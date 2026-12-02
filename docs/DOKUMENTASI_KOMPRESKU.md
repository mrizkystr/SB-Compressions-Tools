# Dokumentasi Teknis Proyek KompresKu (`SBCompressionsTools`)

**Versi Dokumen:** 1.0  
**Aplikasi:** KompresKu (`v1.0`)  
**Bahasa & Stack:** Python 3.10+, CustomTkinter, pytest  

---

## 1. Pendahuluan & Ringkasan Proyek

**KompresKu** adalah aplikasi desktop berbasis Python (**CustomTkinter**) untuk mengompresi dan mendekompresi berkas tunggal maupun folder secara mandiri (**from scratch**), tanpa menggunakan library kompresi bawaan Python (`zipfile`, `zlib`, `gzip`, `lzma`, `rarfile`).

Seluruh algoritma kompresi utama—**Run-Length Encoding (RLE)**, **Huffman Coding**, dan **LZ77 (Sliding Window)**—beserta format arsip biner custom **`.kres`** dirancang dan diimplementasikan langsung pada level byte dan bit, dilengkapi verifikasi integritas **SHA-256** serta antarmuka grafis modern bergaya *Soft Light / Modern Neutral*.

### 1.1 Tujuan Proyek
1. Memahami dan mengimplementasikan cara kerja algoritma kompresi *lossless* (**RLE**, **Huffman Coding**, dan **LZ77**) pada level byte dan bit.
2. Merancang format berkas arsip biner custom (`.kres`) yang mendukung penyimpanan metadata berkas tunggal maupun struktur direktori folder lengkap (termasuk folder kosong).
3. Menyediakan aplikasi desktop yang responsif, aman (proteksi *path traversal* & validasi SHA-256), serta mudah digunakan untuk menguji dan membandingkan performa tiap algoritma secara nyata.

### 1.2 Fitur Utama
- **Kompresi File Tunggal**: Mengompresi file teks maupun biner ke format `.kres` dengan pilihan algoritma **Huffman**, **LZ77**, atau **RLE** tanpa memodifikasi berkas sumber.
- **Dekompresi Otomatis & Terverifikasi**: Membaca header `.kres`, mendeteksi mode arsip dan algoritma secara otomatis, memulihkan data 100% identik, dan memverifikasi ukuran serta digest **SHA-256**.
- **Kompresi & Dekompresi Folder**: Mengarsipkan seluruh isi folder beserta subdirektori dan folder kosong ke dalam satu file `.kres`, lalu mengekstraknya kembali dengan proteksi terhadap *path traversal* (`safe_extract_path`).
- **Statistik Kompresi Akurat**: Menghitung ukuran asli, ukuran hasil, *Compression Ratio* (`%`), *Space Saving* (`%`), waktu eksekusi (`time.perf_counter()`), dan status operasi.
- **Dashboard & Riwayat Operasi**: Menyajikan ringkasan metrik penggunaan, pintasan aksi cepat, serta riwayat operasi lokal yang tersimpan persisten dalam JSON.

---

## 2. Arsitektur & Struktur Direktori

Proyek ini terorganisasi secara modular menjadi lima lapisan utama: **Entry Point**, **Algorithms**, **Core**, **Utils**, dan **GUI**, ditambah direktori **Tests** untuk pengujian otomatis.

