"""Core Virtual File System (VFS) engine managing inodes, paths, and operations."""

import math
from pathlib import Path
import threading
import time
from typing import Dict, List, Tuple

from core.block_manager import BLOCK_EOF, BlockManager
from core.exceptions import (
    VFSCircularError,
    VFSDiskFullError,
    VFSExistsError,
    VFSInvalidPathError,
    VFSNotEmptyError,
    VFSNotFoundError,
    VFSNotInitializedError,
    VFSPermissionError,
)
from core.inode import Inode, MAX_NAME_BYTES
from core.storage import DEFAULT_BLOCK_SIZE, DEFAULT_DISK_SIZE, VirtualDiskStorage
from core.superblock import Superblock


class VirtualFileSystem:
    """High-level VFS controller backed by disk.vfs."""

    def __init__(self, disk_path: str | Path = "disk.vfs") -> None:
        self.storage = VirtualDiskStorage(disk_path)
        self.superblock: Superblock | None = None
        self.block_manager: BlockManager | None = None
        self.inodes: List[Inode] = []
        self._lock = threading.RLock()

    @property
    def is_mounted(self) -> bool:
        return self.superblock is not None and self.block_manager is not None

    def _require_mounted(self) -> None:
        if not self.is_mounted:
            raise VFSNotInitializedError("Virtual disk belum dimount atau belum diformat.")

    # ------------------------------------------------------------------
    # Mount & Format
    # ------------------------------------------------------------------

    def format(
        self,
        disk_name: str = "VFS_DISK",
        disk_size: int = DEFAULT_DISK_SIZE,
        block_size: int = DEFAULT_BLOCK_SIZE,
    ) -> Superblock:
        """Format (or reformat) disk.vfs and mount the fresh filesystem."""
        with self._lock:
            sb, bm, inodes = self.storage.format_disk(
                disk_name=disk_name,
                disk_size=disk_size,
                block_size=block_size,
            )
            self.superblock = sb
            self.block_manager = bm
            self.inodes = inodes
            return sb

    def mount(self) -> Superblock:
        """Load and validate an existing disk.vfs into memory."""
        with self._lock:
            sb, bm, inodes = self.storage.load_disk()
            self.superblock = sb
            self.block_manager = bm
            self.inodes = inodes
            return sb

    # ------------------------------------------------------------------
    # Path & Name Validation
    # ------------------------------------------------------------------

    @staticmethod
    def validate_name(name: str) -> str:
        """Validate a single file or directory name."""
        if not name or not name.strip():
            raise VFSInvalidPathError("Nama file atau folder tidak boleh kosong.")
        if "\x00" in name or "/" in name or "\\" in name:
            raise VFSInvalidPathError(f"Nama tidak valid: '{name}'.")
        if name in (".", ".."):
            raise VFSInvalidPathError(f"Nama tidak diperbolehkan: '{name}'.")
        if len(name.encode("utf-8")) > MAX_NAME_BYTES:
            raise VFSInvalidPathError(
                f"Nama '{name}' melebihi batas maksimal {MAX_NAME_BYTES} bytes."
            )
        return name

    @staticmethod
    def normalize_path(path: str, cwd: str = "/") -> str:
        """Normalize a virtual path safely within VFS root (/)."""
        if not isinstance(path, str) or not path.strip():
            raise VFSInvalidPathError("Path tidak boleh kosong.")
        if "\x00" in path:
            raise VFSInvalidPathError("Path mengandung karakter ilegal.")

        cleaned = path.strip().replace("\\", "/")
        if not cleaned.startswith("/"):
            base = cwd.strip().replace("\\", "/") or "/"
            cleaned = f"{base.rstrip('/')}/{cleaned}"

        parts: List[str] = []
        for segment in cleaned.split("/"):
            if not segment or segment == ".":
                continue
            if segment == "..":
                if not parts:
                    raise VFSInvalidPathError(
                        "Akses ditolak: path traversal keluar dari root VFS (/)."
                    )
                parts.pop()
            else:
                parts.append(segment)

        return "/" + "/".join(parts)

    @staticmethod
    def split_path(norm_path: str) -> Tuple[str, str]:
        """Split normalized path into (parent_path, name)."""
        if norm_path == "/":
            return "/", "/"
        idx = norm_path.rfind("/")
        parent = norm_path[:idx] or "/"
        name = norm_path[idx + 1 :]
        return parent, name

    # ------------------------------------------------------------------
    # Internal Inode Helpers
    # ------------------------------------------------------------------

    def _find_child(self, parent_id: int, name: str) -> Inode | None:
        for inode in self.inodes:
            if (
                inode.status == "active"
                and inode.inode_id != 0
                and inode.parent_id == parent_id
                and inode.name == name
            ):
                return inode
        return None

    def _get_children(self, dir_id: int) -> List[Inode]:
        return [
            inode
            for inode in self.inodes
            if inode.status == "active" and inode.inode_id != 0 and inode.parent_id == dir_id
        ]

    def _resolve_inode(self, path: str, cwd: str = "/") -> Inode:
        self._require_mounted()
        norm = self.normalize_path(path, cwd)
        if norm == "/":
            return self.inodes[0]

        curr = self.inodes[0]
        for segment in norm.strip("/").split("/"):
            if curr.file_type != "dir":
                raise VFSNotFoundError(f"'{curr.name}' bukan direktori.")
            nxt = self._find_child(curr.inode_id, segment)
            if nxt is None:
                raise VFSNotFoundError(f"Path tidak ditemukan: '{norm}'.")
            curr = nxt
        return curr

    def _alloc_inode(self) -> Inode:
        for inode in self.inodes:
            if inode.status == "free":
                return inode
        raise VFSDiskFullError("Inode penuh: tidak ada slot inode kosong tersisa.")

    def _sync_superblock_counts(self) -> None:
        assert self.superblock is not None and self.block_manager is not None
        self.superblock.used_blocks = self.block_manager.used_blocks
        self.superblock.free_blocks = self.block_manager.free_blocks
        self.superblock.used_inodes = sum(1 for i in self.inodes if i.status == "active")
        self.superblock.touch()

    def get_full_path(self, inode_id: int) -> str:
        """Reconstruct absolute virtual path for an inode ID."""
        self._require_mounted()
        if inode_id == 0:
            return "/"
        parts: List[str] = []
        curr = self.inodes[inode_id]
        visited = set()
        while curr.inode_id != 0:
            if curr.inode_id in visited:
                break
            visited.add(curr.inode_id)
            parts.append(curr.name)
            curr = self.inodes[curr.parent_id]
        return "/" + "/".join(reversed(parts))

    def _is_descendant(self, ancestor_id: int, candidate_id: int) -> bool:
        """Return True if candidate_id is ancestor_id or inside ancestor_id's subtree."""
        if ancestor_id == candidate_id:
            return True
        curr = self.inodes[candidate_id]
        visited = set()
        while curr.inode_id != 0:
            if curr.inode_id in visited:
                return False
            visited.add(curr.inode_id)
            if curr.parent_id == ancestor_id:
                return True
            curr = self.inodes[curr.parent_id]
        return False

    # ------------------------------------------------------------------
    # Directory Operations
    # ------------------------------------------------------------------

    def mkdir(self, path: str, cwd: str = "/", parents: bool = True) -> Inode:
        """Create a directory (supports nested creation when parents=True)."""
        with self._lock:
            self._require_mounted()
            assert self.superblock is not None and self.block_manager is not None

            norm = self.normalize_path(path, cwd)
            if norm == "/":
                raise VFSExistsError("Root directory '/' sudah ada.")

            segments = norm.strip("/").split("/")
            curr = self.inodes[0]
            created_any = False
            last_created: Inode | None = None

            # Stage changes cleanly: track newly allocated inode IDs in case of disk full
            allocated_ids: List[int] = []
            try:
                for idx, seg in enumerate(segments):
                    self.validate_name(seg)
                    existing = self._find_child(curr.inode_id, seg)
                    is_last = idx == len(segments) - 1

                    if existing is not None:
                        if existing.file_type != "dir":
                            raise VFSExistsError(
                                f"'{seg}' sudah ada sebagai file."
                            )
                        if is_last:
                            raise VFSExistsError(f"Folder '{norm}' sudah ada.")
                        curr = existing
                    else:
                        if not is_last and not parents:
                            raise VFSNotFoundError(
                                f"Parent directory untuk '{norm}' tidak ditemukan."
                            )
                        new_inode = self._alloc_inode()
                        now = time.time()
                        new_inode.name = seg
                        new_inode.file_type = "dir"
                        new_inode.size = 0
                        new_inode.parent_id = curr.inode_id
                        new_inode.created_at = now
                        new_inode.modified_at = now
                        new_inode.permissions = "rwxr-xr-x"
                        new_inode.first_block = -1
                        new_inode.block_count = 0
                        new_inode.status = "active"
                        allocated_ids.append(new_inode.inode_id)
                        curr.touch()
                        curr = new_inode
                        last_created = new_inode
                        created_any = True

                if created_any:
                    self._sync_superblock_counts()
                    self.storage.commit(self.superblock, self.block_manager, self.inodes)
                assert last_created is not None
                return last_created
            except Exception:
                # Rollback staged inodes on failure
                for iid in allocated_ids:
                    self.inodes[iid] = Inode.empty(iid)
                raise

    def list_dir(self, path: str = "/", cwd: str = "/") -> List[Inode]:
        """List children of a directory, sorted folders-first then alphabetically."""
        with self._lock:
            node = self._resolve_inode(path, cwd)
            if node.file_type != "dir":
                raise VFSInvalidPathError(f"'{path}' bukan direktori.")
            children = self._get_children(node.inode_id)
            children.sort(key=lambda x: (0 if x.file_type == "dir" else 1, x.name.lower()))
            return children

    # ------------------------------------------------------------------
    # File Operations (Create, Write, Read)
    # ------------------------------------------------------------------

    def create_file(
        self,
        path: str,
        content: bytes | str = b"",
        cwd: str = "/",
        overwrite: bool = False,
    ) -> Inode:
        """Create a new virtual file and optionally write initial content."""
        with self._lock:
            self._require_mounted()
            norm = self.normalize_path(path, cwd)
            if norm == "/":
                raise VFSInvalidPathError("Tidak dapat membuat file dengan path '/'.")

            parent_path, name = self.split_path(norm)
            self.validate_name(name)
            parent = self._resolve_inode(parent_path, "/")
            if parent.file_type != "dir":
                raise VFSInvalidPathError(f"Parent '{parent_path}' bukan direktori.")

            existing = self._find_child(parent.inode_id, name)
            if existing is not None:
                if existing.file_type == "dir":
                    raise VFSExistsError(f"'{norm}' sudah ada sebagai folder.")
                if not overwrite:
                    raise VFSExistsError(f"File '{norm}' sudah ada.")
                return self.write_file(norm, content, cwd="/", create_if_missing=False)

            raw = content.encode("utf-8") if isinstance(content, str) else content
            assert self.superblock is not None and self.block_manager is not None

            bs = self.superblock.block_size
            needed_blocks = math.ceil(len(raw) / bs) if len(raw) > 0 else 0

            # Allocate inode & blocks safely
            new_inode = self._alloc_inode()
            allocated_blocks: List[int] = []
            try:
                if needed_blocks > 0:
                    allocated_blocks = self.block_manager.allocate(needed_blocks)

                now = time.time()
                new_inode.name = name
                new_inode.file_type = "file"
                new_inode.size = len(raw)
                new_inode.parent_id = parent.inode_id
                new_inode.created_at = now
                new_inode.modified_at = now
                new_inode.permissions = "rw-r--r--"
                new_inode.first_block = allocated_blocks[0] if allocated_blocks else -1
                new_inode.block_count = needed_blocks
                new_inode.status = "active"

                block_updates: Dict[int, bytes] = {}
                for i, blk_idx in enumerate(allocated_blocks):
                    block_updates[blk_idx] = raw[i * bs : (i + 1) * bs]

                parent.touch()
                self._sync_superblock_counts()
                self.storage.commit(
                    self.superblock, self.block_manager, self.inodes, block_updates
                )
                return new_inode
            except Exception:
                if allocated_blocks:
                    self.block_manager.deallocate(allocated_blocks[0])
                self.inodes[new_inode.inode_id] = Inode.empty(new_inode.inode_id)
                raise

    def write_file(
        self,
        path: str,
        content: bytes | str,
        cwd: str = "/",
        create_if_missing: bool = True,
    ) -> Inode:
        """Write/update content of a virtual file safely (allocates before freeing old blocks)."""
        with self._lock:
            self._require_mounted()
            assert self.superblock is not None and self.block_manager is not None

            norm = self.normalize_path(path, cwd)
            try:
                node = self._resolve_inode(norm, "/")
            except VFSNotFoundError:
                if create_if_missing:
                    return self.create_file(norm, content, cwd="/", overwrite=False)
                raise

            if node.file_type != "file":
                raise VFSInvalidPathError(f"'{norm}' adalah folder, bukan file.")

            raw = content.encode("utf-8") if isinstance(content, str) else content
            bs = self.superblock.block_size
            needed_blocks = math.ceil(len(raw) / bs) if len(raw) > 0 else 0

            # Allocate new blocks FIRST so existing data is preserved if disk is full
            new_blocks: List[int] = []
            if needed_blocks > 0:
                new_blocks = self.block_manager.allocate(needed_blocks)

            old_first_block = node.first_block
            old_size = node.size
            old_block_count = node.block_count

            try:
                node.size = len(raw)
                node.first_block = new_blocks[0] if new_blocks else -1
                node.block_count = needed_blocks
                node.touch()

                if old_first_block >= 0:
                    self.block_manager.deallocate(old_first_block)

                block_updates: Dict[int, bytes] = {}
                for i, blk_idx in enumerate(new_blocks):
                    block_updates[blk_idx] = raw[i * bs : (i + 1) * bs]

                self._sync_superblock_counts()
                self.storage.commit(
                    self.superblock, self.block_manager, self.inodes, block_updates
                )
                return node
            except Exception:
                # Restore metadata if commit failed
                if new_blocks:
                    self.block_manager.deallocate(new_blocks[0])
                node.first_block = old_first_block
                node.size = old_size
                node.block_count = old_block_count
                raise

    def read_file(self, path: str, cwd: str = "/") -> bytes:
        """Read raw bytes from a virtual file."""
        with self._lock:
            node = self._resolve_inode(path, cwd)
            if node.file_type != "file":
                raise VFSInvalidPathError(f"'{path}' adalah folder, bukan file.")
            if node.size == 0 or node.first_block < 0:
                return b""
            assert self.superblock is not None and self.block_manager is not None
            chain = self.block_manager.get_chain(node.first_block)
            raw = self.storage.read_blocks(self.superblock, chain)
            return raw[: node.size]

    def read_text(self, path: str, cwd: str = "/") -> str:
        """Read UTF-8 text from a virtual file."""
        return self.read_file(path, cwd).decode("utf-8", errors="replace")

    # ------------------------------------------------------------------
    # Delete, Copy, Move, Rename
    # ------------------------------------------------------------------

    def delete(self, path: str, cwd: str = "/", recursive: bool = False) -> int:
        """Delete a file or directory. Returns number of deleted inodes."""
        with self._lock:
            self._require_mounted()
            assert self.superblock is not None and self.block_manager is not None

            norm = self.normalize_path(path, cwd)
            if norm == "/":
                raise VFSPermissionError("Root directory '/' tidak boleh dihapus.")

            target = self._resolve_inode(norm, "/")
            if target.file_type == "dir":
                children = self._get_children(target.inode_id)
                if children and not recursive:
                    raise VFSNotEmptyError(
                        f"Folder '{norm}' tidak kosong. Gunakan penghapusan recursive."
                    )

            to_delete: List[Inode] = []
            stack = [target]
            while stack:
                curr = stack.pop()
                to_delete.append(curr)
                if curr.file_type == "dir":
                    stack.extend(self._get_children(curr.inode_id))

            parent = self.inodes[target.parent_id]
            for node in to_delete:
                if node.first_block >= 0:
                    self.block_manager.deallocate(node.first_block)
                self.inodes[node.inode_id] = Inode.empty(node.inode_id)

            parent.touch()
            self._sync_superblock_counts()
            self.storage.commit(self.superblock, self.block_manager, self.inodes)
            return len(to_delete)

    def copy(self, src_path: str, dst_path: str, cwd: str = "/") -> Inode:
        """Copy a file or directory (recursively) to dst_path."""
        with self._lock:
            self._require_mounted()
            assert self.superblock is not None and self.block_manager is not None

            src_norm = self.normalize_path(src_path, cwd)
            dst_norm = self.normalize_path(dst_path, cwd)

            if src_norm == "/":
                raise VFSPermissionError("Root directory '/' tidak dapat disalin.")

            src_node = self._resolve_inode(src_norm, "/")

            # Determine destination parent and new name
            dst_existing: Inode | None = None
            try:
                dst_existing = self._resolve_inode(dst_norm, "/")
            except VFSNotFoundError:
                dst_existing = None

            if dst_existing is not None and dst_existing.file_type == "dir":
                dst_parent = dst_existing
                dst_name = src_node.name
            else:
                dst_parent_path, dst_name = self.split_path(dst_norm)
                self.validate_name(dst_name)
                dst_parent = self._resolve_inode(dst_parent_path, "/")
                if dst_parent.file_type != "dir":
                    raise VFSInvalidPathError(f"Tujuan '{dst_parent_path}' bukan direktori.")

            # Prevent circular copy of a directory into itself/descendant
            if src_node.file_type == "dir" and self._is_descendant(
                src_node.inode_id, dst_parent.inode_id
            ):
                raise VFSCircularError(
                    "Tidak dapat menyalin folder ke dalam dirinya sendiri atau turunannya."
                )

            conflict = self._find_child(dst_parent.inode_id, dst_name)
            if conflict is not None:
                raise VFSExistsError(f"Tujuan '{dst_name}' sudah ada di direktori target.")

            # Pre-check required inodes and blocks before mutating
            subtree_inodes, needed_blocks = self._measure_subtree(src_node)
            free_inodes = sum(1 for i in self.inodes if i.status == "free")
            if subtree_inodes > free_inodes:
                raise VFSDiskFullError(
                    f"Inode tidak cukup untuk menyalin: butuh {subtree_inodes}, tersisa {free_inodes}."
                )
            if needed_blocks > self.block_manager.free_blocks:
                raise VFSDiskFullError(
                    f"Disk penuh: butuh {needed_blocks} block, tersisa {self.block_manager.free_blocks}."
                )

            block_updates: Dict[int, bytes] = {}
            created_inodes: List[Inode] = []
            allocated_chains: List[int] = []

            try:
                root_copy = self._clone_subtree(
                    src_node, dst_parent.inode_id, dst_name, block_updates, created_inodes, allocated_chains
                )
                dst_parent.touch()
                self._sync_superblock_counts()
                self.storage.commit(
                    self.superblock, self.block_manager, self.inodes, block_updates
                )
                return root_copy
            except Exception:
                for fb in allocated_chains:
                    self.block_manager.deallocate(fb)
                for ci in created_inodes:
                    self.inodes[ci.inode_id] = Inode.empty(ci.inode_id)
                raise

    def _measure_subtree(self, node: Inode) -> Tuple[int, int]:
        """Return (total_inodes, total_blocks) required to clone `node`."""
        assert self.superblock is not None
        bs = self.superblock.block_size
        count = 1
        blocks = math.ceil(node.size / bs) if (node.file_type == "file" and node.size > 0) else 0
        if node.file_type == "dir":
            for child in self._get_children(node.inode_id):
                c_inodes, c_blocks = self._measure_subtree(child)
                count += c_inodes
                blocks += c_blocks
        return count, blocks

    def _clone_subtree(
        self,
        src: Inode,
        new_parent_id: int,
        new_name: str,
        block_updates: Dict[int, bytes],
        created_inodes: List[Inode],
        allocated_chains: List[int],
    ) -> Inode:
        assert self.superblock is not None and self.block_manager is not None
        clone = self._alloc_inode()
        now = time.time()
        clone.name = new_name
        clone.file_type = src.file_type
        clone.size = src.size
        clone.parent_id = new_parent_id
        clone.created_at = now
        clone.modified_at = now
        clone.permissions = src.permissions
        clone.first_block = -1
        clone.block_count = 0
        clone.status = "active"
        created_inodes.append(clone)

        if src.file_type == "file" and src.size > 0 and src.first_block >= 0:
            src_chain = self.block_manager.get_chain(src.first_block)
            raw = self.storage.read_blocks(self.superblock, src_chain)[: src.size]
            bs = self.superblock.block_size
            needed = math.ceil(len(raw) / bs)
            new_blocks = self.block_manager.allocate(needed)
            clone.first_block = new_blocks[0]
            clone.block_count = needed
            allocated_chains.append(new_blocks[0])
            for i, blk_idx in enumerate(new_blocks):
                block_updates[blk_idx] = raw[i * bs : (i + 1) * bs]
        elif src.file_type == "dir":
            for child in self._get_children(src.inode_id):
                self._clone_subtree(
                    child, clone.inode_id, child.name, block_updates, created_inodes, allocated_chains
                )

        return clone

    def move(self, src_path: str, dst_path: str, cwd: str = "/") -> Inode:
        """Move or rename a file or directory safely."""
        with self._lock:
            self._require_mounted()
            assert self.superblock is not None and self.block_manager is not None

            src_norm = self.normalize_path(src_path, cwd)
            dst_norm = self.normalize_path(dst_path, cwd)

            if src_norm == "/":
                raise VFSPermissionError("Root directory '/' tidak boleh dipindahkan.")
            if src_norm == dst_norm:
                return self._resolve_inode(src_norm, "/")

            src_node = self._resolve_inode(src_norm, "/")

            dst_existing: Inode | None = None
            try:
                dst_existing = self._resolve_inode(dst_norm, "/")
            except VFSNotFoundError:
                dst_existing = None

            if dst_existing is not None and dst_existing.file_type == "dir":
                dst_parent = dst_existing
                dst_name = src_node.name
            else:
                dst_parent_path, dst_name = self.split_path(dst_norm)
                self.validate_name(dst_name)
                dst_parent = self._resolve_inode(dst_parent_path, "/")
                if dst_parent.file_type != "dir":
                    raise VFSInvalidPathError(f"Tujuan '{dst_parent_path}' bukan direktori.")

            if src_node.file_type == "dir" and self._is_descendant(
                src_node.inode_id, dst_parent.inode_id
            ):
                raise VFSCircularError(
                    "Tidak dapat memindahkan folder ke dalam dirinya sendiri atau turunannya."
                )

            conflict = self._find_child(dst_parent.inode_id, dst_name)
            if conflict is not None and conflict.inode_id != src_node.inode_id:
                raise VFSExistsError(f"Tujuan '{dst_name}' sudah ada di direktori target.")

            old_parent = self.inodes[src_node.parent_id]
            src_node.parent_id = dst_parent.inode_id
            src_node.name = dst_name
            src_node.touch()
            old_parent.touch()
            dst_parent.touch()

            self._sync_superblock_counts()
            self.storage.commit(self.superblock, self.block_manager, self.inodes)
            return src_node

    def rename(self, path: str, new_name: str, cwd: str = "/") -> Inode:
        """Rename a file or directory within its current parent."""
        with self._lock:
            norm = self.normalize_path(path, cwd)
            if norm == "/":
                raise VFSPermissionError("Root directory '/' tidak boleh diubah namanya.")
            self.validate_name(new_name)
            parent_path, _ = self.split_path(norm)
            dst_path = f"{parent_path.rstrip('/')}/{new_name}" if parent_path != "/" else f"/{new_name}"
            return self.move(norm, dst_path, cwd="/")

    # ------------------------------------------------------------------
    # Search & Info / Stat
    # ------------------------------------------------------------------

    def search(self, query: str, base_path: str = "/") -> List[Tuple[str, Inode]]:
        """Search active files and folders whose name contains `query` (case-insensitive)."""
        with self._lock:
            self._require_mounted()
            q = query.strip().lower()
            base_node = self._resolve_inode(base_path, "/")
            results: List[Tuple[str, Inode]] = []

            def _walk(node: Inode, curr_path: str) -> None:
                for child in self._get_children(node.inode_id):
                    child_path = (
                        f"{curr_path.rstrip('/')}/{child.name}"
                        if curr_path != "/"
                        else f"/{child.name}"
                    )
                    if not q or q in child.name.lower():
                        results.append((child_path, child))
                    if child.file_type == "dir":
                        _walk(child, child_path)

            _walk(base_node, self.normalize_path(base_path, "/"))
            results.sort(key=lambda item: (0 if item[1].file_type == "dir" else 1, item[0].lower()))
            return results

    def get_inode(self, path: str, cwd: str = "/") -> Inode:
        """Return Inode metadata for a path."""
        with self._lock:
            return self._resolve_inode(path, cwd)

    def get_inode_blocks(self, inode_id: int) -> List[int]:
        """Return list of data block indices used by an inode."""
        with self._lock:
            self._require_mounted()
            assert self.block_manager is not None
            inode = self.inodes[inode_id]
            if inode.first_block < 0:
                return []
            return self.block_manager.get_chain(inode.first_block)

    def get_active_inodes(self) -> List[Inode]:
        """Return all active inodes."""
        with self._lock:
            self._require_mounted()
            return [i for i in self.inodes if i.status == "active"]

    def get_info(self) -> dict:
        """Return comprehensive filesystem statistics and superblock metadata."""
        with self._lock:
            self._require_mounted()
            assert self.superblock is not None and self.block_manager is not None

            sb = self.superblock
            active = [i for i in self.inodes if i.status == "active"]
            total_files = sum(1 for i in active if i.file_type == "file")
            total_folders = sum(1 for i in active if i.file_type == "dir")

            data_capacity = sb.total_blocks * sb.block_size
            used_data_bytes = sb.used_blocks * sb.block_size
            free_data_bytes = sb.free_blocks * sb.block_size
            logical_used_bytes = sum(i.size for i in active if i.file_type == "file")
            usage_pct = (sb.used_blocks / sb.total_blocks * 100.0) if sb.total_blocks else 0.0

            return {
                "disk_name": sb.disk_name,
                "disk_file": str(self.storage.disk_path),
                "total_capacity": sb.total_capacity,
                "data_capacity": data_capacity,
                "used_capacity": used_data_bytes,
                "free_capacity": free_data_bytes,
                "logical_used_bytes": logical_used_bytes,
                "usage_percent": usage_pct,
                "block_size": sb.block_size,
                "total_blocks": sb.total_blocks,
                "used_blocks": sb.used_blocks,
                "free_blocks": sb.free_blocks,
                "max_inodes": sb.max_inodes,
                "used_inodes": sb.used_inodes,
                "free_inodes": sb.max_inodes - sb.used_inodes,
                "total_files": total_files,
                "total_folders": total_folders,
                "version": sb.version,
                "root_inode": sb.root_inode,
                "created_at": sb.created_at,
                "modified_at": sb.modified_at,
                "status": "Mounted (Healthy)",
            }
