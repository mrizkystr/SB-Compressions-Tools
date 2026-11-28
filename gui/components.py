"""Komponen GUI reusable dan palet warna tema gelap modern untuk KompresKu."""

from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path
from typing import Optional

import customtkinter as ctk

from utils.file_utils import format_size
from utils.statistics import CompressionStats

# Palet warna tema gelap modern (Slate + Indigo/Blue)
PALETTE = {
    "bg_main": "#0B1120",
    "bg_sidebar": "#111827",
    "bg_card": "#1E293B",
    "bg_card_alt": "#162032",
    "border": "#334155",
    "accent": "#6366F1",
    "accent_hover": "#4F46E5",
    "blue": "#3B82F6",
    "blue_hover": "#2563EB",
    "success": "#10B981",
    "warning": "#F59E0B",
    "error": "#EF4444",
    "text_primary": "#F8FAFC",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
}

ALGO_OPTIONS = ["Huffman", "LZ77", "RLE"]

ALGO_DESCRIPTIONS = {
    "RLE": "Run-Length Encoding — Mengganti urutan byte yang berulang menjadi pasangan jumlah dan nilai byte. Sangat efektif untuk data dengan banyak pengulangan beruntun.",
    "Huffman": "Huffman Coding — Membangun Huffman Tree dari frekuensi kemunculan byte menggunakan Priority Queue sehingga byte yang sering muncul mendapat kode bit lebih pendek.",
    "LZ77": "LZ77 Sliding Window — Mendeteksi pola byte berulang pada jendela geser dan menggantinya dengan token (offset, length, next_byte).",
}


def open_file_location(path_str: str) -> None:
    """Membuka file manager pada lokasi file/folder yang diberikan."""
    target = Path(path_str)
    try:
        if target.is_dir():
            folder = str(target)
        else:
            folder = str(target.parent)

        system = platform.system()
        if system == "Linux":
            subprocess.Popen(["xdg-open", folder])
        elif system == "Darwin":
            subprocess.Popen(["open", folder])
        elif system == "Windows":
            os.startfile(folder)  # type: ignore[attr-defined]
    except Exception:
        pass


class CardFrame(ctk.CTkFrame):
    """Panel kartu dengan sudut membulat dan border halus."""

    def __init__(self, master, fg_color: Optional[str] = None, **kwargs) -> None:
        super().__init__(
            master,
            fg_color=fg_color or PALETTE["bg_card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=14,
            **kwargs,
        )


class SectionHeader(ctk.CTkFrame):
    """Header halaman berisi judul utama dan subjudul singkat."""

    def __init__(self, master, title: str, subtitle: str) -> None:
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)

        title_lbl = ctk.CTkLabel(
            self,
            text=title,
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        title_lbl.grid(row=0, column=0, sticky="w")

        sub_lbl = ctk.CTkLabel(
            self,
            text=subtitle,
            font=ctk.CTkFont(size=13),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        sub_lbl.grid(row=1, column=0, sticky="w", pady=(2, 0))


class StatCard(CardFrame):
    """Kartu KPI ringkasan untuk Dashboard."""

    def __init__(
        self,
        master,
        title: str,
        initial_value: str = "0",
        subtitle: str = "",
        accent_color: Optional[str] = None,
    ) -> None:
        super().__init__(master)
        self.grid_columnconfigure(0, weight=1)

        bar = ctk.CTkFrame(
            self,
            height=4,
            corner_radius=4,
            fg_color=accent_color or PALETTE["accent"],
        )
        bar.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))

        self.title_label = ctk.CTkLabel(
            self,
            text=title,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.title_label.grid(row=1, column=0, sticky="w", padx=16)

        self.value_label = ctk.CTkLabel(
            self,
            text=initial_value,
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.value_label.grid(row=2, column=0, sticky="w", padx=16, pady=(4, 2))

        self.subtitle_label = ctk.CTkLabel(
            self,
            text=subtitle,
            font=ctk.CTkFont(size=11),
            text_color=PALETTE["text_muted"],
            anchor="w",
        )
        self.subtitle_label.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 14))

    def set_value(self, value: str, subtitle: Optional[str] = None) -> None:
        self.value_label.configure(text=value)
        if subtitle is not None:
            self.subtitle_label.configure(text=subtitle)


