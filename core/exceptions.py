"""Custom exceptions for the Virtual File System (VFS)."""


class VFSError(Exception):
    """Base exception for all VFS errors."""


class VFSNotInitializedError(VFSError):
    """Raised when an operation is attempted on an unmounted/unformatted VFS."""


class VFSCorruptError(VFSError):
    """Raised when disk.vfs fails signature, checksum, or structural validation."""


class VFSNotFoundError(VFSError):
    """Raised when a virtual file or directory does not exist."""


class VFSExistsError(VFSError):
    """Raised when a file or directory with the same name already exists."""


class VFSInvalidPathError(VFSError):
    """Raised when a virtual path is malformed, empty, or invalid."""


class VFSDiskFullError(VFSError):
    """Raised when there are not enough free blocks or free inodes."""


class VFSNotEmptyError(VFSError):
    """Raised when attempting to non-recursively delete a non-empty directory."""


class VFSPermissionError(VFSError):
    """Raised when an operation is forbidden (e.g., deleting or moving root /)."""


class VFSCircularError(VFSError):
    """Raised when moving or copying a directory into itself or its descendant."""
