"""Pengelola riwayat operasi kompresi dan dekompresi untuk menu History dan Dashboard."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class HistoryEntry:
    """Satu catatan riwayat operasi kompresi/dekompresi."""

    timestamp: str
    operation: str
    file_name: str
    algorithm: str
    original_size: int
    result_size: int
    compression_ratio: float
    space_saving: float
    elapsed_time: float
    status: str


class HistoryManager:
    """Menyimpan dan memuat riwayat operasi dari file JSON lokal."""

    def __init__(self, history_file: Optional[Path] = None, max_entries: int = 200) -> None:
        if history_file is None:
            history_file = Path.home() / ".kompresku" / "history.json"
        self.history_file = Path(history_file)
        self.max_entries = max_entries
        self._memory_fallback: List[HistoryEntry] = []

    def load_entries(self) -> List[HistoryEntry]:
        """Memuat daftar riwayat terbaru terlebih dahulu."""
        try:
            if not self.history_file.exists():
                return list(self._memory_fallback)
            raw = self.history_file.read_text(encoding="utf-8")
            data = json.loads(raw)
            if not isinstance(data, list):
                return []
            entries: List[HistoryEntry] = []
            for item in data:
                if isinstance(item, dict):
                    entries.append(
                        HistoryEntry(
                            timestamp=str(item.get("timestamp", "")),
                            operation=str(item.get("operation", "")),
                            file_name=str(item.get("file_name", "")),
                            algorithm=str(item.get("algorithm", "")),
                            original_size=int(item.get("original_size", 0)),
                            result_size=int(item.get("result_size", 0)),
                            compression_ratio=float(item.get("compression_ratio", 0.0)),
                            space_saving=float(item.get("space_saving", 0.0)),
                            elapsed_time=float(item.get("elapsed_time", 0.0)),
                            status=str(item.get("status", "")),
                        )
                    )
            return entries
        except (OSError, ValueError, TypeError):
            return list(self._memory_fallback)

    def add_entry(
        self,
        operation: str,
        file_name: str,
        algorithm: str,
        original_size: int,
        result_size: int,
        compression_ratio: float,
        space_saving: float,
        elapsed_time: float,
        status: str,
    ) -> HistoryEntry:
        """Menambahkan entri riwayat baru dan menyimpannya ke disk."""
        entry = HistoryEntry(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            operation=operation,
            file_name=file_name,
            algorithm=algorithm,
            original_size=original_size,
            result_size=result_size,
            compression_ratio=compression_ratio,
            space_saving=space_saving,
            elapsed_time=elapsed_time,
            status=status,
        )
        entries = self.load_entries()
        entries.insert(0, entry)
        entries = entries[: self.max_entries]
        self._save_entries(entries)
        return entry

    def clear(self) -> None:
        """Menghapus semua riwayat operasi."""
        self._memory_fallback = []
        try:
            if self.history_file.exists():
                self.history_file.unlink()
        except OSError:
            pass

    def get_summary(self) -> Dict[str, Any]:
        """Menghitung ringkasan statistik riwayat untuk Dashboard."""
        entries = self.load_entries()
        compress_ops = [
            e for e in entries if e.operation.startswith("Kompres") and "Berhasil" in e.status
        ]
        decompress_ops = [
            e for e in entries if e.operation.startswith("Dekompres") and "Berhasil" in e.status
        ]
        success_count = sum(1 for e in entries if "Berhasil" in e.status)
        fail_count = sum(1 for e in entries if "Gagal" in e.status)

        total_orig = sum(e.original_size for e in compress_ops)
        total_comp = sum(e.result_size for e in compress_ops)
        total_saved = max(0, total_orig - total_comp)
        avg_saving = (
            ((total_orig - total_comp) / total_orig) * 100.0 if total_orig > 0 else 0.0
        )

        algo_counts = Counter(e.algorithm for e in entries if e.algorithm)
        top_algo = algo_counts.most_common(1)[0][0] if algo_counts else "-"

        return {
            "total_operations": len(entries),
            "total_compressions": len(compress_ops),
            "total_decompressions": len(decompress_ops),
            "success_count": success_count,
            "fail_count": fail_count,
            "total_saved_bytes": total_saved,
            "avg_space_saving": avg_saving,
            "top_algorithm": top_algo,
        }

    def _save_entries(self, entries: List[HistoryEntry]) -> None:
        self._memory_fallback = list(entries)
        try:
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            payload = [asdict(e) for e in entries]
            self.history_file.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except OSError:
            # Tetap simpan di memori jika direktori home tidak dapat ditulisi
            pass
