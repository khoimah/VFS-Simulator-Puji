"""Native desktop light theme (Windows 11 File Explorer inspired) for VFS GUI."""

import platform
import tkinter as tk
from tkinter import ttk

# Native Windows 11 File Explorer Light Palette
BG_MAIN = "#FFFFFF"
BG_SURFACE = "#F9F9F9"
BG_SIDEBAR = "#F3F3F3"
BG_TOPBAR = "#F9F9F9"
BG_STATUSBAR = "#F3F3F3"
BG_CARD = "#FFFFFF"
BG_INPUT = "#FFFFFF"
BG_HOVER = "#E9E9E9"
BG_SELECTED = "#CCE8FF"
BG_SELECTED_TREE = "#E5F1FB"
BORDER = "#D6D6D6"
BORDER_LIGHT = "#E5E5E5"

FG_PRIMARY = "#1A1A1A"
FG_SECONDARY = "#5C5C5C"
FG_MUTED = "#767676"

ACCENT = "#0067C0"
ACCENT_HOVER = "#005A9E"
ACCENT_DARK = "#CCE8FF"  # Selection background
SUCCESS = "#107C10"
WARNING = "#9D5D00"
DANGER = "#C42B1C"
FOLDER_COLOR = "#1A1A1A"
FILE_COLOR = "#1A1A1A"


def get_fonts() -> dict:
    """Return cross-platform native UI and monospace font tuples."""
    is_win = platform.system() == "Windows"
    ui_family = "Segoe UI" if is_win else "Ubuntu"
    mono_family = "Consolas" if is_win else "DejaVu Sans Mono"
    return {
        "title": (ui_family, 12, "bold"),
        "subtitle": (ui_family, 10, "bold"),
        "body": (ui_family, 9),
        "body_bold": (ui_family, 9, "bold"),
        "small": (ui_family, 8),
        "metric": (ui_family, 13, "bold"),
        "mono": (mono_family, 10),
        "mono_small": (mono_family, 9),
    }


