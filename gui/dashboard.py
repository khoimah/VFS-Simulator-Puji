"""Dashboard view displaying storage metrics, usage bars, and quick actions."""

import tkinter as tk
from tkinter import ttk
from typing import Callable

from core.filesystem import VirtualFileSystem
from core.operations import format_bytes, format_timestamp
from gui import styles


class DashboardView(ttk.Frame):
    """Overview dashboard for VFS capacity, inodes, blocks, and status."""

    def __init__(
        self,
        parent: tk.Misc,
        vfs: VirtualFileSystem,
        fonts: dict,
        on_navigate: Callable[[str], None],
        on_new_folder: Callable[[], None],
        on_new_file: Callable[[], None],
        on_format: Callable[[], None],
    ) -> None:
        super().__init__(parent, padding=20)
        self.vfs = vfs
        self.fonts = fonts
        self.on_navigate = on_navigate
        self.on_new_folder = on_new_folder
        self.on_new_file = on_new_file
        self.on_format = on_format

        self.metric_vars: dict[str, tk.StringVar] = {}
        self.status_vars: dict[str, tk.StringVar] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        # Header & Quick Actions
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 16))

        title_box = ttk.Frame(header)
        title_box.pack(side="left")
        ttk.Label(title_box, text="Dashboard Virtual File System", font=self.fonts["title"]).pack(
            anchor="w"
        )
        ttk.Label(
            title_box,
            text="Ringkasan kapasitas penyimpanan, inode, block, dan status filesystem virtual.",
            foreground=styles.FG_SECONDARY,
        ).pack(anchor="w")

        actions = ttk.Frame(header)
        actions.pack(side="right")
        ttk.Button(actions, text="+ Folder", style="Accent.TButton", command=self.on_new_folder).pack(
            side="left", padx=4
        )
        ttk.Button(actions, text="+ File", style="Accent.TButton", command=self.on_new_file).pack(
            side="left", padx=4
        )
        ttk.Button(
            actions,
            text="File Explorer",
            style="Secondary.TButton",
            command=lambda: self.on_navigate("explorer"),
        ).pack(side="left", padx=4)
        ttk.Button(
            actions,
            text="Terminal",
            style="Secondary.TButton",
            command=lambda: self.on_navigate("terminal"),
        ).pack(side="left", padx=4)
        ttk.Button(actions, text="Format Disk", style="Danger.TButton", command=self.on_format).pack(
            side="left", padx=(4, 0)
        )

        # Metric Cards Grid (2 rows x 3 columns)
        cards_frame = ttk.Frame(self)
        cards_frame.pack(fill="x", pady=(0, 16))
        for col in range(3):
            cards_frame.columnconfigure(col, weight=1)

        card_defs = [
            ("total_storage", "Total Storage", "Kapasitas data virtual", styles.ACCENT),
            ("used_storage", "Used Storage", "Kapasitas block terpakai", styles.WARNING),
            ("free_storage", "Free Storage", "Kapasitas kosong tersedia", styles.SUCCESS),
            ("files_folders", "Files & Folders", "Total file dan direktori", styles.ACCENT),
            ("inode_usage", "Inode Usage", "Inode terpakai / total", "#cba6f7"),
            ("block_usage", "Block Usage", "Block terpakai / total", "#74c7ec"),
        ]

        for idx, (key, title, sub, color) in enumerate(card_defs):
            r, c = divmod(idx, 3)
            card = ttk.Frame(cards_frame, style="Card.TFrame", padding=16)
            card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)

            ttk.Label(card, text=title, style="CardMuted.TLabel").pack(anchor="w")
            var = tk.StringVar(value="-")
            self.metric_vars[key] = var
            ttk.Label(
                card,
                textvariable=var,
                background=styles.BG_CARD,
                foreground=color,
                font=self.fonts["metric"],
            ).pack(anchor="w", pady=(6, 4))
            ttk.Label(card, text=sub, style="CardMuted.TLabel").pack(anchor="w")

        # Bottom Split: Usage Bars + Filesystem Status
        bottom = ttk.Frame(self)
        bottom.pack(fill="both", expand=True)
        bottom.columnconfigure(0, weight=3)
        bottom.columnconfigure(1, weight=2)
        bottom.rowconfigure(0, weight=1)

        # Usage Bars Card
        usage_card = ttk.Frame(bottom, style="Card.TFrame", padding=18)
        usage_card.grid(row=0, column=0, sticky="nsew", padx=(6, 6), pady=6)
        ttk.Label(usage_card, text="Visualisasi Penggunaan Disk", style="CardTitle.TLabel").pack(
            anchor="w", pady=(0, 14)
        )

        self.storage_pct_var = tk.StringVar(value="0.0%")
        self.storage_bar = self._add_progress_row(
            usage_card, "Storage Usage (Block)", self.storage_pct_var
        )

        self.inode_pct_var = tk.StringVar(value="0.0%")
        self.inode_bar = self._add_progress_row(usage_card, "Inode Table Usage", self.inode_pct_var)

        self.logical_label_var = tk.StringVar(value="Logical File Data: 0 B")
        ttk.Label(
            usage_card,
            textvariable=self.logical_label_var,
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(14, 0))

        # Filesystem Status Card
        status_card = ttk.Frame(bottom, style="Card.TFrame", padding=18)
        status_card.grid(row=0, column=1, sticky="nsew", padx=(6, 6), pady=6)
        ttk.Label(status_card, text="Status Filesystem", style="CardTitle.TLabel").pack(
            anchor="w", pady=(0, 12)
        )

        status_fields = [
            ("disk_name", "Nama Disk"),
            ("disk_file", "File Virtual"),
            ("version", "Versi VFS"),
            ("block_size", "Block Size"),
            ("created_at", "Waktu Format"),
            ("status", "Status"),
        ]
        for idx, (k, label) in enumerate(status_fields):
            row = ttk.Frame(status_card, style="Card.TFrame")
            row.pack(fill="x", pady=4)
            ttk.Label(row, text=f"{label}:", style="CardMuted.TLabel", width=14).pack(side="left")
            var = tk.StringVar(value="-")
            self.status_vars[k] = var
            fg = styles.SUCCESS if k == "status" else styles.FG_PRIMARY
            ttk.Label(
                row,
                textvariable=var,
                background=styles.BG_CARD,
                foreground=fg,
                font=self.fonts["body_bold"] if k in ("disk_name", "status") else self.fonts["body"],
            ).pack(side="left", fill="x", expand=True)

    def _add_progress_row(
        self, parent: ttk.Frame, label: str, pct_var: tk.StringVar
    ) -> ttk.Progressbar:
        row_top = ttk.Frame(parent, style="Card.TFrame")
        row_top.pack(fill="x", pady=(6, 4))
        ttk.Label(row_top, text=label, style="Card.TLabel").pack(side="left")
        ttk.Label(
            row_top,
            textvariable=pct_var,
            background=styles.BG_CARD,
            foreground=styles.ACCENT,
            font=self.fonts["body_bold"],
        ).pack(side="right")

        bar = ttk.Progressbar(parent, mode="determinate", maximum=100)
        bar.pack(fill="x", pady=(0, 12))
        return bar

    def refresh(self) -> None:
        """Update all dashboard metrics from the VFS."""
        if not self.vfs.is_mounted:
            for v in self.metric_vars.values():
                v.set("-")
            for v in self.status_vars.values():
                v.set("Unmounted")
            self.storage_bar["value"] = 0
            self.inode_bar["value"] = 0
            self.storage_pct_var.set("0.0%")
            self.inode_pct_var.set("0.0%")
            return

        info = self.vfs.get_info()
        self.metric_vars["total_storage"].set(format_bytes(info["data_capacity"]))
        self.metric_vars["used_storage"].set(format_bytes(info["used_capacity"]))
        self.metric_vars["free_storage"].set(format_bytes(info["free_capacity"]))
        self.metric_vars["files_folders"].set(
            f"{info['total_files']} File / {info['total_folders']} Folder"
        )
        self.metric_vars["inode_usage"].set(f"{info['used_inodes']} / {info['max_inodes']}")
        self.metric_vars["block_usage"].set(f"{info['used_blocks']} / {info['total_blocks']}")

        storage_pct = info["usage_percent"]
        inode_pct = (
            (info["used_inodes"] / info["max_inodes"] * 100.0) if info["max_inodes"] else 0.0
        )
        self.storage_bar["value"] = storage_pct
        self.inode_bar["value"] = inode_pct
        self.storage_pct_var.set(f"{storage_pct:.1f}% ({info['used_blocks']} block)")
        self.inode_pct_var.set(f"{inode_pct:.1f}% ({info['used_inodes']} inode)")
        self.logical_label_var.set(
            f"Ukuran logis isi file: {format_bytes(info['logical_used_bytes'])} | "
            f"Ukuran file disk.vfs: {format_bytes(info['total_capacity'])}"
        )

        self.status_vars["disk_name"].set(info["disk_name"])
        self.status_vars["disk_file"].set(info["disk_file"])
        self.status_vars["version"].set(f"VFS v{info['version']}")
        self.status_vars["block_size"].set(f"{info['block_size']} Bytes")
        self.status_vars["created_at"].set(format_timestamp(info["created_at"]))
        self.status_vars["status"].set(info["status"])
