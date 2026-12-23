#!/usr/bin/env python3
"""Fetch the upstream clone a driver package needs, at the pinned commit.  Standard library plus ``git``.

The corpus (``labs/``, ``robots/``, ~3,000 repositories) is not part of the open-source repository, but gate G1 to G4 and G7
read the card's ``local_path`` clone at the card's pinned commit.  This fetches just that one repository:

    python3 tools/fetch_clone.py MHS/drivers/labs/tiagocoutinho__julabo          # from a driver directory
    python3 tools/fetch_clone.py gh.tiagocoutinho/julabo                          # or a package id
    python3 tools/fetch_clone.py --exemplars                                      # the four exemplars
    python3 tools/fetch_clone.py <dir> --source /path/to/a/local/clone            # offline: clone from a local path
    python3 tools/fetch_clone.py <dir> --companions                               # also the companions below

It makes a shallow clone of ``upstream.repo_url`` (``--source`` replaces the URL) at exactly ``upstream.commit`` into
``<root>/<local_path>``.  An existing directory is left alone if it is already at the pinned commit and has no local changes;
otherwise the command stops (it never deletes or resets anything).  Exit code 0 on success, 1 on a failure, 2 on usage.

Companion sources.  A card may cite other repositories (``companions``).  With ``--companions`` this also fetches those
that are repositories of the corpus, each into its own ``local_path`` at the commit the citing card pins, and without
their submodules.  A companion with a ``lock`` alias is not one of them: ``tools/fetch_companions.py`` puts it back.

Git submodules.  The gates read a path inside a git submodule from the submodule's own checkout at the commit the pinned
tree records (``mhs.driver.upstream``, SUBMODULES), so a package that names such a path (a MuJoCo model, a cited source
line) needs that submodule too.  After the clone this fetches every submodule whose path the driver package's files
name (``--submodules cited``, the default), every submodule (``all``) or none (``none``), each shallow and at its
gitlink commit, with ``git@github.com:`` URLs read over https; a submodule of such a submodule too, the way the gates
follow two levels.  With ``--source`` a submodule comes from the source
clone's own checkout of it.  A submodule that cannot be fetched is an error: the gate would refuse the paths in it.
One case is a warning instead, in both modes and with ``cited`` and ``all``: a gitlink that the upstream's
``.gitmodules`` names no submodule for (the file is absent, or readable and without an entry whose path is exactly the
gitlink's) has no URL and can be fetched by nobody; the gate decides, since it still refuses a fact that cites a path
inside such a gitlink.  A ``.gitmodules`` that git cannot read, and a path written with a trailing slash, stay errors.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[1]


def git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    # GIT_LFS_SKIP_SMUDGE: a host with git-lfs would download every git-lfs object of the upstream on checkout (1.6 GB
    # for one package). The gates read source text, never those objects, and `mhs sim build` fetches the objects a
    # simulator record names itself, digest by digest; so the clone keeps the pointer files, on every host.
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=cwd, capture_output=True, text=True, check=False,
                          env=dict(os.environ, GIT_LFS_SKIP_SMUDGE="1"))


#: ssh forms of a GitHub URL that an anonymous fetch (CI, a reader without keys) cannot use, and their https form
HTTPS_FOR = {"git@github.com:": "https://github.com/", "ssh://git@github.com/": "https://github.com/"}
#: package files whose text may name a path of the upstream tree
PACKAGE_TEXT = (".py", ".md", ".json", ".txt", ".yaml", ".yml", ".toml")
#: how deep the gates follow submodules (``mhs.driver.upstream``): a submodule of a submodule is depth 2
MAX_DEPTH = 2


def gitlinks(clone: Path) -> list[str]:
    """Paths of the git submodules the checked-out tree records (mode 160000 entries of the index)."""
    listing = git("ls-files", "--stage", cwd=clone).stdout
    return sorted(line.split("\t", 1)[1] for line in listing.splitlines() if line.startswith("160000 ") and "\t" in line)


def gitmodules_paths(clone: Path) -> dict[str, str] | None:
    """``{submodule name: path}`` of the clone's ``.gitmodules``: empty when the file is absent or names no path,
    ``None`` when git cannot read the file.  Read with ``--null``, so a name or a path may hold any character."""
    if not (clone / ".gitmodules").is_file():
        return {}
    result = git("config", "--null", "-f", ".gitmodules", "--get-regexp", r"^submodule\..*\.path$", cwd=clone)
    if result.returncode not in (0, 1):   # 1: no such key in a readable file
        return None
    mapping: dict[str, str] = {}
    for record in result.stdout.split("\0"):
        if not record:
            continue
        key, _, value = record.partition("\n")
        mapping[key[len("submodule."):-len(".path")]] = value
    return mapping


def package_text(root: Path, card: dict) -> str:
    """The text of the driver package's files, where a path of the upstream tree may be named."""
    directory = root / (card.get("driver_dir") or "")
    if not card.get("driver_dir") or not directory.is_dir():
        return ""
    # Not sim.lock.json: its notes list every submodule an export of the simulator run held, which the gate on the
    # fake backend never reads (one upstream records a gitlink that its .gitmodules has no URL for).
    return "\n".join(path.read_text(encoding="utf-8", errors="replace") for path in sorted(directory.iterdir())
                     if path.is_file() and path.suffix in PACKAGE_TEXT and path.name != "sim.lock.json")