```text
SBCompressionsTools/
├── main.py                         # Entry point aplikasi desktop KompresKu
├── requirements.txt                # Dependensi proyek (customtkinter>=5.2.0, pytest>=8.0.0)
├── README.md                       # Ringkasan proyek dan panduan cepat
├── algorithms/                     # Implementasi algoritma kompresi from scratch
│   ├── __init__.py
│   ├── rle.py                      # Run-Length Encoding berbasis control-byte
│   ├── huffman.py                  # Huffman Coding (Tree, min-heap, bit-packing)
│   └── lz77.py                     # LZ77 Sliding Window + indeks trigram
├── core/                           # Orkestrasi arsip .kres, kompresi, dekompresi, folder
│   ├── __init__.py
│   ├── archive_format.py           # Spesifikasi & I/O biner format .kres
│   ├── compressor.py               # Layanan kompresi byte & file tunggal
│   ├── decompressor.py             # Layanan dekompresi & verifikasi SHA-256
│   └── folder_handler.py           # Layanan kompresi & ekstraksi folder rekursif
├── utils/                          # Utilitas pendukung
│   ├── __init__.py
│   ├── file_utils.py               # Format ukuran, SHA-256, safe_extract_path, walk folder
│   ├── statistics.py               # CompressionStats & kalkulasi rasio/penghematan
│   └── history.py                  # HistoryManager (~/.kompresku/history.json)
├── gui/                            # Antarmuka grafis CustomTkinter
│   ├── __init__.py
│   ├── app.py                      # KompresKuApp (sidebar, topbar, routing, shortcuts)
│   ├── components.py               # Palet warna, font, widget reusable, dialog file
│   ├── icons.py                    # Generator ikon vektor berbasis Pillow
│   ├── dashboard.py                # Halaman Ringkasan (DashboardPage)
│   ├── compress_page.py            # Halaman Kompres File (CompressPage)
│   ├── decompress_page.py          # Halaman Ekstrak Arsip (DecompressPage)
│   ├── folder_page.py              # Halaman Kompres Folder (FolderCompressionPage)
│   └── history_page.py             # Halaman Aktivitas / Riwayat (HistoryPage)
└── tests/                          # Pengujian otomatis berbasis pytest (36 test case)
    ├── __init__.py
    ├── test_rle.py
    ├── test_huffman.py
    ├── test_lz77.py
    └── test_archive_and_folder.py
```

### Alur Data Sistem
```text
[GUI Pages / Pemanggil]
        │
        ├──► Kompresi File  ──► core.compressor.compress_file()
        │                              ├──► utils.file_utils.compute_sha256_bytes()
        │                              ├──► algorithms.{rle|huffman|lz77}.compress()
        │                              └──► core.archive_format.write_single_file_archive()
        │
        ├──► Kompresi Folder ─► core.folder_handler.compress_folder()
        │                              ├──► utils.file_utils.collect_folder_entries()
        │                              ├──► core.compressor.compress_bytes() [per file]
        │                              └──► core.archive_format.write_folder_archive()
        │
        └──► Dekompresi     ──► core.decompressor.decompress_archive()
                                       ├──► core.archive_format.inspect_archive()
                                       ├──► Mode 1: decompress_file() + SHA-256 check
                                       └──► Mode 2: decompress_folder() + safe_extract_path()
```

---

## 3. Spesifikasi Algoritma Kompresi (*From Scratch*)

### 3.1 Run-Length Encoding (RLE) — `algorithms/rle.py`
Implementasi RLE berbasis byte menggunakan skema **control-byte** agar data acak/tidak berulang tidak membengkak hingga 2× lipat.

- **Konstanta Utama**:
  - `MAX_RUN_LENGTH = 129`
  - `MAX_LITERAL_LENGTH = 128`
- **Format Token**:
  1. **Run Berulang (`0x80..0xFF`, bit ke-7 = `1`)**:  
     Digunakan ketika ditemukan minimal 2 byte identik berturut-turut (hingga 129 byte).  
     Format: `[0x80 | (jumlah - 2)][nilai_byte]` (total 2 byte).
  2. **Run Literal (`0x00..0x7F`, bit ke-7 = `0`)**:  
     Mengelompokkan 1 hingga 128 byte yang tidak berulang. Pengumpulan literal berhenti apabila ditemukan minimal 3 byte identik berturut-turut agar blok literal tidak terpecah sia-sia untuk pengulangan 2 byte.  
     Format: `[jumlah - 1][byte_1, byte_2, ..., byte_n]`.
- **API Publik**:
  - `compress(data: bytes) -> bytes`
  - `decompress(compressed: bytes) -> bytes` (melempar `ValueError` jika stream rusak atau terpotong).

### 3.2 Huffman Coding — `algorithms/huffman.py`
Implementasi pengkodean entropi berbasis **Binary Tree** (`HuffmanNode`) dan **Priority Queue** (`heapq`).

