"""Layanan kompresi dan dekompresi folder (multi-file & subfolder) ke/dari arsip `.kres`."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, List, Optional

from core.archive_format import (
    ALGO_ID_TO_NAME,
    FolderArchiveRecord,
    FolderFileEntry,
    normalize_algorithm_id,
    read_folder_archive,
    write_folder_archive,
)
from core.compressor import compress_bytes
from core.decompressor import decompress_bytes
from utils.file_utils import (
    collect_folder_entries,
    compute_sha256_bytes,
    safe_extract_path,
)
from utils.statistics import CompressionStats, build_stats

ProgressCallback = Optional[Callable[[float, str], None]]


def compress_folder(
    folder_path: str | Path,
    output_path: Optional[str | Path] = None,
    algorithm: str | int = "Huffman",
    progress_callback: ProgressCallback = None,
) -> CompressionStats:
    """Mengompresi seluruh isi folder (termasuk subfolder) menjadi satu arsip `.kres`.

    Args:
        folder_path: Path folder sumber.
        output_path: Path file arsip `.kres` tujuan (opsional).
        algorithm: Algoritma kompresi (`RLE`, `Huffman`, `LZ77`).
        progress_callback: Callback progres `(progress_0_to_1, message)`.

    Returns:
        Objek `CompressionStats` untuk seluruh folder.
    """
    src_dir = Path(folder_path).resolve()
    if not src_dir.exists() or not src_dir.is_dir():
        raise NotADirectoryError(f"Folder sumber tidak ditemukan: {folder_path}")

    dst = (
        Path(output_path)
        if output_path is not None
        else src_dir.parent / f"{src_dir.name}.kres"
    )
    # Cegah menulis arsip ke dalam folder yang sedang dikompresi agar tidak rekursif/rusak
    try:
        dst.resolve().relative_to(src_dir)
        raise ValueError("File arsip tujuan tidak boleh disimpan di dalam folder yang sedang dikompresi.")
    except ValueError as exc:
        if "tidak boleh disimpan" in str(exc):
            raise

    algo_id = normalize_algorithm_id(algorithm)
    algo_name = ALGO_ID_TO_NAME[algo_id]

    start_time = time.perf_counter()

    if progress_callback:
        progress_callback(0.05, f"Memindai folder {src_dir.name}...")

    directories, file_pairs = collect_folder_entries(src_dir)
    total_files = len(file_pairs)

    entries: List[FolderFileEntry] = []
    total_original_size = 0

    for idx, (abs_file, rel_posix) in enumerate(file_pairs, start=1):
        if progress_callback:
            ratio = 0.05 + (0.80 * (idx - 1) / max(1, total_files))
            progress_callback(ratio, f"Mengompresi ({idx}/{total_files}): {rel_posix}")

        raw_data = abs_file.read_bytes()
        orig_size = len(raw_data)
        total_original_size += orig_size
        sha256_digest = compute_sha256_bytes(raw_data)
        compressed_data, algo_metadata, entry_algo_id = compress_bytes(raw_data, algo_id)

        entries.append(
            FolderFileEntry(
                file_name=abs_file.name,
                relative_path=rel_posix,
                original_size=orig_size,
                algorithm_id=entry_algo_id,
                sha256_digest=sha256_digest,
                algo_metadata=algo_metadata,
                compressed_data=compressed_data,
            )
        )

    if progress_callback:
        progress_callback(0.90, f"Menulis arsip folder {dst.name}...")

    archive_record = FolderArchiveRecord(
        root_name=src_dir.name,
        algorithm_id=algo_id,
        directories=directories,
        files=entries,
    )
    archive_size = write_folder_archive(dst, archive_record)
    elapsed = time.perf_counter() - start_time

    if progress_callback:
        progress_callback(1.0, f"Kompresi folder selesai ({total_files} file).")

    return build_stats(
        file_name=src_dir.name,
        algorithm=algo_name,
        original_size=total_original_size,
        compressed_size=archive_size,
        elapsed_time=elapsed,
        status="Berhasil",
        file_count=total_files,
        output_path=str(dst),
    )


def decompress_folder(
    archive_path: str | Path,
    output_dir: str | Path,
    create_root_subdir: bool = True,
    progress_callback: ProgressCallback = None,
) -> CompressionStats:
    """Mendekompresi arsip folder `.kres` dan mengembalikan struktur folder semula.

    Args:
        archive_path: Path file arsip `.kres` mode folder.
        output_dir: Direktori induk tempat hasil ekstraksi disimpan.
        create_root_subdir: Jika True, membuat subfolder sesuai nama folder asli di dalam `output_dir`.
        progress_callback: Callback progres `(progress_0_to_1, message)`.

    Returns:
        Objek `CompressionStats` hasil dekompresi folder.
    """
    src = Path(archive_path)
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"File arsip tidak ditemukan: {archive_path}")

    archive_size = src.stat().st_size
    start_time = time.perf_counter()

    if progress_callback:
        progress_callback(0.05, f"Membaca arsip folder {src.name}...")

    archive = read_folder_archive(src)
    base_out = Path(output_dir)
    target_root = (base_out / archive.root_name) if create_root_subdir else base_out
    target_root.mkdir(parents=True, exist_ok=True)

    # Buat seluruh struktur subdirektori terlebih dahulu (termasuk folder kosong)
    for rel_dir in archive.directories:
        dir_target = safe_extract_path(target_root, rel_dir)
        dir_target.mkdir(parents=True, exist_ok=True)

    total_files = len(archive.files)
    total_original_size = 0

    for idx, entry in enumerate(archive.files, start=1):
        if progress_callback:
            ratio = 0.10 + (0.85 * (idx - 1) / max(1, total_files))
            progress_callback(ratio, f"Mengekstrak ({idx}/{total_files}): {entry.relative_path}")

        restored_data = decompress_bytes(
            entry.compressed_data,
            entry.algo_metadata,
            entry.algorithm_id,
        )

        if len(restored_data) != entry.original_size:
            raise ValueError(
                f"Ukuran file '{entry.relative_path}' tidak cocok setelah dekompresi."
            )

        if compute_sha256_bytes(restored_data) != entry.sha256_digest:
            raise ValueError(
                f"Checksum SHA-256 '{entry.relative_path}' tidak valid (file rusak)."
            )

        out_file = safe_extract_path(target_root, entry.relative_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_bytes(restored_data)
        total_original_size += entry.original_size

    elapsed = time.perf_counter() - start_time
    algo_name = ALGO_ID_TO_NAME[archive.algorithm_id]

    if progress_callback:
        progress_callback(1.0, f"Ekstraksi selesai ({total_files} file terverifikasi).")

    return build_stats(
        file_name=archive.root_name,
        algorithm=algo_name,
        original_size=total_original_size,
        compressed_size=archive_size,
        elapsed_time=elapsed,
        status="Berhasil (SHA-256 Valid)",
        file_count=total_files,
        output_path=str(target_root),
        sha256_verified=True,
    )
