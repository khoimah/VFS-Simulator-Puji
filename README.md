# Virtual File System (VFS) Berbasis GUI Python

Aplikasi desktop **Virtual File System (VFS)** yang dibuat menggunakan Python 3 dan Tkinter untuk memenuhi tugas **Project Sistem Berkas**. Seluruh file, folder, metadata, dan blok data disimpan di dalam satu file disk virtual lokal bernama **`disk.vfs`** dengan arsitektur filesystem buatan sendiri (tanpa menggunakan filesystem OS sebagai backend penyimpanan).

---

## Tujuan Aplikasi

- Mensimulasikan cara kerja sistem berkas (filesystem) secara nyata: **Superblock**, **Block Allocation Table**, **Inode Table**, dan **Data Blocks**.
- Menyediakan antarmuka desktop modern (Dark Mode) serta Command Console interaktif untuk mengelola file dan folder virtual secara offline di **Ubuntu Linux** maupun **Windows 10/11**.
- Menjamin data tersimpan secara permanen (persistent) di dalam `disk.vfs` dengan mekanisme *atomic save*.

---

## Fitur Utama

1. **Format Disk (`format`)** — Membuat/memformat ulang `disk.vfs` dengan nama disk, ukuran disk (default 10 MB), dan ukuran block (512 / 1024 / 2048 / 4096 Bytes) yang dapat disesuaikan.
2. **Buat Folder (`mkdir`)** — Membuat folder virtual tunggal maupun bertingkat (nested), contoh `/Documents/College`.
3. **Buat & Tulis File (`create` / `write`)** — Membuat file virtual dan menyimpan isinya ke dalam block virtual melalui GUI Editor maupun Terminal.
4. **Baca & Edit File (`read` / `cat`)** — Membuka file dengan double-click di File Explorer ke dalam Text Editor internal, mengedit, dan menyimpan kembali.
5. **List Direktori (`ls` / `dir`)** — Menampilkan daftar folder dan file lengkap dengan tipe, ukuran, inode ID, tanggal dibuat, dan tanggal dimodifikasi.
6. **Hapus (`delete` / `rm`)** — Menghapus file, folder kosong, atau folder berisi secara recursive dengan konfirmasi, sekaligus membebaskan inode dan block.
7. **Salin (`copy`)** — Menyalin file maupun folder secara recursive dengan data independen serta validasi kapasitas disk.
8. **Pindah & Rename (`move`)** — Memindahkan atau mengganti nama file/folder dengan perlindungan terhadap *circular directory*.
9. **Info & Inspector (`info` / `stat`)** — Menampilkan statistik kapasitas, progress bar penggunaan, Superblock, serta **Inode & Block Inspector**.
10. **Terminal / Command Console** — Konsol perintah internal yang sepenuhnya beroperasi di dalam VFS.
11. **Pencarian (Search)** — Mencari file atau folder di seluruh VFS melalui bilah pencarian di Topbar.

---

## Teknologi yang Digunakan

- **Python 3** (Standard Library: `struct`, `zlib`, `pathlib`, `threading`, `shutil`, `shlex`, `unittest`)
- **Tkinter / ttk** — GUI desktop native dengan tema Dark Mode
- **Binary Custom Storage** — Struktur biner terpaket (`struct`) untuk Superblock, Block Table, dan Inode Table di dalam `disk.vfs`

Tidak ada dependency eksternal (`pip install`) yang wajib dipasang.

---

## Struktur Project

```text
virtual_file_system/
├── main.py                  # Entry point aplikasi desktop
├── requirements.txt         # Catatan dependensi (pure Python stdlib)
├── run.sh                   # Launcher Ubuntu / Linux
├── run.bat                  # Launcher Windows 10/11
├── README.md                # Dokumentasi project
├── disk.vfs                 # File disk virtual (dibuat otomatis saat format)
│
├── core/
│   ├── __init__.py
│   ├── exceptions.py        # Custom exceptions VFS
│   ├── superblock.py        # Struktur biner Superblock + CRC32 checksum
│   ├── inode.py             # Struktur biner Inode (256 bytes/record)
│   ├── block_manager.py     # Manajemen alokasi & dealokasi block (FAT-style)
│   ├── storage.py           # I/O biner disk.vfs & atomic commit
│   ├── filesystem.py        # Engine VFS, validasi path & operasi CRUD
│   └── operations.py        # Helper format & VFSCommandShell untuk Terminal
│
├── gui/
│   ├── __init__.py
│   ├── styles.py            # Tema Dark Mode & styling ttk
│   ├── dialogs.py           # Dialog Format Disk, Input, dan Properties Inode
│   ├── editor.py            # Text Editor internal untuk file virtual
│   ├── dashboard.py         # Halaman Dashboard metrik & status
│   ├── file_explorer.py     # Halaman File Explorer (Tree, Table, Context Menu)
│   ├── disk_info.py         # Halaman Disk Information & Inode/Block Inspector
│   ├── terminal.py          # Halaman Terminal / Command Console
│   └── app.py               # Window utama (Sidebar, Topbar, Settings, Threading)
│
└── tests/
    ├── __init__.py
    ├── test_storage.py      # Unit test Superblock, Inode, BlockManager, Storage
    ├── test_filesystem.py   # Unit test operasi VFS, validasi, & persistence
    └── test_operations.py   # Unit test perintah Terminal VFSCommandShell
```

