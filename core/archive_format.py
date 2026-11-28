"""Definisi serta pembaca/penulis format arsip biner custom `.kres`.

Struktur Header Global (7 byte):
- Magic Header : 4 byte  (b"KRES")
- Versi Format : 1 byte  (uint8, saat ini 1)
- Mode Arsip   : 1 byte  (uint8, 1 = File Tunggal, 2 = Folder)
- Algoritma    : 1 byte  (uint8, 1 = RLE, 2 = Huffman, 3 = LZ77)

Body Mode 1 (File Tunggal):
- Nama file asli     : uint16 panjang + UTF-8 bytes
- Ekstensi file asli : uint16 panjang + UTF-8 bytes
- Ukuran file asli   : uint64
- SHA-256 digest     : 32 byte
- Panjang metadata   : uint32
- Metadata algoritma : N byte
- Panjang data       : uint64
- Data terkompresi   : M byte

Body Mode 2 (Arsip Folder):
- Nama folder induk  : uint16 panjang + UTF-8 bytes
- Jumlah subdirektori: uint32
  - Untuk setiap dir : uint16 panjang + path relatif POSIX UTF-8
- Jumlah file        : uint32
  - Untuk setiap file:
    - Nama file      : uint16 panjang + UTF-8 bytes
    - Path relatif   : uint16 panjang + path relatif POSIX UTF-8
    - Ukuran asli    : uint64
    - Algoritma      : uint8
    - SHA-256 digest : 32 byte
    - Panjang meta   : uint32
    - Metadata algo  : N byte
    - Panjang data   : uint64
    - Data kompresi  : M byte
"""

from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, List, Tuple

MAGIC_HEADER = b"KRES"
FORMAT_VERSION = 1

MODE_SINGLE_FILE = 1
MODE_FOLDER = 2

ALGO_RLE = 1
ALGO_HUFFMAN = 2
ALGO_LZ77 = 3

ALGO_NAME_TO_ID = {
    "RLE": ALGO_RLE,
    "HUFFMAN": ALGO_HUFFMAN,
    "LZ77": ALGO_LZ77,
}

ALGO_ID_TO_NAME = {
    ALGO_RLE: "RLE",
    ALGO_HUFFMAN: "Huffman",
    ALGO_LZ77: "LZ77",
}

_GLOBAL_HEADER_FMT = "<4sBBB"
_GLOBAL_HEADER_SIZE = struct.calcsize(_GLOBAL_HEADER_FMT)


@dataclass
class SingleFileRecord:
    """Data lengkap arsip `.kres` untuk file tunggal."""

    original_name: str
    original_ext: str
    original_size: int
    algorithm_id: int
    sha256_digest: bytes
    algo_metadata: bytes
    compressed_data: bytes


@dataclass
class FolderFileEntry:
    """Satu entri file di dalam arsip `.kres` mode folder."""

    file_name: str
    relative_path: str
    original_size: int
    algorithm_id: int
    sha256_digest: bytes
    algo_metadata: bytes
    compressed_data: bytes


@dataclass
class FolderArchiveRecord:
    """Data lengkap arsip `.kres` untuk folder."""

    root_name: str
    algorithm_id: int
    directories: List[str]
    files: List[FolderFileEntry]


@dataclass
class KresArchiveInfo:
    """Ringkasan metadata arsip `.kres` tanpa memuat payload terkompresi ke memori."""

    version: int
    mode: int
    algorithm_id: int
    algorithm_name: str
    display_name: str
    original_ext: str
    original_size: int
    archive_size: int
    file_count: int
    dir_count: int
    entries_preview: List[Tuple[str, int, str]] = field(default_factory=list)


def normalize_algorithm_id(algorithm: str | int) -> int:
    """Mengonversi nama atau ID algoritma menjadi ID integer valid."""
    if isinstance(algorithm, int):
        if algorithm in ALGO_ID_TO_NAME:
            return algorithm
        raise ValueError(f"ID algoritma tidak dikenal: {algorithm}")
    key = algorithm.strip().upper()
    if key in ALGO_NAME_TO_ID:
        return ALGO_NAME_TO_ID[key]
    raise ValueError(f"Algoritma tidak dikenal: {algorithm}. Pilihan: RLE, Huffman, LZ77.")


def _read_exact(stream: BinaryIO, size: int, label: str) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise ValueError(f"File arsip .kres rusak atau terpotong saat membaca {label}.")
    return data


def _write_str(stream: BinaryIO, text: str) -> None:
    encoded = text.encode("utf-8")
    if len(encoded) > 0xFFFF:
        raise ValueError(f"Nama/path terlalu panjang untuk header .kres: {text[:40]}...")
    stream.write(struct.pack("<H", len(encoded)))
    stream.write(encoded)


