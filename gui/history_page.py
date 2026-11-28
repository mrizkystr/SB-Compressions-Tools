"""Halaman Riwayat Operasi Kompresi & Dekompresi pada KompresKu."""

from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

from gui.components import PALETTE, CardFrame, SectionHeader
from utils.file_utils import format_size
from utils.history import HistoryManager


class HistoryPage(ctk.CTkScrollableFrame):
    """Menampilkan tabel riwayat operasi kompresi dan dekompresi."""

    def __init__(self, master, history_manager: HistoryManager) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        top_bar.grid_columnconfigure(0, weight=1)

        SectionHeader(
            top_bar,
            title="Riwayat Operasi",
            subtitle="Catatan seluruh aktivitas kompresi dan dekompresi yang telah dijalankan",
        ).grid(row=0, column=0, sticky="w")

        btn_group = ctk.CTkFrame(top_bar, fg_color="transparent")
        btn_group.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            btn_group,
            text="Refresh",
            width=90,
            height=34,
            corner_radius=8,
            fg_color=PALETTE["bg_card"],
            border_width=1,
            border_color=PALETTE["border"],
            hover_color=PALETTE["bg_card_alt"],
            command=self.refresh,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_group,
            text="Hapus Riwayat",
            width=120,
            height=34,
            corner_radius=8,
            fg_color="#7F1D1D",
            hover_color=PALETTE["error"],
            command=self._clear_history,
        ).pack(side="left")

        self.table_card = CardFrame(self)
        self.table_card.grid(row=1, column=0, sticky="ew")
        self.table_card.grid_columnconfigure(0, weight=1)

        # Header kolom tabel
        headers = [
            ("Tanggal", 145),
            ("Operasi", 115),
            ("Nama File", 200),
            ("Algoritma", 85),
            ("Ukuran Asli", 95),
            ("Ukuran Hasil", 95),
            ("Status", 120),
        ]
        header_row = ctk.CTkFrame(self.table_card, fg_color=PALETTE["bg_card_alt"], corner_radius=8)
        header_row.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 6))
        for col, (text, min_w) in enumerate(headers):
            header_row.grid_columnconfigure(col, weight=1 if col == 2 else 0, minsize=min_w)
            ctk.CTkLabel(
                header_row,
                text=text,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=PALETTE["text_secondary"],
                anchor="w",
            ).grid(row=0, column=col, sticky="w", padx=10, pady=8)

        self.rows_container = ctk.CTkFrame(self.table_card, fg_color="transparent")
        self.rows_container.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 14))
        self.rows_container.grid_columnconfigure(0, weight=1)

    def refresh(self) -> None:
        """Memuat ulang daftar riwayat ke dalam tabel."""
        for child in self.rows_container.winfo_children():
            child.destroy()

        entries = self.history_manager.load_entries()
        if not entries:
            ctk.CTkLabel(
                self.rows_container,
                text="Belum ada riwayat operasi tersimpan.",
                font=ctk.CTkFont(size=13),
                text_color=PALETTE["text_muted"],
            ).grid(row=0, column=0, pady=24)
            return

        col_widths = [145, 115, 200, 85, 95, 95, 120]
        for idx, entry in enumerate(entries):
            row_bg = PALETTE["bg_card_alt"] if idx % 2 == 0 else "transparent"
            row = ctk.CTkFrame(self.rows_container, fg_color=row_bg, corner_radius=8)
            row.grid(row=idx, column=0, sticky="ew", pady=2)

            values = [
                entry.timestamp,
                entry.operation,
                entry.file_name,
                entry.algorithm,
                format_size(entry.original_size),
                format_size(entry.result_size),
                entry.status,
            ]
            for col, (val, min_w) in enumerate(zip(values, col_widths)):
                row.grid_columnconfigure(col, weight=1 if col == 2 else 0, minsize=min_w)
                color = PALETTE["text_primary"]
                if col == 6:
                    color = PALETTE["success"] if "Berhasil" in val else PALETTE["error"]
                elif col == 3:
                    color = PALETTE["accent"]

                ctk.CTkLabel(
                    row,
                    text=val,
                    font=ctk.CTkFont(size=12, weight="bold" if col in (2, 6) else "normal"),
                    text_color=color,
                    anchor="w",
                ).grid(row=0, column=col, sticky="w", padx=10, pady=8)

    def _clear_history(self) -> None:
        if not self.history_manager.load_entries():
            return
        if messagebox.askyesno("Konfirmasi", "Hapus seluruh riwayat operasi?"):
            self.history_manager.clear()
            self.refresh()
