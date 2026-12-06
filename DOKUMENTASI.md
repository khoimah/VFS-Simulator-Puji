# Dokumentasi Teknis & Panduan Pengguna: Virtual File System (VFS) Simulator

**Versi Filesystem:** VFS v1 (Custom Binary)  
**Bahasa & Runtime:** Python 3.10+ (Standard Library & Tkinter)  
**Platform:** Ubuntu / Linux & Windows 10/11  
**File Penyimpanan Virtual:** `disk.vfs`

---

## Daftar Isi

1. [Gambaran Umum Project](#1-gambaran-umum-project)
2. [Arsitektur & Struktur Project](#2-arsitektur--struktur-project)
3. [Desain Penyimpanan Biner (`disk.vfs`)](#3-desain-penyimpanan-biner-diskvfs)
4. [Referensi Modul Core (`core/`)](#4-referensi-modul-core-core)
5. [Referensi Modul GUI (`gui/`)](#5-referensi-modul-gui-gui)
6. [Panduan Command Console (Terminal VFS)](#6-panduan-command-console-terminal-vfs)
7. [Instalasi, Cara Menjalankan, & Keyboard Shortcuts](#7-instalasi-cara-menjalankan--keyboard-shortcuts)
8. [Panduan Cara Menggunakan Program](#8-panduan-cara-menggunakan-program)
9. [Pengujian Otomatis (`tests/`)](#9-pengujian-otomatis-tests)

---

## 1. Gambaran Umum Project

**Virtual File System (VFS) Simulator** adalah aplikasi desktop berbasis Python 3 dan Tkinter yang mensimulasikan cara kerja sistem berkas (*filesystem*) secara nyata di dalam satu file kontainer biner lokal bernama `disk.vfs`. Seluruh struktur direktori, file, metadata inode, tabel alokasi block, dan isi data disimpan di dalam `disk.vfs` menggunakan format biner buatan sendiri—tanpa memanfaatkan struktur direktori sistem operasi host sebagai backend penyimpanan.

### Tujuan & Keunggulan Utama
- **Simulasi Nyata Struktur Sistem Berkas:** Mengimplementasikan **Superblock** (dengan validasi *magic number* & **CRC32 checksum**), **Block Allocation Table** bergaya FAT (*File Allocation Table*), **Inode Table** berukuran tetap (256 byte per record), dan **Data Blocks**.
- **Antarmuka Desktop Native:** Menyediakan GUI bertema *Native Light Mode* (terinspirasi Windows 11 File Explorer) lengkap dengan File Explorer, Text Editor internal, Disk Properties & Inode Inspector, serta Terminal Console interaktif.
- **Ketahanan Data (*Atomic Save*):** Setiap penulisan metadata dan data block dilakukan ke file sementara (`disk.vfs.tmp`), di-*flush* dengan `os.fsync()`, lalu ditukar secara atomik melalui `os.replace()` untuk mencegah kerusakan `disk.vfs` apabila aplikasi berhenti mendadak.
- **Zero External Dependencies:** Dibangun sepenuhnya menggunakan *Python Standard Library* (`struct`, `zlib`, `pathlib`, `threading`, `shutil`, `shlex`, `unittest`, `tkinter`), tanpa memerlukan `pip install` paket pihak ketiga.

---

## 2. Arsitektur & Struktur Project

Aplikasi ini menerapkan pemisahan tanggung jawab (*separation of concerns*) menjadi empat lapisan utama:

1. **Entry Point (`main.py`, `run.sh`, `run.bat`):** Menginisialisasi path aplikasi, memuat `VFSApp`, dan mengarahkan file disk virtual ke `disk.vfs`.
2. **Core Engine (`core/`):** Menangani struktur biner, alokasi block, manajemen inode, validasi path, operasi CRUD filesystem, persistensi atomik, serta interpreter perintah shell (`VFSCommandShell`).
3. **GUI Layer (`gui/`):** Menyediakan antarmuka desktop Tkinter/ttk, dialog modal, text editor, inspector inode/block, serta sinkronisasi state ketika terjadi mutasi dari GUI maupun Terminal.
4. **Automated Tests (`tests/`):** Kumpulan unit test `unittest` untuk memverifikasi integritas biner, operasi filesystem, validasi error, dan alur kerja shell.

### Struktur Direktori & Deskripsi File

```text
VFS-Simulator-Puji/
├── main.py                  # Entry point aplikasi desktop (memanggil gui.app.VFSApp)
├── requirements.txt         # Catatan kebutuhan runtime (Python 3.10+ & python3-tk)
├── run.sh                   # Launcher shell script untuk Ubuntu / Linux
├── run.bat                  # Launcher batch script untuk Windows 10/11
├── README.md                # Ringkasan dokumentasi awal project
├── DOKUMENTASI.md           # Dokumentasi teknis & panduan lengkap (Markdown)
├── DOKUMENTASI.pdf          # Dokumentasi teknis & panduan lengkap (PDF)
├── disk.vfs                 # File disk virtual biner (dibuat saat format)
│
├── core/
│   ├── __init__.py          # Inisialisasi package core
│   ├── exceptions.py        # Definisi hierarki custom exception VFS
│   ├── superblock.py        # Struktur biner Superblock (1024 byte) + CRC32 checksum
│   ├── inode.py             # Struktur biner Inode (256 byte/record)
│   ├── block_manager.py     # Manajemen alokasi & rantai block bergaya FAT
│   ├── storage.py           # Layout disk, I/O biner, & atomic commit pada disk.vfs
│   ├── filesystem.py        # Engine utama VirtualFileSystem (CRUD, path, search, stat)
│   └── operations.py        # Helper format_bytes/timestamp & VFSCommandShell
│
├── gui/
│   ├── __init__.py          # Inisialisasi package gui
│   ├── styles.py            # Palet warna Native Light Mode & konfigurasi style ttk
│   ├── icons.py             # Generator ikon grafis bawaan untuk toolbar & explorer
│   ├── dialogs.py           # Dialog modal: FormatDiskDialog, InputDialog, PropertiesDialog
│   ├── editor.py            # VirtualTextEditor (editor teks bergaya Notepad)
│   ├── dashboard.py         # DashboardView (metrik kapasitas & status filesystem)
│   ├── file_explorer.py     # FileExplorerView (tabel, sorting, clipboard, DnD, context menu)
│   ├── disk_info.py         # DiskInfoView (tab General & Inode/Block Inspector)
│   ├── terminal.py          # TerminalView (konsol perintah interaktif VFS)
│   └── app.py               # VFSApp (window utama, menubar, sidebar, topbar, statusbar)
│
└── tests/
    ├── __init__.py          # Inisialisasi package tests
    ├── test_storage.py      # Unit test Superblock, Inode, BlockManager, & VirtualDiskStorage
    ├── test_filesystem.py   # Unit test operasi VFS, validasi keamanan, & persistensi
    └── test_operations.py   # Unit test alur kerja perintah VFSCommandShell
```

---

## 3. Desain Penyimpanan Biner (`disk.vfs`)

File `disk.vfs` dibagi menjadi **4 area biner berurutan** dengan format *little-endian* (`<`):

```text
+--------------------+------------------------+--------------------+------------------------+
| Superblock (1 KB)  | Block Allocation Table |    Inode Table     |      Data Blocks       |
| Offset: 0          | (4 bytes x total_blk)  | (256 bytes x max)  | (block_size x total)   |
| Ukuran: 1024 bytes | Offset: bitmap_offset  | Offset: inode_tbl  | Offset: data_offset    |
+--------------------+------------------------+--------------------+------------------------+
```

### 3.1 Perhitungan Layout Disk (`VirtualDiskStorage.compute_layout`)

Parameter default saat format disk:
- **Ukuran disk default:** `10 MB` (`10 * 1024 * 1024` bytes)
- **Ukuran disk minimal:** `256 KB` (`256 * 1024` bytes)
- **Ukuran block yang didukung:** `512`, `1024` (default), `2048`, atau `4096` bytes
- **Jumlah Inode Maksimal (`max_inodes`):**
  `max_inodes = max(64, min(4096, disk_size // 8192))`
- **Jumlah Data Block (`total_blocks`):**
  `fixed_overhead = 1024 + (max_inodes * 256)`
  `total_blocks = (disk_size - fixed_overhead) // (block_size + 4)`
  *(Minimal harus menghasilkan >= 16 block.)*
- **Offset Area:**
  - `bitmap_offset` = `1024`
  - `inode_table_offset` = `bitmap_offset + total_blocks * 4`
  - `data_offset` = `inode_table_offset + max_inodes * 256`

### 3.2 Struktur Biner Superblock (`core/superblock.py`)

Superblock menempati **1024 byte** pertama di offset `0`. Payload biner menggunakan format `struct` `<8sH64sQIIIIIIIQQQdd` (150 byte) diikuti CRC32 `<I` (4 byte) = **154 byte**, kemudian dipad dengan byte nol (`\x00`) hingga 1024 byte.

| Field | Format Struct | Ukuran | Keterangan |
|---|---|---|---|
| `magic` | `8s` | 8 B | Signature filesystem: `b"VFS_PUJI"` |
| `version` | `H` | 2 B | Versi filesystem (`FS_VERSION = 1`) |
| `disk_name` | `64s` | 64 B | Nama disk virtual (UTF-8, di-pad `\x00`) |
| `total_capacity` | `Q` | 8 B | Total ukuran file `disk.vfs` (bytes) |
| `block_size` | `I` | 4 B | Ukuran per block (`512`/`1024`/`2048`/`4096`) |
| `total_blocks` | `I` | 4 B | Jumlah total data block |
| `used_blocks` | `I` | 4 B | Jumlah block yang sedang terpakai |
| `free_blocks` | `I` | 4 B | Jumlah block yang kosong |
| `max_inodes` | `I` | 4 B | Kapasitas maksimal slot inode |
| `used_inodes` | `I` | 4 B | Jumlah inode aktif (minimal 1 untuk root `/`) |
| `root_inode` | `I` | 4 B | ID inode root (`0`) |
| `bitmap_offset` | `Q` | 8 B | Offset awal Block Allocation Table |
| `inode_table_offset` | `Q` | 8 B | Offset awal Inode Table |
| `data_offset` | `Q` | 8 B | Offset awal area Data Blocks |
| `created_at` | `d` | 8 B | Timestamp Unix waktu format disk |
| `modified_at` | `d` | 8 B | Timestamp Unix modifikasi terakhir |
| `checksum` | `I` | 4 B | `zlib.crc32(body) & 0xFFFFFFFF` |

Saat `Superblock.unpack()` dipanggil, sistem memvalidasi panjang data, kecocokan CRC32 checksum, `magic == b"VFS_PUJI"`, `version == 1`, `block_size`, serta konsistensi `used_blocks + free_blocks == total_blocks`.

### 3.3 Struktur Biner Inode (`core/inode.py`)

Setiap file atau direktori direpresentasikan oleh 1 record **Inode** berukuran tetap **256 byte**. Layout struct `<IBB128sQIdd12siI` dipad dengan `\x00` hingga 256 byte.

| Field | Format Struct | Ukuran | Keterangan |
|---|---|---|---|
| `inode_id` | `I` | 4 B | ID unik inode (`0` adalah root `/`) |
| `status` | `B` | 1 B | `0` (`STATUS_FREE`) atau `1` (`STATUS_ACTIVE`) |
| `file_type` | `B` | 1 B | `0` (`TYPE_FILE`) atau `1` (`TYPE_DIR`) |
| `name` | `128s` | 128 B | Nama file/folder UTF-8 (`MAX_NAME_BYTES = 128`) |
| `size` | `Q` | 8 B | Ukuran data logis file dalam bytes (`0` untuk folder) |
| `parent_id` | `I` | 4 B | Inode ID dari direktori induk (`0` untuk root) |
| `created_at` | `d` | 8 B | Timestamp Unix saat dibuat |
| `modified_at` | `d` | 8 B | Timestamp Unix saat terakhir diubah |
| `permissions` | `12s` | 12 B | String hak akses ASCII (contoh: `"rwxr-xr-x"`, `"rw-r--r--"`) |
| `first_block` | `i` | 4 B | Indeks data block pertama (`-1` jika kosong/folder) |
| `block_count` | `I` | 4 B | Jumlah total block yang dialokasikan |

### 3.4 Block Allocation Table (`core/block_manager.py`)

`BlockManager` mengelola array integer bertipe `int32` (`4` byte per entry) sebanyak `total_blocks`:
- **`-2` (`BLOCK_FREE`):** Block kosong dan siap dialokasikan.
- **`-1` (`BLOCK_EOF`):** Penanda akhir rantai block (*End of File*) dari sebuah file.
- **`>= 0`:** Menunjuk ke indeks block berikutnya dalam rantai file tersebut.

**Proteksi & Keamanan Alokasi:**
- `allocate(count)` memeriksa ketersediaan seluruh block yang diminta terlebih dahulu; jika tidak cukup, `VFSDiskFullError` dilempar tanpa mengubah state tabel.
- `get_chain(first_block)` melacak `visited` set untuk mendeteksi *circular block reference* serta indeks di luar rentang `[0, total_blocks)` (`VFSCorruptError`).
- `deallocate(first_block)` menelusuri rantai dan mengembalikan seluruh block ke `BLOCK_FREE`.

### 3.5 Mekanisme Atomic Commit (`core/storage.py`)

Method `VirtualDiskStorage.commit(...)` menjamin konsistensi file `disk.vfs`:
1. Menyalin `disk.vfs` ke file sementara `disk.vfs.tmp` (`shutil.copyfile`).
2. Menulis ulang Superblock (offset `0`), Block Table (`bitmap_offset`), Inode Table (`inode_table_offset`), dan hanya block data yang berubah (`block_updates`, di-pad nol hingga `block_size`).
3. Memanggil `f.flush()` dan `os.fsync(f.fileno())` agar buffer OS benar-benar tertulis ke disk fisik.
4. Menukar `disk.vfs.tmp` menjadi `disk.vfs` secara atomik via `os.replace()`. Jika terjadi error di tengah proses, file `.tmp` dihapus otomatis.

---

## 4. Referensi Modul Core (`core/`)

### 4.1 Hierarki Custom Exceptions (`core/exceptions.py`)

Semua error spesifik VFS mewarisi `VFSError(Exception)`:

| Exception | Kapan Dilempar |
|---|---|
| `VFSNotInitializedError` | Operasi dijalankan sebelum `disk.vfs` diformat atau dimount. |
| `VFSCorruptError` | Signature salah, CRC32 mismatch, tabel terpotong, root inode rusak, atau rantai block corrupt. |
| `VFSNotFoundError` | Path file/direktori tidak ditemukan di VFS. |
| `VFSExistsError` | Nama file/folder sudah ada di direktori tujuan, atau mencoba membuat folder di atas file yang sudah ada. |
| `VFSInvalidPathError` | Path kosong, mengandung `\x00`, traversal `..` keluar dari root `/`, nama `.` / `..`, atau nama > 128 bytes. |
| `VFSDiskFullError` | Block kosong atau slot inode kosong tidak mencukupi. |
| `VFSNotEmptyError` | Menghapus direktori berisi tanpa flag `recursive=True`. |
| `VFSPermissionError` | Mencoba menghapus, memindahkan, menyalin, atau me-rename root directory `/`. |
| `VFSCircularError` | Mencoba menyalin atau memindahkan direktori ke dalam dirinya sendiri atau turunannya. |

### 4.2 Engine `VirtualFileSystem` (`core/filesystem.py`)

Seluruh method publik dilindungi oleh `threading.RLock()` agar aman digunakan dari UI thread maupun worker thread.

| Method | Parameter Utama | Deskripsi |
|---|---|---|
| `format(...)` | `disk_name`, `disk_size`, `block_size` | Memformat `disk.vfs` baru dan langsung me-mount-nya. |
| `mount()` | — | Membaca dan memvalidasi `disk.vfs` ke memori. |
| `mkdir(...)` | `path`, `cwd="/"`, `parents=True` | Membuat folder (mendukung nested folder); rollback inode jika gagal. |
| `list_dir(...)` | `path="/"`, `cwd="/"` | Mengembalikan daftar child inode, terurut folder lebih dulu lalu alfabetis. |
| `create_file(...)` | `path`, `content=b""`, `cwd="/"`, `overwrite=False` | Membuat file baru dan menulis konten awal ke block data. |
| `write_file(...)` | `path`, `content`, `cwd="/"`, `create_if_missing=True` | Menulis konten baru; **mengalokasikan block baru dulu** sebelum membebaskan block lama agar data lama tetap aman jika disk penuh. |
| `read_file(...)` | `path`, `cwd="/"` | Membaca raw `bytes` file sesuai `node.size`. |
| `read_text(...)` | `path`, `cwd="/"` | Membaca isi file sebagai string UTF-8. |
| `delete(...)` | `path`, `cwd="/"`, `recursive=False` | Menghapus file/folder, membebaskan inode & block; mengembalikan jumlah inode yang dibebaskan. |
| `copy(...)` | `src_path`, `dst_path`, `cwd="/"` | Menyalin file atau folder secara rekursif dengan alokasi block independen dan pra-cek kapasitas. |
| `move(...)` | `src_path`, `dst_path`, `cwd="/"` | Memindahkan atau mengganti nama file/folder dengan deteksi *circular directory*. |
| `rename(...)` | `path`, `new_name`, `cwd="/"` | Mengganti nama file/folder di dalam direktori induknya. |
| `search(...)` | `query`, `base_path="/"` | Mencari file/folder secara rekursif (case-insensitive). |
| `get_inode(...)` | `path`, `cwd="/"` | Mengambil objek `Inode` dari suatu path. |
| `get_inode_blocks(...)` | `inode_id` | Mengembalikan list indeks block yang digunakan sebuah inode. |
| `get_active_inodes()` | — | Mengembalikan seluruh inode berstatus `"active"`. |
| `get_info()` | — | Mengembalikan dictionary statistik lengkap kapasitas, block, inode, jumlah file/folder, dan timestamp. |

### 4.3 Helper & Command Interpreter (`core/operations.py`)

- `format_bytes(num_bytes: int) -> str`: Mengubah ukuran byte menjadi format terbaca (`B`, `KB`, `MB`, `GB`).
- `format_timestamp(ts: float) -> str`: Mengubah Unix timestamp menjadi format `YYYY-MM-DD HH:MM:SS` (atau `"-"` jika `<= 0`).
- `CommandResult`: Dataclass hasil eksekusi perintah shell (`output`, `is_error`, `mutated`, `clear_screen`).
- `VFSCommandShell(vfs)`: Interpreter perintah terminal yang mengelola `cwd` (default `"/"`) dan mem-parsing argumen menggunakan `shlex.split()`.

---

## 5. Referensi Modul GUI (`gui/`)

Antarmuka grafis dibangun menggunakan **Tkinter / ttk** dengan tema **Native Light Mode** (`gui/styles.py`, palet warna terinspirasi Windows 11 File Explorer: background utama `#FFFFFF`, surface `#F9F9F9`, sidebar `#F3F3F3`, aksen `#0067C0`) serta font adaptif OS (`Segoe UI` / `Consolas` di Windows, `Ubuntu` / `DejaVu Sans Mono` di Linux).

### 5.1 Komponen Utama Window (`gui/app.py` — `VFSApp`)
- **Menu Bar:**
  - `File`: New Folder, New File, Open, Format Virtual Disk, Reload Virtual Disk, Exit.
  - `Edit`: Cut, Copy, Paste, Rename, Delete, Select All, Properties.
  - `View`: Refresh, Toggle Navigation Pane, Sort by (Name, Type, Size, Date Modified, Inode), Confirm before deleting.
  - `Tools`: Disk Information, Format Virtual Disk, Check Filesystem, Command Console (Terminal).
  - `Help`: Keyboard Shortcuts, About.
- **Top Navigation Bar:** Tombol `Back`, `Forward`, `Up`, Address/Breadcrumb bar (klik untuk mode edit path atau tekan `Ctrl+L`), dan Search bar real-time.
- **Sidebar (Navigation Pane):** Akses cepat ke `Quick Access` (`Recent`, `Virtual Disk (/)`), `Tree Direktori`, `Disk Information`, dan `Terminal Console`.
- **Startup Mount:** Saat aplikasi dibuka, `VFSApp` otomatis mencoba me-mount `disk.vfs`. Jika belum ada, dialog `FormatDiskDialog` akan muncul otomatis; proses format dijalankan di background thread agar UI tetap responsif.

### 5.2 Modul Tampilan & Dialog
- **`FileExplorerView` (`gui/file_explorer.py`):** Menampilkan isi direktori dalam `ttk.Treeview` multi-kolom (`Name`, `Type`, `Size`, `Date Modified`, `Inode`). Mendukung sorting tiap kolom, multi-seleksi, clipboard internal (`Copy`/`Cut`/`Paste`), *Drag & Drop* memindahkan item ke folder target, double-click untuk membuka folder/editor, serta *context menu* klik kanan.
- **`VirtualTextEditor` (`gui/editor.py`):** Window `tk.Toplevel` bergaya Notepad yang terhubung langsung ke file di dalam VFS. Dilengkapi menu `File` (`Save`, `Save As...`, `Reload from Disk`, `Close`), menu `Edit` (`Undo`, `Redo`, `Cut`, `Copy`, `Paste`, `Select All`), toolbar cepat, indikator status `Saved`/`Unsaved`, serta status bar jumlah baris, kolom, dan byte.
- **`DiskInfoView` (`gui/disk_info.py`):** Tampilan bergaya *Windows Disk Properties* dengan 2 tab:
  1. **General:** Ringkasan kapasitas, progress bar penggunaan, detail lokasi disk, waktu format/modifikasi, ukuran block, jumlah block, dan jumlah inode.
  2. **Inode & Block Inspector:** Tabel seluruh inode aktif beserta virtual path, tipe, ukuran, parent ID, permissions, jumlah block, dan daftar *Block Chain IDs*.
- **`DashboardView` (`gui/dashboard.py`):** Halaman ringkasan dengan 6 kartu metrik (`Total Storage`, `Used Storage`, `Free Storage`, `Files & Folders`, `Inode Usage`, `Block Usage`), visualisasi progress bar, dan tombol aksi cepat.
- **`TerminalView` (`gui/terminal.py`):** Konsol perintah dengan area output berwarna gelap (`#1E1E1E`) dengan tag warna `prompt`, `error`, `success`, `muted`, riwayat perintah (`Up`/`Down`), serta sinkronisasi otomatis ke File Explorer/Dashboard setiap kali ada perintah yang memodifikasi VFS (`res.mutated == True`).
- **`Dialogs` (`gui/dialogs.py`):**
  - `FormatDiskDialog`: Pengaturan nama disk, kapasitas (MB), block size (`512`/`1024`/`2048`/`4096`), dan peringatan penghapusan data.
  - `InputDialog`: Dialog input teks generik untuk membuat/mengganti nama file atau folder.
  - `PropertiesDialog`: Dialog properti detail untuk sebuah file/folder (nama, tipe, path, ukuran, inode, parent ID, block count, block chain, timestamp).

---

## 6. Panduan Command Console (Terminal VFS)

Seluruh perintah pada `VFSCommandShell` beroperasi secara ketat di dalam lingkungan VFS (`vfs:/$ `):

| Perintah | Alias | Keterangan | Contoh Penggunaan |
|---|---|---|---|
| `format [nama] [mb] [blk]` | — | Format ulang `disk.vfs` dengan parameter opsional | `format MYDISK 10 1024` |
| `mkdir <path>` | — | Membuat folder virtual (mendukung path bertingkat) | `mkdir /Documents/College` |
| `create <path>` | — | Membuat file virtual kosong | `create notes.txt` |
| `write <path> "<teks>"` | — | Menulis teks ke file (otomatis buat file jika belum ada) | `write notes.txt "Hello VFS"` |
| `read <path>` | `cat` | Membaca dan menampilkan isi teks file | `cat /Documents/notes.txt` |
| `ls [path]` | `dir` | Menampilkan daftar isi direktori (tipe, inode, ukuran, modified, nama) | `ls /Documents` |
| `delete [-r] <path>` | `rm` | Menghapus file atau folder (`-r` / `-rf` / `--recursive` untuk folder berisi) | `rm -r /Documents` |
| `copy <src> <dst>` | `cp` | Menyalin file atau folder secara rekursif | `copy notes.txt backup.txt` |
| `move <src> <dst>` | `mv` | Memindahkan atau mengganti nama file/folder | `move notes.txt /Documents/notes.txt` |
| `info` | — | Menampilkan informasi kapasitas, block, inode, dan status disk | `info` |
| `stat [path]` | — | Menampilkan metadata lengkap inode & daftar block ID (tanpa argumen = `info`) | `stat /Documents/notes.txt` |
| `pwd` | — | Menampilkan direktori aktif (*working directory*) saat ini | `pwd` |
| `cd [path]` | — | Berpindah ke direktori lain (tanpa argumen = kembali ke `/`) | `cd /Documents` |
| `clear` | — | Membersihkan layar output terminal | `clear` |
| `help` | — | Menampilkan daftar perintah yang tersedia | `help` |

---

## 7. Instalasi, Cara Menjalankan, & Keyboard Shortcuts

### 7.1 Ubuntu / Debian Linux
1. Pastikan Python 3 dan Tkinter terpasang:
   ```bash
   sudo apt update && sudo apt install -y python3 python3-tk
   ```
2. Jalankan aplikasi:
   ```bash
   python3 main.py
   ```
   Atau melalui script launcher:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```

### 7.2 Windows 10 / 11
1. Pastikan Python 3.10+ telah terpasang dari [python.org](https://www.python.org/) (Tkinter sudah disertakan dalam installer resmi).
2. Jalankan melalui Command Prompt / PowerShell:
   ```cmd
   python main.py
   ```
   Atau klik ganda file `run.bat`.

### 7.3 Daftar Keyboard Shortcuts GUI

| Shortcut | Fungsi |
|---|---|
| `Ctrl+N` | Buat file baru (*New File*) |
| `Ctrl+Shift+N` | Buat folder baru (*New Folder*) |
| `Ctrl+A` | Pilih semua item (*Select All*) |
| `Ctrl+C` | Salin item terpilih (*Copy*) |
| `Ctrl+X` | Potong item terpilih (*Cut*) |
| `Ctrl+V` | Tempel item dari clipboard (*Paste*) |
| `F2` | Ganti nama item terpilih (*Rename*) |
| `Delete` | Hapus item terpilih (*Delete*) |
| `Alt+Enter` | Buka dialog *Properties* item terpilih |
| `Ctrl+L` | Fokus & edit path pada Address Bar |
| `F5` | Refresh tampilan |
| `Enter` / Double-Click | Buka folder atau buka file di Text Editor |
| `Ctrl+S` *(di Editor)* | Simpan isi file ke `disk.vfs` |

---

## 8. Panduan Cara Menggunakan Program

Bagian ini menjelaskan langkah-langkah praktis penggunaan **Virtual File System (VFS) Simulator** dari awal aplikasi dibuka hingga mengelola file melalui GUI maupun Command Console.

### 8.1 Pertama Kali Membuka Aplikasi (Mount & Format Disk)

1. Jalankan aplikasi (`python3 main.py`, `./run.sh`, atau `run.bat`).
2. Saat dibuka, `VFSApp` otomatis mencoba me-mount file kontainer biner `disk.vfs` di direktori project.
3. **Jika `disk.vfs` belum ada**, dialog **Format Virtual Disk** akan muncul secara otomatis:
   - **Disk Name:** Masukkan nama disk virtual (misalnya `MY_VFS`).
   - **Capacity (MB):** Tentukan ukuran disk virtual (default `10 MB`, minimal `0.25 MB` / `256 KB`).
   - **Block Size (bytes):** Pilih ukuran per block (`512`, `1024`, `2048`, atau `4096` bytes).
   - Klik **Format** untuk membuat `disk.vfs` dan langsung me-mount root directory `/`.
4. **Format Ulang atau Muat Ulang Kapan Saja:**
   - Buka menu **File -> Format Virtual Disk...** atau **Tools -> Format Virtual Disk...** untuk memformat ulang `disk.vfs` (seluruh data sebelumnya di `disk.vfs` akan terhapus).
   - Buka **File -> Reload Virtual Disk** untuk memuat ulang kondisi `disk.vfs` dari penyimpanan.

### 8.2 Navigasi Antarmuka File Explorer

- **Sidebar (Navigation Pane):**
  - Klik **Home**, **Virtual Disk**, atau **Root Directory** untuk berpindah ke direktori root `/`.
  - Klik **Documents**, **Downloads**, atau **Pictures** untuk langsung membuka folder tersebut (jika belum ada di dalam `disk.vfs`, folder akan dibuat otomatis).
  - Klik **Recent Files** untuk menampilkan daftar file yang baru saja dibuat atau dimodifikasi.
  - Klik **Disk Information** untuk membuka halaman statistik kapasitas dan *Inode & Block Inspector*.
  - Sidebar dapat disembunyikan atau ditampilkan kembali lewat menu **View -> Toggle Navigation Pane**.
- **Top Navigation Bar & Address Bar:**
  - Gunakan tombol **Back**, **Forward**, **Up**, dan **Refresh** (`F5`) untuk berpindah antar folder.
  - Klik area **Address / Breadcrumb Bar** (atau tekan `Ctrl+L`) untuk masuk ke mode edit path, ketik path tujuan (misalnya `/Documents/Tugas`), lalu tekan `Enter` (atau `Esc` untuk membatalkan).
- **Search Bar:**
  - Ketik kata kunci pada kotak pencarian di kanan atas, lalu tekan `Enter` atau klik ikon kaca pembesar untuk mencari file/folder secara rekursif (*case-insensitive*) di seluruh VFS.
- **Pengurutan (Sorting) & Status Bar:**
  - Klik header kolom tabel (`Name`, `Type`, `Size`, `Date Modified`, `Inode`) atau pilih melalui menu **View -> Sort by** untuk mengurutkan tampilan.
  - Status bar di bagian bawah menampilkan jumlah item, status operasi terakhir, dan ringkasan kapasitas terpakai.

### 8.3 Mengelola File & Folder melalui GUI

1. **Membuat Folder Baru:**
   - Klik tombol **New Folder** pada toolbar (atau **File -> New Folder** / `Ctrl+Shift+N`), ketik nama folder, lalu tekan `OK`.
2. **Membuat File Baru:**
   - Klik tombol **New File** pada toolbar (atau **File -> New File** / `Ctrl+N`), ketik nama file (misalnya `catatan.txt`), lalu tekan `OK`.
3. **Membuka & Mengedit Isi File (`VirtualTextEditor`):**
   - Klik ganda (*double-click*) file yang diinginkan, atau pilih file lalu tekan `Enter` / **File -> Open**.
   - File akan terbuka di jendela **VirtualTextEditor**. Ketik atau ubah isi teks, lalu simpan ke `disk.vfs` melalui **File -> Save** atau tekan `Ctrl+S` (status `Saved` / `Unsaved` terlihat pada editor).
   - Editor juga menyediakan **File -> Save As...**, **File -> Reload from Disk**, serta menu **Edit** (`Undo`, `Redo`, `Cut`, `Copy`, `Paste`, `Select All`).
4. **Menyalin, Memotong, & Menempel (Copy / Cut / Paste):**
   - Pilih satu atau beberapa item (`Ctrl+A` untuk memilih semua), lalu klik **Copy** (`Ctrl+C`) atau **Cut** (`Ctrl+X`) melalui toolbar, menu **Edit**, atau klik kanan (*context menu*).
   - Buka folder tujuan, lalu pilih **Paste** (`Ctrl+V`).
5. **Memindahkan dengan Drag & Drop:**
   - Klik dan seret (*drag*) file atau folder di dalam tabel File Explorer, lalu lepaskan (*drop*) di atas folder tujuan untuk memindahkannya.
6. **Mengganti Nama & Menghapus:**
   - Pilih item lalu tekan `F2` (atau klik kanan -> **Rename**) untuk mengganti nama.
   - Pilih item lalu klik **Delete** di toolbar atau tekan tombol `Delete` untuk menghapus. Pengaturan konfirmasi hapus dapat diubah di menu **View -> Confirm before deleting**.
7. **Melihat Properti File / Folder:**
   - Pilih item lalu klik **Properties** di toolbar (atau tekan `Alt+Enter` / klik kanan -> **Properties**) untuk melihat detail tipe, virtual path, ukuran, inode ID, parent ID, jumlah block, daftar block chain, dan timestamp.

### 8.4 Memeriksa Kapasitas, Inode, & Kesehatan Filesystem

1. Klik **Disk Information** di sidebar (atau **Tools -> Disk Information**) untuk melihat dua tab informasi:
   - **Tab General:** Menampilkan ringkasan kapasitas terpakai vs kosong, lokasi file `disk.vfs`, ukuran block, jumlah block, jumlah inode, serta waktu format dan modifikasi terakhir.
   - **Tab Inode & Block Inspector:** Menampilkan tabel seluruh inode aktif beserta path virtual, tipe (`file`/`dir`), ukuran, permissions, jumlah block, dan daftar *Block Chain IDs*.
2. Untuk memeriksa konsistensi struktur filesystem secara langsung, buka menu **Tools -> Check Filesystem**.

### 8.5 Menggunakan Command Console (Terminal VFS)

1. Buka konsol interaktif melalui menu **Tools -> Command Console (Terminal)...** sehingga jendela **VFS Command Console** (`vfs:/$ `) terbuka.
2. Berikut contoh alur penggunaan perintah dari awal hingga akhir di terminal:
   ```text
   vfs:/$ mkdir /Proyek
   vfs:/$ cd /Proyek
   vfs:/$ create readme.txt
   vfs:/$ write readme.txt "Catatan awal proyek VFS"
   vfs:/$ ls
   vfs:/$ cat readme.txt
   vfs:/$ stat readme.txt
   vfs:/$ cp readme.txt backup.txt
   vfs:/$ info
   ```
3. Gunakan tombol panah **Up / Down** untuk menelusuri riwayat perintah, ketik `clear` untuk membersihkan layar konsol, dan ketik `help` untuk melihat seluruh daftar perintah.
4. Setiap perintah yang mengubah isi VFS (seperti `mkdir`, `write`, `rm`, `cp`, `mv`, `format`) akan otomatis menyegarkan tampilan File Explorer dan Disk Information pada GUI.

---

## 9. Pengujian Otomatis (`tests/`)

Project ini dilengkapi **15 unit test** menggunakan modul standar `unittest`:

- **`tests/test_storage.py` (4 test):**
  - `test_superblock_pack_unpack_and_corruption`: Menguji serialisasi Superblock dan deteksi korupsi CRC32 / signature.
  - `test_inode_pack_unpack`: Menguji serialisasi record Inode 256 byte untuk file dan direktori.
  - `test_block_allocation_and_deallocation`: Menguji alokasi berantai, dealokasi block, dan error `VFSDiskFullError`.
  - `test_format_disk_and_load`: Menguji format `disk.vfs` dan pembacaan ulang dari disk.
- **`tests/test_filesystem.py` (10 test):**
  - `test_mkdir_and_nested_folder`: Pembuatan folder tunggal dan bertingkat.
  - `test_create_write_read_file`: Pembuatan, penulisan multi-block, penimpaan, dan pembacaan file.
  - `test_delete_file_and_block_deallocation`: Penghapusan file dan pembebasan kembali block serta inode.
  - `test_delete_folder_empty_and_recursive`: Penghapusan folder kosong vs folder berisi (`VFSNotEmptyError` & `recursive=True`).
  - `test_copy_file_and_folder_independence`: Verifikasi data hasil copy independen dari file asli.
  - `test_move_file_and_folder_and_circular_check`: Pemindahan/rename serta proteksi `VFSCircularError`.
  - `test_duplicate_name_validation`: Penolakan nama duplikat (`VFSExistsError`).
  - `test_path_validation_and_root_protection`: Proteksi path traversal (`..` keluar dari `/`) dan proteksi root `/`.
  - `test_disk_full_safety`: Verifikasi integritas data lama saat penulisan gagal karena disk penuh.
  - `test_persistence_across_restart`: Verifikasi data tetap utuh saat `VirtualFileSystem` di-mount ulang dari `disk.vfs`.
- **`tests/test_operations.py` (1 test):**
  - `test_shell_workflow`: Menguji alur lengkap perintah `VFSCommandShell` (`mkdir`, `cd`, `pwd`, `create`, `write`, `cat`, `ls`, `copy`, `move`, `stat`, `rm -r`, `info`).

### Menjalankan Unit Test
```bash
python3 -m unittest discover -s tests -v
```

**Hasil Eksekusi Terverifikasi:**
```text
Ran 15 tests in 0.479s

OK
```
