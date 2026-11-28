"""Layanan dekompresi arsip `.kres` beserta verifikasi integritas SHA-256."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional

from algorithms import huffman, lz77, rle
from core.archive_format import (
    ALGO_HUFFMAN,
    ALGO_ID_TO_NAME,
    ALGO_LZ77,
    ALGO_RLE,
    MODE_FOLDER,
    MODE_SINGLE_FILE,
    inspect_archive,
    read_single_file_archive,
)
from utils.file_utils import compute_sha256_bytes
from utils.statistics import CompressionStats, build_stats

ProgressCallback = Optional[Callable[[float, str], None]]


def decompress_bytes(compressed_data: bytes, algo_metadata: bytes, algorithm_id: int) -> bytes:
    """Mendekompresi byte terkompresi berdasarkan ID algoritma."""
    if algorithm_id == ALGO_RLE:
        return rle.decompress(compressed_data)
    if algorithm_id == ALGO_HUFFMAN:
        return huffman.decompress(compressed_data, algo_metadata)
    if algorithm_id == ALGO_LZ77:
        return lz77.decompress(compressed_data)
    raise ValueError(f"ID algoritma tidak didukung: {algorithm_id}")


def decompress_file(
    archive_path: str | Path,
    output_path: Optional[str | Path] = None,
    progress_callback: ProgressCallback = None,
) -> CompressionStats:
    """Mendekompresi arsip `.kres` mode file tunggal dan memverifikasi integritasnya.

    Args:
        archive_path: Path file arsip `.kres`.
        output_path: Path file atau folder tujuan (opsional).
        progress_callback: Fungsi callback `(progress_0_to_1, message)`.

    Returns:
        Objek `CompressionStats` dengan `sha256_verified=True`.
    """
    src = Path(archive_path)
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"File arsip tidak ditemukan: {archive_path}")

    archive_size = src.stat().st_size
    start_time = time.perf_counter()

    if progress_callback:
        progress_callback(0.15, f"Membaca metadata arsip {src.name}...")

    record = read_single_file_archive(src)
    algo_name = ALGO_ID_TO_NAME[record.algorithm_id]

    if progress_callback:
        progress_callback(0.45, f"Mendekompresi menggunakan algoritma {algo_name}...")

    restored_data = decompress_bytes(
        record.compressed_data,
        record.algo_metadata,
        record.algorithm_id,
    )

    if len(restored_data) != record.original_size:
        raise ValueError(
            f"Ukuran hasil dekompresi ({len(restored_data)} B) tidak sesuai "
            f"dengan ukuran asli ({record.original_size} B)."
        )

    actual_digest = compute_sha256_bytes(restored_data)
    if actual_digest != record.sha256_digest:
        raise ValueError("Verifikasi SHA-256 gagal: file hasil dekompresi korup atau tidak identik.")

    if output_path is None:
        dst = src.parent / record.original_name
    else:
        candidate = Path(output_path)
        dst = candidate / record.original_name if candidate.is_dir() else candidate

    if progress_callback:
        progress_callback(0.85, f"Menyimpan file {dst.name}...")

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(restored_data)

    elapsed = time.perf_counter() - start_time
    if progress_callback:
        progress_callback(1.0, "Dekompresi selesai & terverifikasi SHA-256.")

    return build_stats(
        file_name=record.original_name,
        algorithm=algo_name,
        original_size=record.original_size,
        compressed_size=archive_size,
        elapsed_time=elapsed,
        status="Berhasil (SHA-256 Valid)",
        file_count=1,
        output_path=str(dst),
        sha256_verified=True,
    )


def decompress_archive(
    archive_path: str | Path,
    output_target: Optional[str | Path] = None,
    progress_callback: ProgressCallback = None,
) -> CompressionStats:
    """Mendeteksi mode arsip `.kres` (file tunggal atau folder) lalu mendekompresinya."""
    info = inspect_archive(archive_path)
    if info.mode == MODE_SINGLE_FILE:
        return decompress_file(archive_path, output_target, progress_callback=progress_callback)
    if info.mode == MODE_FOLDER:
        from core.folder_handler import decompress_folder

        target_dir = output_target if output_target is not None else Path(archive_path).parent
        return decompress_folder(archive_path, target_dir, progress_callback=progress_callback)
    raise ValueError(f"Mode arsip tidak dikenali: {info.mode}")