- **Tahapan Kompresi**:
  1. `count_frequencies(data: bytes) -> Dict[int, int]`: Menghitung frekuensi kemunculan tiap nilai byte (`0..255`).
  2. `build_huffman_tree(freq_map: Dict[int, int]) -> Optional[HuffmanNode]`: Membangun pohon Huffman secara deterministik dari bawah ke atas menggunakan min-heap berisi tuple `(frekuensi, id_pengurut, node)`.
  3. `generate_codes(root: Optional[HuffmanNode]) -> Dict[int, Tuple[int, int]]`: Menghasilkan tabel kode prefix-free dalam format `{byte: (kode_int, panjang_bit)}` untuk pengemasan bit yang cepat. Kasus khusus file dengan **1 jenis byte unik** diberi kode `(0, 1)`.
  4. `serialize_metadata(original_size: int, freq_map: Dict[int, int]) -> bytes`: Menyerialisasi ukuran asli dan tabel frekuensi menggunakan lebar byte frekuensi adaptif (`_FREQ_FORMATS`: `1`→`"B"`, `2`→`"H"`, `4`→`"I"`, `8`→`"Q"`) dengan header `<QHB` (*little-endian* `uint64` ukuran asli, `uint16` jumlah simbol unik, `uint8` lebar frekuensi).
  5. **Bit-Packing**: Mengemas kode biner ke `bytearray` menggunakan akumulator integer, dengan *padding* bit nol di sisi kanan pada byte terakhir.
- **API Publik**:
  - `compress(data: bytes) -> Tuple[bytes, bytes]` (mengembalikan `(compressed_bytes, metadata_bytes)`).
  - `decompress(compressed: bytes, metadata: bytes) -> bytes` (membangun ulang pohon dari `metadata`, menangani kasus kosong dan 1 simbol unik, serta memvalidasi keutuhan data).
  - `generate_code_strings(root)` & `deserialize_metadata(metadata)` untuk inspeksi dan pembacaan metadata.

### 3.3 LZ77 (Sliding Window) — `algorithms/lz77.py`
Implementasi kompresi berbasis kamus (*dictionary-based*) menggunakan jendela geser dan indeks trigram (3-byte).

- **Konstanta Utama**:
  - `DEFAULT_WINDOW_SIZE = 4096` (rentang valid `1..65535`)
  - `MIN_MATCH = 3`
  - `MAX_MATCH = 130` (rentang `3..130` dikodekan pada 7 bit `0..127` bersama flag `0x80`)
  - `MAX_LITERAL_BATCH = 126` (header `0x02..0x7F` merepresentasikan `1..126` byte literal)
  - `_TAG_MATCH_EOF = 0x01` (penanda kecocokan yang berakhir tepat di EOF tanpa `next_byte`)
- **Struktur Data & Token**:
  - `LZ77Token(NamedTuple)`: `(offset: int, length: int, next_byte: Optional[int])`.
  - Indeks trigram `defaultdict(lambda: deque(maxlen=32))` menjaga pencarian kecocokan terpanjang tetap efisien secara praktis (`O(N)`).
- **Format Serialisasi Biner**:
  - **Match dengan `next_byte`**: `[0x80 | (length - 3)]` + `<HB` (`offset` `uint16`, `next_byte` `uint8`).
  - **Match di EOF (`next_byte is None`)**: `[0x01]` + `<HB` (`offset` `uint16`, `length` `uint8`).
  - **Batch Literal**: `[count + 1]` (`0x02..0x7F`) diikuti `count` byte mentah.
- **Dekompresi**: `detokenize()` menyalin byte satu per satu dari posisi `len(out) - offset` sehingga mendukung **overlapping match** secara penuh.
- **API Publik**: `tokenize()`, `serialize_tokens()`, `deserialize_tokens()`, `detokenize()`, `compress(data, window_size=4096)`, `decompress(compressed)`.

---

## 4. Spesifikasi Format Arsip Biner Custom `.kres` (`core/archive_format.py`)

Seluruh bilangan multi-byte menggunakan urutan **little-endian (`<`)** dan string dienkode dalam **UTF-8** dengan prefiks panjang `uint16`.

### 4.1 Global Header (7 Byte — `<4sBBB`)

