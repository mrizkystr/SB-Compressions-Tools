"""Utilitas pengelolaan berkas, path lintas platform, dan hash integritas."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
from typing import List, Tuple


def format_size(size_bytes: int) -> str:
    """Memformat ukuran byte menjadi string yang mudah dibaca (B, KB, MB, GB)."""
    if size_bytes < 0:
        return "0 B"
    if size_bytes < 1024:
        return f"{size_bytes} B"
    value = float(size_bytes)
    for unit in ("KB", "MB", "GB", "TB"):
        value /= 1024.0
        if value < 1024.0 or unit == "TB":
            return f"{value:.2f} {unit}"
    return f"{size_bytes} B"


def compute_sha256_bytes(data: bytes) -> bytes:
    """Menghitung digest SHA-256 (32 byte) dari data bytes."""
    return hashlib.sha256(data).digest()


def compute_sha256_hex(data: bytes) -> str:
    """Menghitung hash SHA-256 dalam format hex string."""
    return hashlib.sha256(data).hexdigest()


def compute_file_sha256_hex(file_path: str | Path) -> str:
    """Menghitung hash SHA-256 file secara bertahap (hemat memori)."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def safe_extract_path(base_dir: Path, relative_posix_path: str) -> Path:
    """Memvalidasi dan membentuk path tujuan ekstraksi agar aman dari path traversal.

    Mencegah path seperti '../../etc/passwd' atau path absolut keluar dari `base_dir`.
    """
    posix = PurePosixPath(relative_posix_path)
    if posix.is_absolute():
        raise ValueError(f"Path tidak aman (absolut): {relative_posix_path}")

    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Path tidak aman (traversal): {relative_posix_path}")

    base_resolved = base_dir.resolve()
    target = base_resolved.joinpath(*parts)
    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise ValueError(f"Path keluar dari direktori tujuan: {relative_posix_path}") from exc
    return target


def collect_folder_entries(folder_path: str | Path) -> Tuple[List[str], List[Tuple[Path, str]]]:
    """Mengumpulkan semua subdirektori dan file dalam folder secara rekursif.

    Returns:
        Tuple berisi:
        - empty_or_all_dirs: Daftar path relatif direktori (POSIX '/') yang diurutkan.
        - files: Daftar tuple (Path_absolut_file, path_relatif_POSIX).
    """
    root = Path(folder_path).resolve()
    if not root.exists() or not root.is_dir():
        raise NotADirectoryError(f"Folder tidak ditemukan: {folder_path}")

    dirs: List[str] = []
    files: List[Tuple[Path, str]] = []

    for current_root, dir_names, file_names in os.walk(root):
        dir_names.sort()
        file_names.sort()
        current_path = Path(current_root)
        rel_dir = current_path.relative_to(root)

        if rel_dir != Path("."):
            dirs.append(rel_dir.as_posix())

        for fname in file_names:
            full_file = current_path / fname
            rel_file = full_file.relative_to(root).as_posix()
            files.append((full_file, rel_file))

    return dirs, files
