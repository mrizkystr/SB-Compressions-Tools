"""Pengujian unit untuk algoritma Run-Length Encoding (RLE)."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

import pytest

from algorithms import rle
from core.compressor import compress_file
from core.decompressor import decompress_file


def _assert_roundtrip(data: bytes) -> bytes:
    compressed = rle.compress(data)
    restored = rle.decompress(compressed)
    assert restored == data
    assert hashlib.sha256(restored).hexdigest() == hashlib.sha256(data).hexdigest()
    return compressed


def test_rle_empty_data() -> None:
    compressed = _assert_roundtrip(b"")
    assert compressed == b""


def test_rle_small_files() -> None:
    for sample in (b"A", b"AB", b"AA", b"AAB", b"ABB", b"\x00", b"\xff\x00"):
        _assert_roundtrip(sample)


def test_rle_highly_repetitive_data() -> None:
    data = b"A" * 500 + b"\x00" * 300 + b"B" * 200
    compressed = _assert_roundtrip(data)
    # Data berulang harus terkompresi sangat signifikan
    assert len(compressed) < len(data) * 0.1


def test_rle_text_data() -> None:
    text = ("Algoritma Run-Length Encoding pada aplikasi KompresKu.\n" * 25).encode("utf-8")
    _assert_roundtrip(text)


def test_rle_binary_all_bytes() -> None:
    binary = bytes(range(256)) * 8
    _assert_roundtrip(binary)


def test_rle_random_incompressible_data() -> None:
    rng = random.Random(42)
    data = rng.randbytes(8192)
    compressed = _assert_roundtrip(data)
    # Overhead harus minimal (< 2% pada data acak)
    assert len(compressed) < len(data) * 1.02


def test_rle_corrupted_data_raises() -> None:
    with pytest.raises(ValueError):
        rle.decompress(b"\x80")  # Run token tanpa byte nilai
    with pytest.raises(ValueError):
        rle.decompress(b"\x05AB")  # Literal mengklaim 6 byte namun hanya ada 2


def test_rle_file_roundtrip_via_kres(tmp_path: Path) -> None:
    src = tmp_path / "sample.bin"
    src.write_bytes(b"\x7f" * 1024 + b"Hello" + bytes(range(256)))
    kres = tmp_path / "sample.kres"
    out = tmp_path / "restored.bin"

    compress_file(src, kres, algorithm="RLE")
    stats = decompress_file(kres, out)
    assert stats.sha256_verified is True
    assert out.read_bytes() == src.read_bytes()
