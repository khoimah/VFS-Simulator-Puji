"""Inode binary structure for files and directories in the VFS."""

from dataclasses import dataclass
import struct
import time

INODE_SIZE = 256
MAX_NAME_BYTES = 128

_INODE_FORMAT = "<IBB128sQIdd12siI"
_INODE_PACKED_SIZE = struct.calcsize(_INODE_FORMAT)

STATUS_FREE = 0
STATUS_ACTIVE = 1

TYPE_FILE = 0
TYPE_DIR = 1


@dataclass
class Inode:
    """Represents a file or directory metadata entry in the VFS inode table."""

    inode_id: int
    name: str
    file_type: str  # "file" or "dir"
    size: int
    parent_id: int
    created_at: float
    modified_at: float
    permissions: str = "rw-r--r--"
    first_block: int = -1
    block_count: int = 0
    status: str = "active"  # "active" or "free"

    @classmethod
    def empty(cls, inode_id: int) -> "Inode":
        """Create a free/unused inode slot."""
        return cls(
            inode_id=inode_id,
            name="",
            file_type="file",
            size=0,
            parent_id=0,
            created_at=0.0,
            modified_at=0.0,
            permissions="---------",
            first_block=-1,
            block_count=0,
            status="free",
        )

    def pack(self) -> bytes:
        """Serialize inode into a fixed 256-byte binary record."""
        status_code = STATUS_ACTIVE if self.status == "active" else STATUS_FREE
        type_code = TYPE_DIR if self.file_type == "dir" else TYPE_FILE
        name_bytes = self.name.encode("utf-8")[:MAX_NAME_BYTES].ljust(MAX_NAME_BYTES, b"\x00")
        perm_bytes = self.permissions.encode("ascii", errors="replace")[:12].ljust(12, b"\x00")

        raw = struct.pack(
            _INODE_FORMAT,
            self.inode_id,
            status_code,
            type_code,
            name_bytes,
            self.size,
            self.parent_id,
            self.created_at,
            self.modified_at,
            perm_bytes,
            self.first_block,
            self.block_count,
        )
        return raw.ljust(INODE_SIZE, b"\x00")

    @classmethod
    def unpack(cls, data: bytes) -> "Inode":
        """Deserialize a 256-byte binary record into an Inode."""
        (
            inode_id,
            status_code,
            type_code,
            name_bytes,
            size,
            parent_id,
            created_at,
            modified_at,
            perm_bytes,
            first_block,
            block_count,
        ) = struct.unpack(_INODE_FORMAT, data[:_INODE_PACKED_SIZE])

        status = "active" if status_code == STATUS_ACTIVE else "free"
        file_type = "dir" if type_code == TYPE_DIR else "file"
        name = name_bytes.rstrip(b"\x00").decode("utf-8", errors="replace")
        permissions = perm_bytes.rstrip(b"\x00").decode("ascii", errors="replace") or "rw-r--r--"

        return cls(
            inode_id=inode_id,
            name=name,
            file_type=file_type,
            size=size,
            parent_id=parent_id,
            created_at=created_at,
            modified_at=modified_at,
            permissions=permissions,
            first_block=first_block,
            block_count=block_count,
            status=status,
        )

    def touch(self) -> None:
        """Update modification timestamp."""
        self.modified_at = time.time()
