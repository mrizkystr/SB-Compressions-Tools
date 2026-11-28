"""Pengujian integrasi untuk format arsip `.kres`, kompresi folder, statistik, dan keamanan."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

import pytest

from core.archive_format import (
    MODE_FOLDER,
    MODE_SINGLE_FILE,
    inspect_archive,
)
from core.compressor import compress_file
from core.decompressor import decompress_archive
from core.folder_handler import compress_folder, decompress_folder
from utils.file_utils import format_size, safe_extract_path
from utils.history import HistoryManager
from utils.statistics import calculate_compression_ratio, calculate_space_saving


def test_statistics_formulas() -> None:
    assert calculate_compression_ratio(1000, 250) == pytest.approx(25.0)
    assert calculate_space_saving(1000, 250) == pytest.approx(75.0)
    assert calculate_compression_ratio(0, 10) == 0.0
    assert calculate_space_saving(0, 10) == 0.0
    assert format_size(512) == "512 B"
    assert format_size(2048) == "2.00 KB"


def test_kres_magic_header_and_metadata_inspection(tmp_path: Path) -> None:
    src = tmp_path / "laporan.csv"
    src.write_text("id,nama,nilai\n" + "1,Budi,95\n" * 50, encoding="utf-8")
    kres = tmp_path / "laporan.kres"

    stats = compress_file(src, kres, algorithm="Huffman")
    assert kres.read_bytes()[:4] == b"KRES"
    assert stats.original_size == src.stat().st_size
    assert stats.compressed_size == kres.stat().st_size

    info = inspect_archive(kres)
    assert info.mode == MODE_SINGLE_FILE
    assert info.algorithm_name == "Huffman"
    assert info.display_name == "laporan.csv"
    assert info.original_ext == ".csv"
    assert info.original_size == src.stat().st_size


def test_invalid_kres_file_rejected(tmp_path: Path) -> None:
    bad = tmp_path / "bukan_kres.kres"
    bad.write_bytes(b"PK\x03\x04dummy_zip_header")
    with pytest.raises(ValueError):
        inspect_archive(bad)


def test_source_file_is_never_modified(tmp_path: Path) -> None:
    src = tmp_path / "asli.dat"
    raw = b"\x11\x22\x33" * 200
    src.write_bytes(raw)
    hash_before = hashlib.sha256(src.read_bytes()).hexdigest()

    compress_file(src, tmp_path / "asli.kres", algorithm="LZ77")
    assert hashlib.sha256(src.read_bytes()).hexdigest() == hash_before


@pytest.mark.parametrize("algorithm", ["RLE", "Huffman", "LZ77"])
def test_folder_compression_and_extraction_roundtrip(tmp_path: Path, algorithm: str) -> None:
    root = tmp_path / "TugasKuliah"
    (root / "src" / "nested").mkdir(parents=True)
    (root / "kosong_dir").mkdir()

    rng = random.Random(77)
    files_map = {
        "catatan.txt": ("Catatan algoritma kompresi.\n" * 40).encode("utf-8"),
        "kosong.txt": b"",
        "src/kode.py": ("print('KompresKu')\n" * 30).encode("utf-8"),
        "src/nested/gambar.bin": b"\x89PNG\r\n\x1a\n" + rng.randbytes(1500),
        "src/nested/ulang.dat": b"\xab" * 1000,
    }

    for rel, content in files_map.items():
        (root / rel).write_bytes(content)

    archive_path = tmp_path / f"TugasKuliah_{algorithm}.kres"
    comp_stats = compress_folder(root, archive_path, algorithm=algorithm)
    assert comp_stats.file_count == len(files_map)
    assert comp_stats.original_size == sum(len(v) for v in files_map.values())

    info = inspect_archive(archive_path)
    assert info.mode == MODE_FOLDER
    assert info.algorithm_name == algorithm
    assert info.file_count == len(files_map)

    extract_parent = tmp_path / f"hasil_{algorithm}"
    dec_stats = decompress_archive(archive_path, extract_parent)
    assert dec_stats.sha256_verified is True
    assert dec_stats.file_count == len(files_map)

    restored_root = extract_parent / "TugasKuliah"
    assert (restored_root / "kosong_dir").is_dir()
    for rel, expected_bytes in files_map.items():
        restored_file = restored_root / rel
        assert restored_file.exists()
        assert restored_file.read_bytes() == expected_bytes


def test_path_traversal_blocked(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        safe_extract_path(tmp_path, "../rahasia.txt")
    with pytest.raises(ValueError):
        safe_extract_path(tmp_path, "/etc/passwd")


def test_corrupted_archive_fails_sha256(tmp_path: Path) -> None:
    src = tmp_path / "penting.txt"
    src.write_bytes(b"Data penting yang tidak boleh korup! " * 20)
    kres = tmp_path / "penting.kres"
    compress_file(src, kres, algorithm="RLE")

    # Ubah 1 byte di akhir payload terkompresi
    data = bytearray(kres.read_bytes())
    data[-1] ^= 0xFF
    kres.write_bytes(bytes(data))

    with pytest.raises(ValueError):
        decompress_archive(kres, tmp_path / "penting_out.txt")


def test_empty_folder_archive(tmp_path: Path) -> None:
    empty_dir = tmp_path / "FolderKosong"
    empty_dir.mkdir()
    kres = tmp_path / "FolderKosong.kres"

    stats = compress_folder(empty_dir, kres, algorithm="Huffman")
    assert stats.file_count == 0
    assert stats.original_size == 0

    out_parent = tmp_path / "out_empty"
    decompress_folder(kres, out_parent)
    assert (out_parent / "FolderKosong").is_dir()


def test_history_manager_persistence(tmp_path: Path) -> None:
    hist_file = tmp_path / "history.json"
    hm = HistoryManager(history_file=hist_file)
    hm.add_entry(
        operation="Kompres File",
        file_name="uji.txt",
        algorithm="Huffman",
        original_size=1000,
        result_size=400,
        compression_ratio=40.0,
        space_saving=60.0,
        elapsed_time=0.012,
        status="Berhasil",
    )
    loaded = hm.load_entries()
    assert len(loaded) == 1
    assert loaded[0].file_name == "uji.txt"
    summary = hm.get_summary()
    assert summary["total_saved_bytes"] == 600
    assert summary["top_algorithm"] == "Huffman"
    hm.clear()
    assert hm.load_entries() == []
