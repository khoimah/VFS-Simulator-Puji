"""Native OS-style modal dialogs for VFS operations."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional, Tuple

from core.inode import Inode
from core.operations import format_bytes, format_timestamp
from gui import styles


class FormatDiskDialog(tk.Toplevel):
    """OS utility-style dialog for formatting or creating disk.vfs."""

    def __init__(
        self,
        parent: tk.Misc,
        fonts: dict,
        disk_exists: bool = False,
        default_name: str = "Local Virtual Disk",
    ) -> None:
        super().__init__(parent)
        self.title("Format Virtual Disk")
        self.configure(bg=styles.BG_SURFACE)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.fonts = fonts
        self.disk_exists = disk_exists
        self.result: Optional[Tuple[str, int, int]] = None

        self._build_ui(default_name)
        self.update_idletasks()
        self._center(parent)

    def _center(self, parent: tk.Misc) -> None:
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        px = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - h) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")

    def _build_ui(self, default_name: str) -> None:
        container = ttk.Frame(self, style="Surface.TFrame", padding=16)
        container.pack(fill="both", expand=True)

        form = ttk.Frame(container, style="Surface.TFrame")
        form.pack(fill="x")

        ttk.Label(form, text="Disk Name:", style="Surface.TLabel").grid(
            row=0, column=0, sticky="w", pady=5
        )
        self.name_var = tk.StringVar(value=default_name)
        name_entry = ttk.Entry(form, textvariable=self.name_var, width=28)
        name_entry.grid(row=0, column=1, sticky="ew", padx=(14, 0), pady=5)
        name_entry.focus_set()

        ttk.Label(form, text="Capacity (MB):", style="Surface.TLabel").grid(
            row=1, column=0, sticky="w", pady=5
        )
        self.size_var = tk.StringVar(value="10")
        size_combo = ttk.Combobox(
            form,
            textvariable=self.size_var,
            values=["1", "2", "5", "10", "20", "50", "100"],
            width=25,
        )
        size_combo.grid(row=1, column=1, sticky="ew", padx=(14, 0), pady=5)

        ttk.Label(form, text="Block Size (Bytes):", style="Surface.TLabel").grid(
            row=2, column=0, sticky="w", pady=5
        )
        self.block_var = tk.StringVar(value="1024")
        block_combo = ttk.Combobox(
            form,
            textvariable=self.block_var,
            values=["512", "1024", "2048", "4096"],
            state="readonly",
            width=25,
        )
        block_combo.grid(row=2, column=1, sticky="ew", padx=(14, 0), pady=5)

        ttk.Label(form, text="Filesystem Version:", style="Surface.TLabel").grid(
            row=3, column=0, sticky="w", pady=5
        )
        self.version_var = tk.StringVar(value="VFS v1 (Custom Binary)")
        ver_combo = ttk.Combobox(
            form,
            textvariable=self.version_var,
            values=["VFS v1 (Custom Binary)"],
            state="readonly",
            width=25,
        )
        ver_combo.grid(row=3, column=1, sticky="ew", padx=(14, 0), pady=5)

        form.columnconfigure(1, weight=1)

        # Native warning box
        warn_frame = tk.Frame(
            container,
            bg="#FFF4CE",
            highlightbackground="#E6C96E",
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        warn_frame.pack(fill="x", pady=(14, 12))
        tk.Label(
            warn_frame,
            text="Formatting this virtual disk will permanently erase all files and directories.",
            bg="#FFF4CE",
            fg="#5C4400",
            font=self.fonts["small"],
            wraplength=340,
            justify="left",
        ).pack(anchor="w")

        ttk.Separator(container, orient="horizontal").pack(fill="x", pady=(0, 10))

        btns = ttk.Frame(container, style="Surface.TFrame")
        btns.pack(fill="x")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(
            btns,
            text="Format",
            style="Accent.TButton",
            command=self._on_submit,
        ).pack(side="right")

        self.bind("<Return>", lambda _e: self._on_submit())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _on_submit(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Validation", "Disk Name cannot be empty.", parent=self)
            return
        try:
            size_mb = float(self.size_var.get().strip())
            if size_mb < 0.25 or size_mb > 512:
                messagebox.showerror(
                    "Validation", "Capacity must be between 0.25 MB and 512 MB.", parent=self
                )
                return
            block_size = int(self.block_var.get().strip())
        except ValueError:
            messagebox.showerror("Validation", "Capacity and Block Size must be numbers.", parent=self)
            return

        if self.disk_exists:
            ok = messagebox.askyesno(
                "Format Virtual Disk",
                "Formatting this virtual disk will permanently erase all files and directories.\n\n"
                f"Disk Name: {name}\nCapacity: {size_mb:g} MB\nBlock Size: {block_size} Bytes\n\n"
                "Do you want to continue?",
                icon="warning",
                parent=self,
            )
            if not ok:
                return

        self.result = (name, int(size_mb * 1024 * 1024), block_size)
        self.destroy()


class InputDialog(tk.Toplevel):
    """Native-style text input dialog."""

    def __init__(
        self,
        parent: tk.Misc,
        fonts: dict,
        title: str,
        prompt: str,
        initial_value: str = "",
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=styles.BG_SURFACE)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.result: Optional[str] = None

        container = ttk.Frame(self, style="Surface.TFrame", padding=16)
        container.pack(fill="both", expand=True)

        ttk.Label(container, text=prompt, style="Surface.TLabel").pack(anchor="w", pady=(0, 8))
        self.entry_var = tk.StringVar(value=initial_value)
        entry = ttk.Entry(container, textvariable=self.entry_var, width=42)
        entry.pack(fill="x", pady=(0, 14))
        entry.focus_set()
        entry.select_range(0, "end")

        btns = ttk.Frame(container, style="Surface.TFrame")
        btns.pack(fill="x")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(btns, text="OK", style="Accent.TButton", command=self._submit).pack(side="right")

        self.bind("<Return>", lambda _e: self._submit())
        self.bind("<Escape>", lambda _e: self.destroy())

        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")

    def _submit(self) -> None:
        val = self.entry_var.get().strip()
        if not val:
            messagebox.showerror("Validation", "Input cannot be empty.", parent=self)
            return
        self.result = val
        self.destroy()


class PropertiesDialog(tk.Toplevel):
    """Windows Properties-style dialog for a virtual file or folder."""

    def __init__(
        self,
        parent: tk.Misc,
        fonts: dict,
        full_path: str,
        inode: Inode,
        blocks: list[int],
    ) -> None:
        super().__init__(parent)
        self.title(f"{inode.name} Properties")
        self.configure(bg=styles.BG_SURFACE)
        self.resizable(False, False)
        self.transient(parent)

        container = ttk.Frame(self, style="Surface.TFrame", padding=12)
        container.pack(fill="both", expand=True)

        notebook = ttk.Notebook(container)
        notebook.pack(fill="both", expand=True)

        # General Tab
        tab_gen = ttk.Frame(notebook, padding=14)
        notebook.add(tab_gen, text="General")

        ttk.Label(tab_gen, text=inode.name, font=fonts["subtitle"]).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8)
        )
        ttk.Separator(tab_gen, orient="horizontal").grid(
            row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8)
        )

        gen_rows = [
            ("Type:", "File folder" if inode.file_type == "dir" else "Virtual File"),
            ("Location:", full_path),
            ("Size:", f"{format_bytes(inode.size)} ({inode.size:,} bytes)"),
            ("Created:", format_timestamp(inode.created_at)),
            ("Modified:", format_timestamp(inode.modified_at)),
            ("Permissions:", inode.permissions),
        ]
        for idx, (k, v) in enumerate(gen_rows, start=2):
            ttk.Label(tab_gen, text=k, style="Muted.TLabel", width=14).grid(
                row=idx, column=0, sticky="nw", pady=3
            )
            ttk.Label(tab_gen, text=v, wraplength=280).grid(
                row=idx, column=1, sticky="w", pady=3, padx=(8, 0)
            )

        # Inode / Storage Tab
        tab_inode = ttk.Frame(notebook, padding=14)
        notebook.add(tab_inode, text="Inode & Blocks")

        inode_rows = [
            ("Inode ID:", f"#{inode.inode_id}"),
            ("Parent Inode:", f"#{inode.parent_id}"),
            ("Status:", inode.status),
            ("Block Count:", str(inode.block_count)),
            ("Block IDs:", ", ".join(map(str, blocks)) if blocks else "None"),
        ]
        for idx, (k, v) in enumerate(inode_rows):
            ttk.Label(tab_inode, text=k, style="Muted.TLabel", width=14).grid(
                row=idx, column=0, sticky="nw", pady=3
            )
            ttk.Label(tab_inode, text=v, wraplength=280).grid(
                row=idx, column=1, sticky="w", pady=3, padx=(8, 0)
            )

        btns = ttk.Frame(container, style="Surface.TFrame")
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="OK", style="Accent.TButton", command=self.destroy).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self.destroy())

        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")