| Offset | Field | Tipe / Ukuran | Nilai / Keterangan |
| :--- | :--- | :--- | :--- |
| `0x00` | `magic` | `4s` (4 byte) | `b"KRES"` |
| `0x04` | `version` | `uint8` (1 byte) | `1` (`FORMAT_VERSION`) |
| `0x05` | `mode` | `uint8` (1 byte) | `1` = File Tunggal (`MODE_SINGLE_FILE`), `2` = Folder (`MODE_FOLDER`) |
| `0x06` | `algorithm_id` | `uint8` (1 byte) | `1` = RLE, `2` = Huffman, `3` = LZ77 |

### 4.2 Body Mode 1 — File Tunggal (`SingleFileRecord`)
1. `original_name`: `uint16` panjang + UTF-8 bytes
2. `original_ext`: `uint16` panjang + UTF-8 bytes
3. `original_size`: `uint64`
4. `sha256_digest`: `32` byte mentah
5. `meta_len`: `uint32` + `algo_metadata` (`meta_len` byte)
6. `data_len`: `uint64` + `compressed_data` (`data_len` byte)

### 4.3 Body Mode 2 — Arsip Folder (`FolderArchiveRecord`)
1. `root_name`: `uint16` panjang + UTF-8 bytes
2. `dir_count`: `uint32`
3. Daftar subdirektori (`dir_count` kali): `uint16` panjang + path relatif POSIX (`/`) UTF-8
4. `file_count`: `uint32`
5. Daftar entri file (`FolderFileEntry`, `file_count` kali):
   - `file_name`: `uint16` panjang + UTF-8 bytes
   - `relative_path`: `uint16` panjang + path relatif POSIX UTF-8
   - `original_size`: `uint64`
   - `algorithm_id`: `uint8`
   - `sha256_digest`: `32` byte mentah
   - `meta_len`: `uint32` + `algo_metadata` (`meta_len` byte)
   - `data_len`: `uint64` + `compressed_data` (`data_len` byte)

### 4.4 Inspeksi Cepat Metadata (`inspect_archive`)
Fungsi `inspect_archive(archive_path) -> KresArchiveInfo` membaca header dan metadata tiap entri (dengan melewati payload menggunakan `f.seek(..., os.SEEK_CUR)` pada mode folder) tanpa memuat data terkompresi ke memori. Mengembalikan ringkasan arsip termasuk hingga 100 entri pratinjau (`entries_preview`).

---

## 5. Layanan Inti & Utilitas

### 5.1 Modul `core/`
- **`core/compressor.py`**:
  - `compress_bytes(data, algorithm) -> Tuple[bytes, bytes, int]`
  - `compress_file(input_path, output_path=None, algorithm="Huffman", progress_callback=None) -> CompressionStats`: Memastikan `output_path` tidak menimpa `input_path`, menghitung SHA-256 sumber, mengompresi data, dan menulis arsip `.kres`.
- **`core/decompressor.py`**:
  - `decompress_bytes(compressed_data, algo_metadata, algorithm_id) -> bytes`
  - `decompress_file(archive_path, output_path=None, progress_callback=None) -> CompressionStats`: Memvalidasi ukuran hasil (`len(restored_data) == record.original_size`) dan mencocokkan digest SHA-256 sebelum menulis file output.
  - `decompress_archive(archive_path, output_target=None, progress_callback=None) -> CompressionStats`: Mendeteksi mode arsip secara otomatis lalu mengarahkan ke `decompress_file()` atau `decompress_folder()`.
- **`core/folder_handler.py`**:
  - `compress_folder(folder_path, output_path=None, algorithm="Huffman", progress_callback=None) -> CompressionStats`: Mencegah penulisan arsip `.kres` di dalam folder yang sedang dikompresi, memindai seluruh direktori/file secara terurut, dan mengompresi tiap file.
  - `decompress_folder(archive_path, output_dir, create_root_subdir=True, progress_callback=None) -> CompressionStats`: Membuat seluruh struktur folder terlebih dahulu (termasuk folder kosong), memvalidasi path dengan `safe_extract_path()`, dan memverifikasi ukuran serta SHA-256 setiap file.

