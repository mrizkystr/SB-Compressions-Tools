# KompresKu — Aplikasi Kompresi Berkas

**KompresKu** adalah aplikasi desktop berbasis Python (CustomTkinter) untuk mengompresi dan mendekompresi berkas maupun folder secara mandiri tanpa menggunakan library kompresi bawaan Python (`zipfile`, `zlib`, `gzip`, `lzma`, `rarfile`). Seluruh algoritma kompresi utama—**Run-Length Encoding (RLE)**, **Huffman Coding**, dan **LZ77**—beserta format arsip biner custom `.kres` diimplementasikan langsung dari awal (*from scratch*).

---

## Tujuan Project

1. Memahami dan mengimplementasikan cara kerja algoritma kompresi lossless (**RLE**, **Huffman Coding**, dan **LZ77**) pada level byte dan bit.
2. Merancang format berkas arsip biner custom (`.kres`) yang mampu menyimpan metadata berkas tunggal maupun struktur direktori folder.
3. Menyediakan aplikasi desktop yang modern, responsif, dan mudah digunakan oleh mahasiswa untuk menguji serta membandingkan performa tiap algoritma secara nyata.

---

## Fitur Utama

- **Kompresi File Tunggal**: Mengompresi file teks maupun biner ke format `.kres` dengan pilihan algoritma RLE, Huffman, atau LZ77.
- **Dekompresi Otomatis & Terverifikasi**: Membaca metadata `.kres`, mendeteksi algoritma & mode arsip secara otomatis, mengembalikan file identik 100%, serta memverifikasi integritas menggunakan **SHA-256**.
- **Kompresi & Dekompresi Folder**: Mengarsipkan seluruh isi folder termasuk subdirektori (dan folder kosong) ke dalam satu file `.kres`, lalu mengekstraknya kembali dengan struktur folder yang utuh serta proteksi terhadap *path traversal*.
- **Statistik Kompresi Akurat**: Menghitung ukuran asli, ukuran hasil, rasio kompresi (`%`), persentase penghematan ruang (`%`), waktu eksekusi, dan status operasi dari file yang benar-benar diproses.
- **Dashboard & Riwayat Operasi**: Menampilkan ringkasan metrik penggunaan, pintasan aksi cepat, serta riwayat operasi yang tersimpan secara lokal.

---

## Penjelasan Algoritma Kompresi

### 1. Run-Length Encoding (RLE) — [`algorithms/rle.py`](algorithms/rle.py)
Implementasi RLE berbasis byte menggunakan skema *control-byte*:
- **Run Berulang (`0x80..0xFF`)**: Jika ditemukan minimal 2 byte identik berturut-turut (maksimum 129 byte per token), disimpan sebagai `[0x80 | (jumlah - 2)][nilai_byte]`.
- **Run Literal (`0x00..0x7F`)**: Byte yang tidak berulang dikelompokkan hingga 128 byte dalam bentuk `[jumlah - 1][byte_1, byte_2, ...]`.
- **Kelebihan**: Sangat cepat dan mampu menekan data dengan banyak pengulangan beruntun (seperti pola piksel seragam atau padding) hingga >95%, sementara data acak hanya bertambah ~0,8% (tidak membengkak 2x lipat).

### 2. Huffman Coding — [`algorithms/huffman.py`](algorithms/huffman.py)
Implementasi manual menggunakan struktur data **Binary Tree** (`HuffmanNode`) dan **Priority Queue** (`heapq`):
1. Menghitung frekuensi kemunculan tiap nilai byte (`0..255`).
2. Membangun *Huffman Tree* secara deterministik dari bawah ke atas dengan menggabungkan dua node berfrekuensi terkecil.
3. Menghasilkan kode biner berpanjang variabel (*prefix-free code*) untuk setiap simbol—byte yang sering muncul mendapat kode lebih pendek.
4. Mengemas aliran bit ke dalam array byte menggunakan akumulator integer.
5. Menyimpan panjang asli dan tabel frekuensi ringkas pada bagian `algo_metadata` di arsip `.kres` agar *Huffman Tree* dapat dibangun ulang secara identik saat dekompresi.
6. Menangani kasus khusus file kosong dan file dengan 1 jenis byte unik.

### 3. LZ77 (Sliding Window) — [`algorithms/lz77.py`](algorithms/lz77.py)
Implementasi algoritma berbasis kamus (*dictionary-based*) menggunakan jendela geser:
1. Menggunakan *search buffer* default `4096` byte dan indeks trigram (3-byte) agar pencarian kecocokan terpanjang berjalan cepat dalam kompleksitas linear praktis.
2. Menghasilkan token `LZ77Token(offset, length, next_byte)`:
   - Kecocokan minimal 3 byte (maksimum 130 byte) dikodekan dengan `offset`, `length`, serta `next_byte` (atau `None` jika kecocokan berakhir tepat di akhir file / EOF).
   - Byte tanpa kecocokan disimpan sebagai token literal `(0, 0, byte)` dan dikemas dalam batch literal saat serialisasi biner.