def fetch_submodules(root: Path, card: dict, source: str | None, mode: str) -> int:
    """Check out the submodules the package needs at their gitlink commits, and the submodules of those submodules
    (the gates follow two levels, ``mhs.driver.upstream``).  0 when all of them are in place."""
    text = package_text(root, card) if mode == "cited" else ""
    return _fetch_level(root / card["local_path"], "", Path(source) if source else None, mode, text, card, 1)


def _fetch_level(clone: Path, prefix: str, source: Path | None, mode: str, text: str, card: dict, depth: int) -> int:
    status = 0
    for link in gitlinks(clone):
        full = prefix + link   # the path from the outer clone's root, as the package names it
        if mode != "all" and full + "/" not in text:
            continue
        gitlink = git("ls-files", "--stage", "--", link, cwd=clone).stdout.split()[1]
        head = git("rev-parse", "HEAD", cwd=clone / link).stdout.strip() if (clone / link / ".git").exists() else ""
        if head == gitlink:
            print(f"ok      {card['package_id']}: submodule {full} is already at {gitlink[:12]}")
        else:
            mapping = gitmodules_paths(clone)
            if mapping is None:
                print(f"error: {card['package_id']}: git cannot read .gitmodules of {prefix or 'the clone'}, so "
                      f"submodule {full} cannot be looked up", file=sys.stderr)
                status = 1
                continue
            names = [name for name, path in mapping.items() if path == link]
            if not names and any(path != link and path.rstrip("/") == link for path in mapping.values()):
                print(f"error: {card['package_id']}: .gitmodules names submodule {full} with a trailing slash, "
                      f"which git does not accept", file=sys.stderr)
                status = 1
                continue
            if not names:
                # The upstream records a gitlink that its .gitmodules names no submodule for (the file is absent, or
                # readable and without an entry whose path is exactly this one): there is no URL, so nobody can
                # fetch it.  That is reported and is not an error of this fetch; the gate still refuses a fact that
                # cites a path inside it.
                print(f"warning: {card['package_id']}: the upstream records a gitlink at {full} that its "
                      f".gitmodules names no submodule for; it cannot be fetched", file=sys.stderr)
                continue
            config = ["-c", "protocol.file.allow=always"]
            for ssh, https in HTTPS_FOR.items():
                config += ["-c", f"url.{https}.insteadOf={ssh}"]
            if source is not None:  # offline: the source clone's own checkout of the submodule, if it has one
                local = source / link
                if not (local / ".git").exists():
                    print(f"error: {card['package_id']}: the source clone has no checkout of submodule {full}",
                          file=sys.stderr)
                    status = 1
                    continue
                if len(names) != 1:
                    print(f"error: {card['package_id']}: .gitmodules does not name submodule {full} once",
                          file=sys.stderr)
                    status = 1
                    continue
                config += ["-c", f"submodule.{names[0]}.url={local}"]
            result = git(*config, "submodule", "update", "--init", "--depth", "1", "--", link, cwd=clone)
            head = git("rev-parse", "HEAD", cwd=clone / link).stdout.strip() if result.returncode == 0 else ""
            if head != gitlink:
                print(f"error: submodule {full} of {card['package_id']} is not at {gitlink[:12]}: "
                      f"{result.stderr.strip()[-300:] or 'HEAD ' + (head[:12] or '?')}", file=sys.stderr)
                status = 1
                continue
            print(f"fetched {card['package_id']}: submodule {full} at {gitlink[:12]}")
        if depth < MAX_DEPTH:
            status |= _fetch_level(clone / link, full + "/", source / link if source is not None else None, mode,
                                   text, card, depth + 1)
    return status


