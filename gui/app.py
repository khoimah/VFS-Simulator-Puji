"""Main application window for Virtual File System Simulator (Native File Manager UI)."""

from pathlib import Path
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict

from core.exceptions import VFSCorruptError, VFSError, VFSNotInitializedError
from core.filesystem import VirtualFileSystem
from core.operations import format_bytes
from gui import styles
from gui.dialogs import FormatDiskDialog
from gui.disk_info import DiskInfoView
from gui.file_explorer import FileExplorerView
from gui.icons import create_icons
from gui.terminal import TerminalView


class VFSApp(tk.Tk):
    """Native OS File Explorer-inspired Main Window for the Virtual File System Simulator."""

    def __init__(self, disk_path: str | Path = "disk.vfs") -> None:
        super().__init__()
        self.title("Virtual File System Simulator")
        self.geometry("1160x700")
        self.minsize(900, 560)

        self.fonts = styles.apply_native_theme(self)
        self.icons = create_icons()
        self.vfs = VirtualFileSystem(disk_path)
        self.confirm_delete_var = tk.BooleanVar(value=True)

        self.nav_buttons: Dict[str, tk.Button] = {}
        self.active_nav = "virtual_disk"
        self.active_view = "explorer"
        self._sidebar_visible = True
        self._path_edit_mode = False
        self._terminal_win: tk.Toplevel | None = None
        self._terminal_view: TerminalView | None = None

        self._build_menubar()
        self._build_layout()
        self._bind_shortcuts()
        self.after(100, self._startup_mount)

    # ------------------------------------------------------------------
    # Menu Bar
    # ------------------------------------------------------------------

    def _build_menubar(self) -> None:
        menubar = tk.Menu(self)

        # File
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(
            label="New Folder", accelerator="Ctrl+Shift+N", command=self._cmd_new_folder
        )
        file_menu.add_command(
            label="New File", accelerator="Ctrl+N", command=self._cmd_new_file
        )
        file_menu.add_command(
            label="Open", accelerator="Enter", command=lambda: self.explorer.open_selected()
        )
        file_menu.add_separator()
        file_menu.add_command(label="Format Virtual Disk...", command=self.open_format_dialog)
        file_menu.add_command(label="Reload Virtual Disk", command=self._reload_disk)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", accelerator="Ctrl+Q", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        # Edit
        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(
            label="Cut", accelerator="Ctrl+X", command=lambda: self.explorer.cut_to_clipboard()
        )
        edit_menu.add_command(
            label="Copy", accelerator="Ctrl+C", command=lambda: self.explorer.copy_to_clipboard()
        )
        edit_menu.add_command(
            label="Paste", accelerator="Ctrl+V", command=lambda: self.explorer.paste_from_clipboard()
        )
        edit_menu.add_separator()
        edit_menu.add_command(
            label="Rename", accelerator="F2", command=lambda: self.explorer.rename_selected()
        )
        edit_menu.add_command(
            label="Delete", accelerator="Del", command=lambda: self.explorer.delete_selected()
        )
        edit_menu.add_separator()
        edit_menu.add_command(
            label="Select All", accelerator="Ctrl+A", command=lambda: self.explorer._select_all()
        )
        edit_menu.add_command(
            label="Properties", accelerator="Alt+Enter", command=lambda: self.explorer.show_properties()
        )
        menubar.add_cascade(label="Edit", menu=edit_menu)

        # View
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Refresh", accelerator="F5", command=self.refresh_all)
        view_menu.add_command(label="Toggle Navigation Pane", command=self._toggle_sidebar)
        view_menu.add_separator()
        sort_menu = tk.Menu(view_menu, tearoff=0)
        sort_menu.add_command(label="Name", command=lambda: self.explorer._sort_by("name"))
        sort_menu.add_command(label="Type", command=lambda: self.explorer._sort_by("type"))
        sort_menu.add_command(label="Size", command=lambda: self.explorer._sort_by("size"))
        sort_menu.add_command(label="Date Modified", command=lambda: self.explorer._sort_by("modified"))
        sort_menu.add_command(label="Inode", command=lambda: self.explorer._sort_by("inode"))
        view_menu.add_cascade(label="Sort by", menu=sort_menu)
        view_menu.add_separator()
        view_menu.add_checkbutton(
            label="Confirm before deleting", variable=self.confirm_delete_var
        )
        menubar.add_cascade(label="View", menu=view_menu)

        # Tools
        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(
            label="Disk Information", command=lambda: self._on_sidebar_click("disk_info")
        )
        tools_menu.add_command(label="Format Virtual Disk...", command=self.open_format_dialog)
        tools_menu.add_command(
            label="Check Filesystem", command=lambda: self.disk_info._check_filesystem()
        )
        tools_menu.add_separator()
        tools_menu.add_command(label="Command Console (Terminal)...", command=self._open_terminal)
        menubar.add_cascade(label="Tools", menu=tools_menu)

        # Help
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Keyboard Shortcuts", command=self._show_shortcuts)
        help_menu.add_separator()
        help_menu.add_command(label="About Virtual File System Simulator", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.configure(menu=menubar)

    # ------------------------------------------------------------------
    # Main Window Layout
    # ------------------------------------------------------------------

    def _build_layout(self) -> None:
        # 1. Top Navigation + Breadcrumb + Search Bar
        nav_bar = ttk.Frame(self, style="Topbar.TFrame", padding=(8, 5))
        nav_bar.pack(side="top", fill="x")

        self.btn_back = ttk.Button(
            nav_bar,
            image=self.icons["back"],
            style="Tool.TButton",
            command=lambda: self.explorer.go_back(),
        )
        self.btn_back.pack(side="left", padx=(0, 1))

        self.btn_fwd = ttk.Button(
            nav_bar,
            image=self.icons["forward"],
            style="Tool.TButton",
            command=lambda: self.explorer.go_forward(),
        )
        self.btn_fwd.pack(side="left", padx=(0, 1))

        self.btn_up = ttk.Button(
            nav_bar,
            image=self.icons["up"],
            style="Tool.TButton",
            command=lambda: self.explorer.go_up(),
        )
        self.btn_up.pack(side="left", padx=(0, 1))

        self.btn_refresh = ttk.Button(
            nav_bar,
            image=self.icons["refresh"],
            style="Tool.TButton",
            command=self.refresh_all,
        )
        self.btn_refresh.pack(side="left", padx=(0, 8))

        # Breadcrumb / Address Bar Container
        self.address_frame = tk.Frame(
            nav_bar,
            bg=styles.BG_MAIN,
            highlightbackground=styles.BORDER,
            highlightthickness=1,
        )
        self.address_frame.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.breadcrumb_inner = tk.Frame(self.address_frame, bg=styles.BG_MAIN)
        self.breadcrumb_inner.pack(side="left", fill="x", expand=True, padx=4, pady=2)
        self.breadcrumb_inner.bind("<Button-1>", lambda _e: self._enter_path_edit())

        self.path_var = tk.StringVar(value="/")
        self.path_entry = ttk.Entry(self.address_frame, textvariable=self.path_var)
        self.path_entry.bind("<Return>", self._submit_path_edit)
        self.path_entry.bind("<Escape>", lambda _e: self._exit_path_edit())
        self.path_entry.bind("<FocusOut>", lambda _e: self._exit_path_edit())

        # Search Box on the right
        search_box = tk.Frame(
            nav_bar,
            bg=styles.BG_MAIN,
            highlightbackground=styles.BORDER,
            highlightthickness=1,
        )
        search_box.pack(side="right")

        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(
            search_box,
            textvariable=self.search_var,
            width=22,
            bg=styles.BG_MAIN,
            fg=styles.FG_PRIMARY,
            relief="flat",
            borderwidth=0,
            font=self.fonts["body"],
        )
        self.search_entry.pack(side="left", padx=(6, 2), pady=3)
        self.search_entry.bind("<Return>", lambda _e: self._on_search())

        ttk.Button(
            search_box,
            image=self.icons["search"],
            style="Tool.TButton",
            command=self._on_search,
        ).pack(side="right")

        ttk.Separator(self, orient="horizontal").pack(side="top", fill="x")

        # 2. Action Toolbar (New Folder, New File, Delete, Copy, Paste, Properties)
        action_bar = ttk.Frame(self, style="Topbar.TFrame", padding=(8, 4))
        action_bar.pack(side="top", fill="x")

        toolbar_btns = [
            ("New Folder", "new_folder", self._cmd_new_folder),
            ("New File", "new_file", self._cmd_new_file),
            None,
            ("Copy", "copy", lambda: self.explorer.copy_to_clipboard()),
            ("Paste", "paste", lambda: self.explorer.paste_from_clipboard()),
            ("Delete", "delete", lambda: self.explorer.delete_selected()),
            None,
            ("Properties", "properties", lambda: self.explorer.show_properties()),
        ]
        for item in toolbar_btns:
            if item is None:
                ttk.Separator(action_bar, orient="vertical").pack(
                    side="left", fill="y", padx=6, pady=2
                )
            else:
                text, icon_key, cmd = item
                ttk.Button(
                    action_bar,
                    text=f" {text}",
                    image=self.icons[icon_key],
                    compound="left",
                    style="Tool.TButton",
                    command=cmd,
                ).pack(side="left", padx=1)

        ttk.Separator(self, orient="horizontal").pack(side="top", fill="x")

        # 3. Bottom Status Bar (pack before body so it stays pinned at bottom)
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        statusbar = ttk.Frame(self, style="Statusbar.TFrame", padding=(10, 4))
        statusbar.pack(side="bottom", fill="x")

        self.status_items_var = tk.StringVar(value="0 items")
        ttk.Label(
            statusbar,
            textvariable=self.status_items_var,
            style="Statusbar.TLabel",
        ).pack(side="left")

        ttk.Separator(statusbar, orient="vertical").pack(side="left", fill="y", padx=10, pady=1)

        self.footer_msg_var = tk.StringVar(value="Ready.")
        ttk.Label(
            statusbar,
            textvariable=self.footer_msg_var,
            style="Statusbar.TLabel",
        ).pack(side="left")

        self.footer_cap_var = tk.StringVar(value="Unmounted")
        ttk.Label(
            statusbar,
            textvariable=self.footer_cap_var,
            style="Statusbar.TLabel",
        ).pack(side="right")

        # 4. Main PanedWindow: Sidebar (left) + Content Area (right)
        self.paned = ttk.PanedWindow(self, orient="horizontal")
        self.paned.pack(side="top", fill="both", expand=True)

        self.sidebar = ttk.Frame(self.paned, style="Sidebar.TFrame", width=190, padding=(4, 8))
        self.paned.add(self.sidebar, weight=0)

        nav_items = [
            ("home", "Home", "home"),
            ("virtual_disk", "Virtual Disk", "disk"),
            ("root", "Root Directory", "root"),
            ("documents", "Documents", "documents"),
            ("downloads", "Downloads", "downloads"),
            ("pictures", "Pictures", "pictures"),
            ("recent", "Recent Files", "recent"),
            None,
            ("disk_info", "Disk Information", "info"),
        ]

        for entry in nav_items:
            if entry is None:
                ttk.Separator(self.sidebar, orient="horizontal").pack(fill="x", padx=8, pady=6)
                continue
            key, label, icon_key = entry
            btn = tk.Button(
                self.sidebar,
                text=f"  {label}",
                image=self.icons[icon_key],
                compound="left",
                anchor="w",
                bg=styles.BG_SIDEBAR,
                fg=styles.FG_PRIMARY,
                activebackground=styles.BG_HOVER,
                activeforeground=styles.FG_PRIMARY,
                font=self.fonts["body"],
                relief="flat",
                bd=0,
                padx=10,
                pady=6,
                highlightthickness=0,
                command=lambda k=key: self._on_sidebar_click(k),
            )
            btn.pack(fill="x", pady=1, padx=2)
            self.nav_buttons[key] = btn

        # Content Area (File Explorer + Disk Information)
        self.content = ttk.Frame(self.paned)
        self.paned.add(self.content, weight=1)

        self.explorer = FileExplorerView(
            self.content,
            self.vfs,
            self.fonts,
            self.icons,
            on_mutated=self._on_vfs_mutated,
            confirm_delete_getter=lambda: self.confirm_delete_var.get(),
            on_path_changed=self._on_explorer_path_changed,
            on_selection_changed=self._on_selection_changed,
        )

        self.disk_info = DiskInfoView(
            self.content,
            self.vfs,
            self.fonts,
            on_format=self.open_format_dialog,
            on_close=lambda: self._show_view("explorer"),
        )

        self._show_view("explorer")
        self._highlight_sidebar("virtual_disk")

    def _bind_shortcuts(self) -> None:
        self.bind("<Control-n>", lambda _e: self._cmd_new_file())
        self.bind("<Control-N>", lambda _e: self._cmd_new_file())
        self.bind("<Control-Shift-N>", lambda _e: self._cmd_new_folder())
        self.bind("<Control-l>", lambda _e: self._enter_path_edit())
        self.bind("<Control-L>", lambda _e: self._enter_path_edit())
        self.bind("<F5>", lambda _e: self.refresh_all())
        self.bind("<Control-q>", lambda _e: self.destroy())
        self.bind("<Control-Q>", lambda _e: self.destroy())

    # ------------------------------------------------------------------
    # Breadcrumb & Address Bar
    # ------------------------------------------------------------------

    def _update_breadcrumbs(self, path: str, mode: str) -> None:
        if self._path_edit_mode:
            return
        for child in self.breadcrumb_inner.winfo_children():
            child.destroy()

        if mode == "unmounted":
            tk.Label(
                self.breadcrumb_inner,
                text="Virtual Disk (Unmounted)",
                bg=styles.BG_MAIN,
                fg=styles.FG_SECONDARY,
                font=self.fonts["body"],
            ).pack(side="left", padx=4)
            return

        if mode == "recent":
            tk.Label(
                self.breadcrumb_inner,
                text="Virtual Disk  >  Recent Files",
                bg=styles.BG_MAIN,
                fg=styles.FG_PRIMARY,
                font=self.fonts["body"],
            ).pack(side="left", padx=4)
            return

        if mode.startswith("search:"):
            query = mode.split(":", 1)[1]
            tk.Label(
                self.breadcrumb_inner,
                text=f"Virtual Disk  >  Search Results: \"{query}\"",
                bg=styles.BG_MAIN,
                fg=styles.FG_PRIMARY,
                font=self.fonts["body"],
            ).pack(side="left", padx=4)
            return

        # Build clickable breadcrumb segments: Virtual Disk > Documents > Project
        segments = [("Virtual Disk", "/")]
        if path != "/":
            parts = [p for p in path.strip("/").split("/") if p]
            acc = ""
            for part in parts:
                acc += f"/{part}"
                segments.append((part, acc))

        for idx, (label, target_path) in enumerate(segments):
            if idx > 0:
                tk.Label(
                    self.breadcrumb_inner,
                    text=">",
                    bg=styles.BG_MAIN,
                    fg=styles.FG_MUTED,
                    font=self.fonts["small"],
                ).pack(side="left", padx=2)

            btn = tk.Button(
                self.breadcrumb_inner,
                text=label,
                bg=styles.BG_MAIN,
                fg=styles.FG_PRIMARY,
                activebackground=styles.BG_HOVER,
                relief="flat",
                bd=0,
                padx=5,
                pady=1,
                font=self.fonts["body_bold"] if idx == len(segments) - 1 else self.fonts["body"],
                cursor="hand2",
                command=lambda p=target_path: self.explorer.navigate_to(p),
            )
            btn.pack(side="left")

    def _enter_path_edit(self) -> None:
        if self.active_view != "explorer" or not self.vfs.is_mounted:
            return
        self._path_edit_mode = True
        self.path_var.set(self.explorer.current_path)
        self.breadcrumb_inner.pack_forget()
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.path_entry.focus_set()
        self.path_entry.select_range(0, "end")

    def _submit_path_edit(self, _event: tk.Event | None = None) -> None:
        target = self.path_var.get().strip() or "/"
        self._exit_path_edit()
        self.explorer.navigate_to(target)

    def _exit_path_edit(self) -> None:
        if not self._path_edit_mode:
            return
        self._path_edit_mode = False
        self.path_entry.pack_forget()
        self.breadcrumb_inner.pack(side="left", fill="x", expand=True, padx=4, pady=2)
        self._update_breadcrumbs(self.explorer.current_path, "dir")

    # ------------------------------------------------------------------
    # Sidebar & View Switching
    # ------------------------------------------------------------------

    def _show_view(self, key: str) -> None:
        self.active_view = key
        if key == "explorer":
            self.disk_info.pack_forget()
            self.explorer.pack(fill="both", expand=True)
            self.explorer.refresh()
        elif key == "disk_info":
            self.explorer.pack_forget()
            self.disk_info.pack(fill="both", expand=True)
            self.disk_info.refresh()

    def _highlight_sidebar(self, active_key: str) -> None:
        self.active_nav = active_key
        for key, btn in self.nav_buttons.items():
            if key == active_key:
                btn.configure(bg=styles.BG_SELECTED_TREE, font=self.fonts["body_bold"])
            else:
                btn.configure(bg=styles.BG_SIDEBAR, font=self.fonts["body"])

    def _on_sidebar_click(self, key: str) -> None:
        self._highlight_sidebar(key)
        if key == "disk_info":
            self._show_view("disk_info")
            return

        self._show_view("explorer")
        if not self.vfs.is_mounted:
            return

        if key in ("home", "virtual_disk", "root"):
            self.explorer.navigate_to("/")
        elif key == "recent":
            self.explorer.show_recent_files()
        elif key in ("documents", "downloads", "pictures"):
            folder_map = {
                "documents": "/Documents",
                "downloads": "/Downloads",
                "pictures": "/Pictures",
            }
            target = folder_map[key]
            try:
                self.vfs.get_inode(target)
            except VFSError:
                try:
                    self.vfs.mkdir(target, parents=True)
                except VFSError as exc:
                    messagebox.showerror("Error", str(exc), parent=self)
                    return
            self.explorer.navigate_to(target)

    def _toggle_sidebar(self) -> None:
        if self._sidebar_visible:
            self.paned.forget(self.sidebar)
            self._sidebar_visible = False
        else:
            self.paned.insert(0, self.sidebar, weight=0)
            self._sidebar_visible = True

    def _on_explorer_path_changed(self, path: str, mode: str) -> None:
        self._update_breadcrumbs(path, mode)
        self.btn_back.configure(state="normal" if self.explorer.can_go_back() else "disabled")
        self.btn_fwd.configure(state="normal" if self.explorer.can_go_forward() else "disabled")
        self.btn_up.configure(state="normal" if self.explorer.can_go_up() else "disabled")

    def _on_selection_changed(self, total_items: int, selected_count: int) -> None:
        if selected_count > 0:
            self.status_items_var.set(f"{total_items} items  |  {selected_count} selected")
        else:
            self.status_items_var.set(f"{total_items} items")

    # ------------------------------------------------------------------
    # Refresh & VFS Mutations
    # ------------------------------------------------------------------

    def refresh_all(self) -> None:
        if self.vfs.is_mounted:
            info = self.vfs.get_info()
            self.footer_cap_var.set(
                f"{info['disk_name']} (VFS)  |  "
                f"Used: {format_bytes(info['used_capacity'])} / {format_bytes(info['data_capacity'])} "
                f"({info['usage_percent']:.1f}%)  |  "
                f"Inodes: {info['used_inodes']}/{info['max_inodes']}"
            )
        else:
            self.footer_cap_var.set("Virtual Disk Unmounted")

        if self.active_view == "explorer":
            self.explorer.refresh()
        else:
            self.disk_info.refresh()

    def _on_vfs_mutated(self, message: str) -> None:
        self.footer_msg_var.set(message)
        self.refresh_all()

    def _cmd_new_folder(self) -> None:
        self._show_view("explorer")
        self.explorer.create_folder()

    def _cmd_new_file(self) -> None:
        self._show_view("explorer")
        self.explorer.create_file()

    def _on_search(self) -> None:
        if not self.vfs.is_mounted:
            messagebox.showwarning("Search", "No virtual disk is currently mounted.", parent=self)
            return
        query = self.search_var.get().strip()
        self._show_view("explorer")
        if not query:
            self.explorer.navigate_to(self.explorer.current_path, record_history=False)
        else:
            self.explorer.show_search_results(query)
            self.footer_msg_var.set(f"Search results for '{query}'.")

    # ------------------------------------------------------------------
    # Startup, Mount, Format
    # ------------------------------------------------------------------

    def _startup_mount(self) -> None:
        if not self.vfs.storage.exists():
            self.footer_msg_var.set("disk.vfs not found. Opening Format dialog...")
            self.open_format_dialog(startup=True)
            return

        try:
            self.vfs.mount()
            self.footer_msg_var.set("Mounted disk.vfs.")
            self.refresh_all()
        except VFSCorruptError as exc:
            self.refresh_all()
            messagebox.showerror(
                "Corrupt Virtual Disk",
                f"Failed to load disk.vfs:\n{exc}\n\n"
                "You can re-format the virtual disk via Tools -> Format Virtual Disk.",
                parent=self,
            )
        except VFSError as exc:
            self.refresh_all()
            messagebox.showerror("Mount Error", str(exc), parent=self)

    def _reload_disk(self) -> None:
        try:
            self.vfs.mount()
            self.footer_msg_var.set("Reloaded disk.vfs.")
            self.refresh_all()
        except (VFSError, VFSNotInitializedError) as exc:
            messagebox.showerror("Reload Error", str(exc), parent=self)

    def open_format_dialog(self, startup: bool = False) -> None:
        default_name = (
            self.vfs.superblock.disk_name if self.vfs.superblock else "Local Virtual Disk"
        )
        dlg = FormatDiskDialog(
            self,
            self.fonts,
            disk_exists=self.vfs.storage.exists(),
            default_name=default_name,
        )
        self.wait_window(dlg)
        if not dlg.result:
            if startup and not self.vfs.is_mounted:
                self.footer_msg_var.set("No active disk.vfs. Use Tools -> Format Virtual Disk.")
            return

        disk_name, disk_size, block_size = dlg.result
        self.footer_msg_var.set("Formatting disk.vfs...")
        self.configure(cursor="watch")

        def _worker() -> None:
            try:
                sb = self.vfs.format(
                    disk_name=disk_name, disk_size=disk_size, block_size=block_size
                )
                self.after(0, lambda: self._on_format_done(sb, None))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda: self._on_format_done(None, exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_format_done(self, sb, error) -> None:
        self.configure(cursor="")
        if error is not None:
            messagebox.showerror("Format Failed", str(error), parent=self)
            self.footer_msg_var.set("Format failed.")
            return

        if self._terminal_view is not None:
            self._terminal_view.reset_cwd()
        self.explorer.history = ["/"]
        self.explorer.history_idx = 0
        self.explorer.navigate_to("/")
        self.refresh_all()
        self.footer_msg_var.set(f"Formatted '{sb.disk_name}' successfully.")

    # ------------------------------------------------------------------
    # Tools & Help Dialogs
    # ------------------------------------------------------------------

    def _open_terminal(self) -> None:
        if self._terminal_win is not None and self._terminal_win.winfo_exists():
            self._terminal_win.lift()
            self._terminal_win.focus_force()
            return

        win = tk.Toplevel(self)
        win.title("VFS Command Console")
        win.geometry("760x480")
        win.configure(bg=styles.BG_MAIN)
        self._terminal_win = win
        self._terminal_view = TerminalView(
            win, self.vfs, self.fonts, on_mutated=self._on_vfs_mutated
        )
        self._terminal_view.pack(fill="both", expand=True)
        self._terminal_view.focus_input()

    def _show_shortcuts(self) -> None:
        messagebox.showinfo(
            "Keyboard Shortcuts",
            "Ctrl+N          New File\n"
            "Ctrl+Shift+N    New Folder\n"
            "Ctrl+A          Select All\n"
            "Ctrl+C          Copy\n"
            "Ctrl+X          Cut\n"
            "Ctrl+V          Paste\n"
            "F2              Rename\n"
            "Delete          Delete selected\n"
            "Alt+Enter       Properties\n"
            "Ctrl+L          Edit path\n"
            "F5              Refresh",
            parent=self,
        )

    def _show_about(self) -> None:
        messagebox.showinfo(
            "About Virtual File System Simulator",
            "Virtual File System Simulator\n\n"
            "Desktop file manager interface for managing a custom binary\n"
            "virtual disk (disk.vfs) with Superblock, Inode Table,\n"
            "and FAT-style Block Allocation Table.",
            parent=self,
        )
