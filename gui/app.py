"""Jendela utama aplikasi desktop KompresKu dengan struktur sidebar, topbar, dan navigasi modern."""

from __future__ import annotations

from typing import Dict, Tuple

import customtkinter as ctk

from gui.components import (
    PALETTE,
    RADIUS,
    ToastNotification,
    parse_clipboard_path,
    ui_font,
)
from gui.compress_page import CompressPage
from gui.dashboard import DashboardPage
from gui.decompress_page import DecompressPage
from gui.folder_page import FolderCompressionPage
from gui.history_page import HistoryPage
from gui.icons import get_icon
from utils.history import HistoryManager

NAV_ITEMS = [
    ("dashboard", "Ringkasan", "overview"),
    ("compress", "Kompres File", "compress"),
    ("decompress", "Ekstrak Arsip", "extract"),
    ("folder", "Kompres Folder", "folder"),
    ("history", "Aktivitas", "activity"),
]


class KompresKuApp(ctk.CTk):
    """Aplikasi desktop KompresKu berbasis CustomTkinter."""

    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self.title("KompresKu")
        self.geometry("1160x740")
        self.minsize(960, 620)
        self.configure(fg_color=PALETTE["bg_app"])

        self.history_manager = HistoryManager()
        self.nav_rows: Dict[str, Tuple[ctk.CTkFrame, ctk.CTkFrame, ctk.CTkButton]] = {}
        self.pages: Dict[str, ctk.CTkBaseClass] = {}
        self.active_page_key: str = ""
        self._is_closing: bool = False
        self._destroyed: bool = False

        # Grid utama: Sidebar | 1px divider | Main (Topbar + Content)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=0)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        ctk.CTkFrame(self, width=1, fg_color=PALETTE["border"], corner_radius=0).grid(
            row=0, column=1, sticky="ns"
        )
        self._build_main_area()

        self.toast = ToastNotification(self)
        self._bind_shortcuts()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show_page("dashboard")

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(
            self,
            width=228,
            fg_color=PALETTE["bg_sidebar"],
            corner_radius=0,
            border_width=0,
        )
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(7, weight=1)

        # Brand Logo & Version
        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=16, pady=(18, 14))
        brand.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            brand,
            text="",
            image=get_icon("logo", PALETTE["accent"], 24),
        ).grid(row=0, column=0, padx=(0, 10))

        ctk.CTkLabel(
            brand,
            text="KompresKu",
            font=ui_font(15, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=1, sticky="w")

        ver_pill = ctk.CTkFrame(brand, fg_color=PALETTE["bg_surface_alt"], corner_radius=RADIUS["sm"])
        ver_pill.grid(row=0, column=2, sticky="e")
        ctk.CTkLabel(
            ver_pill,
            text="v1.0",
            font=ui_font(10, "bold", mono=True),
            text_color=PALETTE["text_muted"],
        ).pack(padx=6, pady=1)

        ctk.CTkFrame(sidebar, height=1, fg_color=PALETTE["border"]).grid(
            row=1, column=0, sticky="ew", padx=14, pady=(0, 12)
        )

        # Navigation Items
        for idx, (key, label, icon_name) in enumerate(NAV_ITEMS, start=2):
            row_wrap = ctk.CTkFrame(sidebar, fg_color="transparent", corner_radius=RADIUS["md"], height=36)
            row_wrap.grid(row=idx, column=0, sticky="ew", padx=10, pady=2)
            row_wrap.grid_propagate(False)
            row_wrap.grid_columnconfigure(1, weight=1)

            indicator = ctk.CTkFrame(
                row_wrap,
                width=3,
                height=18,
                corner_radius=2,
                fg_color="transparent",
            )
            indicator.grid(row=0, column=0, padx=(4, 2), pady=9)

            btn = ctk.CTkButton(
                row_wrap,
                text=f" {label}",
                image=get_icon(icon_name, PALETTE["text_secondary"], 16),
                compound="left",
                height=34,
                corner_radius=RADIUS["md"],
                anchor="w",
                font=ui_font(13),
                fg_color="transparent",
                hover_color=PALETTE["bg_surface"],
                text_color=PALETTE["text_secondary"],
                command=lambda k=key: self.show_page(k),
            )
            btn.grid(row=0, column=1, sticky="ew", padx=(0, 4))
            self.nav_rows[key] = (row_wrap, indicator, btn)

        # Compact Technical Footer
        ctk.CTkFrame(sidebar, height=1, fg_color=PALETTE["border"]).grid(
            row=8, column=0, sticky="ew", padx=14, pady=(8, 0)
        )

        footer = ctk.CTkFrame(sidebar, fg_color="transparent")
        footer.grid(row=9, column=0, sticky="ew", padx=16, pady=(12, 16))

        ctk.CTkLabel(
            footer,
            text="Arsip .kres v1",
            font=ui_font(11, "bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(anchor="w")

        ctk.CTkLabel(
            footer,
            text="Huffman · LZ77 · RLE\nVerifikasi SHA-256",
            font=ui_font(10),
            text_color=PALETTE["text_muted"],
            anchor="w",
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

    def _build_main_area(self) -> None:
        main_shell = ctk.CTkFrame(self, fg_color=PALETTE["bg_app"], corner_radius=0)
        main_shell.grid(row=0, column=2, sticky="nsew")
        main_shell.grid_columnconfigure(0, weight=1)
        main_shell.grid_rowconfigure(2, weight=1)

        # Minimalist Topbar
        topbar = ctk.CTkFrame(main_shell, height=46, fg_color=PALETTE["bg_topbar"], corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        crumb_wrap = ctk.CTkFrame(topbar, fg_color="transparent")
        crumb_wrap.grid(row=0, column=0, sticky="w", padx=28, pady=10)

        ctk.CTkLabel(
            crumb_wrap,
            text="KompresKu",
            font=ui_font(12),
            text_color=PALETTE["text_muted"],
        ).pack(side="left")

        ctk.CTkLabel(
            crumb_wrap,
            text="",
            image=get_icon("chevron_right", PALETTE["text_muted"], 12),
        ).pack(side="left", padx=6)

        self.topbar_title = ctk.CTkLabel(
            crumb_wrap,
            text="Ringkasan",
            font=ui_font(13, "bold"),
            text_color=PALETTE["text_primary"],
        )
        self.topbar_title.pack(side="left")

        ctk.CTkLabel(
            topbar,
            text="Ctrl+1–5 Navigasi · Ctrl+O Pilih",
            font=ui_font(11, mono=True),
            text_color=PALETTE["text_muted"],
        ).grid(row=0, column=1, sticky="e", padx=28)

        ctk.CTkFrame(main_shell, height=1, fg_color=PALETTE["border"], corner_radius=0).grid(
            row=1, column=0, sticky="ew"
        )

        # Content Container
        self.content_area = ctk.CTkFrame(main_shell, fg_color="transparent")
        self.content_area.grid(row=2, column=0, sticky="nsew", padx=28, pady=20)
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
            notify_callback=self.show_toast,
        )
        self.pages["decompress"] = DecompressPage(
            self.content_area,
            history_manager=self.history_manager,
            notify_callback=self.show_toast,
        )
        self.pages["folder"] = FolderCompressionPage(
            self.content_area,
            history_manager=self.history_manager,
            notify_callback=self.show_toast,
        )
        self.pages["history"] = HistoryPage(
            self.content_area,
            history_manager=self.history_manager,
            notify_callback=self.show_toast,
        )

    def _bind_shortcuts(self) -> None:
        for idx, (key, _label, _icon) in enumerate(NAV_ITEMS, start=1):
            self.bind(f"<Control-Key-{idx}>", lambda _e, k=key: self.show_page(k))

        self.bind("<Control-o>", self._on_shortcut_open)
        self.bind("<Control-O>", self._on_shortcut_open)
        self.bind("<Control-v>", self._on_shortcut_paste)
        self.bind("<Control-V>", self._on_shortcut_paste)
        self.bind("<F5>", self._on_shortcut_refresh)

    def _on_shortcut_open(self, _event) -> None:
        page = self.pages.get(self.active_page_key)
        if page is not None and hasattr(page, "trigger_browse"):
            page.trigger_browse()  # type: ignore[attr-defined]

    def _on_shortcut_paste(self, _event) -> None:
        # Abaikan jika fokus sedang berada di input pencarian
        focused = self.focus_get()
        if focused is not None and "entry" in str(focused).lower():
            return
        try:
            raw = self.clipboard_get()
        except Exception:
            return
        path = parse_clipboard_path(raw)
        if path is None:
            return

        if self.active_page_key == "compress" and path.is_file():
            self.pages["compress"].load_file(path)  # type: ignore[attr-defined]
            self.show_toast(f"Berkas dimuat: {path.name}", "info")
        elif self.active_page_key == "decompress" and path.is_file():
            self.pages["decompress"].load_file(path)  # type: ignore[attr-defined]
            self.show_toast(f"Arsip dimuat: {path.name}", "info")
        elif self.active_page_key == "folder" and path.is_dir():
            self.pages["folder"].load_folder(path)  # type: ignore[attr-defined]
            self.show_toast(f"Folder dimuat: {path.name}", "info")

    def _on_shortcut_refresh(self, _event) -> None:
        page = self.pages.get(self.active_page_key)
        if page is not None and hasattr(page, "refresh"):
            page.refresh()  # type: ignore[attr-defined]
            self.show_toast("Tampilan diperbarui", "info")

    def show_toast(self, message: str, tone: str = "info") -> None:
        self.toast.show(message, tone=tone)

    def show_page(self, page_key: str) -> None:
        """Menampilkan halaman yang dipilih dan memperbarui highlight navigasi serta topbar."""
        if page_key not in self.pages:
            return
        self.active_page_key = page_key

        for key, label, icon_name in NAV_ITEMS:
            row_wrap, indicator, btn = self.nav_rows[key]
            if key == page_key:
                self.topbar_title.configure(text=label)
                row_wrap.configure(fg_color=PALETTE["bg_active_nav"])
                indicator.configure(fg_color=PALETTE["accent"])
                btn.configure(
                    fg_color="transparent",
                    hover_color=PALETTE["bg_active_nav"],
                    text_color=PALETTE["accent"],
                    font=ui_font(13, "bold"),
                    image=get_icon(icon_name, PALETTE["accent"], 16),
                )
            else:
                row_wrap.configure(fg_color="transparent")
                indicator.configure(fg_color="transparent")
                btn.configure(
                    fg_color="transparent",
                    hover_color=PALETTE["bg_hover"],
                    text_color=PALETTE["text_secondary"],
                    font=ui_font(13),
                    image=get_icon(icon_name, PALETTE["text_secondary"], 16),
                )

        for key, page in self.pages.items():
            if key != page_key:
                page.grid_remove()

        target_page = self.pages[page_key]
        if hasattr(target_page, "refresh"):
            target_page.refresh()  # type: ignore[attr-defined]
        target_page.grid(row=0, column=0, sticky="nsew")

    def _cancel_pending_after_callbacks(self) -> None:
        """Membatalkan seluruh callback after() yang masih terjadwal sebelum window dihancurkan."""
        if hasattr(self, "toast"):
            self.toast.hide()
        try:
            after_ids = self.tk.call("after", "info")
            for after_id in after_ids:
                try:
                    self.tk.call("after", "cancel", after_id)
                except Exception:
                    pass
        except Exception:
            pass

    def _on_close(self) -> None:
        """Handler penutupan jendela utama agar seluruh timer dan mainloop berhenti bersih."""
        if self._is_closing:
            return
        self._is_closing = True
        self._cancel_pending_after_callbacks()
        try:
            self.quit()
        except Exception:
            pass
        self.destroy()

    def destroy(self) -> None:
        """Menghancurkan root window sekali saja setelah membatalkan seluruh callback after()."""
        if self._destroyed:
            return
        self._is_closing = True
        self._destroyed = True
        self._cancel_pending_after_callbacks()
        super().destroy()
