"""Superblock binary structure and metadata for the Virtual File System."""

from dataclasses import dataclass
import struct
import time
import zlib

from core.exceptions import VFSCorruptError

MAGIC_NUMBER = b"VFS_PUJI"
FS_VERSION = 1
SUPERBLOCK_SIZE = 1024

# Little-endian binary layout (150 bytes payload + 4 bytes CRC32 = 154 bytes)
_BODY_FORMAT = "<8sH64sQIIIIIIIQQQdd"
_CRC_FORMAT = "<I"
_FULL_FORMAT = _BODY_FORMAT + "I"
_BODY_SIZE = struct.calcsize(_BODY_FORMAT)
_FULL_SIZE = struct.calcsize(_FULL_FORMAT)


@dataclass
class Superblock:
    """Stores filesystem-wide metadata at offset 0 of disk.vfs."""

    disk_name: str
    total_capacity: int
    block_size: int
    total_blocks: int
    used_blocks: int
    free_blocks: int
    max_inodes: int
    used_inodes: int
    root_inode: int
    bitmap_offset: int
    inode_table_offset: int
    data_offset: int
    created_at: float
    modified_at: float
    version: int = FS_VERSION
    magic: bytes = MAGIC_NUMBER

    def pack(self) -> bytes:
        """Serialize superblock to a fixed 1024-byte block with CRC32 checksum."""
        name_bytes = self.disk_name.encode("utf-8")[:64].ljust(64, b"\x00")
        body = struct.pack(
            _BODY_FORMAT,
            self.magic,
            self.version,
            name_bytes,
            self.total_capacity,
            self.block_size,
            self.total_blocks,
            self.used_blocks,
            self.free_blocks,
            self.max_inodes,
            self.used_inodes,
            self.root_inode,
            self.bitmap_offset,
            self.inode_table_offset,
            self.data_offset,
            self.created_at,
            self.modified_at,
        )
        checksum = zlib.crc32(body) & 0xFFFFFFFF
        raw = body + struct.pack(_CRC_FORMAT, checksum)
        return raw.ljust(SUPERBLOCK_SIZE, b"\x00")

    @classmethod
    def unpack(cls, data: bytes) -> "Superblock":
        """Deserialize and validate a superblock from raw bytes."""
        if len(data) < _FULL_SIZE:
            raise VFSCorruptError("Superblock data is truncated.")

        body = data[:_BODY_SIZE]
        (stored_crc,) = struct.unpack(_CRC_FORMAT, data[_BODY_SIZE:_FULL_SIZE])
        computed_crc = zlib.crc32(body) & 0xFFFFFFFF
        if stored_crc != computed_crc:
            raise VFSCorruptError("Superblock checksum mismatch (disk.vfs may be corrupt).")

        (
            magic,
            version,
            name_bytes,
            total_capacity,
            block_size,
            total_blocks,
            used_blocks,
            free_blocks,
            max_inodes,
            used_inodes,
            root_inode,
            bitmap_offset,
            inode_table_offset,
            data_offset,
            created_at,
            modified_at,
        ) = struct.unpack(_BODY_FORMAT, body)

        if magic != MAGIC_NUMBER:
            raise VFSCorruptError("Invalid VFS signature: not a valid disk.vfs file.")
        if version != FS_VERSION:
            raise VFSCorruptError(f"Unsupported VFS version: {version}.")
        if block_size not in (512, 1024, 2048, 4096):
            raise VFSCorruptError(f"Invalid block size in superblock: {block_size}.")
        if used_blocks + free_blocks != total_blocks:
            raise VFSCorruptError("Inconsistent block counts in superblock.")

        disk_name = name_bytes.rstrip(b"\x00").decode("utf-8", errors="replace") or "VFS_DISK"
        return cls(
            disk_name=disk_name,
            total_capacity=total_capacity,
            block_size=block_size,
            total_blocks=total_blocks,
            used_blocks=used_blocks,
            free_blocks=free_blocks,
            max_inodes=max_inodes,
            used_inodes=used_inodes,
            root_inode=root_inode,
            bitmap_offset=bitmap_offset,
            inode_table_offset=inode_table_offset,
            data_offset=data_offset,
            created_at=created_at,
            modified_at=modified_at,
            version=version,
            magic=magic,
        )

    def touch(self) -> None:
        """Update modified timestamp."""
        self.modified_at = time.time()
