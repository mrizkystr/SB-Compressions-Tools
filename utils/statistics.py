"""Perhitungan statistik kompresi dan dekompresi secara akurat."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class CompressionStats:
    """Menyimpan metrik hasil operasi kompresi atau dekompresi."""

    file_name: str
    algorithm: str
    original_size: int
    compressed_size: int
    compression_ratio: float
    space_saving: float
    elapsed_time: float
    status: str
    file_count: int = 1
    output_path: str = ""
    sha256_verified: Optional[bool] = None


def calculate_compression_ratio(original_size: int, compressed_size: int) -> float:
    """Menghitung rasio kompresi dalam persen: (Ukuran Hasil / Ukuran Asli) * 100."""
    if original_size <= 0:
        return 0.0
    return (compressed_size / original_size) * 100.0


def calculate_space_saving(original_size: int, compressed_size: int) -> float:
    """Menghitung penghematan ruang dalam persen: ((Asli - Hasil) / Asli) * 100."""
    if original_size <= 0:
        return 0.0
    return ((original_size - compressed_size) / original_size) * 100.0


def build_stats(
    file_name: str,
    algorithm: str,
    original_size: int,
    compressed_size: int,
    elapsed_time: float,
    status: str = "Berhasil",
    file_count: int = 1,
    output_path: str = "",
    sha256_verified: Optional[bool] = None,
) -> CompressionStats:
    """Membangun objek CompressionStats dari ukuran aktual dan waktu proses."""
    return CompressionStats(
        file_name=file_name,
        algorithm=algorithm,
        original_size=original_size,
        compressed_size=compressed_size,
        compression_ratio=calculate_compression_ratio(original_size, compressed_size),
        space_saving=calculate_space_saving(original_size, compressed_size),
        elapsed_time=elapsed_time,
        status=status,
        file_count=file_count,
        output_path=output_path,
        sha256_verified=sha256_verified,
    )
