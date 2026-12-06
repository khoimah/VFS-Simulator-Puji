"""Entry point for the Virtual File System (VFS) Desktop Application."""

from pathlib import Path
import sys


def main() -> None:
    app_dir = Path(__file__).resolve().parent
    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))

    from gui.app import VFSApp

    disk_path = app_dir / "disk.vfs"
    app = VFSApp(disk_path=disk_path)
    app.mainloop()


if __name__ == "__main__":
    main()
