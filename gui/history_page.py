"""Halaman Aktivitas / Riwayat operasi kompresi dan ekstraksi KompresKu."""

from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from gui.components import (
    PALETTE,
    RADIUS,
    ConfirmModal,
    SectionHeader,
    StatusBadge,
    SurfacePanel,
    ui_font,
)
from gui.icons import get_icon, icon_for_filename
from utils.file_utils import format_size
from utils.history import HistoryManager


class HistoryPage(ctk.CTkScrollableFrame):
    """Log aktivitas profesional dengan pencarian, filter operasi, pengurutan, dan modal konfirmasi."""

    FILTER_OPTIONS = ["Semua", "Kompres File", "Kompres Folder", "Dekompres"]

    def __init__(
        self,
        master,
        history_manager: HistoryManager,
        notify_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.notify_callback = notify_callback
        self._sort_desc = True

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        # Top Header + Action Buttons
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        top_bar.grid_columnconfigure(0, weight=1)

        SectionHeader(
            top_bar,
            title="Aktivitas",
            subtitle="Log seluruh operasi kompresi dan ekstraksi beserta metrik hasilnya.",
        ).grid(row=0, column=0, sticky="w")

        btn_group = ctk.CTkFrame(top_bar, fg_color="transparent")
        btn_group.grid(row=0, column=1, sticky="e")

        ctk.CTkButton(
            btn_group,
            text="Segarkan",
            image=get_icon("refresh", PALETTE["text_primary"], 14),
            compound="left",
            width=102,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self._manual_refresh,
        ).pack(side="left", padx=(0, 8))

        self.clear_btn = ctk.CTkButton(
            btn_group,
            text="Hapus Riwayat",
            image=get_icon("trash", PALETTE["error"], 14),
            compound="left",
            width=126,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["error_bg"],
            hover_color="#3B1A1D",
            border_width=1,
            border_color="#4C1D22",
            text_color=PALETTE["error"],
            command=self._clear_history,
        )
        self.clear_btn.pack(side="left")

        # Filter & Search Toolbar
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        toolbar.grid_columnconfigure(0, weight=1)

        search_box = SurfacePanel(toolbar, fg_color=PALETTE["bg_surface"], corner_radius=RADIUS["md"])
        search_box.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        search_box.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            search_box,
            text="",
            image=get_icon("search", PALETTE["text_muted"], 14),
        ).grid(row=0, column=0, padx=(10, 6), pady=6)

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        self.search_entry = ctk.CTkEntry(
            search_box,
            textvariable=self.search_var,
            placeholder_text="Cari nama berkas atau algoritma…",
            height=30,
            border_width=0,
            fg_color="transparent",
            font=ui_font(12),
            text_color=PALETTE["text_primary"],
            placeholder_text_color=PALETTE["text_muted"],
        )
        self.search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        self.filter_var = ctk.StringVar(value=self.FILTER_OPTIONS[0])
        self.filter_menu = ctk.CTkOptionMenu(
            toolbar,
            values=self.FILTER_OPTIONS,
            variable=self.filter_var,
            width=148,
            height=34,
            corner_radius=RADIUS["md"],
            font=ui_font(12),
            fg_color=PALETTE["bg_surface"],
            button_color=PALETTE["bg_surface_alt"],
            button_hover_color=PALETTE["bg_hover"],
            dropdown_fg_color=PALETTE["bg_surface_alt"],
            dropdown_hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_primary"],
            command=lambda _v: self.refresh(),
        )
        self.filter_menu.grid(row=0, column=1, padx=(0, 8))

        self.sort_btn = ctk.CTkButton(
            toolbar,
            text="Urut: Terbaru",
            width=112,
            height=34,
            corner_radius=RADIUS["md"],
            font=ui_font(12),
            fg_color=PALETTE["bg_surface"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_secondary"],
            command=self._toggle_sort,
        )
        self.sort_btn.grid(row=0, column=2)

        # Compact Table Panel
        self.table_panel = SurfacePanel(self)
        self.table_panel.grid(row=2, column=0, sticky="ew")
        self.table_panel.grid_columnconfigure(0, weight=1)

        thead = ctk.CTkFrame(self.table_panel, fg_color=PALETTE["bg_surface_alt"], corner_radius=0, height=32)
        thead.grid(row=0, column=0, sticky="ew", padx=1, pady=(1, 0))
        thead.grid_propagate(False)

        self._col_specs = [
            ("WAKTU", 136, 0),
            ("OPERASI", 130, 0),
            ("BERKAS", 200, 1),
            ("ALGORITMA", 84, 0),
            ("ASLI", 84, 0),
            ("HASIL", 84, 0),
            ("STATUS", 92, 0),
        ]
        for idx, (label, min_w, weight) in enumerate(self._col_specs):
            thead.grid_columnconfigure(idx, weight=weight, minsize=min_w)
            ctk.CTkLabel(
                thead,
                text=label,
                font=ui_font(10, "bold"),
                text_color=PALETTE["text_muted"],
                anchor="w",
            ).grid(row=0, column=idx, sticky="w", padx=12, pady=6)

        ctk.CTkFrame(self.table_panel, height=1, fg_color=PALETTE["border"]).grid(
            row=1, column=0, sticky="ew"
        )

        self.rows_container = ctk.CTkFrame(self.table_panel, fg_color="transparent")
        self.rows_container.grid(row=2, column=0, sticky="ew", padx=1, pady=(0, 1))
        self.rows_container.grid_columnconfigure(0, weight=1)

    def _toggle_sort(self) -> None:
        self._sort_desc = not self._sort_desc
        self.sort_btn.configure(text="Urut: Terbaru" if self._sort_desc else "Urut: Terlama")
        self.refresh()

    def _manual_refresh(self) -> None:
        self.refresh()
        if self.notify_callback:
            self.notify_callback("Riwayat aktivitas diperbarui", "info")

    def refresh(self) -> None:
        """Memuat ulang, memfilter, dan menampilkan log aktivitas."""
        for child in self.rows_container.winfo_children():
            child.destroy()

        all_entries = self.history_manager.load_entries()
        self.clear_btn.configure(state="normal" if all_entries else "disabled")

        query = self.search_var.get().strip().lower()
        op_filter = self.filter_var.get()

        filtered = []
        for entry in all_entries:
            if op_filter == "Kompres File" and entry.operation != "Kompres File":
                continue
            elif op_filter == "Kompres Folder" and entry.operation != "Kompres Folder":
                continue
            elif op_filter == "Dekompres" and not entry.operation.startswith("Dekompres"):
                continue

            if query:
                haystack = f"{entry.file_name} {entry.algorithm} {entry.operation}".lower()
                if query not in haystack:
                    continue
            filtered.append(entry)

        if not self._sort_desc:
            filtered.reverse()

        if not filtered:
            empty = ctk.CTkFrame(self.rows_container, fg_color="transparent")
            empty.grid(row=0, column=0, sticky="ew", pady=42)

            ctk.CTkLabel(
                empty,
                text="",
                image=get_icon("activity", PALETTE["text_muted"], 22),
            ).pack(pady=(0, 8))

            msg = (
                "Belum ada aktivitas operasi yang tercatat."
                if not all_entries
                else "Tidak ada aktivitas yang cocok dengan pencarian atau filter."
            )
            ctk.CTkLabel(
                empty,
                text=msg,
                font=ui_font(13, "bold"),
                text_color=PALETTE["text_secondary"],
            ).pack()
            return

        for idx, entry in enumerate(filtered):
            row = ctk.CTkFrame(self.rows_container, fg_color="transparent", corner_radius=0)
            row.grid(row=idx * 2, column=0, sticky="ew")
            for c_idx, (_, min_w, weight) in enumerate(self._col_specs):
                row.grid_columnconfigure(c_idx, weight=weight, minsize=min_w)

            # Subtle hover state on row
            row.bind("<Enter>", lambda _e, r=row: r.configure(fg_color=PALETTE["bg_surface_alt"]))
            row.bind("<Leave>", lambda _e, r=row: r.configure(fg_color="transparent"))

            ctk.CTkLabel(
                row,
                text=entry.timestamp,
                font=ui_font(11, mono=True),
                text_color=PALETTE["text_muted"],
                anchor="w",
            ).grid(row=0, column=0, sticky="w", padx=12, pady=9)

            is_comp = "Kompres" in entry.operation
            op_cell = ctk.CTkFrame(row, fg_color="transparent")
            op_cell.grid(row=0, column=1, sticky="w", padx=12, pady=9)
            ctk.CTkLabel(
                op_cell,
                text="",
                image=get_icon(
                    "compress" if is_comp else "extract",
                    PALETTE["accent"] if is_comp else PALETTE["info"],
                    14,
                ),
            ).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(
                op_cell,
                text=entry.operation,
                font=ui_font(12),
                text_color=PALETTE["text_primary"],
            ).pack(side="left")

            fname = entry.file_name
            if len(fname) > 36:
                fname = fname[:33] + "…"
            file_cell = ctk.CTkFrame(row, fg_color="transparent")
            file_cell.grid(row=0, column=2, sticky="w", padx=12, pady=9)
            ctk.CTkLabel(
                file_cell,
                text="",
                image=get_icon(icon_for_filename(entry.file_name), PALETTE["text_secondary"], 14),
            ).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(
                file_cell,
                text=fname,
                font=ui_font(12, "bold"),
                text_color=PALETTE["text_primary"],
                anchor="w",
            ).pack(side="left")

            ctk.CTkLabel(
                row,
                text=entry.algorithm or "—",
                font=ui_font(12, mono=True),
                text_color=PALETTE["text_secondary"],
                anchor="w",
            ).grid(row=0, column=3, sticky="w", padx=12)

            ctk.CTkLabel(
                row,
                text=format_size(entry.original_size),
                font=ui_font(12, mono=True),
                text_color=PALETTE["text_secondary"],
                anchor="w",
            ).grid(row=0, column=4, sticky="w", padx=12)

            ctk.CTkLabel(
                row,
                text=format_size(entry.result_size),
                font=ui_font(12, mono=True),
                text_color=PALETTE["text_primary"],
                anchor="w",
            ).grid(row=0, column=5, sticky="w", padx=12)

            ok = "Berhasil" in entry.status
            StatusBadge(
                row,
                text="Berhasil" if ok else "Gagal",
                tone="success" if ok else "error",
            ).grid(row=0, column=6, sticky="w", padx=12)

            if idx < len(filtered) - 1:
                ctk.CTkFrame(self.rows_container, height=1, fg_color=PALETTE["border"]).grid(
                    row=idx * 2 + 1, column=0, sticky="ew"
                )

    def _clear_history(self) -> None:
        if not self.history_manager.load_entries():
            return

        def _do_clear() -> None:
            self.history_manager.clear()
            self.refresh()
            if self.notify_callback:
                self.notify_callback("Seluruh riwayat aktivitas telah dihapus", "info")

        ConfirmModal(
            self,
            title="Hapus Riwayat Aktivitas",
            message="Tindakan ini akan menghapus seluruh catatan operasi kompresi dan ekstraksi dari perangkat ini.",
            confirm_text="Hapus Semua",
            cancel_text="Batal",
            danger=True,
            on_confirm=_do_clear,
        )
