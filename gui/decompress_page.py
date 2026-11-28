"""Halaman Dekompresi arsip `.kres` (mendukung file tunggal maupun folder)."""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Optional

import customtkinter as ctk

from core.archive_format import (
    MODE_FOLDER,
    MODE_SINGLE_FILE,
    KresArchiveInfo,
    inspect_archive,
)
from core.decompressor import decompress_archive
from gui.components import PALETTE, CardFrame, SectionHeader, StatsResultPanel
from utils.file_utils import format_size
from utils.history import HistoryManager
from utils.statistics import CompressionStats


class DecompressPage(ctk.CTkScrollableFrame):
    """Halaman untuk membuka arsip `.kres`, mendeteksi metadata, dan mendekompresi."""

    def __init__(self, master, history_manager: HistoryManager) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.selected_archive: Optional[Path] = None
        self.archive_info: Optional[KresArchiveInfo] = None
        self.is_running = False

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()

    def _build_ui(self) -> None:
        SectionHeader(
            self,
            title="Dekompres File & Arsip",
            subtitle="Deteksi otomatis metadata .kres, dekompresi lossless, dan verifikasi SHA-256",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        form_card = CardFrame(self)
        form_card.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        form_card.grid_columnconfigure(0, weight=1)

        # Pilih file arsip
        browse_row = ctk.CTkFrame(form_card, fg_color="transparent")
        browse_row.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 12))
        browse_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            browse_row,
            text="1. Pilih File Arsip (.kres)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        self.path_entry = ctk.CTkEntry(
            browse_row,
            placeholder_text="Belum ada arsip .kres dipilih...",
            height=38,
            corner_radius=8,
            fg_color=PALETTE["bg_card_alt"],
            border_color=PALETTE["border"],
            state="readonly",
        )
        self.path_entry.grid(row=1, column=0, sticky="ew", padx=(0, 10))

        self.browse_btn = ctk.CTkButton(
            browse_row,
            text="Browse Archive",
            width=140,
            height=38,
            corner_radius=8,
            fg_color=PALETTE["blue"],
            hover_color=PALETTE["blue_hover"],
            command=self._browse_archive,
        )
        self.browse_btn.grid(row=1, column=1)

        # Panel Informasi Metadata Arsip
        meta_box = ctk.CTkFrame(
            form_card,
            fg_color=PALETTE["bg_card_alt"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        meta_box.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 14))
        meta_box.grid_columnconfigure((0, 1, 2), weight=1)

        self.lbl_mode = self._make_meta_cell(meta_box, 0, 0, "Mode Arsip", "-")
        self.lbl_algo = self._make_meta_cell(meta_box, 0, 1, "Algoritma Terdeteksi", "-")
        self.lbl_version = self._make_meta_cell(meta_box, 0, 2, "Versi Format", "-")

        self.lbl_orig_name = self._make_meta_cell(meta_box, 1, 0, "Nama Asli", "-")
        self.lbl_orig_size = self._make_meta_cell(meta_box, 1, 1, "Ukuran Asli", "-")
        self.lbl_arc_size = self._make_meta_cell(meta_box, 1, 2, "Ukuran Arsip", "-")

        # Tombol Decompress & Progress
        action_row = ctk.CTkFrame(form_card, fg_color="transparent")
        action_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 16))
        action_row.grid_columnconfigure(0, weight=1)

        self.decompress_btn = ctk.CTkButton(
            action_row,
            text="Decompress Sekarang",
            height=42,
            corner_radius=10,
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color=PALETTE["blue"],
            hover_color=PALETTE["blue_hover"],
            command=self._start_decompress,
        )
        self.decompress_btn.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self.progress_bar = ctk.CTkProgressBar(
            action_row,
            height=10,
            corner_radius=5,
            progress_color=PALETTE["blue"],
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=1, column=0, sticky="ew")

        self.status_label = ctk.CTkLabel(
            action_row,
            text="Pilih arsip .kres untuk melihat metadata dan mendekompresi.",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.status_label.grid(row=2, column=0, sticky="w", pady=(6, 0))

        # Panel hasil dekompresi
        self.stats_panel = StatsResultPanel(self, heading="Status & Statistik Dekompresi")
        self.stats_panel.grid(row=2, column=0, sticky="ew")

    def _make_meta_cell(self, parent, row: int, col: int, title: str, initial: str) -> ctk.CTkLabel:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row, column=col, sticky="ew", padx=12, pady=8)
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

    def _browse_archive(self) -> None:
        if self.is_running:
            return
        file_path = filedialog.askopenfilename(
            title="Pilih Arsip .kres",
            filetypes=[("KompresKu Archive", "*.kres"), ("All Files", "*.*")],
        )
        if not file_path:
            return

        path = Path(file_path)
        try:
            info = inspect_archive(path)
        except Exception as exc:
            messagebox.showerror("Arsip Tidak Valid", f"Gagal membaca metadata arsip:\n{exc}")
            return

        self.selected_archive = path
        self.archive_info = info

        self.path_entry.configure(state="normal")
        self.path_entry.delete(0, "end")
        self.path_entry.insert(0, str(path))
        self.path_entry.configure(state="readonly")

        mode_str = (
            "File Tunggal"
            if info.mode == MODE_SINGLE_FILE
            else f"Folder ({info.file_count} file, {info.dir_count} subfolder)"
        )
        self.lbl_mode.configure(text=mode_str)
        self.lbl_algo.configure(text=info.algorithm_name)
        self.lbl_version.configure(text=f"v{info.version} (.kres)")
        self.lbl_orig_name.configure(text=info.display_name)
        self.lbl_orig_size.configure(text=f"{format_size(info.original_size)} ({info.original_size:,} B)")
        self.lbl_arc_size.configure(text=f"{format_size(info.archive_size)} ({info.archive_size:,} B)")

        self.progress_bar.set(0)
        self.status_label.configure(
            text=f"Arsip siap didekompresi ({info.algorithm_name}).",
            text_color=PALETTE["text_secondary"],
        )

    def _start_decompress(self) -> None:
        if self.is_running:
            return
        if self.selected_archive is None or self.archive_info is None:
            messagebox.showwarning("Peringatan", "Silakan pilih file arsip .kres terlebih dahulu.")
            return

        info = self.archive_info
        if info.mode == MODE_SINGLE_FILE:
            ext = info.original_ext
            filetypes = [("Original File", f"*{ext}"), ("All Files", "*.*")] if ext else [("All Files", "*.*")]
            output_target = filedialog.asksaveasfilename(
                title="Simpan File Hasil Dekompresi",
                initialdir=str(self.selected_archive.parent),
                initialfile=info.display_name,
                defaultextension=ext,
                filetypes=filetypes,
            )
        elif info.mode == MODE_FOLDER:
            output_target = filedialog.askdirectory(
                title="Pilih Folder Tujuan Ekstraksi",
                initialdir=str(self.selected_archive.parent),
            )
        else:
            messagebox.showerror("Error", "Mode arsip tidak dikenali.")
            return

        if not output_target:
            return

        self._set_busy(True)
        self.stats_panel.reset()
        src = self.selected_archive
        mode_label = "Dekompres File" if info.mode == MODE_SINGLE_FILE else "Dekompres Folder"

        def _worker() -> None:
            try:
                stats = decompress_archive(
                    src,
                    output_target,
                    progress_callback=lambda p, msg: self.after(0, self._on_progress, p, msg),
                )
                self.after(0, self._on_success, stats, mode_label)
            except Exception as exc:
                self.after(0, self._on_error, info.display_name, info.algorithm_name, mode_label, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.is_running = busy
        state = "disabled" if busy else "normal"
        self.browse_btn.configure(state=state)
        self.decompress_btn.configure(state=state)

    def _on_progress(self, value: float, message: str) -> None:
        self.progress_bar.set(value)
        self.status_label.configure(text=message, text_color=PALETTE["text_secondary"])

    def _on_success(self, stats: CompressionStats, mode_label: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(1.0)
        self.status_label.configure(
            text="Dekompresi berhasil dan checksum SHA-256 terverifikasi identik!",
            text_color=PALETTE["success"],
        )
        self.stats_panel.update_stats(stats, is_decompression=True)
        self.history_manager.add_entry(
            operation=mode_label,
            file_name=stats.file_name,
            algorithm=stats.algorithm,
            original_size=stats.original_size,
            result_size=stats.compressed_size,
            compression_ratio=stats.compression_ratio,
            space_saving=stats.space_saving,
            elapsed_time=stats.elapsed_time,
            status=stats.status,
        )

    def _on_error(self, file_name: str, algo: str, mode_label: str, error_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(0)
        self.status_label.configure(text=f"Gagal: {error_msg}", text_color=PALETTE["error"])
        self.history_manager.add_entry(
            operation=mode_label,
            file_name=file_name,
            algorithm=algo,
            original_size=0,
            result_size=0,
            compression_ratio=0.0,
            space_saving=0.0,
            elapsed_time=0.0,
            status="Gagal",
        )
        messagebox.showerror("Dekompresi Gagal", error_msg)