def apply_native_theme(root: tk.Tk) -> dict:
    """Configure ttk styles for a clean native desktop File Explorer UI."""
    fonts = get_fonts()
    style = ttk.Style(root)
    style.theme_use("clam")

    root.configure(bg=BG_MAIN)

    style.configure(".", background=BG_MAIN, foreground=FG_PRIMARY, font=fonts["body"])
    style.configure("TFrame", background=BG_MAIN)
    style.configure("Surface.TFrame", background=BG_SURFACE)
    style.configure("Topbar.TFrame", background=BG_TOPBAR)
    style.configure("Sidebar.TFrame", background=BG_SIDEBAR)
    style.configure("Statusbar.TFrame", background=BG_STATUSBAR)
    style.configure("Card.TFrame", background=BG_CARD, relief="solid", borderwidth=1)

    style.configure("TLabel", background=BG_MAIN, foreground=FG_PRIMARY, font=fonts["body"])
    style.configure("Surface.TLabel", background=BG_SURFACE, foreground=FG_PRIMARY, font=fonts["body"])
    style.configure("Muted.TLabel", background=BG_MAIN, foreground=FG_SECONDARY, font=fonts["small"])
    style.configure("Sidebar.TLabel", background=BG_SIDEBAR, foreground=FG_SECONDARY, font=fonts["small"])
    style.configure("Statusbar.TLabel", background=BG_STATUSBAR, foreground=FG_SECONDARY, font=fonts["small"])
    style.configure("Card.TLabel", background=BG_CARD, foreground=FG_PRIMARY, font=fonts["body"])
    style.configure("CardMuted.TLabel", background=BG_CARD, foreground=FG_SECONDARY, font=fonts["small"])
    style.configure("CardTitle.TLabel", background=BG_CARD, foreground=FG_PRIMARY, font=fonts["subtitle"])

    # Standard native-looking flat toolbar button
    style.configure(
        "Tool.TButton",
        background=BG_TOPBAR,
        foreground=FG_PRIMARY,
        font=fonts["body"],
        padding=(7, 4),
        borderwidth=0,
        relief="flat",
    )
    style.map(
        "Tool.TButton",
        background=[("active", BG_HOVER), ("pressed", "#DCDCDC"), ("disabled", BG_TOPBAR)],
        foreground=[("disabled", FG_MUTED)],
    )

    # Standard dialog/action button
    style.configure(
        "TButton",
        background="#FDFDFD",
        foreground=FG_PRIMARY,
        font=fonts["body"],
        padding=(12, 4),
        borderwidth=1,
        bordercolor=BORDER,
        relief="solid",
    )
    style.map(
        "TButton",
        background=[("active", BG_HOVER), ("pressed", "#E0E0E0")],
    )

    style.configure(
        "Accent.TButton",
        background=ACCENT,
        foreground="#FFFFFF",
        font=fonts["body_bold"],
        padding=(12, 4),
        borderwidth=1,
        bordercolor=ACCENT,
    )
    style.map(
        "Accent.TButton",
        background=[("active", ACCENT_HOVER), ("pressed", "#004578")],
    )

    style.configure(
        "Secondary.TButton",
        background="#FDFDFD",
        foreground=FG_PRIMARY,
        font=fonts["body"],
        padding=(10, 4),
        borderwidth=1,
        bordercolor=BORDER,
    )
    style.map("Secondary.TButton", background=[("active", BG_HOVER), ("pressed", "#E0E0E0")])

    style.configure(
        "Danger.TButton",
        background=DANGER,
        foreground="#FFFFFF",
        font=fonts["body_bold"],
        padding=(10, 4),
        borderwidth=1,
        bordercolor=DANGER,
    )
    style.map("Danger.TButton", background=[("active", "#A4262C")])

    style.configure(
        "TEntry",
        fieldbackground=BG_INPUT,
        foreground=FG_PRIMARY,
        insertcolor=FG_PRIMARY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        padding=(5, 3),
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", ACCENT)],
        lightcolor=[("focus", ACCENT)],
    )

    style.configure(
        "TCombobox",
        fieldbackground=BG_INPUT,
        background="#F3F3F3",
        foreground=FG_PRIMARY,
        arrowcolor=FG_PRIMARY,
        bordercolor=BORDER,
        padding=(5, 3),
    )
    style.map("TCombobox", fieldbackground=[("readonly", BG_INPUT)])

    # Explorer Treeview
    style.configure(
        "Treeview",
        background=BG_MAIN,
        foreground=FG_PRIMARY,
        fieldbackground=BG_MAIN,
        borderwidth=0,
        rowheight=24,
        font=fonts["body"],
    )
    style.configure(
        "Treeview.Heading",
        background="#F9F9F9",
        foreground=FG_SECONDARY,
        font=fonts["body_bold"],
        borderwidth=1,
        bordercolor=BORDER_LIGHT,
        relief="flat",
        padding=(6, 4),
    )
    style.map(
        "Treeview",
        background=[("selected", BG_SELECTED)],
        foreground=[("selected", FG_PRIMARY)],
    )
    style.map("Treeview.Heading", background=[("active", BG_HOVER)])

    # Progressbar (Windows Storage green/blue style)
    style.configure(
        "Horizontal.TProgressbar",
        troughcolor="#E6E6E6",
        background=ACCENT,
        bordercolor=BORDER,
        lightcolor=ACCENT,
        darkcolor=ACCENT,
        borderwidth=1,
        thickness=16,
    )

    # Notebook (Windows Properties Tabs)
    style.configure("TNotebook", background=BG_SURFACE, borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background="#EAEAEA",
        foreground=FG_PRIMARY,
        padding=(12, 4),
        font=fonts["body"],
        bordercolor=BORDER,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", BG_MAIN)],
        foreground=[("selected", FG_PRIMARY)],
    )

    style.configure("TSeparator", background=BORDER)
    style.configure("TPanedwindow", background=BORDER_LIGHT)
    style.configure("Sash", sashthickness=3, background=BORDER_LIGHT)

    return fonts


# Backward-compatible alias
apply_dark_theme = apply_native_theme
