"""High-level VFS helpers and virtual command shell interpreter."""

from dataclasses import dataclass
from datetime import datetime
import shlex
from typing import Tuple

from core.exceptions import VFSError
from core.filesystem import VirtualFileSystem
from core.storage import DEFAULT_BLOCK_SIZE, DEFAULT_DISK_SIZE


def format_bytes(num_bytes: int) -> str:
    """Human-readable byte formatting."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    for unit in ("KB", "MB", "GB"):
        num_bytes_f = num_bytes / 1024.0
        if num_bytes_f < 1024.0 or unit == "GB":
            return f"{num_bytes_f:.2f} {unit}"
        num_bytes = int(num_bytes_f)
    return f"{num_bytes} B"


def format_timestamp(ts: float) -> str:
    """Format Unix timestamp into readable date-time string."""
    if ts <= 0:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


@dataclass
class CommandResult:
    """Result of executing a virtual shell command."""

    output: str
    is_error: bool = False
    mutated: bool = False
    clear_screen: bool = False


class VFSCommandShell:
    """Executes virtual filesystem commands strictly inside the VFS."""

    HELP_TEXT = (
        "Perintah Virtual File System yang tersedia:\n"
        "  format [nama] [size_mb] [block_size]  - Format ulang disk.vfs\n"
        "  mkdir <path>                          - Buat folder virtual (mendukung bertingkat)\n"
        "  create <path>                         - Buat file virtual kosong\n"
        "  write <path> \"<teks>\"                 - Tulis teks ke file virtual\n"
        "  read <path> | cat <path>              - Baca isi file virtual\n"
        "  ls [path] | dir [path]                - Tampilkan isi direktori\n"
        "  delete [-r] <path> | rm [-r] <path>   - Hapus file atau folder (-r untuk recursive)\n"
        "  copy <src> <dst>                      - Salin file atau folder\n"
        "  move <src> <dst>                      - Pindahkan / rename file atau folder\n"
        "  info                                  - Tampilkan informasi kapasitas & filesystem\n"
        "  stat [path]                           - Tampilkan metadata inode atau info disk\n"
        "  pwd                                   - Tampilkan direktori aktif saat ini\n"
        "  cd [path]                             - Pindah direktori aktif\n"
        "  clear                                 - Bersihkan layar terminal\n"
        "  help                                  - Tampilkan daftar perintah"
    )

    def __init__(self, vfs: VirtualFileSystem) -> None:
        self.vfs = vfs
        self.cwd = "/"

    def execute(self, raw_command: str) -> CommandResult:
        """Parse and execute a single command line strictly within VFS."""
        stripped = raw_command.strip()
        if not stripped:
            return CommandResult(output="")

        try:
            tokens = shlex.split(stripped)
        except ValueError as exc:
            return CommandResult(output=f"Syntax error: {exc}", is_error=True)

        cmd = tokens[0].lower()
        args = tokens[1:]

        try:
            if cmd == "help":
                return CommandResult(output=self.HELP_TEXT)

            if cmd == "clear":
                return CommandResult(output="", clear_screen=True)

            if cmd == "pwd":
                return CommandResult(output=self.cwd)

            if cmd == "format":
                return self._cmd_format(args)

            if cmd == "cd":
                return self._cmd_cd(args)

            if cmd == "mkdir":
                if len(args) != 1:
                    return CommandResult("Penggunaan: mkdir <path>", is_error=True)
                node = self.vfs.mkdir(args[0], cwd=self.cwd, parents=True)
                return CommandResult(
                    f"Folder dibuat: {self.vfs.get_full_path(node.inode_id)} (Inode #{node.inode_id})",
                    mutated=True,
                )

            if cmd == "create":
                if len(args) != 1:
                    return CommandResult("Penggunaan: create <path>", is_error=True)
                node = self.vfs.create_file(args[0], b"", cwd=self.cwd, overwrite=False)
                return CommandResult(
                    f"File dibuat: {self.vfs.get_full_path(node.inode_id)} (Inode #{node.inode_id})",
                    mutated=True,
                )

            if cmd == "write":
                if len(args) < 2:
                    return CommandResult("Penggunaan: write <path> \"<teks>\"", is_error=True)
                path = args[0]
                text = " ".join(args[1:])
                node = self.vfs.write_file(path, text, cwd=self.cwd, create_if_missing=True)
                return CommandResult(
                    f"Berhasil menulis {node.size} bytes ({node.block_count} block) ke '{self.vfs.get_full_path(node.inode_id)}'.",
                    mutated=True,
                )

            if cmd in ("read", "cat"):
                if len(args) != 1:
                    return CommandResult(f"Penggunaan: {cmd} <path>", is_error=True)
                content = self.vfs.read_text(args[0], cwd=self.cwd)
                return CommandResult(output=content if content else "(file kosong)")

            if cmd in ("ls", "dir"):
                target = args[0] if args else self.cwd
                entries = self.vfs.list_dir(target, cwd=self.cwd)
                if not entries:
                    return CommandResult(output="(direktori kosong)")
                lines = [
                    f"{'TIPE':<6} {'INODE':<7} {'UKURAN':<10} {'MODIFIED':<20} {'NAMA'}",
                    "-" * 65,
                ]
                for item in entries:
                    t_label = "<DIR>" if item.file_type == "dir" else "FILE"
                    size_str = "-" if item.file_type == "dir" else format_bytes(item.size)
                    mod_str = format_timestamp(item.modified_at)
                    lines.append(
                        f"{t_label:<6} #{item.inode_id:<6} {size_str:<10} {mod_str:<20} {item.name}"
                    )
                return CommandResult(output="\n".join(lines))

            if cmd in ("delete", "rm"):
                return self._cmd_delete(args, cmd)

            if cmd in ("copy", "cp"):
                if len(args) != 2:
                    return CommandResult("Penggunaan: copy <sumber> <tujuan>", is_error=True)
                node = self.vfs.copy(args[0], args[1], cwd=self.cwd)
                return CommandResult(
                    f"Berhasil menyalin ke '{self.vfs.get_full_path(node.inode_id)}'.",
                    mutated=True,
                )

            if cmd in ("move", "mv"):
                if len(args) != 2:
                    return CommandResult("Penggunaan: move <sumber> <tujuan>", is_error=True)
                node = self.vfs.move(args[0], args[1], cwd=self.cwd)
                return CommandResult(
                    f"Berhasil memindahkan ke '{self.vfs.get_full_path(node.inode_id)}'.",
                    mutated=True,
                )

            if cmd == "info":
                return self._cmd_info()

            if cmd == "stat":
                if not args:
                    return self._cmd_info()
                node = self.vfs.get_inode(args[0], cwd=self.cwd)
                blocks = self.vfs.get_inode_blocks(node.inode_id)
                lines = [
                    f"Path       : {self.vfs.get_full_path(node.inode_id)}",
                    f"Inode ID   : {node.inode_id}",
                    f"Tipe       : {'Directory' if node.file_type == 'dir' else 'File'}",
                    f"Ukuran     : {node.size} bytes ({format_bytes(node.size)})",
                    f"Parent ID  : {node.parent_id}",
                    f"Hak Akses  : {node.permissions}",
                    f"Dibuat     : {format_timestamp(node.created_at)}",
                    f"Diubah     : {format_timestamp(node.modified_at)}",
                    f"Jml Block  : {node.block_count}",
                    f"Block IDs  : {blocks if blocks else '[]'}",
                    f"Status     : {node.status}",
                ]
                return CommandResult(output="\n".join(lines))

            return CommandResult(
                f"Perintah tidak dikenal: '{cmd}'. Ketik 'help' untuk daftar perintah.",
                is_error=True,
            )

        except VFSError as exc:
            return CommandResult(output=f"Error: {exc}", is_error=True)
        except ValueError as exc:
            return CommandResult(output=f"Input tidak valid: {exc}", is_error=True)

    def _cmd_format(self, args: list[str]) -> CommandResult:
        disk_name = args[0] if len(args) >= 1 else "VFS_DISK"
        size_mb = float(args[1]) if len(args) >= 2 else DEFAULT_DISK_SIZE / (1024 * 1024)
        block_size = int(args[2]) if len(args) >= 3 else DEFAULT_BLOCK_SIZE
        disk_size = int(size_mb * 1024 * 1024)

        sb = self.vfs.format(disk_name=disk_name, disk_size=disk_size, block_size=block_size)
        self.cwd = "/"
        return CommandResult(
            output=(
                f"Format berhasil!\n"
                f"Disk Name  : {sb.disk_name}\n"
                f"Disk Size  : {format_bytes(sb.total_capacity)}\n"
                f"Block Size : {sb.block_size} Bytes\n"
                f"Filesystem : VFS v{sb.version}\n"
                f"Root       : /"
            ),
            mutated=True,
        )

    def _cmd_cd(self, args: list[str]) -> CommandResult:
        if not args:
            self.cwd = "/"
            return CommandResult(output="/")
        target = self.vfs.normalize_path(args[0], self.cwd)
        node = self.vfs.get_inode(target, cwd="/")
        if node.file_type != "dir":
            return CommandResult(f"Error: '{target}' bukan direktori.", is_error=True)
        self.cwd = target
        return CommandResult(output=self.cwd)

    def _cmd_delete(self, args: list[str], cmd: str) -> CommandResult:
        recursive = False
        paths = []
        for a in args:
            if a in ("-r", "-rf", "--recursive"):
                recursive = True
            else:
                paths.append(a)
        if len(paths) != 1:
            return CommandResult(f"Penggunaan: {cmd} [-r] <path>", is_error=True)
        target_norm = self.vfs.normalize_path(paths[0], self.cwd)
        count = self.vfs.delete(target_norm, cwd="/", recursive=recursive)
        if self.cwd == target_norm or self.cwd.startswith(target_norm.rstrip("/") + "/"):
            self.cwd = "/"
        return CommandResult(
            f"Berhasil menghapus '{target_norm}' ({count} inode dibebaskan).",
            mutated=True,
        )

    def _cmd_info(self) -> CommandResult:
        info = self.vfs.get_info()
        lines = [
            f"Nama Disk        : {info['disk_name']}",
            f"File Disk        : {info['disk_file']}",
            f"Total Kapasitas  : {format_bytes(info['total_capacity'])} (Data: {format_bytes(info['data_capacity'])})",
            f"Terpakai         : {format_bytes(info['used_capacity'])} ({info['usage_percent']:.2f}%)",
            f"Kosong           : {format_bytes(info['free_capacity'])}",
            f"Block Size       : {info['block_size']} Bytes",
            f"Block (Used/Tot) : {info['used_blocks']} / {info['total_blocks']} (Free: {info['free_blocks']})",
            f"Inode (Used/Tot) : {info['used_inodes']} / {info['max_inodes']} (Free: {info['free_inodes']})",
            f"Total File/Folder: {info['total_files']} file, {info['total_folders']} folder",
            f"Versi Filesystem : VFS v{info['version']}",
            f"Waktu Format     : {format_timestamp(info['created_at'])}",
            f"Status           : {info['status']}",
        ]
        return CommandResult(output="\n".join(lines))
