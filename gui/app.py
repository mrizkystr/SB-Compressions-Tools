"""Jendela utama aplikasi desktop KompresKu."""

from __future__ import annotations

from typing import Dict

import customtkinter as ctk

from gui.components import PALETTE
from gui.compress_page import CompressPage
from gui.dashboard import DashboardPage
from gui.decompress_page import DecompressPage
from gui.folder_page import FolderCompressionPage
from gui.history_page import HistoryPage
from utils.history import HistoryManager


class KompresKuApp(ctk.CTk):
    """Aplikasi GUI KompresKu berbasis CustomTkinter."""

    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("KompresKu — File Compression Application")
        self.geometry("1120x720")
        self.minsize(920, 620)
        self.configure(fg_color=PALETTE["bg_main"])

        self.history_manager = HistoryManager()
        self.nav_buttons: Dict[str, ctk.CTkButton] = {}
        self.pages: Dict[str, ctk.CTkBaseClass] = {}
        self.active_page_key: str = ""

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_content()
        self.show_page("dashboard")

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(
            self,
            width=235,
            fg_color=PALETTE["bg_sidebar"],
            corner_radius=0,
            border_width=0,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(8, weight=1)

        # Brand Logo & Subtitle
        brand_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand_frame.grid(row=0, column=0, sticky="ew", padx=20, pady=(24, 22))

        logo_badge = ctk.CTkLabel(
            brand_frame,
            text="K",
            width=38,
            height=38,
            corner_radius=10,
            fg_color=PALETTE["accent"],
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=PALETTE["text_primary"],
        )
        logo_badge.pack(side="left", padx=(0, 12))

        title_col = ctk.CTkFrame(brand_frame, fg_color="transparent")
        title_col.pack(side="left", fill="x")

        ctk.CTkLabel(
            title_col,
            text="KompresKu",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_col,
            text="File Compression App",
            font=ctk.CTkFont(size=11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(anchor="w")

        # Pemisah halus
        ctk.CTkFrame(sidebar, height=1, fg_color=PALETTE["border"]).grid(
            row=1, column=0, sticky="ew", padx=18, pady=(0, 16)
        )

        # Navigasi Menu
        nav_items = [
            ("dashboard", "Dashboard"),
            ("compress", "Kompres File"),
            ("decompress", "Dekompresi"),
            ("folder", "Kompres Folder"),
            ("history", "Riwayat"),
        ]

        for idx, (key, label) in enumerate(nav_items, start=2):
            btn = ctk.CTkButton(
                sidebar,
                text=f"  {label}",
                height=42,
                corner_radius=10,
                anchor="w",
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color="transparent",
                hover_color=PALETTE["bg_card"],
                text_color=PALETTE["text_secondary"],
                command=lambda k=key: self.show_page(k),
            )
            btn.grid(row=idx, column=0, sticky="ew", padx=14, pady=4)
            self.nav_buttons[key] = btn

        # Footer Info Format & Algoritma
        footer = ctk.CTkFrame(
            sidebar,
            fg_color=PALETTE["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=PALETTE["border"],
        )
        footer.grid(row=9, column=0, sticky="ew", padx=14, pady=18)

        ctk.CTkLabel(
            footer,
            text="Format Arsip: .kres v1",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).pack(anchor="w", padx=12, pady=(10, 2))

        ctk.CTkLabel(
            footer,
            text="RLE • Huffman • LZ77\nVerifikasi Integritas SHA-256",
            font=ctk.CTkFont(size=10),
            text_color=PALETTE["text_secondary"],
            anchor="w",
            justify="left",
        ).pack(anchor="w", padx=12, pady=(0, 10))

    def _build_content(self) -> None:
        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.grid(row=0, column=1, sticky="nsew", padx=24, pady=22)
        self.content_area.grid_columnconfigure(0, weight=1)
        self.content_area.grid_rowconfigure(0, weight=1)

        self.pages["dashboard"] = DashboardPage(
            self.content_area,
            history_manager=self.history_manager,
            navigate_callback=self.show_page,
        )
        self.pages["compress"] = CompressPage(
            self.content_area,
            history_manager=self.history_manager,
        )
        self.pages["decompress"] = DecompressPage(
            self.content_area,
            history_manager=self.history_manager,
        )
        self.pages["folder"] = FolderCompressionPage(
            self.content_area,
            history_manager=self.history_manager,
        )
        self.pages["history"] = HistoryPage(
            self.content_area,
            history_manager=self.history_manager,
        )

        # Jangan grid semua halaman sekaligus; CTkScrollableFrame tidak
        # mendukung tkraise() karena komponen canvas internal-nya tidak
        # ikut naik z-order.  Cukup buat widget-nya tanpa menempatkannya;
        # show_page() akan meng-grid halaman aktif saja.

    def show_page(self, page_key: str) -> None:
        """Menampilkan halaman yang dipilih dan memperbarui highlight navigasi.

        Menggunakan grid/grid_remove alih-alih tkraise agar CTkScrollableFrame
        (yang membungkus canvas internal) benar-benar tersembunyi/ditampilkan.
        """
        if page_key not in self.pages:
            return
        self.active_page_key = page_key

        for key, btn in self.nav_buttons.items():
            if key == page_key:
                btn.configure(
                    fg_color=PALETTE["accent"],
                    hover_color=PALETTE["accent_hover"],
                    text_color=PALETTE["text_primary"],
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=PALETTE["bg_card"],
                    text_color=PALETTE["text_secondary"],
                )

        # Sembunyikan semua halaman terlebih dahulu, lalu tampilkan yang dipilih.
        for key, page in self.pages.items():
            if key != page_key:
                page.grid_remove()

        target_page = self.pages[page_key]
        if hasattr(target_page, "refresh"):
            target_page.refresh()  # type: ignore[attr-defined]
        target_page.grid(row=0, column=0, sticky="nsew")
