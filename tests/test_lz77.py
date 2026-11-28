"""Pengujian unit untuk algoritma LZ77 Sliding Window."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path

import pytest

from algorithms import lz77
from core.compressor import compress_file
from core.decompressor import decompress_file


def _assert_roundtrip(data: bytes) -> bytes:
    compressed = lz77.compress(data)
    restored = lz77.decompress(compressed)
    assert restored == data
    assert hashlib.sha256(restored).hexdigest() == hashlib.sha256(data).hexdigest()
    return compressed


def test_lz77_empty_data() -> None:
    compressed = _assert_roundtrip(b"")
    assert compressed == b""


def test_lz77_small_files() -> None:
    for sample in (b"A", b"AB", b"ABC", b"ABCD", b"AAAA", b"ABABAB"):
        _assert_roundtrip(sample)


def test_lz77_overlapping_match() -> None:
    # Menguji kecocokan tumpang-tindih (mis. offset=1, length=N) dan EOF tanpa next_byte
    data = b"A" * 500
    tokens = lz77.tokenize(data)
    assert any(t.offset == 1 and t.length > 3 for t in tokens)
    assert lz77.detokenize(tokens) == data
    _assert_roundtrip(data)


def test_lz77_text_repetitive() -> None:
    text = (
        "LZ77 menggunakan sliding window untuk menemukan pola berulang pada teks "
        "dan menggantinya dengan token (offset, length, next_byte).\n"
        * 40
    ).encode("utf-8")
    compressed = _assert_roundtrip(text)
    assert len(compressed) < len(text) * 0.2


def test_lz77_binary_data() -> None:
    binary = (bytes(range(256)) + b"\xaa\xbb\xcc\xdd" * 16) * 8
    compressed = _assert_roundtrip(binary)
    assert len(compressed) < len(binary)


def test_lz77_random_incompressible_data() -> None:
    rng = random.Random(2026)
    data = rng.randbytes(8192)
    compressed = _assert_roundtrip(data)
    # Batch literal menjaga agar data acak tidak membesar ekstrem
    assert len(compressed) < len(data) * 1.05


def test_lz77_corrupted_stream_raises() -> None:
    with pytest.raises(ValueError):
        lz77.decompress(b"\x80\x05\x00")  # Token match terpotong
    with pytest.raises(ValueError):
        lz77.detokenize([lz77.LZ77Token(offset=10, length=4, next_byte=65)])


def test_lz77_file_roundtrip_via_kres(tmp_path: Path) -> None:
    src = tmp_path / "data.json"
    src.write_text('{"app": "KompresKu", "status": "ok"}\n' * 100, encoding="utf-8")
    kres = tmp_path / "data.kres"
    out = tmp_path / "data_restored.json"

    compress_file(src, kres, algorithm="LZ77")
    stats = decompress_file(kres, out)
    assert stats.sha256_verified is True
    assert out.read_bytes() == src.read_bytes()
