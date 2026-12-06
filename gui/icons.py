"""Programmatic 16x16 native-style icons using Tkinter PhotoImage (no external deps, no emoji)."""

import tkinter as tk
from typing import Dict


def _make_icon(grid: list[str], palette: dict[str, str]) -> tk.PhotoImage:
    """Build a 16x16 tk.PhotoImage from a 16-row ASCII pixel grid."""
    h = len(grid)
    w = len(grid[0]) if h else 16
    img = tk.PhotoImage(width=w, height=h)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch != "." and ch in palette:
                img.put(palette[ch], (x, y))
    return img


def create_icons() -> Dict[str, tk.PhotoImage]:
    """Create and return a dictionary of 16x16 PhotoImage icons.

    Must be called after tk.Tk() is created, and the caller must keep
    a reference to the returned dict so images are not garbage-collected.
    """
    mono = "#424242"
    mono_light = "#757575"
    accent = "#0067C0"
    folder_fill = "#F4C44E"
    folder_edge = "#C69214"
    folder_tab = "#E0AD2E"
    file_fill = "#FFFFFF"
    file_edge = "#6E6E6E"
    danger = "#C42B1C"

    icons: Dict[str, tk.PhotoImage] = {}

    # Folder icon (16x16, Windows Explorer style)
    icons["folder"] = _make_icon(
        [
            "................",
            "................",
            ".EEEEEE.........",
            ".ETTTTTE........",
            ".ETTTTTTEEEEEEE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EFFFFFFFFFFFFE.",
            ".EEEEEEEEEEEEEE.",
            "................",
            "................",
        ],
        {"E": folder_edge, "T": folder_tab, "F": folder_fill},
    )

    # Monochrome folder icon (for sidebar)
    icons["sidebar_folder"] = _make_icon(
        [
            "................",
            "................",
            ".MMMMMM.........",
            ".M....M.........",
            ".M....MMMMMMMMM.",
            ".M............M.",
            ".M............M.",
            ".M............M.",
            ".M............M.",
            ".M............M.",
            ".M............M.",
            ".M............M.",
            ".M............M.",
            ".MMMMMMMMMMMMMM.",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Generic file icon (16x16)
    icons["file"] = _make_icon(
        [
            "................",
            "..EEEEEEE.......",
            "..EFFFFFEE......",
            "..EFFFFFEFE.....",
            "..EFFFFFEEEE....",
            "..EFFFFFFFFE....",
            "..EFLLLLLLFE....",
            "..EFFFFFFFFE....",
            "..EFLLLLLLFE....",
            "..EFFFFFFFFE....",
            "..EFLLLLFFFE....",
            "..EFFFFFFFFE....",
            "..EFFFFFFFFE....",
            "..EEEEEEEEEE....",
            "................",
            "................",
        ],
        {"E": file_edge, "F": file_fill, "L": "#B0B0B0"},
    )

    # Home icon (monochrome)
    icons["home"] = _make_icon(
        [
            "................",
            ".......MM.......",
            "......MMMM......",
            ".....MM..MM.....",
            "....MM....MM....",
            "...MM......MM...",
            "..MM........MM..",
            ".MM..........MM.",
            "...M........M...",
            "...M..MMMM..M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...MMMMMMMMMM...",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Virtual Disk / Drive icon (monochrome)
    icons["disk"] = _make_icon(
        [
            "................",
            "................",
            "................",
            "..MMMMMMMMMMMM..",
            ".M............M.",
            ".M............M.",
            ".MMMMMMMMMMMMMM.",
            ".M............M.",
            ".M..LL......A.M.",
            ".M............M.",
            "..MMMMMMMMMMMM..",
            "................",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono, "L": mono_light, "A": accent},
    )

    # Root directory icon (monochrome)
    icons["root"] = _make_icon(
        [
            "................",
            "..MMMMMMMMMMMM..",
            ".M............M.",
            ".M..M.........M.",
            ".M..M...MMM...M.",
            ".M..M.........M.",
            ".M..M..M......M.",
            ".M..M..M..MM..M.",
            ".M..M..M......M.",
            ".M.....M..MM..M.",
            ".M............M.",
            "..MMMMMMMMMMMM..",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Documents icon (monochrome)
    icons["documents"] = _make_icon(
        [
            "................",
            "..MMMMMMM.......",
            "..M.....MM......",
            "..M.....M.M.....",
            "..M.....MMMM....",
            "..M........M....",
            "..M..MMMM..M....",
            "..M........M....",
            "..M..MMMM..M....",
            "..M........M....",
            "..M..MMM...M....",
            "..M........M....",
            "..M........M....",
            "..MMMMMMMMMM....",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Downloads icon (monochrome)
    icons["downloads"] = _make_icon(
        [
            "................",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            "....M..MM..M....",
            ".....M.MM.M.....",
            "......MMMM......",
            ".......MM.......",
            "................",
            "..M..........M..",
            "..M..........M..",
            "..MMMMMMMMMMMM..",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Pictures icon (monochrome)
    icons["pictures"] = _make_icon(
        [
            "................",
            ".MMMMMMMMMMMMMM.",
            ".M............M.",
            ".M..MM........M.",
            ".M..MM........M.",
            ".M............M.",
            ".M........MM..M.",
            ".M...M...MMMM.M.",
            ".M..MMM.MMMMM.M.",
            ".M.MMMMMMMMMM.M.",
            ".MMMMMMMMMMMMMM.",
            ".MMMMMMMMMMMMMM.",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Recent files / clock icon (monochrome)
    icons["recent"] = _make_icon(
        [
            "................",
            ".....MMMMMM.....",
            "...MM......MM...",
            "..M..........M..",
            "..M....MM....M..",
            ".M.....MM.....M.",
            ".M.....MM.....M.",
            ".M.....MMMMM..M.",
            ".M............M.",
            "..M..........M..",
            "..M..........M..",
            "...MM......MM...",
            ".....MMMMMM.....",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Info / Disk Information icon (monochrome)
    icons["info"] = _make_icon(
        [
            "................",
            ".....MMMMMM.....",
            "...MM......MM...",
            "..M....MM....M..",
            "..M....MM....M..",
            ".M............M.",
            ".M.....MM.....M.",
            ".M.....MM.....M.",
            ".M.....MM.....M.",
            ".M.....MM.....M.",
            "..M....MM....M..",
            "..M..........M..",
            "...MM......MM...",
            ".....MMMMMM.....",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Back arrow
    icons["back"] = _make_icon(
        [
            "................",
            "................",
            ".......M........",
            "......MM........",
            ".....MM.........",
            "....MM..........",
            "...MMMMMMMMMMM..",
            "..MMMMMMMMMMMM..",
            "...MMMMMMMMMMM..",
            "....MM..........",
            ".....MM.........",
            "......MM........",
            ".......M........",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Forward arrow
    icons["forward"] = _make_icon(
        [
            "................",
            "................",
            "........M.......",
            "........MM......",
            ".........MM.....",
            "..........MM....",
            "..MMMMMMMMMMM...",
            "..MMMMMMMMMMMM..",
            "..MMMMMMMMMMM...",
            "..........MM....",
            ".........MM.....",
            "........MM......",
            "........M.......",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Up arrow
    icons["up"] = _make_icon(
        [
            "................",
            ".......MM.......",
            "......MMMM......",
            ".....MM..MM.....",
            "....MM.MM.MM....",
            "...MM..MM..MM...",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            ".......MM.......",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Refresh icon
    icons["refresh"] = _make_icon(
        [
            "................",
            "................",
            ".....MMMMMM.....",
            "...MM......MM...",
            "..M........MMM..",
            ".M........MMMMM.",
            ".M..............",
            ".M..............",
            ".M..............",
            ".MMMMM........M.",
            "..MMM........M..",
            "...MM......MM...",
            ".....MMMMMM.....",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # New Folder icon
    icons["new_folder"] = _make_icon(
        [
            "................",
            ".MMMMM..........",
            ".M....M.........",
            ".M....MMMMMMMMM.",
            ".M............M.",
            ".M.....MM.....M.",
            ".M.....MM.....M.",
            ".M...MMMMMM...M.",
            ".M.....MM.....M.",
            ".M.....MM.....M.",
            ".M............M.",
            ".MMMMMMMMMMMMMM.",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": accent},
    )

    # New File icon
    icons["new_file"] = _make_icon(
        [
            "................",
            "..MMMMMMM.......",
            "..M.....MM......",
            "..M.....M.M.....",
            "..M.....MMMM....",
            "..M........M....",
            "..M...AA...M....",
            "..M.AAAAAA.M....",
            "..M...AA...M....",
            "..M........M....",
            "..M........M....",
            "..MMMMMMMMMM....",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono, "A": accent},
    )

    # Delete icon
    icons["delete"] = _make_icon(
        [
            "................",
            ".....MMMMMM.....",
            "..MMMMMMMMMMMM..",
            "...M........M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...M..M..M..M...",
            "...M........M...",
            "...MMMMMMMMMM...",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": danger},
    )

    # Copy icon
    icons["copy"] = _make_icon(
        [
            "................",
            "..MMMMMMM.......",
            "..M.....M.......",
            "..M..MMMMMMM....",
            "..M..M.....M....",
            "..M..M.....M....",
            "..M..M.....M....",
            "..MMMM.....M....",
            ".....M.....M....",
            ".....M.....M....",
            ".....MMMMMMM....",
            "................",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Paste icon
    icons["paste"] = _make_icon(
        [
            "................",
            ".....MMMMMM.....",
            "...MM......MM...",
            "..M..MMMMMM..M..",
            "..M..........M..",
            "..M..MMMMMM..M..",
            "..M..........M..",
            "..M..MMMMMM..M..",
            "..M..........M..",
            "..M..MMMMMM..M..",
            "..M..........M..",
            "..MMMMMMMMMMMM..",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Properties icon
    icons["properties"] = _make_icon(
        [
            "................",
            "..MMMMMMMMMMMM..",
            "..M..........M..",
            "..M..MM..MMM.M..",
            "..M..........M..",
            "..M..MM..MMM.M..",
            "..M..........M..",
            "..M..MM..MMM.M..",
            "..M..........M..",
            "..M..MM..MMM.M..",
            "..M..........M..",
            "..MMMMMMMMMMMM..",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono},
    )

    # Search icon
    icons["search"] = _make_icon(
        [
            "................",
            "....MMMMM.......",
            "..MM.....MM.....",
            ".M.........M....",
            ".M.........M....",
            ".M.........M....",
            "..MM.....MM.....",
            "....MMMMMM......",
            ".........MM.....",
            "..........MM....",
            "...........MM...",
            "............MM..",
            "................",
            "................",
            "................",
            "................",
        ],
        {"M": mono_light},
    )

    return icons
