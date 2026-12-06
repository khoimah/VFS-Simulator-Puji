"""Notepad-style Text Editor window for reading and editing virtual files."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from core.exceptions import VFSError
from core.filesystem import VirtualFileSystem
from gui import styles
from gui.dialogs import InputDialog


class VirtualTextEditor(tk.Toplevel):
    """Notepad-like text editor bound directly to a file inside the Virtual File System."""

    def __init__(
        self,
        parent: tk.Misc,
        vfs: VirtualFileSystem,
        fonts: dict,
        file_path: str,
        is_new: bool = False,
        on_saved: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.vfs = vfs
        self.fonts = fonts
        self.file_path = file_path
        self.is_new = is_new
        self.on_saved = on_saved
        self.dirty = False

        self.configure(bg=styles.BG_MAIN)
        self.geometry("740x520")
        self.minsize(500, 360)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_menu()
        self._build_ui()
        self._load_content()
        self._update_title()

    def _build_menu(self) -> None:
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Save", accelerator="Ctrl+S", command=self.save)
        file_menu.add_command(label="Save As...", command=self.save_as)
        file_menu.add_command(label="Reload from Disk", command=self._reload)
        file_menu.add_separator()
        file_menu.add_command(label="Close", accelerator="Esc", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Undo", accelerator="Ctrl+Z", command=lambda: self._text_event("<<Undo>>"))
        edit_menu.add_command(label="Redo", accelerator="Ctrl+Y", command=lambda: self._text_event("<<Redo>>"))
        edit_menu.add_separator()
        edit_menu.add_command(label="Cut", accelerator="Ctrl+X", command=lambda: self._text_event("<<Cut>>"))
        edit_menu.add_command(label="Copy", accelerator="Ctrl+C", command=lambda: self._text_event("<<Copy>>"))
        edit_menu.add_command(label="Paste", accelerator="Ctrl+V", command=lambda: self._text_event("<<Paste>>"))
        edit_menu.add_separator()
        edit_menu.add_command(label="Select All", accelerator="Ctrl+A", command=self._select_all)
        menubar.add_cascade(label="Edit", menu=edit_menu)

        self.configure(menu=menubar)

    def _build_ui(self) -> None:
        # Simple Notepad-style toolbar
        toolbar = ttk.Frame(self, style="Topbar.TFrame", padding=(8, 4))
        toolbar.pack(fill="x")

        ttk.Button(toolbar, text="Save", style="Tool.TButton", command=self.save).pack(
            side="left", padx=(0, 2)
        )
        ttk.Button(toolbar, text="Save As...", style="Tool.TButton", command=self.save_as).pack(
            side="left", padx=(0, 2)
        )
        ttk.Button(toolbar, text="Reload", style="Tool.TButton", command=self._reload).pack(
            side="left", padx=(0, 8)
        )

        self.path_label = ttk.Label(
            toolbar,
            text=self.file_path,
            background=styles.BG_TOPBAR,
            foreground=styles.FG_SECONDARY,
            font=self.fonts["small"],
        )
        self.path_label.pack(side="left", padx=(6, 0))

        ttk.Button(toolbar, text="Close", style="Tool.TButton", command=self._on_close).pack(
            side="right"
        )
        self.status_badge = ttk.Label(
            toolbar,
            text="Saved",
            background=styles.BG_TOPBAR,
            foreground=styles.SUCCESS,
            font=self.fonts["small"],
        )
        self.status_badge.pack(side="right", padx=(0, 10))

        ttk.Separator(self, orient="horizontal").pack(fill="x")

        # Text Area with Scrollbar
        editor_frame = ttk.Frame(self)
        editor_frame.pack(fill="both", expand=True)

        yscroll = ttk.Scrollbar(editor_frame, orient="vertical")
        yscroll.pack(side="right", fill="y")

        self.text = tk.Text(
            editor_frame,
            wrap="word",
            bg=styles.BG_MAIN,
            fg=styles.FG_PRIMARY,
            insertbackground=styles.FG_PRIMARY,
            selectbackground=styles.BG_SELECTED,
            selectforeground=styles.FG_PRIMARY,
            font=self.fonts["mono"],
            relief="flat",
            borderwidth=0,
            padx=10,
            pady=8,
            undo=True,
            yscrollcommand=yscroll.set,
        )
        self.text.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.text.yview)

        # Bottom Status Bar
        ttk.Separator(self, orient="horizontal").pack(fill="x")
        footer = ttk.Frame(self, style="Statusbar.TFrame", padding=(10, 3))
        footer.pack(fill="x")

        self.stats_label = ttk.Label(
            footer,
            text="Ln 1, Col 1  |  0 bytes  |  0 lines",
            style="Statusbar.TLabel",
        )
        self.stats_label.pack(side="left")

        ttk.Label(
            footer,
            text="UTF-8  |  Virtual File System",
            style="Statusbar.TLabel",
        ).pack(side="right")

        self.text.bind("<<Modified>>", self._on_text_modified)
        self.text.bind("<KeyRelease>", lambda _e: self._update_stats())
        self.text.bind("<ButtonRelease-1>", lambda _e: self._update_stats())
        self.text.bind("<Control-a>", lambda _e: self._select_all())
        self.bind("<Control-s>", lambda _e: self.save())
        self.bind("<Control-S>", lambda _e: self.save())

    def _text_event(self, sequence: str) -> None:
        try:
            self.text.event_generate(sequence)
        except tk.TclError:
            pass

    def _select_all(self) -> str:
        self.text.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _load_content(self) -> None:
        if not self.is_new:
            try:
                content = self.vfs.read_text(self.file_path)
            except VFSError as exc:
                messagebox.showerror("Error Reading File", str(exc), parent=self)
                content = ""
        else:
            content = ""

        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.edit_modified(False)
        self.dirty = self.is_new
        self._update_stats()
        self._update_title()

    def _on_text_modified(self, _event: tk.Event) -> None:
        if self.text.edit_modified():
            self.dirty = True
            self.text.edit_modified(False)
            self._update_stats()
            self._update_title()

    def _update_stats(self) -> None:
        raw = self.text.get("1.0", "end-1c")
        byte_len = len(raw.encode("utf-8"))
        lines = raw.count("\n") + 1 if raw else 1
        cursor = self.text.index("insert")
        ln, col = cursor.split(".")
        self.stats_label.configure(
            text=f"Ln {ln}, Col {int(col) + 1}  |  {byte_len:,} bytes  |  {lines} lines"
        )

    def _update_title(self) -> None:
        filename = self.file_path.rsplit("/", 1)[-1] or self.file_path
        prefix = "*" if self.dirty else ""
        self.title(f"{prefix}{filename} - VFS Notepad")
        self.path_label.configure(text=f"{self.file_path}{prefix}")
        if self.dirty:
            self.status_badge.configure(text="Unsaved changes", foreground=styles.WARNING)
        else:
            self.status_badge.configure(text="Saved", foreground=styles.SUCCESS)

    def save(self) -> bool:
        """Save editor content to the virtual file inside disk.vfs."""
        content = self.text.get("1.0", "end-1c")
        try:
            if self.is_new:
                try:
                    self.vfs.create_file(self.file_path, content, overwrite=False)
                except VFSError:
                    self.vfs.write_file(self.file_path, content, create_if_missing=True)
                self.is_new = False
            else:
                self.vfs.write_file(self.file_path, content, create_if_missing=True)

            self.dirty = False
            self.text.edit_modified(False)
            self._update_stats()
            self._update_title()
            if self.on_saved:
                self.on_saved(self.file_path)
            return True
        except VFSError as exc:
            messagebox.showerror("Save Error", str(exc), parent=self)
            return False

    def save_as(self) -> None:
        dlg = InputDialog(
            self,
            self.fonts,
            "Save As",
            "Enter destination virtual path (e.g. /Documents/notes.txt):",
            initial_value=self.file_path,
        )
        self.wait_window(dlg)
        if not dlg.result:
            return
        try:
            norm = self.vfs.normalize_path(dlg.result)
            content = self.text.get("1.0", "end-1c")
            self.vfs.create_file(norm, content, overwrite=True)
            self.file_path = norm
            self.is_new = False
            self.dirty = False
            self._update_stats()
            self._update_title()
            if self.on_saved:
                self.on_saved(self.file_path)
        except VFSError as exc:
            messagebox.showerror("Save As Error", str(exc), parent=self)

    def _reload(self) -> None:
        if self.dirty:
            ok = messagebox.askyesno(
                "Reload File",
                "Unsaved changes will be lost. Reload from virtual disk?",
                parent=self,
            )
            if not ok:
                return
        self.is_new = False
        self._load_content()

    def _on_close(self) -> None:
        if self.dirty:
            choice = messagebox.askyesnocancel(
                "VFS Notepad",
                f"Do you want to save changes to '{self.file_path}'?",
                parent=self,
            )
            if choice is None:
                return
            if choice is True:
                if not self.save():
                    return
        self.destroy()
