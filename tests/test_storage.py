"""Tests for low-level Superblock, Inode, BlockManager, and VirtualDiskStorage."""

from pathlib import Path
import tempfile
import unittest

from core.block_manager import BLOCK_EOF, BLOCK_FREE, BlockManager
from core.exceptions import VFSCorruptError, VFSDiskFullError
from core.inode import INODE_SIZE, Inode
from core.storage import VirtualDiskStorage
from core.superblock import SUPERBLOCK_SIZE, Superblock


class TestStorageAndStructures(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.disk_path = Path(self.tmp_dir.name) / "disk.vfs"
        self.storage = VirtualDiskStorage(self.disk_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_superblock_pack_unpack_and_corruption(self) -> None:
        sb = Superblock(
            disk_name="TEST_DISK",
            total_capacity=1024 * 1024,
            block_size=1024,
            total_blocks=900,
            used_blocks=10,
            free_blocks=890,
            max_inodes=128,
            used_inodes=1,
            root_inode=0,
            bitmap_offset=1024,
            inode_table_offset=4624,
            data_offset=37392,
            created_at=1700000000.0,
            modified_at=1700000001.0,
        )
        packed = sb.pack()
        self.assertEqual(len(packed), SUPERBLOCK_SIZE)
        unpacked = Superblock.unpack(packed)
        self.assertEqual(unpacked.disk_name, "TEST_DISK")
        self.assertEqual(unpacked.total_blocks, 900)

        # Corrupt a byte and verify checksum catches it
        corrupted = bytearray(packed)
        corrupted[12] ^= 0xFF
        with self.assertRaises(VFSCorruptError):
            Superblock.unpack(bytes(corrupted))

    def test_inode_pack_unpack(self) -> None:
        inode = Inode(
            inode_id=5,
            name="catatan.txt",
            file_type="file",
            size=2048,
            parent_id=0,
            created_at=1700000000.0,
            modified_at=1700000005.0,
            permissions="rw-r--r--",
            first_block=12,
            block_count=2,
            status="active",
        )
        packed = inode.pack()
        self.assertEqual(len(packed), INODE_SIZE)
        unpacked = Inode.unpack(packed)
        self.assertEqual(unpacked.inode_id, 5)
        self.assertEqual(unpacked.name, "catatan.txt")
        self.assertEqual(unpacked.first_block, 12)
        self.assertEqual(unpacked.block_count, 2)

    def test_block_allocation_and_deallocation(self) -> None:
        bm = BlockManager(total_blocks=10)
        self.assertEqual(bm.free_blocks, 10)
        self.assertEqual(bm.used_blocks, 0)

        chain = bm.allocate(4)
        self.assertEqual(len(chain), 4)
        self.assertEqual(bm.used_blocks, 4)
        self.assertEqual(bm.free_blocks, 6)
        self.assertEqual(bm.get_chain(chain[0]), chain)
        self.assertEqual(bm.table[chain[-1]], BLOCK_EOF)

        # Allocating more than free should fail without mutating
        with self.assertRaises(VFSDiskFullError):
            bm.allocate(7)
        self.assertEqual(bm.used_blocks, 4)

        freed = bm.deallocate(chain[0])
        self.assertEqual(freed, chain)
        self.assertEqual(bm.used_blocks, 0)
        self.assertEqual(bm.free_blocks, 10)
        self.assertTrue(all(x == BLOCK_FREE for x in bm.table))

    def test_format_disk_and_load(self) -> None:
        disk_size = 512 * 1024  # 512 KB
        sb, bm, inodes = self.storage.format_disk("PUJI_DISK", disk_size, 512)
        self.assertTrue(self.disk_path.is_file())
        self.assertEqual(self.disk_path.stat().st_size, disk_size)
        self.assertEqual(sb.disk_name, "PUJI_DISK")
        self.assertEqual(sb.used_inodes, 1)
        self.assertEqual(inodes[0].name, "/")

        loaded_sb, loaded_bm, loaded_inodes = self.storage.load_disk()
        self.assertEqual(loaded_sb.disk_name, "PUJI_DISK")
        self.assertEqual(loaded_bm.total_blocks, bm.total_blocks)
        self.assertEqual(loaded_inodes[0].file_type, "dir")


if __name__ == "__main__":
    unittest.main()