def _read_str(stream: BinaryIO, label: str) -> str:
    (length,) = struct.unpack("<H", _read_exact(stream, 2, f"panjang {label}"))
    raw = _read_exact(stream, length, label)
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Metadata {label} pada arsip .kres tidak valid (bukan UTF-8).") from exc


def write_single_file_archive(output_path: str | Path, record: SingleFileRecord) -> int:
    """Menulis arsip `.kres` untuk satu file. Mengembalikan ukuran arsip dalam byte."""
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with open(out_file, "wb") as f:
        f.write(
            struct.pack(
                _GLOBAL_HEADER_FMT,
                MAGIC_HEADER,
                FORMAT_VERSION,
                MODE_SINGLE_FILE,
                record.algorithm_id,
            )
        )
        _write_str(f, record.original_name)
        _write_str(f, record.original_ext)
        f.write(struct.pack("<Q", record.original_size))
        if len(record.sha256_digest) != 32:
            raise ValueError("Digest SHA-256 harus berukuran 32 byte.")
        f.write(record.sha256_digest)
        f.write(struct.pack("<I", len(record.algo_metadata)))
        f.write(record.algo_metadata)
        f.write(struct.pack("<Q", len(record.compressed_data)))
        f.write(record.compressed_data)

    return out_file.stat().st_size


def write_folder_archive(output_path: str | Path, archive: FolderArchiveRecord) -> int:
    """Menulis arsip `.kres` untuk folder beserta seluruh file dan subfoldernya."""
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    with open(out_file, "wb") as f:
        f.write(
            struct.pack(
                _GLOBAL_HEADER_FMT,
                MAGIC_HEADER,
                FORMAT_VERSION,
                MODE_FOLDER,
                archive.algorithm_id,
            )
        )
        _write_str(f, archive.root_name)
        f.write(struct.pack("<I", len(archive.directories)))
        for rel_dir in archive.directories:
            _write_str(f, rel_dir)

        f.write(struct.pack("<I", len(archive.files)))
        for entry in archive.files:
            _write_str(f, entry.file_name)
            _write_str(f, entry.relative_path)
            f.write(struct.pack("<QB", entry.original_size, entry.algorithm_id))
            if len(entry.sha256_digest) != 32:
                raise ValueError("Digest SHA-256 entri harus berukuran 32 byte.")
            f.write(entry.sha256_digest)
            f.write(struct.pack("<I", len(entry.algo_metadata)))
            f.write(entry.algo_metadata)
            f.write(struct.pack("<Q", len(entry.compressed_data)))
            f.write(entry.compressed_data)

    return out_file.stat().st_size


def _read_global_header(stream: BinaryIO) -> Tuple[int, int, int]:
    raw = _read_exact(stream, _GLOBAL_HEADER_SIZE, "header global")
    magic, version, mode, algo_id = struct.unpack(_GLOBAL_HEADER_FMT, raw)

    if magic != MAGIC_HEADER:
        raise ValueError("File bukan arsip KompresKu (.kres) yang valid.")
    if version != FORMAT_VERSION:
        raise ValueError(f"Versi format .kres ({version}) tidak didukung.")
    if mode not in (MODE_SINGLE_FILE, MODE_FOLDER):
        raise ValueError(f"Mode arsip .kres tidak dikenal: {mode}.")
    if algo_id not in ALGO_ID_TO_NAME:
        raise ValueError(f"ID algoritma pada arsip tidak dikenal: {algo_id}.")

    return version, mode, algo_id


def read_single_file_archive(archive_path: str | Path) -> SingleFileRecord:
    """Membaca seluruh isi arsip `.kres` mode file tunggal."""
    with open(archive_path, "rb") as f:
        _, mode, algo_id = _read_global_header(f)
        if mode != MODE_SINGLE_FILE:
            raise ValueError("Arsip ini berisi folder, bukan file tunggal.")

        original_name = _read_str(f, "nama file asli")
        original_ext = _read_str(f, "ekstensi file asli")
        (original_size,) = struct.unpack("<Q", _read_exact(f, 8, "ukuran asli"))
        sha256_digest = _read_exact(f, 32, "checksum SHA-256")
        (meta_len,) = struct.unpack("<I", _read_exact(f, 4, "panjang metadata algoritma"))
        algo_metadata = _read_exact(f, meta_len, "metadata algoritma")
        (data_len,) = struct.unpack("<Q", _read_exact(f, 8, "panjang data terkompresi"))
        compressed_data = _read_exact(f, data_len, "data terkompresi")

        return SingleFileRecord(
            original_name=original_name,
            original_ext=original_ext,
            original_size=original_size,
            algorithm_id=algo_id,
            sha256_digest=sha256_digest,
            algo_metadata=algo_metadata,
            compressed_data=compressed_data,
        )


