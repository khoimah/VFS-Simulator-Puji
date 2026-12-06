"""Tests for VirtualFileSystem core operations, validation, and persistence."""

from pathlib import Path
import tempfile
import unittest

from core.exceptions import (
    VFSCircularError,
    VFSDiskFullError,
    VFSExistsError,
    VFSInvalidPathError,
    VFSNotEmptyError,
    VFSNotFoundError,
    VFSPermissionError,
)
from core.filesystem import VirtualFileSystem


class TestVirtualFileSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.disk_path = Path(self.tmp_dir.name) / "disk.vfs"
        self.vfs = VirtualFileSystem(self.disk_path)
        self.vfs.format(disk_name="TEST_VFS", disk_size=512 * 1024, block_size=1024)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_mkdir_and_nested_folder(self) -> None:
        self.vfs.mkdir("/Documents")
        self.vfs.mkdir("/Documents/College/Semester4")
        entries = self.vfs.list_dir("/Documents/College")
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].name, "Semester4")
        self.assertEqual(entries[0].file_type, "dir")

    def test_duplicate_name_validation(self) -> None:
        self.vfs.mkdir("/Projects")
        with self.assertRaises(VFSExistsError):
            self.vfs.mkdir("/Projects")
        self.vfs.create_file("/notes.txt", "hello")
        with self.assertRaises(VFSExistsError):
            self.vfs.create_file("/notes.txt", "world")

    def test_create_write_read_file(self) -> None:
        self.vfs.create_file("/hello.txt")
        self.assertEqual(self.vfs.read_text("/hello.txt"), "")

        payload = "Halo Sistem Berkas!\n" * 100
        node = self.vfs.write_file("/hello.txt", payload)
        self.assertGreater(node.block_count, 1)
        self.assertEqual(self.vfs.read_text("/hello.txt"), payload)

    def test_delete_file_and_block_deallocation(self) -> None:
        info_before = self.vfs.get_info()
        self.vfs.create_file("/big.txt", "A" * 4096)
        info_mid = self.vfs.get_info()
        self.assertEqual(info_mid["used_blocks"], info_before["used_blocks"] + 4)
        self.assertEqual(info_mid["used_inodes"], info_before["used_inodes"] + 1)

        self.vfs.delete("/big.txt")
        info_after = self.vfs.get_info()
        self.assertEqual(info_after["used_blocks"], info_before["used_blocks"])
        self.assertEqual(info_after["used_inodes"], info_before["used_inodes"])

    def test_delete_folder_empty_and_recursive(self) -> None:
        self.vfs.mkdir("/EmptyDir")
        self.vfs.delete("/EmptyDir", recursive=False)
        with self.assertRaises(VFSNotFoundError):
            self.vfs.get_inode("/EmptyDir")

        self.vfs.mkdir("/Docs/Sub")
        self.vfs.create_file("/Docs/Sub/a.txt", "data")
        with self.assertRaises(VFSNotEmptyError):
            self.vfs.delete("/Docs", recursive=False)

        deleted_count = self.vfs.delete("/Docs", recursive=True)
        self.assertEqual(deleted_count, 3)
        self.assertEqual(self.vfs.get_info()["used_blocks"], 0)
        self.assertEqual(self.vfs.get_info()["used_inodes"], 1)  # Only root

    def test_copy_file_and_folder_independence(self) -> None:
        self.vfs.mkdir("/Documents")
        self.vfs.create_file("/Documents/notes.txt", "Original Content")
        self.vfs.copy("/Documents/notes.txt", "/Documents/backup.txt")
        self.assertEqual(self.vfs.read_text("/Documents/backup.txt"), "Original Content")

        # Modify original, backup must remain unchanged
        self.vfs.write_file("/Documents/notes.txt", "Modified Content")
        self.assertEqual(self.vfs.read_text("/Documents/backup.txt"), "Original Content")

        # Copy folder recursively
        self.vfs.copy("/Documents", "/BackupDocs")
        self.assertEqual(self.vfs.read_text("/BackupDocs/notes.txt"), "Modified Content")
        self.assertEqual(self.vfs.read_text("/BackupDocs/backup.txt"), "Original Content")

    def test_move_file_and_folder_and_circular_check(self) -> None:
        self.vfs.mkdir("/Projects")
        self.vfs.mkdir("/Documents")
        self.vfs.create_file("/notes.txt", "Move me")
        self.vfs.move("/notes.txt", "/Documents/notes.txt")
        self.assertEqual(self.vfs.read_text("/Documents/notes.txt"), "Move me")
        with self.assertRaises(VFSNotFoundError):
            self.vfs.get_inode("/notes.txt")

        self.vfs.move("/Projects", "/Documents/Projects")
        self.assertEqual(self.vfs.get_inode("/Documents/Projects").file_type, "dir")

        # Circular move must be rejected
        with self.assertRaises(VFSCircularError):
            self.vfs.move("/Documents", "/Documents/Projects/Documents")

    def test_disk_full_safety(self) -> None:
        self.vfs.create_file("/keep.txt", "Safe data")
        info = self.vfs.get_info()
        too_big = b"X" * ((info["free_blocks"] + 10) * info["block_size"])
        with self.assertRaises(VFSDiskFullError):
            self.vfs.create_file("/overflow.bin", too_big)

        # Existing file and disk integrity must remain intact
        self.assertEqual(self.vfs.read_text("/keep.txt"), "Safe data")

    def test_path_validation_and_root_protection(self) -> None:
        with self.assertRaises(VFSInvalidPathError):
            self.vfs.normalize_path("/../../etc/passwd")
        with self.assertRaises(VFSInvalidPathError):
            self.vfs.normalize_path("")
        with self.assertRaises(VFSPermissionError):
            self.vfs.delete("/", recursive=True)
        with self.assertRaises(VFSPermissionError):
            self.vfs.move("/", "/somewhere")

    def test_persistence_across_restart(self) -> None:
        self.vfs.mkdir("/Persisted")
        self.vfs.create_file("/Persisted/data.txt", "Tersimpan permanen!")

        # Simulate app restart by creating a new VirtualFileSystem instance
        restarted_vfs = VirtualFileSystem(self.disk_path)
        restarted_vfs.mount()
        self.assertEqual(restarted_vfs.read_text("/Persisted/data.txt"), "Tersimpan permanen!")
        self.assertEqual(restarted_vfs.get_info()["total_files"], 1)
        self.assertEqual(restarted_vfs.get_info()["total_folders"], 2)  # root + Persisted


if __name__ == "__main__":
    unittest.main()
