"""Windows/Linux File Manager-style File Explorer view for VFS."""

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Dict, List, Optional, Tuple

from core.exceptions import VFSError
from core.filesystem import VirtualFileSystem
from core.inode import Inode
from core.operations import format_bytes, format_timestamp
from gui import styles
from gui.dialogs import InputDialog, PropertiesDialog
from gui.editor import VirtualTextEditor


class FileExplorerView(ttk.Frame):
    """Row-based File Explorer table with sorting, multi-select, clipboard, DnD, and context menus."""

    def __init__(
        self,
        parent: tk.Misc,
        vfs: VirtualFileSystem,
        fonts: dict,
        icons: Dict[str, tk.PhotoImage],
        on_mutated: Callable[[str], None],
        confirm_delete_getter: Callable[[], bool],
        on_path_changed: Optional[Callable[[str, str], None]] = None,
        on_selection_changed: Optional[Callable[[int, int], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.vfs = vfs
        self.fonts = fonts
        self.icons = icons
        self.on_mutated = on_mutated
        self.confirm_delete_getter = confirm_delete_getter
        self.on_path_changed = on_path_changed
        self.on_selection_changed = on_selection_changed

        self.current_path = "/"
        self.history: List[str] = ["/"]
        self.history_idx = 0

        self.view_mode = "dir"  # "dir", "search", "recent"
        self.search_query = ""

        # Sorting state
        self.sort_col = "name"
        self.sort_desc = False

        # Clipboard state: mode in ("copy", "cut", None)
        self.clipboard_paths: List[str] = []
        self.clipboard_mode: Optional[str] = None

        # Drag-and-drop state
        self._drag_start_y: Optional[int] = None
        self._drag_paths: List[str] = []
        self._dragging = False

        self._row_paths: Dict[str, str] = {}
        self._row_types: Dict[str, str] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        table_container = ttk.Frame(self)
        table_container.pack(fill="both", expand=True)

        yscroll = ttk.Scrollbar(table_container, orient="vertical")
        yscroll.pack(side="right", fill="y")

        xscroll = ttk.Scrollbar(table_container, orient="horizontal")
        xscroll.pack(side="bottom", fill="x")

        cols = ("type", "size", "modified", "inode")
        self.table = ttk.Treeview(
            table_container,
            columns=cols,
            show="tree headings",
            selectmode="extended",
            yscrollcommand=yscroll.set,
            xscrollcommand=xscroll.set,
        )
        self.table.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.table.yview)
        xscroll.config(command=self.table.xview)

        # Configure columns: Name (#0) | Type | Size | Date Modified | Inode
        self.table.heading("#0", text="Name ▲", anchor="w", command=lambda: self._sort_by("name"))
        self.table.column("#0", width=290, minwidth=150, anchor="w", stretch=True)

        col_defs = [
            ("type", "Type", 110, "w"),
            ("size", "Size", 95, "e"),
            ("modified", "Date Modified", 155, "w"),
            ("inode", "Inode", 75, "center"),
        ]
        for cid, label, width, anchor in col_defs:
            self.table.heading(cid, text=label, anchor=anchor, command=lambda c=cid: self._sort_by(c))
            self.table.column(cid, width=width, minwidth=60, anchor=anchor, stretch=False)

        self.table.tag_configure("dir", foreground=styles.FOLDER_COLOR)
        self.table.tag_configure("file", foreground=styles.FILE_COLOR)
        self.table.tag_configure("drop_target", background="#DCEEFF")

        # Event bindings
        self.table.bind("<<TreeviewSelect>>", self._on_select_change)
        self.table.bind("<Double-1>", self._on_double_click)
        self.table.bind("<Return>", lambda _e: self.open_selected())
        self.table.bind("<Button-3>", self._on_right_click)
        self.table.bind("<Delete>", lambda _e: self.delete_selected())
        self.table.bind("<F2>", lambda _e: self.rename_selected())
        self.table.bind("<F5>", lambda _e: self.refresh())
        self.table.bind("<Control-a>", self._select_all)
        self.table.bind("<Control-A>", self._select_all)
        self.table.bind("<Control-c>", lambda _e: self.copy_to_clipboard())
        self.table.bind("<Control-C>", lambda _e: self.copy_to_clipboard())
        self.table.bind("<Control-x>", lambda _e: self.cut_to_clipboard())
        self.table.bind("<Control-X>", lambda _e: self.cut_to_clipboard())
        self.table.bind("<Control-v>", lambda _e: self.paste_from_clipboard())
        self.table.bind("<Control-V>", lambda _e: self.paste_from_clipboard())
        self.table.bind("<Alt-Return>", lambda _e: self.show_properties())

        # Drag-and-drop bindings
        self.table.bind("<ButtonPress-1>", self._on_drag_start, add="+")
        self.table.bind("<B1-Motion>", self._on_drag_motion, add="+")
        self.table.bind("<ButtonRelease-1>", self._on_drag_drop, add="+")

        # Context Menu for item(s)
        self.item_menu = tk.Menu(self, tearoff=0)
        self.item_menu.add_command(label="Open", command=self.open_selected)
        self.item_menu.add_separator()
        self.item_menu.add_command(label="Copy", accelerator="Ctrl+C", command=self.copy_to_clipboard)
        self.item_menu.add_command(label="Cut", accelerator="Ctrl+X", command=self.cut_to_clipboard)
        self.item_menu.add_command(label="Paste", accelerator="Ctrl+V", command=self.paste_from_clipboard)
        self.item_menu.add_separator()
        self.item_menu.add_command(label="Rename", accelerator="F2", command=self.rename_selected)
        self.item_menu.add_command(label="Delete", accelerator="Del", command=self.delete_selected)
        self.item_menu.add_separator()
        self.item_menu.add_command(label="Properties", accelerator="Alt+Enter", command=self.show_properties)

        # Context Menu for empty area
        self.empty_menu = tk.Menu(self, tearoff=0)
        self.empty_menu.add_command(label="New Folder", command=self.create_folder)
        self.empty_menu.add_command(label="New File", command=self.create_file)
        self.empty_menu.add_separator()
        self.empty_menu.add_command(label="Paste", accelerator="Ctrl+V", command=self.paste_from_clipboard)
        self.empty_menu.add_separator()
        self.empty_menu.add_command(label="Refresh", accelerator="F5", command=self.refresh)

    # ------------------------------------------------------------------
    # Navigation & Modes
    # ------------------------------------------------------------------

    def can_go_back(self) -> bool:
        return self.history_idx > 0

    def can_go_forward(self) -> bool:
        return self.history_idx < len(self.history) - 1

    def can_go_up(self) -> bool:
        return self.view_mode == "dir" and self.current_path != "/"

    def navigate_to(self, path: str, record_history: bool = True) -> None:
        if not self.vfs.is_mounted:
            return
        try:
            norm = self.vfs.normalize_path(path)
            node = self.vfs.get_inode(norm)
            if node.file_type != "dir":
                messagebox.showerror("Navigation", f"'{norm}' is not a directory.", parent=self)
                return
        except VFSError as exc:
            messagebox.showerror("Navigation", str(exc), parent=self)
            return

        self.view_mode = "dir"
        self.search_query = ""
        self.current_path = norm

        if record_history:
            if self.history[self.history_idx] != norm:
                self.history = self.history[: self.history_idx + 1]
                self.history.append(norm)
                self.history_idx = len(self.history) - 1

        self.refresh()

    def go_back(self) -> None:
        if self.can_go_back():
            self.history_idx -= 1
            self.navigate_to(self.history[self.history_idx], record_history=False)

    def go_forward(self) -> None:
        if self.can_go_forward():
            self.history_idx += 1
            self.navigate_to(self.history[self.history_idx], record_history=False)

    def go_up(self) -> None:
        if self.view_mode != "dir":
            self.navigate_to(self.current_path, record_history=False)
            return
        if self.current_path == "/":
            return
        parent, _ = self.vfs.split_path(self.current_path)
        self.navigate_to(parent)

    def show_search_results(self, query: str) -> None:
        if not self.vfs.is_mounted:
            return
        self.view_mode = "search"
        self.search_query = query
        self.refresh()

    def show_recent_files(self) -> None:
        if not self.vfs.is_mounted:
            return
        self.view_mode = "recent"
        self.search_query = ""
        self.refresh()

    # ------------------------------------------------------------------
    # Refresh & Sorting
    # ------------------------------------------------------------------

    def _sort_by(self, col: str) -> None:
        if self.sort_col == col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col = col
            self.sort_desc = False
        self._update_heading_indicators()
        self._populate_table()

    def _update_heading_indicators(self) -> None:
        arrow = " ▼" if self.sort_desc else " ▲"
        labels = {
            "name": "Name",
            "type": "Type",
            "size": "Size",
            "modified": "Date Modified",
            "inode": "Inode",
        }
        self.table.heading("#0", text=labels["name"] + (arrow if self.sort_col == "name" else ""))
        for cid in ("type", "size", "modified", "inode"):
            self.table.heading(cid, text=labels[cid] + (arrow if self.sort_col == cid else ""))

    def refresh(self) -> None:
        if not self.vfs.is_mounted:
            self.table.delete(*self.table.get_children())
            self._row_paths.clear()
            self._row_types.clear()
            if self.on_path_changed:
                self.on_path_changed("/", "unmounted")
            if self.on_selection_changed:
                self.on_selection_changed(0, 0)
            return

        if self.view_mode == "dir":
            try:
                node = self.vfs.get_inode(self.current_path)
                if node.file_type != "dir":
                    self.current_path = "/"
            except VFSError:
                self.current_path = "/"

        if self.on_path_changed:
            if self.view_mode == "search":
                self.on_path_changed(self.current_path, f"search:{self.search_query}")
            elif self.view_mode == "recent":
                self.on_path_changed(self.current_path, "recent")
            else:
                self.on_path_changed(self.current_path, "dir")

        self._populate_table()

    def _sort_entries(self, rows: List[Tuple[str, Inode, str]]) -> List[Tuple[str, Inode, str]]:
        """Sort rows with folders ALWAYS appearing above files."""
        folders = [r for r in rows if r[1].file_type == "dir"]
        files = [r for r in rows if r[1].file_type != "dir"]

        def key_fn(row: Tuple[str, Inode, str]):
            _path, item, disp = row
            if self.sort_col == "name":
                return disp.lower()
            if self.sort_col == "type":
                return ("folder" if item.file_type == "dir" else "file", disp.lower())
            if self.sort_col == "size":
                return (item.size, disp.lower())
            if self.sort_col == "modified":
                return (item.modified_at, disp.lower())
            if self.sort_col == "inode":
                return item.inode_id
            return disp.lower()

        folders.sort(key=key_fn, reverse=self.sort_desc)
        files.sort(key=key_fn, reverse=self.sort_desc)
        return folders + files

    def _populate_table(self) -> None:
        self.table.delete(*self.table.get_children())
        self._row_paths.clear()
        self._row_types.clear()

        rows: List[Tuple[str, Inode, str]] = []
        if self.view_mode == "search":
            for full_path, item in self.vfs.search(self.search_query, "/"):
                rows.append((full_path, item, full_path))
        elif self.view_mode == "recent":
            active = [i for i in self.vfs.get_active_inodes() if i.file_type == "file"]
            active.sort(key=lambda i: i.modified_at, reverse=True)
            for item in active[:50]:
                full_path = self.vfs.get_full_path(item.inode_id)
                rows.append((full_path, item, f"{item.name}  ({full_path})"))
        else:
            try:
                entries = self.vfs.list_dir(self.current_path)
            except VFSError:
                entries = []
            for item in entries:
                full_path = (
                    f"{self.current_path.rstrip('/')}/{item.name}"
                    if self.current_path != "/"
                    else f"/{item.name}"
                )
                rows.append((full_path, item, item.name))

        if self.view_mode != "recent":
            rows = self._sort_entries(rows)

        for full_path, item, display_name in rows:
            self._insert_row(full_path, item, display_name)

        if self.on_selection_changed:
            self.on_selection_changed(len(rows), 0)

    def _insert_row(self, full_path: str, item: Inode, display_name: str) -> None:
        is_dir = item.file_type == "dir"
        icon = self.icons["folder"] if is_dir else self.icons["file"]
        type_label = "File folder" if is_dir else self._infer_file_type(item.name)
        size_str = "" if is_dir else format_bytes(item.size)
        tag = "dir" if is_dir else "file"

        iid = self.table.insert(
            "",
            "end",
            text=f" {display_name}",
            image=icon,
            values=(
                type_label,
                size_str,
                format_timestamp(item.modified_at),
                f"#{item.inode_id}",
            ),
            tags=(tag,),
        )
        self._row_paths[iid] = full_path
        self._row_types[iid] = item.file_type

    @staticmethod
    def _infer_file_type(name: str) -> str:
        if "." in name and not name.startswith("."):
            ext = name.rsplit(".", 1)[-1].upper()
            return f"{ext} File"
        return "File"

    # ------------------------------------------------------------------
    # Selection, Keyboard & Drag-and-Drop Events
    # ------------------------------------------------------------------

    def get_selected_paths(self) -> List[str]:
        return [self._row_paths[iid] for iid in self.table.selection() if iid in self._row_paths]

    def _get_primary_selected_path(self) -> Optional[str]:
        paths = self.get_selected_paths()
        return paths[0] if paths else None

    def _on_select_change(self, _event: tk.Event) -> None:
        if self.on_selection_changed:
            self.on_selection_changed(len(self._row_paths), len(self.table.selection()))

    def _select_all(self, _event: tk.Event | None = None) -> str:
        children = self.table.get_children()
        if children:
            self.table.selection_set(children)
        return "break"

    def _on_double_click(self, event: tk.Event) -> None:
        row_id = self.table.identify_row(event.y)
        if not row_id:
            return
        self.table.selection_set(row_id)
        self.open_selected()

    def _on_right_click(self, event: tk.Event) -> None:
        row_id = self.table.identify_row(event.y)
        if row_id:
            if row_id not in self.table.selection():
                self.table.selection_set(row_id)
            paste_state = "normal" if self.clipboard_paths else "disabled"
            self.item_menu.entryconfig("Paste", state=paste_state)
            menu = self.item_menu
        else:
            self.table.selection_remove(self.table.selection())
            paste_state = "normal" if self.clipboard_paths else "disabled"
            self.empty_menu.entryconfig("Paste", state=paste_state)
            menu = self.empty_menu

        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _on_drag_start(self, event: tk.Event) -> None:
        row_id = self.table.identify_row(event.y)
        if row_id:
            self._drag_start_y = event.y
            if row_id in self.table.selection():
                self._drag_paths = self.get_selected_paths()
            else:
                path = self._row_paths.get(row_id)
                self._drag_paths = [path] if path else []
        else:
            self._drag_start_y = None
            self._drag_paths = []
        self._dragging = False

    def _on_drag_motion(self, event: tk.Event) -> None:
        if self._drag_start_y is None or not self._drag_paths:
            return
        if abs(event.y - self._drag_start_y) > 8:
            self._dragging = True
            self.table.configure(cursor="hand2")
            self._clear_drop_highlight()
            target_iid = self.table.identify_row(event.y)
            if target_iid and self._row_types.get(target_iid) == "dir":
                target_path = self._row_paths.get(target_iid)
                if target_path and target_path not in self._drag_paths:
                    tags = list(self.table.item(target_iid, "tags"))
                    if "drop_target" not in tags:
                        tags.append("drop_target")
                        self.table.item(target_iid, tags=tuple(tags))

    def _on_drag_drop(self, event: tk.Event) -> None:
        was_dragging = self._dragging
        drag_paths = list(self._drag_paths)
        self._drag_start_y = None
        self._drag_paths = []
        self._dragging = False
        self.table.configure(cursor="")
        self._clear_drop_highlight()

        if not was_dragging or not drag_paths:
            return

        target_iid = self.table.identify_row(event.y)
        if not target_iid or self._row_types.get(target_iid) != "dir":
            return
        target_dir = self._row_paths.get(target_iid)
        if not target_dir or target_dir in drag_paths:
            return

        moved = 0
        for src in drag_paths:
            if src == target_dir:
                continue
            _, name = self.vfs.split_path(src)
            dst = f"{target_dir.rstrip('/')}/{name}" if target_dir != "/" else f"/{name}"
            if dst == src:
                continue
            try:
                self.vfs.move(src, dst)
                moved += 1
            except VFSError as exc:
                messagebox.showerror("Move Error", str(exc), parent=self)
                break
        if moved:
            self.on_mutated(f"Moved {moved} item(s) to '{target_dir}'.")

    def _clear_drop_highlight(self) -> None:
        for iid in self.table.get_children():
            tags = [t for t in self.table.item(iid, "tags") if t != "drop_target"]
            self.table.item(iid, tags=tuple(tags))

    # ------------------------------------------------------------------
    # CRUD & Clipboard Actions
    # ------------------------------------------------------------------

    def open_selected(self) -> None:
        path = self._get_primary_selected_path()
        if not path:
            return
        try:
            node = self.vfs.get_inode(path)
        except VFSError as exc:
            messagebox.showerror("Error", str(exc), parent=self)
            return

        if node.file_type == "dir":
            self.navigate_to(path)
        else:
            VirtualTextEditor(
                self,
                self.vfs,
                self.fonts,
                file_path=path,
                is_new=False,
                on_saved=lambda saved_path: self.on_mutated(f"Saved '{saved_path}'."),
            )

    def create_folder(self) -> None:
        if not self.vfs.is_mounted:
            return
        target_dir = self.current_path if self.view_mode == "dir" else "/"
        dlg = InputDialog(
            self,
            self.fonts,
            "New Folder",
            f"Enter folder name in '{target_dir}':",
        )
        self.wait_window(dlg)
        if not dlg.result:
            return
        try:
            node = self.vfs.mkdir(dlg.result, cwd=target_dir, parents=True)
            full_path = self.vfs.get_full_path(node.inode_id)
            if self.view_mode != "dir":
                self.view_mode = "dir"
                self.current_path = target_dir
            self.on_mutated(f"Created folder '{full_path}'.")
        except VFSError as exc:
            messagebox.showerror("New Folder Error", str(exc), parent=self)

    def create_file(self) -> None:
        if not self.vfs.is_mounted:
            return
        target_dir = self.current_path if self.view_mode == "dir" else "/"
        dlg = InputDialog(
            self,
            self.fonts,
            "New File",
            f"Enter file name in '{target_dir}':",
        )
        self.wait_window(dlg)
        if not dlg.result:
            return
        try:
            norm = self.vfs.normalize_path(dlg.result, cwd=target_dir)
            self.vfs.create_file(norm, b"", overwrite=False)
            if self.view_mode != "dir":
                self.view_mode = "dir"
                self.current_path = target_dir
            self.on_mutated(f"Created file '{norm}'.")
            VirtualTextEditor(
                self,
                self.vfs,
                self.fonts,
                file_path=norm,
                is_new=False,
                on_saved=lambda saved_path: self.on_mutated(f"Saved '{saved_path}'."),
            )
        except VFSError as exc:
            messagebox.showerror("New File Error", str(exc), parent=self)

    def rename_selected(self) -> None:
        path = self._get_primary_selected_path()
        if not path:
            return
        _, old_name = self.vfs.split_path(path)
        dlg = InputDialog(
            self,
            self.fonts,
            "Rename",
            f"Enter new name for '{old_name}':",
            initial_value=old_name,
        )
        self.wait_window(dlg)
        if not dlg.result or dlg.result == old_name:
            return
        try:
            self.vfs.rename(path, dlg.result)
            self.on_mutated(f"Renamed '{old_name}' to '{dlg.result}'.")
        except VFSError as exc:
            messagebox.showerror("Rename Error", str(exc), parent=self)

    def copy_to_clipboard(self) -> None:
        paths = self.get_selected_paths()
        if not paths:
            return
        self.clipboard_paths = paths
        self.clipboard_mode = "copy"
        self.on_mutated(f"Copied {len(paths)} item(s) to clipboard.")

    def cut_to_clipboard(self) -> None:
        paths = self.get_selected_paths()
        if not paths:
            return
        self.clipboard_paths = paths
        self.clipboard_mode = "cut"
        self.on_mutated(f"Cut {len(paths)} item(s) to clipboard.")

    def _unique_copy_path(self, target_dir: str, name: str) -> str:
        """Generate a non-colliding copy name like Windows Explorer."""
        base_dst = f"{target_dir.rstrip('/')}/{name}" if target_dir != "/" else f"/{name}"
        try:
            self.vfs.get_inode(base_dst)
        except VFSError:
            return base_dst

        if "." in name and not name.startswith("."):
            stem, ext = name.rsplit(".", 1)
            ext = "." + ext
        else:
            stem, ext = name, ""

        idx = 1
        while True:
            suffix = " - Copy" if idx == 1 else f" - Copy ({idx})"
            candidate = f"{target_dir.rstrip('/')}/{stem}{suffix}{ext}" if target_dir != "/" else f"/{stem}{suffix}{ext}"
            try:
                self.vfs.get_inode(candidate)
                idx += 1
            except VFSError:
                return candidate

    def paste_from_clipboard(self) -> None:
        if not self.vfs.is_mounted or not self.clipboard_paths or not self.clipboard_mode:
            return
        target_dir = self.current_path if self.view_mode == "dir" else "/"
        done = 0
        for src in list(self.clipboard_paths):
            _, name = self.vfs.split_path(src)
            try:
                if self.clipboard_mode == "copy":
                    dst = self._unique_copy_path(target_dir, name)
                    self.vfs.copy(src, dst)
                else:
                    dst = f"{target_dir.rstrip('/')}/{name}" if target_dir != "/" else f"/{name}"
                    if dst != src:
                        self.vfs.move(src, dst)
                done += 1
            except VFSError as exc:
                messagebox.showerror("Paste Error", str(exc), parent=self)
                break

        if self.clipboard_mode == "cut" and done == len(self.clipboard_paths):
            self.clipboard_paths = []
            self.clipboard_mode = None

        if done:
            self.on_mutated(f"Pasted {done} item(s) into '{target_dir}'.")

    def delete_selected(self) -> None:
        paths = self.get_selected_paths()
        if not paths:
            return

        if len(paths) == 1:
            path = paths[0]
            try:
                node = self.vfs.get_inode(path)
            except VFSError as exc:
                messagebox.showerror("Delete Error", str(exc), parent=self)
                return

            recursive = False
            if node.file_type == "dir":
                children = self.vfs.list_dir(path)
                if children:
                    if not messagebox.askyesno(
                        "Delete Folder",
                        f"Folder '{path}' contains {len(children)} item(s).\n"
                        "Permanently delete this folder and all its contents?",
                        icon="warning",
                        parent=self,
                    ):
                        return
                    recursive = True
                elif self.confirm_delete_getter():
                    if not messagebox.askyesno(
                        "Delete Folder", f"Delete empty folder '{path}'?", parent=self
                    ):
                        return
            elif self.confirm_delete_getter():
                if not messagebox.askyesno("Delete File", f"Delete file '{path}'?", parent=self):
                    return

            try:
                count = self.vfs.delete(path, recursive=recursive)
                self.on_mutated(f"Deleted '{path}' ({count} inode freed).")
            except VFSError as exc:
                messagebox.showerror("Delete Error", str(exc), parent=self)
        else:
            if not messagebox.askyesno(
                "Delete Multiple Items",
                f"Permanently delete {len(paths)} selected items?",
                icon="warning",
                parent=self,
            ):
                return
            deleted = 0
            for path in paths:
                try:
                    self.vfs.delete(path, recursive=True)
                    deleted += 1
                except VFSError as exc:
                    messagebox.showerror("Delete Error", f"Failed on '{path}': {exc}", parent=self)
                    break
            if deleted:
                self.on_mutated(f"Deleted {deleted} item(s).")

    def show_properties(self) -> None:
        path = self._get_primary_selected_path()
        if not path:
            return
        try:
            inode = self.vfs.get_inode(path)
            blocks = self.vfs.get_inode_blocks(inode.inode_id)
            PropertiesDialog(self, self.fonts, path, inode, blocks)
        except VFSError as exc:
            messagebox.showerror("Properties Error", str(exc), parent=self)
