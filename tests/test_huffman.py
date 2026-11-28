"""Pengujian unit untuk algoritma Huffman Coding."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

import pytest

from algorithms import huffman
from core.compressor import compress_file
from core.decompressor import decompress_file


def _assert_roundtrip(data: bytes) -> tuple[bytes, bytes]:
    compressed, metadata = huffman.compress(data)
    restored = huffman.decompress(compressed, metadata)
    assert restored == data
    assert hashlib.sha256(restored).hexdigest() == hashlib.sha256(data).hexdigest()
    return compressed, metadata


def test_huffman_empty_data() -> None:
    compressed, metadata = _assert_roundtrip(b"")
    assert compressed == b""
    assert metadata == b""


def test_huffman_single_unique_byte() -> None:
    # Kasus khusus pohon Huffman hanya memiliki 1 daun
    for data in (b"X", b"XXXXX", b"\x00" * 500):
        _assert_roundtrip(data)


def test_huffman_small_files() -> None:
    for sample in (b"AB", b"ABC", b"\x01\x02\x03\x02\x01"):
        _assert_roundtrip(sample)


def test_huffman_highly_repetitive_data() -> None:
    data = b"A" * 2000 + b"B" * 300 + b"C" * 50
    compressed, metadata = _assert_roundtrip(data)
    assert len(compressed) + len(metadata) < len(data) * 0.25


def test_huffman_text_data() -> None:
    text = (
        "KompresKu menerapkan Huffman Coding secara manual menggunakan struktur "
        "data Tree dan Priority Queue (heapq) untuk menghasilkan kode bit optimal.\n"
        * 30
    ).encode("utf-8")
    compressed, metadata = _assert_roundtrip(text)
    assert len(compressed) + len(metadata) < len(text)


def test_huffman_binary_and_random_data() -> None:
    binary = bytes(range(256)) * 10
    _assert_roundtrip(binary)

    rng = random.Random(101)
    random_data = rng.randbytes(8192)
    _assert_roundtrip(random_data)


def test_huffman_standalone_blob() -> None:
    data = b"Standalone Huffman blob test " * 40
    blob = huffman.compress_standalone(data)
    assert huffman.decompress_standalone(blob) == data


def test_huffman_corrupted_metadata_raises() -> None:
    with pytest.raises(ValueError):
        huffman.decompress(b"\x00\x01", b"\x01\x02")  # Header terlalu pendek


def test_huffman_file_roundtrip_via_kres(tmp_path: Path) -> None:
    src = tmp_path / "artikel.txt"
    src.write_text("Belajar struktur data dan algoritma kompresi berkas. " * 60, encoding="utf-8")
    kres = tmp_path / "artikel.kres"
    out = tmp_path / "artikel_out.txt"

    compress_file(src, kres, algorithm="Huffman")
    stats = decompress_file(kres, out)
    assert stats.sha256_verified is True
    assert out.read_bytes() == src.read_bytes()