3. Mendukung penyalinan tumpang-tindih (*overlapping match*) saat dekompresi.

---

## Struktur Format Arsip Custom `.kres` — [`core/archive_format.py`](core/archive_format.py)

Setiap file `.kres` diawali dengan **Global Header (7 byte)**:

| Field | Ukuran | Keterangan |
| --- | --- | --- |
| Magic Header | 4 byte | `b"KRES"` |
| Versi Format | 1 byte | `1` (`uint8`) |
| Mode Arsip | 1 byte | `1` = File Tunggal, `2` = Arsip Folder |
| Algoritma | 1 byte | `1` = RLE, `2` = Huffman, `3` = LZ77 |

- **Mode 1 (File Tunggal)** menyimpan: nama file asli, ekstensi asli, ukuran asli (`uint64`), digest SHA-256 (32 byte), panjang & isi metadata algoritma, serta panjang & isi data terkompresi.
- **Mode 2 (Arsip Folder)** menyimpan: nama folder induk, daftar path relatif subdirektori (format POSIX `/`), serta daftar entri file yang masing-masing memuat nama file, path relatif, ukuran asli, ID algoritma, SHA-256, metadata algoritma, dan payload terkompresi.

---

## Struktur Project

```text
SBCompressionsTools/
├── main.py
├── requirements.txt
├── README.md
├── algorithms/
│   ├── __init__.py
│   ├── rle.py
│   ├── huffman.py
│   └── lz77.py
├── core/
│   ├── __init__.py
│   ├── archive_format.py
│   ├── compressor.py
│   ├── decompressor.py
│   └── folder_handler.py
├── gui/
│   ├── __init__.py
│   ├── app.py
│   ├── components.py
│   ├── dashboard.py
│   ├── compress_page.py
│   ├── decompress_page.py
│   ├── folder_page.py
│   └── history_page.py
├── utils/
│   ├── __init__.py
│   ├── file_utils.py
│   ├── statistics.py
│   └── history.py
└── tests/
    ├── __init__.py
    ├── test_rle.py
    ├── test_huffman.py
    ├── test_lz77.py
    └── test_archive_and_folder.py
```

---

## Instalasi & Cara Menjalankan

### Prasyarat
- Python 3.10 atau lebih baru (dengan dukungan `tkinter` bawaan).
- Windows atau Linux.

### Instalasi Dependensi
```bash
pip install -r requirements.txt
```
*(Pada beberapa distro Linux seperti Ubuntu/Debian, pastikan paket `python3-tk` terpasang: `sudo apt install python3-tk`.)*

### Menjalankan Aplikasi GUI
```bash
python3 main.py
```

### Menjalankan Pengujian Otomatis
```bash
python3 -m pytest -v
```

---

## Panduan Singkat Penggunaan GUI

1. **Dashboard**: Menampilkan ringkasan total operasi, total ruang dihemat, rata-rata penghematan, algoritma terpopuler, tombol aksi cepat, dan aktivitas terbaru.
2. **Kompres File**: Klik **Browse File**, pilih algoritma (`Huffman`, `LZ77`, atau `RLE`), lalu klik **Compress ke .kres** dan tentukan lokasi penyimpanan. Statistik hasil langsung tampil setelah selesai.
3. **Dekompresi**: Klik **Browse Archive** dan pilih berkas `.kres`. Aplikasi otomatis membaca mode arsip, algoritma, serta ukuran asli. Klik **Decompress Sekarang** dan pilih lokasi penyimpanan file atau folder tujuan.
4. **Kompres Folder**: Klik **Browse Folder**, pilih algoritma, lalu klik **Compress Folder ke .kres**. Seluruh file dan subfolder akan diarsipkan ke satu file `.kres`.
5. **Riwayat**: Menampilkan seluruh catatan kompresi dan dekompresi beserta tombol **Refresh** dan **Hapus Riwayat**.

---

## Contoh Hasil Pengujian

Pengujian dilakukan terhadap berkas contoh (~10 KB) dengan verifikasi `Original -> Compress (.kres) -> Decompress` (100% identik secara byte & SHA-256):

| Jenis Data | Ukuran Asli | Algoritma | Ukuran `.kres` | Rasio Kompresi | Penghematan Ruang | Waktu |
| --- | --- | --- | --- | --- | --- | --- |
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

Formula yang digunakan:
- **Compression Ratio (%)** = `(Ukuran Hasil Kompresi / Ukuran Asli) × 100`
- **Space Saving (%)** = `((Ukuran Asli - Ukuran Hasil Kompresi) / Ukuran Asli) × 100`
