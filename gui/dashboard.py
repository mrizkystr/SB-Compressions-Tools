"""Halaman Ringkasan (Overview) aplikasi desktop KompresKu."""

from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from gui.components import (
    PALETTE,
    RADIUS,
    SectionHeader,
    StatusBadge,
    SurfacePanel,
    ui_font,
)
from gui.icons import get_icon, icon_for_filename
from utils.file_utils import format_size
from utils.history import HistoryManager


class DashboardPage(ctk.CTkScrollableFrame):
    """Ringkasan utilitas: metrik terpadu, pintasan cepat, dan log aktivitas terbaru."""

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
        SectionHeader(
            self,
            title="Ringkasan",
            subtitle="Ikhtisar operasi kompresi, ruang yang dihemat, dan aktivitas terbaru.",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        # 1. Unified Metrics Strip (1 panel, 4 kolom dipisah hairline vertikal)
        metrics_panel = SurfacePanel(self)
        metrics_panel.grid(row=1, column=0, sticky="ew", pady=(0, 18))
        metrics_panel.grid_columnconfigure((0, 2, 4, 6), weight=1, uniform="metric_col")
        metrics_panel.grid_columnconfigure((1, 3, 5), weight=0)

        self._m_ops_val, self._m_ops_sub = self._make_metric_col(
            metrics_panel, 0, "TOTAL OPERASI", "0", "0 kompres · 0 ekstrak"
        )
        self._make_v_divider(metrics_panel, 1)

        self._m_saved_val, self._m_saved_sub = self._make_metric_col(
            metrics_panel, 2, "RUANG DIHEMAT", "0 B", "Rata-rata 0.0%", value_color=PALETTE["success"]
        )
        self._make_v_divider(metrics_panel, 3)

        self._m_rate_val, self._m_rate_sub = self._make_metric_col(
            metrics_panel, 4, "KEBERHASILAN", "0 / 0", "Algoritma utama: —"
        )
        self._make_v_divider(metrics_panel, 5)

        self._m_last_val, self._m_last_sub = self._make_metric_col(
            metrics_panel, 6, "BERKAS TERAKHIR", "—", "Belum ada operasi", mono_value=False
        )

        # 2. Aksi Cepat (3 tile compact horizontal)
        ctk.CTkLabel(
            self,
            text="Aksi Cepat",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(0, 8))

        actions_row = ctk.CTkFrame(self, fg_color="transparent")
        actions_row.grid(row=3, column=0, sticky="ew", pady=(0, 20))
        actions_row.grid_columnconfigure((0, 1, 2), weight=1, uniform="quick_act")

        action_specs = [
            ("compress", "compress", "Kompres File", "Kompres berkas tunggal ke .kres"),
            ("extract", "decompress", "Ekstrak Arsip", "Buka & verifikasi arsip .kres"),
            ("folder", "folder", "Kompres Folder", "Arsipkan direktori & subfolder"),
        ]

        for col, (icon_name, target, title, desc) in enumerate(action_specs):
            tile = self._make_quick_action_tile(actions_row, icon_name, title, desc, target)
            pad_l = 0 if col == 0 else 6
            pad_r = 0 if col == 2 else 6
            tile.grid(row=0, column=col, sticky="ew", padx=(pad_l, pad_r))

        # 3. Aktivitas Terbaru (Tabel compact dalam 1 panel)
        act_header = ctk.CTkFrame(self, fg_color="transparent")
        act_header.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        act_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            act_header,
            text="Aktivitas Terbaru",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            act_header,
            text="Lihat Semua",
            image=get_icon("chevron_right", PALETTE["text_secondary"], 13),
            compound="right",
            width=96,
            height=26,
            corner_radius=RADIUS["sm"],
            font=ui_font(12),
            fg_color="transparent",
            hover_color=PALETTE["bg_surface"],
            text_color=PALETTE["text_secondary"],
            command=lambda: self.navigate_callback("history"),
        ).grid(row=0, column=1, sticky="e")

        self.activity_panel = SurfacePanel(self)
        self.activity_panel.grid(row=5, column=0, sticky="ew")
        self.activity_panel.grid_columnconfigure(0, weight=1)

        # Header kolom tabel
        thead = ctk.CTkFrame(self.activity_panel, fg_color=PALETTE["bg_surface_alt"], corner_radius=0, height=32)
        thead.grid(row=0, column=0, sticky="ew", padx=1, pady=(1, 0))
        thead.grid_propagate(False)

        cols = [
            ("OPERASI", 125, 0),
            ("BERKAS", 210, 1),
            ("ALGORITMA", 85, 0),
            ("PENGHEMATAN", 95, 0),
            ("STATUS", 95, 0),
            ("WAKTU", 130, 0),
        ]
        for idx, (label, min_w, weight) in enumerate(cols):
            thead.grid_columnconfigure(idx, weight=weight, minsize=min_w)
            ctk.CTkLabel(
                thead,
                text=label,
                font=ui_font(10, "bold"),
                text_color=PALETTE["text_muted"],
                anchor="w",
            ).grid(row=0, column=idx, sticky="w", padx=12, pady=6)

        ctk.CTkFrame(self.activity_panel, height=1, fg_color=PALETTE["border"]).grid(
            row=1, column=0, sticky="ew"
        )

        self.activity_rows = ctk.CTkFrame(self.activity_panel, fg_color="transparent")
        self.activity_rows.grid(row=2, column=0, sticky="ew", padx=1, pady=(0, 1))
        self.activity_rows.grid_columnconfigure(0, weight=1)

    def _make_v_divider(self, parent, col: int) -> None:
        ctk.CTkFrame(parent, width=1, fg_color=PALETTE["border"]).grid(
            row=0, column=col, sticky="ns", pady=12
        )

    def _make_metric_col(
        self,
        parent,
        col: int,
        label: str,
        value: str,
        sub: str,
        value_color: Optional[str] = None,
        mono_value: bool = True,
    ) -> tuple[ctk.CTkLabel, ctk.CTkLabel]:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=0, column=col, sticky="ew", padx=16, pady=14)
        box.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            box,
            text=label,
            font=ui_font(10, "bold"),
            text_color=PALETTE["text_muted"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        val_lbl = ctk.CTkLabel(
            box,
            text=value,
            font=ui_font(18, "bold", mono=mono_value),
            text_color=value_color or PALETTE["text_primary"],
            anchor="w",
        )
        val_lbl.grid(row=1, column=0, sticky="w", pady=(4, 2))

        sub_lbl = ctk.CTkLabel(
            box,
            text=sub,
            font=ui_font(11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        sub_lbl.grid(row=2, column=0, sticky="w")
        return val_lbl, sub_lbl

    def _make_quick_action_tile(
        self,
        parent,
        icon_name: str,
        title: str,
        desc: str,
        target: str,
    ) -> SurfacePanel:
        tile = SurfacePanel(parent, corner_radius=RADIUS["lg"])
        tile.grid_columnconfigure(1, weight=1)

        icon_box = ctk.CTkFrame(
            tile,
            width=34,
            height=34,
            corner_radius=RADIUS["md"],
            fg_color=PALETTE["accent_muted"],
        )
        icon_box.grid(row=0, column=0, rowspan=2, padx=(14, 12), pady=14)
        icon_box.grid_propagate(False)
        ctk.CTkLabel(
            icon_box,
            text="",
            image=get_icon(icon_name, PALETTE["accent"], 16),
        ).place(relx=0.5, rely=0.5, anchor="center")

        title_lbl = ctk.CTkLabel(
            tile,
            text=title,
            font=ui_font(13, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        title_lbl.grid(row=0, column=1, sticky="sw", pady=(12, 0))

        desc_lbl = ctk.CTkLabel(
            tile,
            text=desc,
            font=ui_font(11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        desc_lbl.grid(row=1, column=1, sticky="nw", pady=(1, 12))

        arrow_lbl = ctk.CTkLabel(
            tile,
            text="",
            image=get_icon("chevron_right", PALETTE["text_muted"], 14),
        )
        arrow_lbl.grid(row=0, column=2, rowspan=2, padx=(6, 14))

        def _on_enter(_e) -> None:
            tile.configure(fg_color=PALETTE["bg_surface_alt"], border_color=PALETTE["border_hover"])

        def _on_leave(_e) -> None:
            tile.configure(fg_color=PALETTE["bg_surface"], border_color=PALETTE["border"])

        def _on_click(_e) -> None:
            self.navigate_callback(target)

        for widget in (tile, icon_box, title_lbl, desc_lbl, arrow_lbl):
            widget.configure(cursor="hand2")
            widget.bind("<Enter>", _on_enter)
            widget.bind("<Leave>", _on_leave)
            widget.bind("<Button-1>", _on_click)

        return tile

    def refresh(self) -> None:
        """Memperbarui metrik ringkasan dan tabel aktivitas terbaru."""
        summary = self.history_manager.get_summary()
        entries = self.history_manager.load_entries()

        self._m_ops_val.configure(text=str(summary["total_operations"]))
        self._m_ops_sub.configure(
            text=f"{summary['total_compressions']} kompres · {summary['total_decompressions']} ekstrak"
        )

        self._m_saved_val.configure(text=format_size(summary["total_saved_bytes"]))
        self._m_saved_sub.configure(text=f"Rata-rata {summary['avg_space_saving']:.1f}% penghematan")

        self._m_rate_val.configure(text=f"{summary['success_count']} / {summary['total_operations']}")
        self._m_rate_sub.configure(text=f"Algoritma utama: {summary['top_algorithm']}")

        if entries:
            latest = entries[0]
            fname = latest.file_name
            if len(fname) > 20:
                fname = fname[:17] + "…"
            self._m_last_val.configure(text=fname)
            self._m_last_sub.configure(text=f"{latest.operation} · {latest.algorithm}")
        else:
            self._m_last_val.configure(text="—")
            self._m_last_sub.configure(text="Belum ada operasi")

        for child in self.activity_rows.winfo_children():
            child.destroy()

        recent = entries[:6]
        if not recent:
            empty = ctk.CTkFrame(self.activity_rows, fg_color="transparent")
            empty.grid(row=0, column=0, sticky="ew", pady=28)
            ctk.CTkLabel(
                empty,
                text="Belum ada aktivitas tercatat. Mulai dengan mengompres atau mengekstrak berkas.",
                font=ui_font(12),
                text_color=PALETTE["text_muted"],
            ).pack()
            return

        col_widths = [125, 210, 85, 95, 95, 130]
        for idx, entry in enumerate(recent):
            row = ctk.CTkFrame(self.activity_rows, fg_color="transparent", corner_radius=0)
            row.grid(row=idx * 2, column=0, sticky="ew")
            for c_idx, min_w in enumerate(col_widths):
                row.grid_columnconfigure(c_idx, weight=1 if c_idx == 1 else 0, minsize=min_w)

            is_comp = "Kompres" in entry.operation
            op_icon = get_icon(
                "compress" if is_comp else "extract",
                PALETTE["accent"] if is_comp else PALETTE["info"],
                14,
            )
            op_cell = ctk.CTkFrame(row, fg_color="transparent")
            op_cell.grid(row=0, column=0, sticky="w", padx=12, pady=9)
            ctk.CTkLabel(op_cell, text="", image=op_icon).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(
                op_cell,
                text=entry.operation,
                font=ui_font(12),
                text_color=PALETTE["text_primary"],
            ).pack(side="left")

            fname_disp = entry.file_name
            if len(fname_disp) > 34:
                fname_disp = fname_disp[:31] + "…"
            file_cell = ctk.CTkFrame(row, fg_color="transparent")
            file_cell.grid(row=0, column=1, sticky="w", padx=12, pady=9)
            ctk.CTkLabel(
                file_cell,
                text="",
                image=get_icon(icon_for_filename(entry.file_name), PALETTE["text_secondary"], 14),
            ).pack(side="left", padx=(0, 6))
            ctk.CTkLabel(
                file_cell,
                text=fname_disp,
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
            ).grid(row=0, column=2, sticky="w", padx=12)

            saving_txt = f"{entry.space_saving:.1f}%" if is_comp and "Berhasil" in entry.status else format_size(entry.result_size)
            ctk.CTkLabel(
                row,
                text=saving_txt,
                font=ui_font(12, mono=True),
                text_color=PALETTE["text_secondary"],
                anchor="w",
            ).grid(row=0, column=3, sticky="w", padx=12)

            ok = "Berhasil" in entry.status
            StatusBadge(
                row,
                text="Berhasil" if ok else "Gagal",
                tone="success" if ok else "error",
            ).grid(row=0, column=4, sticky="w", padx=12)

            ctk.CTkLabel(
                row,
                text=entry.timestamp,
                font=ui_font(11, mono=True),
                text_color=PALETTE["text_muted"],
                anchor="w",
            ).grid(row=0, column=5, sticky="w", padx=12)

            if idx < len(recent) - 1:
                ctk.CTkFrame(self.activity_rows, height=1, fg_color=PALETTE["border"]).grid(
                    row=idx * 2 + 1, column=0, sticky="ew"
                )
