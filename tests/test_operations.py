"""Tests for VFSCommandShell terminal commands."""

from pathlib import Path
import tempfile
import unittest

from core.filesystem import VirtualFileSystem
from core.operations import VFSCommandShell


class TestVFSCommandShell(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.disk_path = Path(self.tmp_dir.name) / "disk.vfs"
        self.vfs = VirtualFileSystem(self.disk_path)
        self.vfs.format(disk_name="SHELL_DISK", disk_size=512 * 1024, block_size=1024)
        self.shell = VFSCommandShell(self.vfs)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_shell_workflow(self) -> None:
        res = self.shell.execute("mkdir Documents")
        self.assertFalse(res.is_error)
        self.assertTrue(res.mutated)

        res = self.shell.execute("cd Documents")
        self.assertEqual(res.output, "/Documents")

        res = self.shell.execute("pwd")
        self.assertEqual(res.output, "/Documents")

        res = self.shell.execute('write notes.txt "Hello Virtual File System"')
        self.assertFalse(res.is_error)

        res = self.shell.execute("cat notes.txt")
        self.assertEqual(res.output, "Hello Virtual File System")

        res = self.shell.execute("ls")
        self.assertIn("notes.txt", res.output)

        res = self.shell.execute("copy notes.txt backup.txt")
        self.assertFalse(res.is_error)

        res = self.shell.execute("move backup.txt /backup_root.txt")
        self.assertFalse(res.is_error)

        res = self.shell.execute("stat /backup_root.txt")
        self.assertIn("Inode ID", res.output)

        res = self.shell.execute("info")
        self.assertIn("SHELL_DISK", res.output)

        res = self.shell.execute("rm /backup_root.txt")
        self.assertFalse(res.is_error)


if __name__ == "__main__":
    unittest.main()
