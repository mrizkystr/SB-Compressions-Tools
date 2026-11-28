"""Halaman Kompresi File Tunggal pada aplikasi KompresKu."""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Optional

import customtkinter as ctk

from core.compressor import compress_file
from gui.components import (
    ALGO_DESCRIPTIONS,
    ALGO_OPTIONS,
    PALETTE,
    CardFrame,
    SectionHeader,
    StatsResultPanel,
)
from utils.file_utils import format_size
from utils.history import HistoryManager
from utils.statistics import CompressionStats


class CompressPage(ctk.CTkScrollableFrame):
    """Halaman untuk memilih berkas, memilih algoritma, dan mengompres ke `.kres`."""

    def __init__(self, master, history_manager: HistoryManager) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.selected_file: Optional[Path] = None
        self.is_running = False

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()

    def _build_ui(self) -> None:
        SectionHeader(
            self,
            title="Kompres File",
            subtitle="Kompresi satu berkas teks atau biner menjadi arsip custom .kres",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        # Kartu pemilihan file & algoritma
        form_card = CardFrame(self)
        form_card.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        form_card.grid_columnconfigure(0, weight=1)

        # Baris Browse File
        file_row = ctk.CTkFrame(form_card, fg_color="transparent")
        file_row.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 10))
        file_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            file_row,
            text="1. Pilih Berkas Sumber",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", columnspan=2, pady=(0, 8))

        self.path_entry = ctk.CTkEntry(
            file_row,
            placeholder_text="Belum ada berkas dipilih...",
            height=38,
            corner_radius=8,
            fg_color=PALETTE["bg_card_alt"],
            border_color=PALETTE["border"],
            state="readonly",
        )
        self.path_entry.grid(row=1, column=0, sticky="ew", padx=(0, 10))

        self.browse_btn = ctk.CTkButton(
            file_row,
            text="Browse File",
            width=130,
            height=38,
            corner_radius=8,
            fg_color=PALETTE["blue"],
            hover_color=PALETTE["blue_hover"],
            command=self._browse_file,
        )
        self.browse_btn.grid(row=1, column=1)

        # Info file terpilih
        self.file_info_box = ctk.CTkFrame(
            form_card,
            fg_color=PALETTE["bg_card_alt"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        self.file_info_box.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 14))
        self.file_info_box.grid_columnconfigure((0, 1, 2), weight=1)

        self.lbl_name = self._make_info_cell(self.file_info_box, 0, "Nama Berkas", "-")
        self.lbl_ext = self._make_info_cell(self.file_info_box, 1, "Ekstensi", "-")
        self.lbl_size = self._make_info_cell(self.file_info_box, 2, "Ukuran Asli", "-")

        # Pemilihan Algoritma
        algo_row = ctk.CTkFrame(form_card, fg_color="transparent")
        algo_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))
        algo_row.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            algo_row,
            text="2. Pilih Algoritma Kompresi",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        self.algo_var = ctk.StringVar(value=ALGO_OPTIONS[0])
        self.algo_menu = ctk.CTkOptionMenu(
            algo_row,
            values=ALGO_OPTIONS,
            variable=self.algo_var,
            width=180,
            height=38,
            corner_radius=8,
            fg_color=PALETTE["bg_card_alt"],
            button_color=PALETTE["accent"],
            button_hover_color=PALETTE["accent_hover"],
            command=self._on_algo_changed,
        )
        self.algo_menu.grid(row=1, column=0, sticky="w", padx=(0, 14))

        self.algo_desc_label = ctk.CTkLabel(
            algo_row,
            text=ALGO_DESCRIPTIONS[ALGO_OPTIONS[0]],
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
            wraplength=520,
            justify="left",
        )
        self.algo_desc_label.grid(row=1, column=1, sticky="w")

        # Tombol Compress & Progress
        action_row = ctk.CTkFrame(form_card, fg_color="transparent")
        action_row.grid(row=3, column=0, sticky="ew", padx=18, pady=(0, 16))
        action_row.grid_columnconfigure(0, weight=1)

        self.compress_btn = ctk.CTkButton(
            action_row,
            text="Compress ke .kres",
            height=42,
            corner_radius=10,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            command=self._start_compress,
        )
        self.compress_btn.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self.progress_bar = ctk.CTkProgressBar(
            action_row,
            height=10,
            corner_radius=5,
            progress_color=PALETTE["accent"],
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=1, column=0, sticky="ew")

        self.status_label = ctk.CTkLabel(
            action_row,
            text="Siap mengompresi berkas.",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.status_label.grid(row=2, column=0, sticky="w", pady=(6, 0))

        # Panel Statistik Hasil
        self.stats_panel = StatsResultPanel(self, heading="Statistik Hasil Kompresi")
        self.stats_panel.grid(row=2, column=0, sticky="ew")

    def _make_info_cell(self, parent, col: int, title: str, initial: str) -> ctk.CTkLabel:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=0, column=col, sticky="ew", padx=12, pady=10)
        ctk.CTkLabel(
            frame,
            text=title,
            font=ctk.CTkFont(size=11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(anchor="w")
        val_lbl = ctk.CTkLabel(
            frame,
            text=initial,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        val_lbl.pack(anchor="w")
        return val_lbl

    def _on_algo_changed(self, algo_name: str) -> None:
        self.algo_desc_label.configure(text=ALGO_DESCRIPTIONS.get(algo_name, ""))

    def _browse_file(self) -> None:
        if self.is_running:
            return
        file_path = filedialog.askopenfilename(title="Pilih Berkas untuk Dikompres")
        if not file_path:
            return

        path = Path(file_path)
        if not path.exists() or not path.is_file():
            messagebox.showerror("Error", "Berkas yang dipilih tidak valid.")
            return

        self.selected_file = path
        self.path_entry.configure(state="normal")
        self.path_entry.delete(0, "end")
        self.path_entry.insert(0, str(path))
        self.path_entry.configure(state="readonly")

        size_bytes = path.stat().st_size
        self.lbl_name.configure(text=path.name)
        self.lbl_ext.configure(text=path.suffix if path.suffix else "(tanpa ekstensi)")
        self.lbl_size.configure(text=f"{format_size(size_bytes)} ({size_bytes:,} B)")
        self.progress_bar.set(0)
        self.status_label.configure(text="Berkas siap dikompresi.", text_color=PALETTE["text_secondary"])

    def _start_compress(self) -> None:
        if self.is_running:
            return
        if self.selected_file is None or not self.selected_file.exists():
            messagebox.showwarning("Peringatan", "Silakan pilih berkas terlebih dahulu.")
            return

        default_name = f"{self.selected_file.name}.kres"
        output_path = filedialog.asksaveasfilename(
            title="Simpan Arsip Terkompresi",
            initialdir=str(self.selected_file.parent),
            initialfile=default_name,
            defaultextension=".kres",
            filetypes=[("KompresKu Archive", "*.kres"), ("All Files", "*.*")],
        )
        if not output_path:
            return

        if Path(output_path).resolve() == self.selected_file.resolve():
            messagebox.showerror("Error", "Lokasi output tidak boleh menimpa berkas sumber.")
            return

        self._set_busy(True)
        self.stats_panel.reset()
        algo = self.algo_var.get()
        src = self.selected_file

        def _worker() -> None:
            try:
                stats = compress_file(
                    src,
                    output_path,
                    algorithm=algo,
                    progress_callback=lambda p, msg: self.after(0, self._on_progress, p, msg),
                )
                self.after(0, self._on_success, stats)
            except Exception as exc:
                self.after(0, self._on_error, src.name, algo, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.is_running = busy
        state = "disabled" if busy else "normal"
        self.browse_btn.configure(state=state)
        self.compress_btn.configure(state=state)
        self.algo_menu.configure(state=state)

    def _on_progress(self, value: float, message: str) -> None:
        self.progress_bar.set(value)
        self.status_label.configure(text=message, text_color=PALETTE["text_secondary"])

    def _on_success(self, stats: CompressionStats) -> None:
        self._set_busy(False)
        self.progress_bar.set(1.0)
        self.status_label.configure(
            text=f"Kompresi berhasil! Penghematan ruang: {stats.space_saving:.2f}%",
            text_color=PALETTE["success"],
        )
        self.stats_panel.update_stats(stats, is_decompression=False)
        self.history_manager.add_entry(
            operation="Kompres File",
            file_name=stats.file_name,
            algorithm=stats.algorithm,
            original_size=stats.original_size,
            result_size=stats.compressed_size,
            compression_ratio=stats.compression_ratio,
            space_saving=stats.space_saving,
            elapsed_time=stats.elapsed_time,
            status=stats.status,
        )

    def _on_error(self, file_name: str, algo: str, error_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(0)
        self.status_label.configure(text=f"Gagal: {error_msg}", text_color=PALETTE["error"])
        self.history_manager.add_entry(
            operation="Kompres File",
            file_name=file_name,
            algorithm=algo,
            original_size=0,
            result_size=0,
            compression_ratio=0.0,
            space_saving=0.0,
            elapsed_time=0.0,
            status="Gagal",
        )
        messagebox.showerror("Kompresi Gagal", error_msg)
