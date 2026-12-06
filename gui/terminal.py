"""Interactive VFS Terminal / Command Console view."""

import tkinter as tk
from tkinter import ttk
from typing import Callable, List

from core.filesystem import VirtualFileSystem
from core.operations import VFSCommandShell
from gui import styles


class TerminalView(ttk.Frame):
    """Command console strictly bound to the Virtual File System."""

    def __init__(
        self,
        parent: tk.Misc,
        vfs: VirtualFileSystem,
        fonts: dict,
        on_mutated: Callable[[str], None],
    ) -> None:
        super().__init__(parent, padding=16)
        self.vfs = vfs
        self.fonts = fonts
        self.on_mutated = on_mutated
        self.shell = VFSCommandShell(vfs)
        self.history: List[str] = []
        self.history_pos = 0

        self._build_ui()

    def _build_ui(self) -> None:
        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="VFS Command Console", font=self.fonts["title"]).pack(side="left")
        ttk.Button(
            header,
            text="Help",
            style="Secondary.TButton",
            command=lambda: self._run_command("help"),
        ).pack(side="right", padx=(6, 0))
        ttk.Button(
            header,
            text="Clear",
            style="Secondary.TButton",
            command=lambda: self._run_command("clear"),
        ).pack(side="right")

        # Output area (classic console dark surface inside native frame)
        out_frame = ttk.Frame(self, style="Card.TFrame", padding=1)
        out_frame.pack(fill="both", expand=True, pady=(0, 8))

        yscroll = ttk.Scrollbar(out_frame, orient="vertical")
        yscroll.pack(side="right", fill="y")

        self.output = tk.Text(
            out_frame,
            bg="#1E1E1E",
            fg="#E6E6E6",
            font=self.fonts["mono"],
            relief="flat",
            padx=10,
            pady=10,
            state="disabled",
            wrap="word",
            yscrollcommand=yscroll.set,
        )
        self.output.pack(side="left", fill="both", expand=True)
        yscroll.config(command=self.output.yview)

        self.output.tag_configure("prompt", foreground="#61AFEF")
        self.output.tag_configure("error", foreground="#E06C75")
        self.output.tag_configure("success", foreground="#98C379")
        self.output.tag_configure("muted", foreground="#9DA5B4")

        # Input prompt row
        input_bar = ttk.Frame(self, style="Card.TFrame", padding=(8, 6))
        input_bar.pack(fill="x")

        self.prompt_var = tk.StringVar(value="vfs:/$ ")
        ttk.Label(
            input_bar,
            textvariable=self.prompt_var,
            background=styles.BG_CARD,
            foreground=styles.ACCENT,
            font=self.fonts["mono"],
        ).pack(side="left")

        self.cmd_var = tk.StringVar()
        self.entry = ttk.Entry(
            input_bar,
            textvariable=self.cmd_var,
            font=self.fonts["mono"],
        )
        self.entry.pack(side="left", fill="x", expand=True, padx=(6, 8))
        self.entry.bind("<Return>", self._on_enter)
        self.entry.bind("<Up>", self._on_up)
        self.entry.bind("<Down>", self._on_down)

        ttk.Button(
            input_bar,
            text="Run",
            style="Accent.TButton",
            command=lambda: self._on_enter(None),
        ).pack(side="right")

        self._append(
            "Virtual File System Console siap. Ketik 'help' untuk melihat daftar perintah.\n\n",
            "muted",
        )

    def focus_input(self) -> None:
        self.entry.focus_set()

    def _append(self, text: str, tag: str | None = None) -> None:
        self.output.configure(state="normal")
        if tag:
            self.output.insert("end", text, tag)
        else:
            self.output.insert("end", text)
        self.output.see("end")
        self.output.configure(state="disabled")

    def _on_enter(self, _event: tk.Event | None) -> None:
        cmd = self.cmd_var.get().strip()
        self.cmd_var.set("")
        if not cmd:
            return
        self.history.append(cmd)
        self.history_pos = len(self.history)
        self._run_command(cmd)

    def _run_command(self, cmd: str) -> None:
        self._append(f"{self.prompt_var.get()}{cmd}\n", "prompt")
        res = self.shell.execute(cmd)

        if res.clear_screen:
            self.output.configure(state="normal")
            self.output.delete("1.0", "end")
            self.output.configure(state="disabled")
        elif res.output:
            tag = "error" if res.is_error else None
            self._append(res.output + "\n", tag)

        self.prompt_var.set(f"vfs:{self.shell.cwd}$ ")
        if res.mutated:
            self.on_mutated(f"Terminal: '{cmd}' selesai.")

    def _on_up(self, _event: tk.Event) -> str:
        if self.history and self.history_pos > 0:
            self.history_pos -= 1
            self.cmd_var.set(self.history[self.history_pos])
            self.entry.icursor("end")
        return "break"

    def _on_down(self, _event: tk.Event) -> str:
        if self.history and self.history_pos < len(self.history) - 1:
            self.history_pos += 1
            self.cmd_var.set(self.history[self.history_pos])
            self.entry.icursor("end")
        else:
            self.history_pos = len(self.history)
            self.cmd_var.set("")
        return "break"

    def reset_cwd(self) -> None:
        self.shell.cwd = "/"
        self.prompt_var.set("vfs:/$ ")