### 5.2 Modul `utils/`
- **`utils/file_utils.py`**:
  - `format_size(size_bytes: int) -> str`: Memformat byte ke `B`, `KB`, `MB`, `GB`, `TB`.
  - `compute_sha256_bytes(data)` / `compute_sha256_hex(data)` / `compute_file_sha256_hex(file_path)` (membaca chunk 64 KB).
  - `safe_extract_path(base_dir, relative_posix_path) -> Path`: Menolak path absolut atau segmen `..` untuk mencegah serangan *path traversal*.
  - `collect_folder_entries(folder_path)`: Mengembalikan daftar direktori dan pasangan `(abs_file, rel_posix)` secara deterministik.
- **`utils/statistics.py`**:
  - `CompressionStats`: Dataclass penyimpan metrik (`file_name`, `algorithm`, `original_size`, `compressed_size`, `compression_ratio`, `space_saving`, `elapsed_time`, `status`, `file_count`, `output_path`, `sha256_verified`).
  - `calculate_compression_ratio()` = `(compressed_size / original_size) * 100.0`
  - `calculate_space_saving()` = `((original_size - compressed_size) / original_size) * 100.0`
- **`utils/history.py`**:
  - `HistoryEntry` & `HistoryManager`: Menyimpan hingga `max_entries=200` catatan operasi ke `~/.kompresku/history.json` (dengan fallback memori jika disk tidak dapat ditulis). Menyediakan `get_summary()` untuk metrik Dashboard.

---

## 6. Arsitektur Antarmuka Grafis (GUI)

Antarmuka grafis dibangun menggunakan **CustomTkinter** dengan sistem desain **Soft Light / Modern Neutral** (`PALETTE` di `gui/components.py`), latar aplikasi `#E9EAF0`, sidebar `#DCDDE5` (lebar `228px`), permukaan kartu `#FFFFFF`, dan warna aksen `#7165E8`.

### 6.1 Jendela Utama (`gui/app.py` — `KompresKuApp`)
- **Dimensi**: `1160x740` (minimum `960x620`).
- **Navigasi Sidebar (`NAV_ITEMS`)**:
  1. `dashboard` — **Ringkasan** (`DashboardPage`)
  2. `compress` — **Kompres File** (`CompressPage`)
  3. `decompress` — **Ekstrak Arsip** (`DecompressPage`)
  4. `folder` — **Kompres Folder** (`FolderCompressionPage`)
  5. `history` — **Aktivitas** (`HistoryPage`)
- **Pintasan Keyboard**:
  - `Ctrl+1` .. `Ctrl+5`: Berpindah antar halaman navigasi.
  - `Ctrl+O`: Membuka dialog pilih file/arsip/folder pada halaman aktif (`trigger_browse()`).
  - `Ctrl+V`: Memuat path file/folder dari clipboard langsung ke halaman aktif (`parse_clipboard_path()`).
  - `F5`: Memperbarui tampilan halaman aktif (`refresh()`).
- **Penutupan Bersih**: `_on_close()` dan `destroy()` membatalkan seluruh callback `after()` yang tertunda sebelum menutup `mainloop`.

### 6.2 Komponen UI & Ikon (`gui/components.py`, `gui/icons.py`)
- **Komponen Reusable**: `SurfacePanel`, `SectionHeader`, `StatusBadge`, `ResultSummaryStrip`, `ConfirmModal`, `ToastNotification`.
- **Dialog Berkas Lintas Platform**: `pick_open_file()`, `pick_save_file()`, `pick_directory()` dengan dukungan fallback `zenity` di Linux dan pembersihan environment agar dialog native berjalan stabil.
- **Ikon Vektor**: `gui/icons.py` merender ikon tajam berbasis **Pillow** (*4× supersampling*) serta `icon_for_filename()` untuk mengenali tipe berkas.

