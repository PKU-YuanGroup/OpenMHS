"""The gate container of a simulator record gets the companion clones its task card declares, read-only."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mhs.simenv import _companion_mounts

REPO = Path(__file__).resolve().parents[4]
#: A shipped card with lock companions (clones fetched under work/companions and listed in LOCK.json).
CARD = REPO / "MHS" / "drivers" / "robots" / "rigbetellabs__tortoisebot" / "task.json"


class CompanionMountTests(unittest.TestCase):
    def setUp(self) -> None:
        self.card = json.loads(CARD.read_text(encoding="utf-8"))
        self.entries = [item for item in self.card["companions"] if "lock" in item]
        self.assertTrue(self.entries, "the fixture card has no lock companion any more")
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name).resolve()

    def _tree(self, *, linked: bool, clones: bool = True) -> Path:
        """A project root whose work/companions is a directory, or a link to a directory elsewhere (the corpus)."""
        root = self.tmp / "root"
        root.mkdir()
        store = self.tmp / "elsewhere" / "companions" if linked else root / "work" / "companions"
        store.mkdir(parents=True)
        if linked:
            (root / "work").mkdir()
            (root / "work" / "companions").symlink_to(store)
        (store / "LOCK.json").write_text("{}", encoding="utf-8")
        if clones:
            for item in self.entries:
                (store / Path(item["local_path"]).name).mkdir()
        return root

    def test_each_clone_and_the_lock_file_are_mounted_read_only_at_their_resolved_paths(self) -> None:
        root = self._tree(linked=True)
        mounts = _companion_mounts(root, self.card)
        store = (self.tmp / "elsewhere" / "companions").resolve()
        expected = sorted([store / Path(item["local_path"]).name for item in self.entries] + [store / "LOCK.json"])
        self.assertEqual(mounts, [f"{path}:{path}:ro" for path in expected])
        # The link in the tree points at these paths, so the same paths must exist inside the container.
        self.assertTrue(all(str(root) not in mount for mount in mounts))

    def test_a_directory_in_the_tree_is_mounted_at_its_own_path(self) -> None:
        root = self._tree(linked=False)
        mounts = _companion_mounts(root, self.card)
        self.assertEqual(len(mounts), len(self.entries) + 1)
        self.assertTrue(all(mount.startswith(str(root / "work" / "companions")) and mount.endswith(":ro")
                            for mount in mounts))

    def test_a_missing_clone_is_not_mounted_and_a_card_without_companions_adds_nothing(self) -> None:
        root = self._tree(linked=True, clones=False)
        warnings: list[str] = []
        self.assertEqual(_companion_mounts(root, self.card, warnings=warnings), [])
        self.assertEqual(warnings, [])
        plain = {key: value for key, value in self.card.items() if key != "companions"}
        self.assertEqual(_companion_mounts(root, plain), [])

    def _corpus(self, local_path: str) -> dict:
        return {
            "package_id": "gh.example/card",
            "companions": [{
                "alias": "helper",
                "package_id": "gh.example/helper",
                "commit": "a" * 40,
                "profile": "ros2-humble-gzsim6",
                "local_path": local_path,
                "version_evidence": [{"side": "companion", "ref": "README.md:1", "token": "x"}],
            }],
        }

    def _lock_card(self, local_path: str) -> dict:
        return {
            "package_id": "gh.example/card",
            "companions": [{
                "alias": "gz_sim",
                "package_id": "gh.example/helper",
                "commit": "a" * 40,
                "profile": "ros2-humble-gzsim6",
                "local_path": local_path,
                "lock": "owner__repo@main",
                "ref": "main",
                "version_evidence": [{"side": "companion", "ref": "README.md:1", "token": "x"}],
            }],
        }

    def test_a_corpus_path_with_dotdot_is_not_mounted(self) -> None:
        root = self.tmp / "root"
        escaped = root / "escaped"
        escaped.mkdir(parents=True)
        warnings: list[str] = []
        mounts = _companion_mounts(root, self._corpus("labs/../escaped"), warnings=warnings)
        self.assertEqual(mounts, [])
        self.assertTrue(any(".." in item and "labs/../escaped" in item for item in warnings), warnings)
        missing: list[str] = []
        self.assertEqual(_companion_mounts(root, self._corpus("labs/../missing"), warnings=missing), [])
        self.assertTrue(any(".." in item and "labs/../missing" in item for item in missing), missing)

    def test_a_corpus_symlink_that_leaves_labs_is_not_mounted(self) -> None:
        root = self.tmp / "root"
        parent = root / "labs" / "acme"
        parent.mkdir(parents=True)
        outside = self.tmp / "outside-corpus"
        outside.mkdir()
        (parent / "helper").symlink_to(outside)
        warnings: list[str] = []
        mounts = _companion_mounts(root, self._corpus("labs/acme/helper"), warnings=warnings)
        self.assertEqual(mounts, [])
        self.assertTrue(any("outside" in item and str(outside.resolve()) in item for item in warnings), warnings)

    def test_an_absolute_corpus_path_and_a_lock_path_with_dotdot_are_warnings(self) -> None:
        root = self.tmp / "root"
        root.mkdir()
        cases = (
            self._corpus("/tmp/helper"),
            self._lock_card("work/companions/../owner__repo@aaaaaaaaaaaa"),
            self._lock_card("/tmp/owner__repo@aaaaaaaaaaaa"),
        )
        for card in cases:
            warnings: list[str] = []
            local_path = card["companions"][0]["local_path"]
            self.assertEqual(_companion_mounts(root, card, warnings=warnings), [], local_path)
            self.assertTrue(any("companion not mounted:" in item and "local_path" in item for item in warnings),
                            (local_path, warnings))
        # ``..`` is refused as written, before the path is resolved.
        labs = root / "labs"
        labs.mkdir()
        warnings = []
        self.assertEqual(_companion_mounts(root, self._corpus("labs/foo/.."), warnings=warnings), [])
        self.assertTrue(any(".." in item and "labs/foo/.." in item for item in warnings), warnings)

    def test_a_dotdot_path_that_resolves_inside_labs_is_not_mounted(self) -> None:
        root = self.tmp / "root"
        real = root / "labs" / "owner" / "repo"
        real.mkdir(parents=True)
        alias = root / "alias"
        alias.symlink_to(real)
        warnings: list[str] = []
        mounts = _companion_mounts(root, self._corpus("labs/../alias"), warnings=warnings)
        self.assertEqual(mounts, [])
        self.assertTrue(alias.resolve() == real.resolve())
        self.assertTrue(any(".." in item and "labs/../alias" in item for item in warnings), warnings)

    def test_a_lock_clone_symlink_that_leaves_the_companions_root_is_not_mounted(self) -> None:
        root = self.tmp / "proj"
        name = "owner__repo@" + ("a" * 12)
        store = root / "work" / "companions"
        store.mkdir(parents=True)
        outside = self.tmp / "escaped-clone"
        outside.mkdir()
        (store / name).symlink_to(outside)
        (store / "LOCK.json").write_text("{}\n", encoding="utf-8")
        warnings: list[str] = []
        mounts = _companion_mounts(root, self._lock_card(f"work/companions/{name}"), warnings=warnings)
        self.assertEqual(mounts, [])
        self.assertTrue(any(str(outside.resolve()) in item and "outside" in item for item in warnings), warnings)

    def test_a_lock_file_symlink_that_leaves_is_not_mounted_with_the_clone(self) -> None:
        root = self.tmp / "proj"
        name = "owner__repo@" + ("a" * 12)
        store = root / "work" / "companions"
        clone = store / name
        clone.mkdir(parents=True)
        secret = self.tmp / "secret.json"
        secret.write_text("nope\n", encoding="utf-8")
        (store / "LOCK.json").symlink_to(secret)
        warnings: list[str] = []
        mounts = _companion_mounts(root, self._lock_card(f"work/companions/{name}"), warnings=warnings)
        resolved = clone.resolve()
        self.assertEqual(mounts, [f"{resolved}:{resolved}:ro"])
        self.assertTrue(any("LOCK.json" in item and "outside" in item for item in warnings), warnings)

    def test_companions_root_mounts_its_own_clones_and_refuses_a_link_out(self) -> None:
        root = self.tmp / "proj"
        root.mkdir()
        name = "owner__repo@" + ("a" * 12)
        custom = self.tmp / "custom"
        clone = custom / name
        clone.mkdir(parents=True)
        (custom / "LOCK.json").write_text("{}\n", encoding="utf-8")
        card = self._lock_card(f"work/companions/{name}")
        warnings: list[str] = []
        mounts = _companion_mounts(root, card, companions_root=custom, warnings=warnings)
        resolved = clone.resolve()
        lock = (custom / "LOCK.json").resolve()
        self.assertEqual(warnings, [])
        self.assertEqual(mounts, [f"{path}:{path}:ro" for path in sorted((resolved, lock))])
        outside = self.tmp / "custom-outside"
        outside.mkdir()
        clone.rmdir()
        clone.symlink_to(outside)
        warnings = []
        self.assertEqual(
            _companion_mounts(root, card, companions_root=custom, warnings=warnings), [],
        )
        self.assertTrue(any(str(outside.resolve()) in item for item in warnings), warnings)


if __name__ == "__main__":
    unittest.main()