def read_folder_archive(archive_path: str | Path) -> FolderArchiveRecord:
    """Membaca seluruh isi arsip `.kres` mode folder."""
    with open(archive_path, "rb") as f:
        _, mode, algo_id = _read_global_header(f)
        if mode != MODE_FOLDER:
            raise ValueError("Arsip ini berisi file tunggal, bukan folder.")

        root_name = _read_str(f, "nama folder induk")
        (dir_count,) = struct.unpack("<I", _read_exact(f, 4, "jumlah direktori"))
        directories = [_read_str(f, "path direktori") for _ in range(dir_count)]

        (file_count,) = struct.unpack("<I", _read_exact(f, 4, "jumlah file"))
        files: List[FolderFileEntry] = []
        for _ in range(file_count):
            file_name = _read_str(f, "nama file entri")
            relative_path = _read_str(f, "path relatif entri")
            original_size, entry_algo_id = struct.unpack(
                "<QB", _read_exact(f, 9, "ukuran & algoritma entri")
            )
            if entry_algo_id not in ALGO_ID_TO_NAME:
                raise ValueError(f"Algoritma entri tidak dikenal: {entry_algo_id}")
            sha256_digest = _read_exact(f, 32, "checksum entri")
            (meta_len,) = struct.unpack("<I", _read_exact(f, 4, "panjang metadata entri"))
            algo_metadata = _read_exact(f, meta_len, "metadata entri")
            (data_len,) = struct.unpack("<Q", _read_exact(f, 8, "panjang data entri"))
            compressed_data = _read_exact(f, data_len, "data terkompresi entri")

            files.append(
                FolderFileEntry(
                    file_name=file_name,
                    relative_path=relative_path,
                    original_size=original_size,
                    algorithm_id=entry_algo_id,
                    sha256_digest=sha256_digest,
                    algo_metadata=algo_metadata,
                    compressed_data=compressed_data,
                )
            )

        return FolderArchiveRecord(
            root_name=root_name,
            algorithm_id=algo_id,
            directories=directories,
            files=files,
        )


def inspect_archive(archive_path: str | Path) -> KresArchiveInfo:
    """Membaca informasi metadata arsip `.kres` dengan cepat untuk ditampilkan di GUI."""
    path = Path(archive_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"File arsip tidak ditemukan: {archive_path}")

    archive_size = path.stat().st_size
    with open(path, "rb") as f:
        version, mode, algo_id = _read_global_header(f)
        algo_name = ALGO_ID_TO_NAME[algo_id]

        if mode == MODE_SINGLE_FILE:
            original_name = _read_str(f, "nama file asli")
            original_ext = _read_str(f, "ekstensi file asli")
            (original_size,) = struct.unpack("<Q", _read_exact(f, 8, "ukuran asli"))
            return KresArchiveInfo(
                version=version,
                mode=mode,
                algorithm_id=algo_id,
                algorithm_name=algo_name,
                display_name=original_name,
                original_ext=original_ext,
                original_size=original_size,
                archive_size=archive_size,
                file_count=1,
                dir_count=0,
                entries_preview=[(original_name, original_size, algo_name)],
            )

        root_name = _read_str(f, "nama folder induk")
        (dir_count,) = struct.unpack("<I", _read_exact(f, 4, "jumlah direktori"))
        for _ in range(dir_count):
            _read_str(f, "path direktori")

        (file_count,) = struct.unpack("<I", _read_exact(f, 4, "jumlah file"))
        total_orig_size = 0
        preview: List[Tuple[str, int, str]] = []

        for _ in range(file_count):
            _read_str(f, "nama file entri")
            rel_path = _read_str(f, "path relatif entri")
            orig_size, entry_algo_id = struct.unpack(
                "<QB", _read_exact(f, 9, "ukuran & algoritma entri")
            )
            entry_algo_name = ALGO_ID_TO_NAME.get(entry_algo_id, str(entry_algo_id))
            _read_exact(f, 32, "checksum entri")
            (meta_len,) = struct.unpack("<I", _read_exact(f, 4, "panjang metadata entri"))
            f.seek(meta_len, os.SEEK_CUR)
            (data_len,) = struct.unpack("<Q", _read_exact(f, 8, "panjang data entri"))
            f.seek(data_len, os.SEEK_CUR)

            total_orig_size += orig_size
            if len(preview) < 100:
                preview.append((rel_path, orig_size, entry_algo_name))

        return KresArchiveInfo(
            version=version,
            mode=mode,
            algorithm_id=algo_id,
            algorithm_name=algo_name,
            display_name=root_name,
            original_ext="",
            original_size=total_orig_size,
            archive_size=archive_size,
            file_count=file_count,
            dir_count=dir_count,
            entries_preview=preview,
        )