### 6.3 Ringkasan Halaman
1. **Ringkasan (`gui/dashboard.py`)**: Menampilkan total operasi, total ruang yang dihemat, rata-rata penghematan, algoritma terpopuler, tombol aksi cepat, dan daftar aktivitas terbaru.
2. **Kompres File (`gui/compress_page.py`)**: Memilih berkas sumber, memilih algoritma (`Huffman`, `LZ77`, `RLE`), menjalankan kompresi di *background thread* dengan *progress bar*, lalu menampilkan `ResultSummaryStrip`.
3. **Ekstrak Arsip (`gui/decompress_page.py`)**: Memilih file `.kres`, menampilkan pratinjau metadata otomatis via `inspect_archive()`, memilih lokasi tujuan, dan mengekstrak dengan verifikasi SHA-256.
4. **Kompres Folder (`gui/folder_page.py`)**: Memilih folder sumber, memilih algoritma, mengompresi seluruh isi folder ke satu file `.kres`, dan menampilkan statistik agregat.
5. **Aktivitas (`gui/history_page.py`)**: Menampilkan tabel/daftar seluruh riwayat operasi dari `HistoryManager` beserta fitur **Refresh** dan **Hapus Riwayat** (dengan `ConfirmModal`).

---

## 7. Instalasi, Cara Menjalankan & Pengujian

### 7.1 Prasyarat & Instalasi
- **Python**: 3.10 atau lebih baru (dengan dukungan `tkinter` bawaan).
- **OS**: Linux atau Windows.

```bash
pip install -r requirements.txt
```
*(Pada distro Linux berbasis Debian/Ubuntu, pastikan paket Tkinter terpasang: `sudo apt install python3-tk`.)*

### 7.2 Menjalankan Aplikasi & Pengujian Otomatis
```bash
# Menjalankan aplikasi desktop GUI
python3 main.py

# Menjalankan seluruh unit & integration tests
python3 -m pytest -v
```

### 7.3 Cakupan Pengujian (`tests/`)
Seluruh **36 test case** pada suite pengujian terverifikasi lulus (`36 passed in 0.11s`):
- **`tests/test_rle.py` (8 test)**: Data kosong, file kecil, data sangat berulang, teks, seluruh kombinasi byte biner, data acak, stream rusak, dan round-trip arsip `.kres`.
- **`tests/test_huffman.py` (9 test)**: Data kosong, 1 jenis byte unik, file kecil, data berulang, teks, biner/acak, blob standalone, metadata rusak, dan round-trip arsip `.kres`.
- **`tests/test_lz77.py` (8 test)**: Data kosong, file kecil, *overlapping match*, teks berulang, data biner, data acak, stream rusak, dan round-trip arsip `.kres`.
- **`tests/test_archive_and_folder.py` (11 test)**: Formula statistik, validasi magic header & `inspect_archive()`, penolakan file `.kres` tidak valid, jaminan berkas sumber tidak termodifikasi, round-trip kompresi/ekstraksi folder untuk semua algoritma (`RLE`, `Huffman`, `LZ77`), blokir *path traversal*, kegagalan checksum SHA-256 pada arsip korup, arsip folder kosong, dan persistensi `HistoryManager`.

### 7.4 Contoh Hasil Benchmark (`README.md`)
Pengujian pada berkas contoh (~10 KB) dengan verifikasi `Original -> Compress (.kres) -> Decompress` (100% identik secara byte & SHA-256):

| Jenis Data | Ukuran Asli | Algoritma | Ukuran `.kres` | Rasio Kompresi | Penghematan Ruang | Waktu |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Teks Berulang | 10.200 B | RLE | 10.355 B | 101,52% | -1,52% | 2,47 ms |
| Teks Berulang | 10.200 B | Huffman | 5.343 B | 52,38% | 47,62% | 3,08 ms |
| Teks Berulang | 10.200 B | LZ77 | 438 B | 4,29% | 95,71% | 4,78 ms |
| Byte Identik | 10.240 B | RLE | 235 B | 2,29% | 97,71% | 5,28 ms |
| Byte Identik | 10.240 B | Huffman | 1.369 B | 13,37% | 86,63% | 2,10 ms |
| Byte Identik | 10.240 B | LZ77 | 393 B | 3,84% | 96,16% | 4,18 ms |
| Biner Terpola | 9.984 B | RLE | 6.810 B | 68,21% | 31,79% | 1,71 ms |
| Biner Terpola | 9.984 B | Huffman | 8.729 B | 87,43% | 12,57% | 5,91 ms |
| Biner Terpola | 9.984 B | LZ77 | 639 B | 6,40% | 93,60% | 4,87 ms |
| Data Acak | 10.240 B | RLE | 10.395 B | 101,51% | -1,51% | 2,20 ms |
| Data Acak | 10.240 B | Huffman | 10.835 B | 105,81% | -5,81% | 9,58 ms |
| Data Acak | 10.240 B | LZ77 | 10.398 B | 101,54% | -1,54% | 44,61 ms |

