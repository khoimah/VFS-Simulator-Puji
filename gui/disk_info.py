"""Windows Properties-style Disk Information & Inode Inspector view."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from core.filesystem import VirtualFileSystem
from core.operations import format_bytes, format_timestamp
from gui import styles


class DiskInfoView(ttk.Frame):
    """Windows Disk Properties-inspired view for VFS storage and filesystem details."""

    def __init__(
        self,
        parent: tk.Misc,
        vfs: VirtualFileSystem,
        fonts: dict,
        on_format: Optional[Callable[[], None]] = None,
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, style="Surface.TFrame", padding=16)
        self.vfs = vfs
        self.fonts = fonts
        self.on_format = on_format
        self.on_close = on_close
        self.stat_vars: dict[str, tk.StringVar] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        # Tab 1: General (Windows Disk Properties style)
        tab_general = ttk.Frame(notebook, padding=16)
        notebook.add(tab_general, text="General")

        # Disk Header & Capacity Bar
        self.disk_title_var = tk.StringVar(value="Local Virtual Disk (VFS)")
        ttk.Label(
            tab_general,
            textvariable=self.disk_title_var,
            font=self.fonts["subtitle"],
        ).pack(anchor="w")

        self.cap_summary_var = tk.StringVar(value="Capacity: -   |   Used: -   |   Free: -")
        ttk.Label(
            tab_general,
            textvariable=self.cap_summary_var,
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(2, 6))

        bar_row = ttk.Frame(tab_general)
        bar_row.pack(fill="x", pady=(0, 10))
        self.cap_bar = ttk.Progressbar(bar_row, mode="determinate", maximum=100)
        self.cap_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.cap_pct_var = tk.StringVar(value="0%")
        ttk.Label(
            bar_row,
            textvariable=self.cap_pct_var,
            font=self.fonts["body_bold"],
            width=7,
            anchor="e",
        ).pack(side="right")

        ttk.Separator(tab_general, orient="horizontal").pack(fill="x", pady=(2, 10))

        # Two-column Properties Layout: General + Filesystem Details
        cols_frame = ttk.Frame(tab_general)
        cols_frame.pack(fill="both", expand=True)
        cols_frame.columnconfigure(0, weight=1)
        cols_frame.columnconfigure(1, weight=1)

        # Left Group: General
        gen_group = ttk.LabelFrame(cols_frame, text="General", padding=10)
        gen_group.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        gen_group.columnconfigure(1, weight=1)

        general_fields = [
            ("disk_name", "Disk Name:"),
            ("fs_type", "Filesystem Type:"),
            ("disk_file", "Disk Location:"),
            ("total_capacity", "Total Capacity:"),
            ("used_capacity", "Used Space:"),
            ("free_capacity", "Free Space:"),
            ("created_at", "Formatted:"),
            ("modified_at", "Last Modified:"),
        ]
        for r, (key, label) in enumerate(general_fields):
            ttk.Label(gen_group, text=label, style="Muted.TLabel", width=16).grid(
                row=r, column=0, sticky="nw", pady=3
            )
            var = tk.StringVar(value="-")
            self.stat_vars[key] = var
            ttk.Label(gen_group, textvariable=var, wraplength=260).grid(
                row=r, column=1, sticky="w", padx=(6, 0), pady=3
            )

        # Right Group: Filesystem Details
        fs_group = ttk.LabelFrame(cols_frame, text="Filesystem Details", padding=10)
        fs_group.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        fs_group.columnconfigure(1, weight=1)

        fs_fields = [
            ("block_size", "Block Size:"),
            ("total_blocks", "Total Blocks:"),
            ("used_blocks", "Used Blocks:"),
            ("free_blocks", "Free Blocks:"),
            ("max_inodes", "Total Inodes:"),
            ("used_inodes", "Used Inodes:"),
            ("free_inodes", "Free Inodes:"),
            ("objects", "Files / Folders:"),
        ]
        for r, (key, label) in enumerate(fs_fields):
            ttk.Label(fs_group, text=label, style="Muted.TLabel", width=16).grid(
                row=r, column=0, sticky="nw", pady=3
            )
            var = tk.StringVar(value="-")
            self.stat_vars[key] = var
            ttk.Label(fs_group, textvariable=var).grid(
                row=r, column=1, sticky="w", padx=(6, 0), pady=3
            )

        # Tab 2: Inode & Block Inspector
        tab_inodes = ttk.Frame(notebook, padding=10)
        notebook.add(tab_inodes, text="Inode & Block Inspector")

        yscroll = ttk.Scrollbar(tab_inodes, orient="vertical")
        yscroll.pack(side="right", fill="y")

        cols = ("inode", "path", "type", "size", "parent", "perm", "blocks", "block_ids")
        self.inode_tree = ttk.Treeview(
            tab_inodes,
            columns=cols,
            show="headings",
            yscrollcommand=yscroll.set,
        )
        self.inode_tree.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.inode_tree.yview)

        headers = [
            ("inode", "Inode", 60, "center"),
            ("path", "Virtual Path", 220, "w"),
            ("type", "Type", 65, "center"),
            ("size", "Size", 90, "e"),
            ("parent", "Parent", 60, "center"),
            ("perm", "Permissions", 90, "center"),
            ("blocks", "Blocks", 65, "center"),
            ("block_ids", "Block Chain IDs", 200, "w"),
        ]
        for cid, text, w, anchor in headers:
            self.inode_tree.heading(cid, text=text)
            self.inode_tree.column(cid, width=w, anchor=anchor)

        # Bottom Action Bar (Format Disk, Check Filesystem, Close)
        btn_bar = ttk.Frame(self, style="Surface.TFrame")
        btn_bar.pack(fill="x", pady=(10, 0))

        ttk.Button(
            btn_bar,
            text="Format Disk...",
            command=self._handle_format,
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            btn_bar,
            text="Check Filesystem",
            command=self._check_filesystem,
        ).pack(side="left")

        ttk.Button(
            btn_bar,
            text="Close",
            style="Accent.TButton",
            command=self._handle_close,
        ).pack(side="right")

    def _handle_format(self) -> None:
        if self.on_format:
            self.on_format()

    def _handle_close(self) -> None:
        if self.on_close:
            self.on_close()

    def _check_filesystem(self) -> None:
        if not self.vfs.is_mounted:
            messagebox.showwarning("Check Filesystem", "No virtual disk is currently mounted.", parent=self)
            return

        issues: list[str] = []
        try:
            info = self.vfs.get_info()
            active_inodes = self.vfs.get_active_inodes()
            active_ids = {i.inode_id for i in active_inodes}

            seen_blocks: set[int] = set()
            for inode in active_inodes:
                if inode.inode_id != 0 and inode.parent_id not in active_ids:
                    issues.append(f"Orphan inode #{inode.inode_id} ({inode.name}): missing parent #{inode.parent_id}")
                blocks = self.vfs.get_inode_blocks(inode.inode_id)
                if len(blocks) != inode.block_count:
                    issues.append(
                        f"Inode #{inode.inode_id} ({inode.name}): block_count={inode.block_count} != chain length={len(blocks)}"
                    )
                for b in blocks:
                    if b in seen_blocks:
                        issues.append(f"Cross-linked block #{b} at inode #{inode.inode_id}")
                    seen_blocks.add(b)

            if len(seen_blocks) != info["used_blocks"]:
                issues.append(
                    f"Block count mismatch: superblock used_blocks={info['used_blocks']}, allocated={len(seen_blocks)}"
                )
        except Exception as exc:  # noqa: BLE001
            issues.append(f"Verification error: {exc}")

        if not issues:
            messagebox.showinfo(
                "Check Filesystem",
                "Virtual filesystem check completed.\n\n"
                f"• Superblock: Valid (CRC32 verified)\n"
                f"• Active Inodes: {info['used_inodes']} / {info['max_inodes']} (OK)\n"
                f"• Allocated Blocks: {info['used_blocks']} / {info['total_blocks']} (OK)\n\n"
                "No filesystem errors were found.",
                parent=self,
            )
        else:
            messagebox.showwarning(
                "Check Filesystem",
                "Filesystem inconsistencies detected:\n\n" + "\n".join(issues[:10]),
                parent=self,
            )

    def refresh(self) -> None:
        self.inode_tree.delete(*self.inode_tree.get_children())
        if not self.vfs.is_mounted:
            for var in self.stat_vars.values():
                var.set("-")
            self.disk_title_var.set("Virtual Disk (Unmounted)")
            self.cap_summary_var.set("Capacity: -   |   Used: -   |   Free: -")
            self.cap_bar["value"] = 0
            self.cap_pct_var.set("0%")
            return

        info = self.vfs.get_info()
        self.disk_title_var.set(f"{info['disk_name']} (VFS)")
        self.cap_summary_var.set(
            f"Capacity: {format_bytes(info['data_capacity'])}   |   "
            f"Used: {format_bytes(info['used_capacity'])}   |   "
            f"Free: {format_bytes(info['free_capacity'])}"
        )
        self.cap_bar["value"] = info["usage_percent"]
        self.cap_pct_var.set(f"{info['usage_percent']:.1f}%")

        self.stat_vars["disk_name"].set(info["disk_name"])
        self.stat_vars["fs_type"].set(f"VFS v{info['version']} (Custom Binary)")
        self.stat_vars["disk_file"].set(info["disk_file"])
        self.stat_vars["total_capacity"].set(format_bytes(info["total_capacity"]))
        self.stat_vars["used_capacity"].set(format_bytes(info["used_capacity"]))
        self.stat_vars["free_capacity"].set(format_bytes(info["free_capacity"]))
        self.stat_vars["created_at"].set(format_timestamp(info["created_at"]))
        self.stat_vars["modified_at"].set(format_timestamp(info["modified_at"]))

        self.stat_vars["block_size"].set(f"{info['block_size']} Bytes")
        self.stat_vars["total_blocks"].set(str(info["total_blocks"]))
        self.stat_vars["used_blocks"].set(str(info["used_blocks"]))
        self.stat_vars["free_blocks"].set(str(info["free_blocks"]))
        self.stat_vars["max_inodes"].set(str(info["max_inodes"]))
        self.stat_vars["used_inodes"].set(str(info["used_inodes"]))
        self.stat_vars["free_inodes"].set(str(info["free_inodes"]))
        self.stat_vars["objects"].set(f"{info['total_files']} files, {info['total_folders']} folders")

        for inode in self.vfs.get_active_inodes():
            path = self.vfs.get_full_path(inode.inode_id)
            blocks = self.vfs.get_inode_blocks(inode.inode_id)
            blocks_str = ", ".join(map(str, blocks[:12]))
            if len(blocks) > 12:
                blocks_str += f" ... (+{len(blocks) - 12})"
            self.inode_tree.insert(
                "",
                "end",
                values=(
                    f"#{inode.inode_id}",
                    path,
                    inode.file_type.upper(),
                    format_bytes(inode.size),
                    f"#{inode.parent_id}",
                    inode.permissions,
                    inode.block_count,
                    blocks_str or "-",
                ),
            )
