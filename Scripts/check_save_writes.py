"""Run with python -m unittest Scripts.check_save_writes."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from Scripts import functions


class SaveWrites(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(functions, "PROJECT_ROOT", root))
        self.path = root / "Player" / "data.txt"
        self.backups = root / "Settings" / "Backups"
        self.data = {"name": "Zoë", "level": 1}
        self.text = json.dumps(self.data, indent=2, ensure_ascii=False)

    def test_identical_save_skips_replacement_and_backup(self):
        self.assertIs(functions.write_file(self.path, self.text), True)
        mtime = self.path.stat().st_mtime_ns
        self.assertIs(functions.write_file(self.path, self.text), False)
        self.assertEqual(self.path.stat().st_mtime_ns, mtime)
        self.assertEqual(self.path.read_bytes(), self.text.encode("utf-8"))
        self.assertEqual(json.loads(functions.read_text("Player/data")), self.data)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(list(self.backups.glob("save-*.zip")), [])

    def test_changed_legacy_save_is_backed_up_once(self):
        self.path.parent.mkdir()
        legacy = self.text.replace("\n", "\r\n").encode("utf-8")
        self.path.write_bytes(legacy)
        self.assertEqual(json.loads(functions.read_text("Player/data")), self.data)
        changed = json.dumps({**self.data, "level": 2}, indent=2, ensure_ascii=False)
        self.assertIs(functions.write_file(self.path, changed), True)
        self.assertIs(functions.write_file(self.path, changed), False)
        self.assertEqual(self.path.read_bytes(), changed.encode("utf-8"))
        archive, = self.backups.glob("save-*.zip")
        with zipfile.ZipFile(archive) as backup:
            self.assertEqual(backup.read("Player/data.txt"), legacy)

    def test_failed_replace_preserves_original_and_removes_temp_file(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"{}")
        # Isolate the save replacement from the backup's own atomic rename.
        with patch.object(functions, "backup_before_write"), patch.object(
            functions.os, "replace", side_effect=PermissionError
        ):
            with self.assertRaises(PermissionError):
                functions.write_file(self.path, self.text)
        self.assertEqual(self.path.read_bytes(), b"{}")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
