"""Low-level virtual disk file (disk.vfs) storage and atomic persistence."""

import os
from pathlib import Path
import shutil
import time
from typing import Dict, List, Tuple

from core.block_manager import BLOCK_ENTRY_SIZE, BlockManager
from core.exceptions import VFSCorruptError, VFSNotInitializedError
from core.inode import INODE_SIZE, Inode
from core.superblock import SUPERBLOCK_SIZE, Superblock

DEFAULT_DISK_SIZE = 10 * 1024 * 1024  # 10 MB
DEFAULT_BLOCK_SIZE = 1024
MIN_DISK_SIZE = 256 * 1024  # 256 KB


class VirtualDiskStorage:
    """Handles binary layout, block I/O, and atomic commits on disk.vfs."""

    def __init__(self, disk_path: str | Path) -> None:
        self.disk_path = Path(disk_path)

    def exists(self) -> bool:
        return self.disk_path.is_file()

    @staticmethod
    def compute_layout(disk_size: int, block_size: int) -> Tuple[int, int, int, int, int]:
        """Compute (max_inodes, total_blocks, bitmap_offset, inode_table_offset, data_offset)."""
        if disk_size < MIN_DISK_SIZE:
            raise ValueError(f"Ukuran disk minimal {MIN_DISK_SIZE // 1024} KB.")
        if block_size not in (512, 1024, 2048, 4096):
            raise ValueError("Block size harus 512, 1024, 2048, atau 4096 bytes.")

        max_inodes = max(64, min(4096, disk_size // 8192))
        bitmap_offset = SUPERBLOCK_SIZE
        # Solve: data_offset + total_blocks * block_size <= disk_size
        # where data_offset = SUPERBLOCK_SIZE + total_blocks * 4 + max_inodes * INODE_SIZE
        fixed_overhead = SUPERBLOCK_SIZE + max_inodes * INODE_SIZE
        remaining = disk_size - fixed_overhead
        total_blocks = remaining // (block_size + BLOCK_ENTRY_SIZE)
        if total_blocks < 16:
            raise ValueError("Ukuran disk terlalu kecil untuk menampung metadata dan block.")

        inode_table_offset = bitmap_offset + total_blocks * BLOCK_ENTRY_SIZE
        data_offset = inode_table_offset + max_inodes * INODE_SIZE
        return max_inodes, total_blocks, bitmap_offset, inode_table_offset, data_offset

    def format_disk(
        self,
        disk_name: str = "VFS_DISK",
        disk_size: int = DEFAULT_DISK_SIZE,
        block_size: int = DEFAULT_BLOCK_SIZE,
    ) -> Tuple[Superblock, BlockManager, List[Inode]]:
        """Create and atomically write a brand-new formatted disk.vfs."""
        max_inodes, total_blocks, bitmap_offset, inode_table_offset, data_offset = (
            self.compute_layout(disk_size, block_size)
        )

        now = time.time()
        superblock = Superblock(
            disk_name=disk_name.strip() or "VFS_DISK",
            total_capacity=disk_size,
            block_size=block_size,
            total_blocks=total_blocks,
            used_blocks=0,
            free_blocks=total_blocks,
            max_inodes=max_inodes,
            used_inodes=1,  # Root inode
            root_inode=0,
            bitmap_offset=bitmap_offset,
            inode_table_offset=inode_table_offset,
            data_offset=data_offset,
            created_at=now,
            modified_at=now,
        )

        block_manager = BlockManager(total_blocks=total_blocks)
        inodes = [Inode.empty(i) for i in range(max_inodes)]
        inodes[0] = Inode(
            inode_id=0,
            name="/",
            file_type="dir",
            size=0,
            parent_id=0,
            created_at=now,
            modified_at=now,
            permissions="rwxr-xr-x",
            first_block=-1,
            block_count=0,
            status="active",
        )

        self.disk_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.disk_path.with_suffix(self.disk_path.suffix + ".tmp")

        try:
            with open(tmp_path, "wb") as f:
                f.write(superblock.pack())
                f.write(block_manager.pack())
                for inode in inodes:
                    f.write(inode.pack())
                # Pre-allocate exact disk size with zeroed data blocks
                remaining_bytes = disk_size - data_offset
                chunk = b"\x00" * min(remaining_bytes, 1024 * 1024)
                written = 0
                while written < remaining_bytes:
                    to_write = min(len(chunk), remaining_bytes - written)
                    f.write(chunk[:to_write])
                    written += to_write
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.disk_path)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise

        return superblock, block_manager, inodes

    def load_disk(self) -> Tuple[Superblock, BlockManager, List[Inode]]:
        """Load and validate Superblock, BlockManager, and Inode table from disk.vfs."""
        if not self.exists():
            raise VFSNotInitializedError(f"File disk virtual '{self.disk_path}' tidak ditemukan.")

        file_size = self.disk_path.stat().st_size
        if file_size < SUPERBLOCK_SIZE:
            raise VFSCorruptError("File disk.vfs terlalu kecil atau rusak.")

        with open(self.disk_path, "rb") as f:
            sb_raw = f.read(SUPERBLOCK_SIZE)
            superblock = Superblock.unpack(sb_raw)

            min_expected = superblock.data_offset + superblock.total_blocks * superblock.block_size
            if file_size < min_expected:
                raise VFSCorruptError(
                    f"Ukuran disk.vfs ({file_size} B) lebih kecil dari metadata ({min_expected} B)."
                )

            f.seek(superblock.bitmap_offset)
            bm_raw = f.read(superblock.total_blocks * BLOCK_ENTRY_SIZE)
            block_manager = BlockManager.unpack(bm_raw, superblock.total_blocks)

            f.seek(superblock.inode_table_offset)
            inodes_raw = f.read(superblock.max_inodes * INODE_SIZE)
            if len(inodes_raw) < superblock.max_inodes * INODE_SIZE:
                raise VFSCorruptError("Tabel inode pada disk.vfs terpotong.")

            inodes: List[Inode] = []
            for i in range(superblock.max_inodes):
                start = i * INODE_SIZE
                inodes.append(Inode.unpack(inodes_raw[start : start + INODE_SIZE]))

        if not inodes or inodes[0].status != "active" or inodes[0].file_type != "dir":
            raise VFSCorruptError("Root inode (/) tidak valid atau hilang.")

        return superblock, block_manager, inodes

    def read_blocks(self, superblock: Superblock, block_indices: List[int]) -> bytes:
        """Read and concatenate data from the given block indices."""
        if not block_indices:
            return b""
        chunks: List[bytes] = []
        with open(self.disk_path, "rb") as f:
            for blk_idx in block_indices:
                offset = superblock.data_offset + blk_idx * superblock.block_size
                f.seek(offset)
                chunks.append(f.read(superblock.block_size))
        return b"".join(chunks)

    def commit(
        self,
        superblock: Superblock,
        block_manager: BlockManager,
        inodes: List[Inode],
        block_updates: Dict[int, bytes] | None = None,
    ) -> None:
        """Atomically persist metadata and modified data blocks to disk.vfs."""
        if not self.exists():
            raise VFSNotInitializedError("Disk virtual belum dibuat.")

        tmp_path = self.disk_path.with_suffix(self.disk_path.suffix + ".tmp")
        try:
            shutil.copyfile(self.disk_path, tmp_path)
            with open(tmp_path, "r+b") as f:
                f.seek(0)
                f.write(superblock.pack())

                f.seek(superblock.bitmap_offset)
                f.write(block_manager.pack())

                f.seek(superblock.inode_table_offset)
                inode_bytes = b"".join(inode.pack() for inode in inodes)
                f.write(inode_bytes)

                if block_updates:
                    bs = superblock.block_size
                    for blk_idx, raw in block_updates.items():
                        offset = superblock.data_offset + blk_idx * bs
                        f.seek(offset)
                        padded = raw[:bs].ljust(bs, b"\x00")
                        f.write(padded)

                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.disk_path)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