def load_card(root: Path, target: str) -> dict:
    path = Path(target)
    if not path.is_absolute():
        path = root / path
    if path.is_dir() and (path / "task.json").is_file():
        return json.loads((path / "task.json").read_text(encoding="utf-8"))
    if target.startswith("gh."):
        owner_repo = target[3:].replace("/", "__")
        for track in ("labs", "robots"):
            candidate = root / "MHS" / "registry" / "tasks" / track / f"{owner_repo}.json"
            if candidate.is_file():
                return json.loads(candidate.read_text(encoding="utf-8"))
    raise SystemExit(f"error: {target!r} is neither a driver directory with task.json nor a known package id")


def fetch(root: Path, card: dict, source: str | None, submodules: str = "cited") -> int:
    url = source or card["upstream"]["repo_url"]
    commit = card["upstream"]["commit"]
    dest = root / card["local_path"]
    if dest.exists():
        head = git("rev-parse", "HEAD", cwd=dest).stdout.strip()
        dirty = git("status", "--porcelain", cwd=dest).stdout.strip()
        if head == commit and not dirty:
            print(f"ok      {card['package_id']}: {card['local_path']} is already at {commit[:12]}")
            return 0 if submodules == "none" else fetch_submodules(root, card, source, submodules)
        print(f"error: {card['local_path']} exists (HEAD {head[:12] or '?'}, {'modified' if dirty else 'clean'}) and is not the "
              f"pinned commit {commit[:12]}; remove it yourself if you want a fresh copy", file=sys.stderr)
        return 1
    if not commit:
        print(f"error: {card['package_id']} has no pinned commit (an empty upstream)", file=sys.stderr)
        return 1
    dest.mkdir(parents=True)
    steps = [
        ("init", ["init", "--quiet"]),
        ("remote", ["remote", "add", "origin", url]),
        ("fetch", ["fetch", "--quiet", "--depth", "1", "origin", commit]),
        ("checkout", ["checkout", "--quiet", "--detach", "FETCH_HEAD"]),
    ]
    for name, args in steps:
        result = git(*args, cwd=dest)
        if result.returncode != 0:
            print(f"error: git {name} failed for {card['package_id']}: {result.stderr.strip()[-300:]}", file=sys.stderr)
            return 1
    head = git("rev-parse", "HEAD", cwd=dest).stdout.strip()
    if head != commit:
        print(f"error: fetched {head[:12]}, expected {commit[:12]}", file=sys.stderr)
        return 1
    print(f"fetched {card['package_id']}: {card['local_path']} at {commit[:12]} from {url}")
    return 0 if submodules == "none" else fetch_submodules(root, card, source, submodules)


def fetch_corpus_companions(root: Path, card: dict) -> int:
    """The companions of ``card`` that are repositories of the corpus (no ``lock``), at the commit ``card`` pins."""
    status = 0
    for item in card.get("companions") or []:
        if not isinstance(item, dict) or "lock" in item:
            continue
        companion = load_card(root, str(item.get("package_id")))
        if (item.get("commit"), item.get("local_path")) != (companion["upstream"]["commit"], companion["local_path"]):
            # the corpus holds one checkout of a repository, at the commit of its own card
            print(f"error: {card['package_id']}: companion {item.get('package_id')} is pinned at "
                  f"{str(item.get('commit'))[:12]} in {item.get('local_path')}, and its own card says "
                  f"{str(companion['upstream']['commit'])[:12]} in {companion['local_path']}", file=sys.stderr)
            status = 1
            continue
        status |= fetch(root, companion, None, "none")
    return status


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("targets", nargs="*", help="driver directories or package ids (gh.owner/repo)")
    parser.add_argument("--exemplars", action="store_true", help="the packages listed in MHS/drivers/EXEMPLARS.txt")
    parser.add_argument("--source", help="clone from this path or URL instead of the card's repo_url (one target only)")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repository root (default: found from this file)")
    parser.add_argument("--submodules", choices=("cited", "all", "none"), default="cited",
                        help="git submodules to fetch at their gitlink commits: those whose path the driver package "
                             "names (default), all, or none")
    parser.add_argument("--companions", action="store_true", help="also fetch the corpus repositories a card cites as "
                        "companions (those without a lock alias)")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    targets = list(args.targets)
    if args.exemplars:
        listing = root / "MHS" / "drivers" / "EXEMPLARS.txt"
        targets += [line.strip() for line in listing.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not targets:
        parser.error("name a driver directory or a package id, or pass --exemplars")
    if args.source and len(targets) != 1:
        parser.error("--source works with exactly one target")
    if args.source and args.companions:
        parser.error("--source is offline and names one clone; fetch each companion with its own --source")
    status = 0
    for target in targets:
        card = load_card(root, target)
        status |= fetch(root, card, args.source, args.submodules)
        if args.companions:
            status |= fetch_corpus_companions(root, card)
    return status


if __name__ == "__main__":
    sys.exit(main())