class StatsResultPanel(CardFrame):
    """Panel terstruktur untuk menampilkan seluruh statistik hasil kompresi/dekompresi."""

    def __init__(self, master, heading: str = "Statistik Hasil") -> None:
        super().__init__(master)
        self.grid_columnconfigure((0, 1), weight=1)
        self._current_output_path: str = ""

        header = ctk.CTkLabel(
            self,
            text=heading,
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(16, 10))

        self._fields = [
            ("file_name", "Nama Berkas / Folder"),
            ("algorithm", "Algoritma"),
            ("original_size", "Ukuran Asli"),
            ("compressed_size", "Ukuran Hasil"),
            ("compression_ratio", "Rasio Kompresi"),
            ("space_saving", "Penghematan Ruang"),
            ("elapsed_time", "Waktu Proses"),
            ("status", "Status"),
        ]
        self._value_labels: dict[str, ctk.CTkLabel] = {}

        for idx, (key, label_text) in enumerate(self._fields):
            row = 1 + (idx // 2)
            col = idx % 2

            cell = ctk.CTkFrame(
                self,
                fg_color=PALETTE["bg_card_alt"],
                corner_radius=10,
                border_width=1,
                border_color=PALETTE["border"],
            )
            cell.grid(row=row, column=col, sticky="ew", padx=10 if col == 0 else (4, 16), pady=5)
            if col == 0:
                cell.grid(padx=(16, 4))
            cell.grid_columnconfigure(0, weight=1)

            lbl = ctk.CTkLabel(
                cell,
                text=label_text,
                font=ctk.CTkFont(size=11),
                text_color=PALETTE["text_secondary"],
                anchor="w",
            )
            lbl.grid(row=0, column=0, sticky="w", padx=12, pady=(8, 0))

            val = ctk.CTkLabel(
                cell,
                text="-",
                font=ctk.CTkFont(size=14, weight="bold"),
                text_color=PALETTE["text_primary"],
                anchor="w",
            )
            val.grid(row=1, column=0, sticky="w", padx=12, pady=(2, 8))
            self._value_labels[key] = val

        # Baris output path + tombol buka lokasi
        output_row = ctk.CTkFrame(self, fg_color="transparent")
        output_row.grid(row=5, column=0, columnspan=2, sticky="ew", padx=18, pady=(8, 14))
        output_row.grid_columnconfigure(0, weight=1)

        self.output_label = ctk.CTkLabel(
            output_row,
            text="Lokasi output: -",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
            wraplength=580,
            justify="left",
        )
        self.output_label.grid(row=0, column=0, sticky="w")

        self.open_btn = ctk.CTkButton(
            output_row,
            text="Buka Lokasi",
            width=110,
            height=32,
            corner_radius=8,
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            command=self._open_output,
        )
        self.open_btn.grid(row=0, column=1, sticky="e", padx=(10, 0))
        self.open_btn.grid_remove()  # Sembunyikan sampai ada output

    def _open_output(self) -> None:
        if self._current_output_path:
            open_file_location(self._current_output_path)

    def reset(self) -> None:
        for val in self._value_labels.values():
            val.configure(text="-", text_color=PALETTE["text_primary"])
        self.output_label.configure(text="Lokasi output: -")
        self._current_output_path = ""
        self.open_btn.grid_remove()

    def update_stats(self, stats: CompressionStats, is_decompression: bool = False) -> None:
        name_display = stats.file_name
        if stats.file_count > 1:
            name_display = f"{stats.file_name} ({stats.file_count} file)"

        self._value_labels["file_name"].configure(text=name_display)
        self._value_labels["algorithm"].configure(text=stats.algorithm)
        self._value_labels["original_size"].configure(
            text=f"{format_size(stats.original_size)} ({stats.original_size:,} B)"
        )
        self._value_labels["compressed_size"].configure(
            text=f"{format_size(stats.compressed_size)} ({stats.compressed_size:,} B)"
        )
        self._value_labels["compression_ratio"].configure(
            text=f"{stats.compression_ratio:.2f}%"
        )

        saving_color = (
            PALETTE["success"]
            if stats.space_saving > 0
            else (PALETTE["warning"] if stats.space_saving == 0 else PALETTE["error"])
        )
        self._value_labels["space_saving"].configure(
            text=f"{stats.space_saving:.2f}%",
            text_color=saving_color,
        )

        if stats.elapsed_time < 1.0:
            time_str = f"{stats.elapsed_time * 1000:.1f} ms"
        else:
            time_str = f"{stats.elapsed_time:.3f} detik"
        self._value_labels["elapsed_time"].configure(text=time_str)

        status_color = PALETTE["success"] if "Berhasil" in stats.status else PALETTE["error"]
        self._value_labels["status"].configure(text=stats.status, text_color=status_color)

        prefix = "Lokasi hasil ekstraksi" if is_decompression else "Lokasi arsip tersimpan"
        self._current_output_path = stats.output_path or ""
        self.output_label.configure(text=f"{prefix}: {stats.output_path or '-'}")

        if self._current_output_path:
            self.open_btn.grid(row=0, column=1, sticky="e", padx=(10, 0))
        else:
            self.open_btn.grid_remove()