---

## 8. Panduan Lengkap Cara Pemakaian

Bagian ini menjelaskan langkah demi langkah cara menggunakan aplikasi **KompresKu** melalui antarmuka grafis (GUI) maupun secara programatis melalui modul Python.

### 8.1 Menjalankan Aplikasi
Pastikan dependensi sudah terpasang (`pip install -r requirements.txt`), lalu jalankan:
```bash
python3 main.py
```
Jendela utama **KompresKu** akan terbuka pada halaman **Ringkasan** (*Dashboard*) dengan bilah navigasi di sisi kiri.

### 8.2 Cara Menggunakan Antarmuka Grafis (GUI)

#### A. Halaman Ringkasan (*Dashboard* — `Ctrl+1`)
- Menampilkan 4 kartu metrik utama: total operasi, total ruang dihemat (beserta rata-rata penghematan `%`), tingkat keberhasilan & algoritma utama, serta operasi terakhir.
- Bagian **Aksi Cepat** menyediakan tombol pintas untuk langsung menuju halaman **Kompres File**, **Ekstrak Arsip**, atau **Kompres Folder**.
- Bagian **Aktivitas Terbaru** menampilkan ringkasan riwayat terakhir; klik **Lihat Semua** untuk membuka halaman **Aktivitas**.

#### B. Mengompresi File Tunggal (**Kompres File** — `Ctrl+2`)
1. Pilih berkas sumber melalui salah satu dari tiga cara:
   - Klik tombol **Pilih Berkas**, lalu pilih file dari dialog.
   - Tekan `Ctrl+O` untuk membuka dialog file.
   - Salin path file ke clipboard, lalu tekan `Ctrl+V` di jendela aplikasi.
2. Setelah file dimuat, aplikasi menampilkan nama, format, dan ukuran asli file. (Gunakan tombol **Ganti** untuk mengganti file atau **Hapus** untuk mengosongkan pilihan).
3. Pada bagian **Algoritma Kompresi**, pilih salah satu algoritma:
   - **Huffman**: Optimal untuk teks & data dengan distribusi frekuensi byte tidak merata.
   - **LZ77**: Efektif untuk pola berulang seperti kode sumber, dokumen terstruktur, atau log.
   - **RLE**: Sangat cepat untuk data dengan byte beruntun identik.
4. Pada **Lokasi Output (.kres)**, jalur penyimpanan otomatis terisi sebagai `<nama_file>.kres`. Klik **Ubah…** jika ingin menentukan lokasi/nama arsip sendiri.
5. Klik tombol **Kompres Berkas**. Jika file tujuan sudah ada, konfirmasi penimpaan (**Timpa** / **Batal**) akan muncul.
6. Setelah selesai, panel hasil menampilkan ukuran asli, ukuran `.kres`, rasio kompresi, penghematan ruang, dan waktu proses. Checksum **SHA-256** otomatis disematkan di header arsip.

#### C. Mengekstrak Arsip `.kres` (**Ekstrak Arsip** — `Ctrl+3`)
1. Klik **Pilih Arsip .kres** / **Buka Arsip .kres** (atau tekan `Ctrl+O` / `Ctrl+V`) dan pilih berkas berformat `.kres`.
2. **Inspektor Arsip .kres** otomatis membaca metadata tanpa mengekstrak file terlebih dahulu, lalu menampilkan **Informasi Arsip** (mode arsip: File Tunggal atau Folder, algoritma yang dipakai, ukuran asli, dan daftar pratinjau isi).
3. Pada **Konfigurasi Ekstraksi**, periksa atau ubah **Direktori / File Tujuan** dengan tombol **Ubah…**.
4. *(Opsional)* Centang **Buka folder tujuan setelah ekstraksi selesai** agar file manager terbuka otomatis setelah selesai.
5. Klik **Ekstrak Sekarang**. Aplikasi akan mendekompresi data, memverifikasi panjang byte dan checksum **SHA-256**, lalu menampilkan kartu **Ekstraksi Berhasil** beserta tombol **Buka Folder Tujuan**.

