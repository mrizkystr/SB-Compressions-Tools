"""Layanan kompresi berkas tunggal menggunakan algoritma RLE, Huffman, atau LZ77."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional, Tuple

from algorithms import huffman, lz77, rle
from core.archive_format import (
    ALGO_HUFFMAN,
    ALGO_ID_TO_NAME,
    ALGO_LZ77,
    ALGO_RLE,
    SingleFileRecord,
    normalize_algorithm_id,
    write_single_file_archive,
)
from utils.file_utils import compute_sha256_bytes
from utils.statistics import CompressionStats, build_stats

ProgressCallback = Optional[Callable[[float, str], None]]


def compress_bytes(data: bytes, algorithm: str | int) -> Tuple[bytes, bytes, int]:
    """Mengompresi data mentah sesuai algoritma yang dipilih.

    Returns:
        Tuple (compressed_data, algo_metadata, algorithm_id).
    """
    algo_id = normalize_algorithm_id(algorithm)

    if algo_id == ALGO_RLE:
        return rle.compress(data), b"", algo_id
    if algo_id == ALGO_HUFFMAN:
        compressed, metadata = huffman.compress(data)
        return compressed, metadata, algo_id
    if algo_id == ALGO_LZ77:
        return lz77.compress(data), b"", algo_id

    raise ValueError(f"Algoritma tidak didukung: {algorithm}")


def compress_file(
    input_path: str | Path,
    output_path: Optional[str | Path] = None,
    algorithm: str | int = "Huffman",
    progress_callback: ProgressCallback = None,
) -> CompressionStats:
    """Mengompresi satu berkas ke format arsip `.kres` tanpa mengubah berkas sumber.

    Args:
        input_path: Path file sumber.
        output_path: Path output arsip `.kres` (opsional, default `<nama_file>.kres`).
        algorithm: Nama atau ID algoritma (`RLE`, `Huffman`, `LZ77`).
        progress_callback: Fungsi callback `(progress_0_to_1, message)`.

    Returns:
        Objek `CompressionStats` hasil kompresi aktual.
    """
    src = Path(input_path)
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"File sumber tidak ditemukan: {input_path}")

    dst = Path(output_path) if output_path is not None else src.with_suffix(src.suffix + ".kres")
    if dst.resolve() == src.resolve():
        raise ValueError("Path file tujuan tidak boleh sama dengan file sumber.")

    algo_id = normalize_algorithm_id(algorithm)
    algo_name = ALGO_ID_TO_NAME[algo_id]

    start_time = time.perf_counter()

    if progress_callback:
        progress_callback(0.15, f"Membaca file {src.name}...")

    raw_data = src.read_bytes()
    original_size = len(raw_data)
    sha256_digest = compute_sha256_bytes(raw_data)

    if progress_callback:
        progress_callback(0.45, f"Mengompresi dengan algoritma {algo_name}...")

    compressed_data, algo_metadata, algo_id = compress_bytes(raw_data, algo_id)

    if progress_callback:
        progress_callback(0.80, f"Menulis arsip {dst.name}...")

    record = SingleFileRecord(
        original_name=src.name,
        original_ext=src.suffix,
        original_size=original_size,
        algorithm_id=algo_id,
        sha256_digest=sha256_digest,
        algo_metadata=algo_metadata,
        compressed_data=compressed_data,
    )
    archive_size = write_single_file_archive(dst, record)
    elapsed = time.perf_counter() - start_time

    if progress_callback:
        progress_callback(1.0, "Kompresi selesai.")

    return build_stats(
        file_name=src.name,
        algorithm=algo_name,
        original_size=original_size,
        compressed_size=archive_size,
        elapsed_time=elapsed,
        status="Berhasil",
        file_count=1,
        output_path=str(dst),
    )
