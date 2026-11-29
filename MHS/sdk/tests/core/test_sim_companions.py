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
        self.assertEqual(_companion_mounts(root, self.card), [])
        plain = {key: value for key, value in self.card.items() if key != "companions"}
        self.assertEqual(_companion_mounts(root, plain), [])


if __name__ == "__main__":
    unittest.main()