#### D. Mengompresi Folder (**Kompres Folder** — `Ctrl+4`)
1. Klik **Pilih Folder** / **Pilih Folder Sumber** (atau tekan `Ctrl+O` / `Ctrl+V`) untuk memilih direktori yang ingin diarsipkan.
2. Aplikasi memindai isi folder secara rekursif dan menampilkan pratinjau: nama folder, jumlah file & subfolder, total ukuran, distribusi tipe file teratas, serta panel **Struktur Folder**.
3. Pada **Pengaturan Kompresi**, pilih **Algoritma** (`Huffman`, `LZ77`, atau `RLE`) dan tentukan **Lokasi Output (.kres)** (klik **Ubah…** bila perlu; file `.kres` tidak boleh disimpan di dalam folder sumber yang sedang dikompresi).
4. Klik **Kompres Folder**. Seluruh file dan struktur subdirektori (termasuk folder kosong) akan dikemas ke dalam satu file `.kres`.

#### E. Melihat & Mengelola Riwayat (**Aktivitas** — `Ctrl+5`)
- Menampilkan seluruh catatan operasi kompresi dan dekompresi yang tersimpan di `~/.kompresku/history.json`.
- Gunakan kolom pencarian (*"Cari nama berkas atau algoritma…"*) untuk memfilter riwayat secara langsung.
- Klik **Urut: Terbaru** / **Urut: Terlama** untuk mengubah urutan waktu, **Segarkan** (`F5`) untuk memuat ulang data, atau **Hapus Riwayat** (dengan dialog konfirmasi **Hapus Semua**) untuk membersihkan catatan.

### 8.3 Ringkasan Pintasan Keyboard
| Pintasan | Fungsi |
| :--- | :--- |
| `Ctrl+1` .. `Ctrl+5` | Berpindah halaman (Ringkasan, Kompres File, Ekstrak Arsip, Kompres Folder, Aktivitas) |
| `Ctrl+O` | Membuka dialog pemilihan berkas/arsip/folder pada halaman aktif |
| `Ctrl+V` | Memuat path berkas atau folder langsung dari clipboard ke halaman aktif |
| `F5` | Menyegarkan (*refresh*) tampilan halaman aktif |

### 8.4 Cara Pemakaian via Python API (Programatis)
Modul `core` dan `algorithms` dapat langsung diimpor dan digunakan di skrip Python lain:

```python
from core.compressor import compress_file
from core.decompressor import decompress_archive
from core.folder_handler import compress_folder, decompress_folder

# 1. Kompresi & dekompresi file tunggal
stats_comp = compress_file("contoh.txt", "contoh.txt.kres", algorithm="LZ77")
print(f"Hemat ruang: {stats_comp.space_saving:.2f}% ({stats_comp.elapsed_time:.3f}s)")

stats_decomp = decompress_archive("contoh.txt.kres", output_target="hasil_ekstrak/")
print(f"Status: {stats_decomp.status}, SHA-256 Valid: {stats_decomp.sha256_verified}")

# 2. Kompresi & dekompresi folder
compress_folder("folder_sumber", "arsip_folder.kres", algorithm="Huffman")
decompress_folder("arsip_folder.kres", "folder_tujuan/")
```

Jika hanya membutuhkan kompresi/dekompresi pada level `bytes` di memori:
```python
from algorithms import rle, huffman, lz77

data = b"AAAABBBBBBCCCCCC" * 10
rle_out = rle.decompress(rle.compress(data))
lz_out = lz77.decompress(lz77.compress(data))
huff_comp, huff_meta = huffman.compress(data)
huff_out = huffman.decompress(huff_comp, huff_meta)
```
