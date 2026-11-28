"""Halaman Dashboard utama KompresKu."""

from __future__ import annotations

from typing import Callable

import customtkinter as ctk

from gui.components import PALETTE, CardFrame, SectionHeader, StatCard
from utils.file_utils import format_size
from utils.history import HistoryManager


class DashboardPage(ctk.CTkScrollableFrame):
    """Dashboard ringkasan statistik, pintasan cepat, dan aktivitas kompresi terbaru."""

    def __init__(
        self,
        master,
        history_manager: HistoryManager,
        navigate_callback: Callable[[str], None],
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.navigate_callback = navigate_callback

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = SectionHeader(
            self,
            title="KompresKu",
            subtitle="File Compression Application — Kompresi Berkas & Folder Mandiri (.kres)",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 18))

        # Baris 1: 5 Kartu KPI Statistik
        cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        cards_frame.grid(row=1, column=0, sticky="ew", pady=(0, 18))
        cards_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1, uniform="kpi")

        self.card_compressed = StatCard(
            cards_frame,
            title="FILE DIKOMPRESI",
            initial_value="0",
            subtitle="Total file berhasil dikompresi",
            accent_color=PALETTE["accent"],
        )
        self.card_compressed.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.card_decompressed = StatCard(
            cards_frame,
            title="FILE DIDEKOMPRESI",
            initial_value="0",
            subtitle="Total file berhasil didekompresi",
            accent_color=PALETTE["blue"],
        )
        self.card_decompressed.grid(row=0, column=1, sticky="ew", padx=6)

        self.card_saved = StatCard(
            cards_frame,
            title="RUANG DIHEMAT",
            initial_value="0 B",
            subtitle="Total penghematan aktual",
            accent_color=PALETTE["success"],
        )
        self.card_saved.grid(row=0, column=2, sticky="ew", padx=6)

        self.card_success = StatCard(
            cards_frame,
            title="BERHASIL / GAGAL",
            initial_value="0 / 0",
            subtitle="Operasi berhasil vs gagal",
            accent_color=PALETTE["warning"],
        )
        self.card_success.grid(row=0, column=3, sticky="ew", padx=6)

        self.card_top_algo = StatCard(
            cards_frame,
            title="ALGORITMA POPULER",
            initial_value="-",
            subtitle="Paling sering digunakan",
            accent_color=PALETTE["accent"],
        )
        self.card_top_algo.grid(row=0, column=4, sticky="ew", padx=(6, 0))

        # Baris 2: Aksi Cepat
        actions_card = CardFrame(self)
        actions_card.grid(row=2, column=0, sticky="ew", pady=(0, 18))
        actions_card.grid_columnconfigure((0, 1, 2), weight=1, uniform="actions")

        ctk.CTkLabel(
            actions_card,
            text="Aksi Cepat",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=18, pady=(14, 10))

        btn_specs = [
            (
                "Kompres File",
                "Pilih 1 berkas & kompres ke .kres",
                PALETTE["accent"],
                PALETTE["accent_hover"],
                "compress",
            ),
            (
                "Dekompres Arsip",
                "Ekstrak arsip .kres ke berkas asli",
                PALETTE["blue"],
                PALETTE["blue_hover"],
                "decompress",
            ),
            (
                "Kompres Folder",
                "Arsipkan banyak file & subfolder",
                PALETTE["bg_card_alt"],
                PALETTE["border"],
                "folder",
            ),
        ]

        for col, (label, desc, color, hover, target) in enumerate(btn_specs):
            box = ctk.CTkFrame(
                actions_card,
                fg_color=PALETTE["bg_card_alt"],
                corner_radius=12,
                border_width=1,
                border_color=PALETTE["border"],
            )
            box.grid(
                row=1,
                column=col,
                sticky="ew",
                padx=(16, 6) if col == 0 else ((6, 16) if col == 2 else 6),
                pady=(0, 16),
            )
            box.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                box,
                text=label,
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=PALETTE["text_primary"],
                anchor="w",
            ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 2))

            ctk.CTkLabel(
                box,
                text=desc,
                font=ctk.CTkFont(size=12),
                text_color=PALETTE["text_secondary"],
                anchor="w",
                wraplength=220,
                justify="left",
            ).grid(row=1, column=0, sticky="w", padx=14, pady=(0, 10))

            ctk.CTkButton(
                box,
                text="Buka Menu →",
                height=34,
                corner_radius=8,
                fg_color=color if color != PALETTE["bg_card_alt"] else PALETTE["accent"],
                hover_color=hover if color != PALETTE["bg_card_alt"] else PALETTE["accent_hover"],
                command=lambda t=target: self.navigate_callback(t),
            ).grid(row=2, column=0, sticky="ew", padx=14, pady=(0, 14))

        # Baris 3: Aktivitas Kompresi Terbaru
        self.activity_card = CardFrame(self)
        self.activity_card.grid(row=3, column=0, sticky="ew")
        self.activity_card.grid_columnconfigure(0, weight=1)

        top_row = ctk.CTkFrame(self.activity_card, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 10))
        top_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            top_row,
            text="Aktivitas Kompresi Terbaru",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            top_row,
            text="Lihat Semua Riwayat",
            width=140,
            height=30,
            corner_radius=8,
            fg_color="transparent",
            border_width=1,
            border_color=PALETTE["border"],
            hover_color=PALETTE["bg_card_alt"],
            command=lambda: self.navigate_callback("history"),
        ).grid(row=0, column=1, sticky="e")

        self.activity_list_frame = ctk.CTkFrame(self.activity_card, fg_color="transparent")
        self.activity_list_frame.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 16))
        self.activity_list_frame.grid_columnconfigure(0, weight=1)

    def refresh(self) -> None:
        """Memperbarui kartu KPI dan daftar aktivitas dari HistoryManager."""
        summary = self.history_manager.get_summary()
        self.card_compressed.set_value(
            str(summary["total_compressions"]),
            f"dari {summary['total_operations']} total operasi",
        )
        self.card_decompressed.set_value(
            str(summary["total_decompressions"]),
        )
        self.card_saved.set_value(format_size(summary["total_saved_bytes"]))
        self.card_success.set_value(
            f"{summary['success_count']} / {summary['fail_count']}",
        )
        self.card_top_algo.set_value(summary["top_algorithm"])

        for child in self.activity_list_frame.winfo_children():
            child.destroy()

        entries = self.history_manager.load_entries()[:6]
        if not entries:
            ctk.CTkLabel(
                self.activity_list_frame,
                text="Belum ada aktivitas. Mulai kompres atau dekompres berkas melalui menu di samping.",
                font=ctk.CTkFont(size=13),
                text_color=PALETTE["text_muted"],
                anchor="w",
            ).grid(row=0, column=0, sticky="w", pady=12)
            return

        for idx, entry in enumerate(entries):
            row_frame = ctk.CTkFrame(
                self.activity_list_frame,
                fg_color=PALETTE["bg_card_alt"],
                corner_radius=10,
                border_width=1,
                border_color=PALETTE["border"],
            )
            row_frame.grid(row=idx, column=0, sticky="ew", pady=4)
            row_frame.grid_columnconfigure(1, weight=1)

            op_color = PALETTE["accent"] if "Kompres" in entry.operation else PALETTE["blue"]
            badge = ctk.CTkLabel(
                row_frame,
                text=entry.operation,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=PALETTE["text_primary"],
                fg_color=op_color,
                corner_radius=6,
                width=110,
                height=26,
            )
            badge.grid(row=0, column=0, padx=(12, 10), pady=10)

            info_text = (
                f"{entry.file_name}  •  {entry.algorithm}  •  "
                f"{format_size(entry.original_size)} → {format_size(entry.result_size)}"
            )
            ctk.CTkLabel(
                row_frame,
                text=info_text,
                font=ctk.CTkFont(size=13),
                text_color=PALETTE["text_primary"],
                anchor="w",
            ).grid(row=0, column=1, sticky="w", padx=4)

            status_color = PALETTE["success"] if "Berhasil" in entry.status else PALETTE["error"]
            ctk.CTkLabel(
                row_frame,
                text=f"{entry.space_saving:.1f}% hemat  •  {entry.timestamp}",
                font=ctk.CTkFont(size=12),
                text_color=status_color,
                anchor="e",
            ).grid(row=0, column=2, sticky="e", padx=12)