---

## Cara Install & Menjalankan

### Ubuntu / Linux
1. Pastikan Python 3 dan Tkinter terpasang:
   ```bash
   sudo apt update && sudo apt install -y python3 python3-tk
   ```
2. Jalankan aplikasi:
   ```bash
   python3 main.py
   ```
   Atau gunakan launcher:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```

### Windows 10/11
1. Pastikan Python 3.10+ terpasang dari [python.org](https://www.python.org/) (Tkinter sudah termasuk).
2. Jalankan via Command Prompt / PowerShell:
   ```cmd
   python main.py
   ```
   Atau klik ganda file `run.bat`.

---

## Konsep Penyimpanan Virtual (`disk.vfs`)

File `disk.vfs` dibagi menjadi 4 area berurutan secara biner:

```text
+-------------------+------------------------+-------------------+-----------------------+
| Superblock (1 KB) | Block Allocation Table |    Inode Table    |      Data Blocks      |
| Offset: 0         | (4 bytes x total_blk)  | (256 bytes x max) | (block_size x total)  |
+-------------------+------------------------+-------------------+-----------------------+
```

1. **Superblock** — Menyimpan identitas disk (`VFS_PUJI`), versi, nama disk, total kapasitas, ukuran block, jumlah block/inode terpakai dan kosong, offset setiap area, timestamp, serta **CRC32 checksum** untuk mendeteksi kerusakan file.
2. **Inode** — Setiap file dan folder memiliki 1 Inode berukuran tetap **256 byte** berisi `inode_id`, `name`, `file_type` (`file`/`dir`), `size`, `parent_id`, `created_at`, `modified_at`, `permissions`, `first_block`, `block_count`, dan `status`.
3. **Block Allocation Table & Data Blocks** — Menggunakan tabel rantai block (*FAT-style*): `-2` menandakan block kosong (*FREE*), `-1` menandakan akhir file (*EOF*), dan angka `>= 0` menunjuk ke block berikutnya. Saat file dihapus, seluruh rantai block dikembalikan ke status *FREE*.
4. **Atomic Save** — Setiap perubahan ditulis ke file sementara (`disk.vfs.tmp`), di-*flush* dengan `fsync`, lalu ditukar secara atomik menggunakan `os.replace()` sehingga `disk.vfs` tidak rusak jika aplikasi tertutup mendadak.

---

## Cara Menggunakan GUI & Terminal

- **Pertama Kali Dijalankan**: Jika `disk.vfs` belum ada, wizard **Format Virtual Disk** akan muncul otomatis. Pilih nama, ukuran (default 10 MB), dan ukuran block (default 1024 Bytes).
- **File Explorer**: Gunakan tombol `+ Folder` / `+ File`, double-click folder untuk masuk, double-click file untuk membuka Text Editor, atau klik kanan untuk context menu (`Open`, `Rename`, `Copy To`, `Move To`, `Delete`, `Properties`).
- **Terminal Console**: Jalankan perintah langsung di dalam VFS.

### Daftar Perintah Terminal
| Perintah | Keterangan | Contoh |
|---|---|---|
| `format [nama] [mb] [blk]` | Format ulang `disk.vfs` | `format MYDISK 10 1024` |
| `mkdir <path>` | Buat folder (mendukung bertingkat) | `mkdir /Documents/College` |
| `create <path>` | Buat file kosong | `create notes.txt` |
| `write <path> "<teks>"` | Tulis isi ke file | `write notes.txt "Hello VFS"` |
| `read <path>` / `cat <path>` | Baca isi file | `cat /Documents/notes.txt` |
| `ls [path]` / `dir [path]` | Lihat isi direktori | `ls /Documents` |
| `delete [-r] <path>` / `rm` | Hapus file/folder (`-r` recursive) | `rm -r /Documents` |
| `copy <src> <dst>` | Salin file/folder | `copy notes.txt backup.txt` |
| `move <src> <dst>` | Pindah/rename file/folder | `move notes.txt /Documents/notes.txt` |
| `info` / `stat [path]` | Info disk atau metadata inode | `stat /Documents/notes.txt` |
| `pwd` / `cd [path]` | Cek atau pindah direktori aktif | `cd /Documents` |
| `clear` / `help` | Bersihkan layar / bantuan | `help` |

---

## Automated Testing

Jalankan seluruh unit test dengan perintah:

```bash
python3 -m unittest discover -s tests -v
```
