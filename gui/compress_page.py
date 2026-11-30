"""Halaman Kompres File tunggal pada aplikasi desktop KompresKu."""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import messagebox
from typing import Callable, Optional

import customtkinter as ctk

from core.compressor import compress_file
from gui.components import (
    ALGO_OPTIONS,
    ALGO_SHORT_DESC,
    PALETTE,
    RADIUS,
    ConfirmModal,
    ResultSummaryStrip,
    SectionHeader,
    StatusBadge,
    SurfacePanel,
    pick_open_file,
    pick_save_file,
    safe_after,
    ui_font,
)
from gui.icons import get_icon, icon_for_filename
from utils.file_utils import format_size
from utils.history import HistoryManager
from utils.statistics import CompressionStats


class CompressPage(ctk.CTkScrollableFrame):
    """Halaman utama untuk memilih berkas, mengatur algoritma & output, dan mengompres ke .kres."""

    def __init__(
        self,
        master,
        history_manager: HistoryManager,
        notify_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.notify_callback = notify_callback
        self.selected_file: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.is_running = False

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        self._sync_state_view()

    def _build_ui(self) -> None:
        SectionHeader(
            self,
            title="Kompres File",
            subtitle="Kompres satu berkas menjadi arsip lossless .kres dengan verifikasi SHA-256.",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        # --- State A: Empty State ---
        self.empty_container = ctk.CTkFrame(self, fg_color="transparent")
        self.empty_container.grid(row=1, column=0, sticky="ew")
        self.empty_container.grid_columnconfigure(0, weight=1)

        drop_area = SurfacePanel(self.empty_container, corner_radius=RADIUS["lg"])
        drop_area.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        drop_area.grid_columnconfigure(0, weight=1)

        inner = ctk.CTkFrame(drop_area, fg_color="transparent")
        inner.grid(row=0, column=0, pady=42, padx=24)

        icon_holder = ctk.CTkFrame(
            inner,
            width=44,
            height=44,
            corner_radius=RADIUS["lg"],
            fg_color=PALETTE["accent_muted"],
        )
        icon_holder.pack(pady=(0, 14))
        icon_holder.grid_propagate(False)
        ctk.CTkLabel(
            icon_holder,
            text="",
            image=get_icon("plus", PALETTE["accent"], 20),
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            inner,
            text="Pilih berkas untuk dikompresi",
            font=ui_font(15, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack()

        ctk.CTkLabel(
            inner,
            text="Klik tombol di bawah, tekan Ctrl+O, atau tempel path berkas dengan Ctrl+V.",
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
        ).pack(pady=(4, 16))

        ctk.CTkButton(
            inner,
            text="Pilih Berkas",
            image=get_icon("file", "#FFFFFF", 15),
            compound="left",
            width=148,
            height=36,
            corner_radius=RADIUS["md"],
            font=ui_font(13, "bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            text_color="#FFFFFF",
            command=self.trigger_browse,
        ).pack()

        # Subtle hover feedback on empty area
        def _hover_in(_e) -> None:
            drop_area.configure(border_color=PALETTE["border_hover"])

        def _hover_out(_e) -> None:
            drop_area.configure(border_color=PALETTE["border"])

        drop_area.bind("<Enter>", _hover_in)
        drop_area.bind("<Leave>", _hover_out)

        # Compact algorithm reference strip below empty state
        ref_strip = SurfacePanel(self.empty_container, corner_radius=RADIUS["lg"])
        ref_strip.grid(row=1, column=0, sticky="ew")
        ref_strip.grid_columnconfigure((0, 1, 2), weight=1, uniform="algo_ref")

        for idx, algo in enumerate(ALGO_OPTIONS):
            col_box = ctk.CTkFrame(ref_strip, fg_color="transparent")
            col_box.grid(row=0, column=idx, sticky="nsew", padx=16, pady=12)
            ctk.CTkLabel(
                col_box,
                text=algo,
                font=ui_font(12, "bold"),
                text_color=PALETTE["text_primary"],
                anchor="w",
            ).pack(anchor="w")
            ctk.CTkLabel(
                col_box,
                text=ALGO_SHORT_DESC[algo],
                font=ui_font(11),
                text_color=PALETTE["text_secondary"],
                anchor="w",
                wraplength=240,
                justify="left",
            ).pack(anchor="w", pady=(2, 0))

        # --- State B: Workspace (ketika berkas dipilih) ---
        self.workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace.grid(row=1, column=0, sticky="ew")
        self.workspace.grid_columnconfigure(0, weight=1)

        # 1. File Table Panel
        file_panel = SurfacePanel(self.workspace)
        file_panel.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        file_panel.grid_columnconfigure(0, weight=1)

        thead = ctk.CTkFrame(file_panel, fg_color=PALETTE["bg_surface_alt"], corner_radius=0, height=32)
        thead.grid(row=0, column=0, sticky="ew", padx=1, pady=(1, 0))
        thead.grid_propagate(False)
        thead_cols = [("BERKAS", 240, 1), ("FORMAT", 90, 0), ("UKURAN", 110, 0), ("STATUS", 95, 0), ("", 120, 0)]
        for c_idx, (lbl, min_w, wt) in enumerate(thead_cols):
            thead.grid_columnconfigure(c_idx, weight=wt, minsize=min_w)
            if lbl:
                ctk.CTkLabel(
                    thead,
                    text=lbl,
                    font=ui_font(10, "bold"),
                    text_color=PALETTE["text_muted"],
                    anchor="w",
                ).grid(row=0, column=c_idx, sticky="w", padx=12, pady=6)

        ctk.CTkFrame(file_panel, height=1, fg_color=PALETTE["border"]).grid(row=1, column=0, sticky="ew")

        trow = ctk.CTkFrame(file_panel, fg_color="transparent")
        trow.grid(row=2, column=0, sticky="ew", padx=1, pady=(0, 1))
        for c_idx, (_, min_w, wt) in enumerate(thead_cols):
            trow.grid_columnconfigure(c_idx, weight=wt, minsize=min_w)

        file_cell = ctk.CTkFrame(trow, fg_color="transparent")
        file_cell.grid(row=0, column=0, sticky="w", padx=12, pady=12)
        self.file_icon_lbl = ctk.CTkLabel(file_cell, text="")
        self.file_icon_lbl.pack(side="left", padx=(0, 8))
        self.file_name_lbl = ctk.CTkLabel(
            file_cell,
            text="-",
            font=ui_font(13, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.file_name_lbl.pack(side="left")

        self.file_fmt_lbl = ctk.CTkLabel(
            trow,
            text="-",
            font=ui_font(12, mono=True),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.file_fmt_lbl.grid(row=0, column=1, sticky="w", padx=12)

        self.file_size_lbl = ctk.CTkLabel(
            trow,
            text="-",
            font=ui_font(12, mono=True),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.file_size_lbl.grid(row=0, column=2, sticky="w", padx=12)

        self.file_status_badge = StatusBadge(trow, "Siap", tone="accent")
        self.file_status_badge.grid(row=0, column=3, sticky="w", padx=12)

        row_actions = ctk.CTkFrame(trow, fg_color="transparent")
        row_actions.grid(row=0, column=4, sticky="e", padx=12)

        self.change_btn = ctk.CTkButton(
            row_actions,
            text="Ganti",
            width=64,
            height=28,
            corner_radius=RADIUS["sm"],
            font=ui_font(11, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self.trigger_browse,
        )
        self.change_btn.pack(side="left", padx=(0, 6))

        self.clear_btn = ctk.CTkButton(
            row_actions,
            text="Hapus",
            width=60,
            height=28,
            corner_radius=RADIUS["sm"],
            font=ui_font(11),
            fg_color="transparent",
            hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_secondary"],
            command=self._clear_file,
        )
        self.clear_btn.pack(side="left")

        # 2. Compact Configuration Bar (Algoritma + Lokasi Output)
        config_panel = SurfacePanel(self.workspace)
        config_panel.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        config_panel.grid_columnconfigure((0, 1), weight=1, uniform="cfg_col")

        # Left: Algoritma
        algo_col = ctk.CTkFrame(config_panel, fg_color="transparent")
        algo_col.grid(row=0, column=0, sticky="nsew", padx=16, pady=14)
        algo_col.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            algo_col,
            text="Algoritma Kompresi",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.algo_var = ctk.StringVar(value=ALGO_OPTIONS[0])
        self.algo_seg = ctk.CTkSegmentedButton(
            algo_col,
            values=ALGO_OPTIONS,
            variable=self.algo_var,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            selected_color=PALETTE["accent"],
            selected_hover_color=PALETTE["accent_hover"],
            unselected_color=PALETTE["bg_surface_alt"],
            unselected_hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_primary"],
            command=self._on_algo_changed,
        )
        self.algo_seg.grid(row=1, column=0, sticky="ew")

        self.algo_desc_lbl = ctk.CTkLabel(
            algo_col,
            text=ALGO_SHORT_DESC[ALGO_OPTIONS[0]],
            font=ui_font(11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
            wraplength=360,
            justify="left",
        )
        self.algo_desc_lbl.grid(row=2, column=0, sticky="w", pady=(8, 0))

        # Right: Lokasi Output
        out_col = ctk.CTkFrame(config_panel, fg_color="transparent")
        out_col.grid(row=0, column=1, sticky="nsew", padx=(8, 16), pady=14)
        out_col.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            out_col,
            text="Lokasi Output (.kres)",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        out_row = ctk.CTkFrame(out_col, fg_color="transparent")
        out_row.grid(row=1, column=0, sticky="ew")
        out_row.grid_columnconfigure(0, weight=1)

        self.output_entry = ctk.CTkEntry(
            out_row,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, mono=True),
            fg_color=PALETTE["bg_surface_alt"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_secondary"],
            state="readonly",
        )
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.output_btn = ctk.CTkButton(
            out_row,
            text="Ubah…",
            width=76,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self._choose_output,
        )
        self.output_btn.grid(row=0, column=1)

        ctk.CTkLabel(
            out_col,
            text="Checksum SHA-256 disematkan otomatis pada header arsip.",
            font=ui_font(11),
            text_color=PALETTE["text_muted"],
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))

        # 3. Action & Progress Bar
        action_bar = ctk.CTkFrame(self.workspace, fg_color="transparent")
        action_bar.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        action_bar.grid_columnconfigure(0, weight=1)

        top_act = ctk.CTkFrame(action_bar, fg_color="transparent")
        top_act.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top_act.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            top_act,
            text="Siap mengompresi berkas.",
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.status_label.grid(row=0, column=0, sticky="w")

        self.compress_btn = ctk.CTkButton(
            top_act,
            text="Kompres Berkas",
            image=get_icon("compress", "#FFFFFF", 15),
            compound="left",
            width=168,
            height=36,
            corner_radius=RADIUS["md"],
            font=ui_font(13, "bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            text_color="#FFFFFF",
            command=self._start_compress,
        )
        self.compress_btn.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(
            action_bar,
            height=6,
            corner_radius=3,
            fg_color=PALETTE["bg_surface_alt"],
            progress_color=PALETTE["accent"],
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=1, column=0, sticky="ew")

        # 4. Result Strip (disembunyikan hingga ada hasil)
        self.result_strip = ResultSummaryStrip(self.workspace, heading="Hasil Kompresi")
        self.result_strip.grid(row=3, column=0, sticky="ew")
        self.result_strip.grid_remove()

    def _sync_state_view(self) -> None:
        if self.selected_file is None:
            self.workspace.grid_remove()
            self.empty_container.grid()
        else:
            self.empty_container.grid_remove()
            self.workspace.grid()

    def _on_algo_changed(self, algo_name: str) -> None:
        self.algo_desc_lbl.configure(text=ALGO_SHORT_DESC.get(algo_name, ""))

    def trigger_browse(self) -> None:
        if self.is_running:
            return
        file_path = pick_open_file(parent=self, title="Pilih Berkas untuk Dikompres")
        if file_path:
            self.load_file(Path(file_path))

    def load_file(self, path: Path) -> None:
        if self.is_running:
            return
        if not path.exists() or not path.is_file():
            messagebox.showerror("Error", "Berkas yang dipilih tidak valid.")
            return

        self.selected_file = path
        self.output_path = path.parent / f"{path.name}.kres"

        size_bytes = path.stat().st_size
        self.file_icon_lbl.configure(
            image=get_icon(icon_for_filename(path.name), PALETTE["accent"], 16)
        )
        disp_name = path.name if len(path.name) <= 44 else path.name[:41] + "…"
        self.file_name_lbl.configure(text=disp_name)
        self.file_fmt_lbl.configure(text=path.suffix.upper() if path.suffix else "BIN")
        self.file_size_lbl.configure(text=format_size(size_bytes))
        self.file_status_badge.set_status("Siap", tone="accent")

        self._update_output_display()
        self.progress_bar.set(0)
        self.status_label.configure(
            text=f"Berkas siap dikompresi ({size_bytes:,} byte).",
            text_color=PALETTE["text_secondary"],
        )
        self.result_strip.grid_remove()
        self._sync_state_view()

    def _clear_file(self) -> None:
        if self.is_running:
            return
        self.selected_file = None
        self.output_path = None
        self.result_strip.grid_remove()
        self._sync_state_view()

    def _update_output_display(self) -> None:
        if self.output_path is None:
            return
        txt = str(self.output_path)
        self.output_entry.configure(state="normal")
        self.output_entry.delete(0, "end")
        self.output_entry.insert(0, txt)
        self.output_entry.configure(state="readonly")

    def _choose_output(self) -> None:
        if self.is_running or self.selected_file is None:
            return
        initial_dir = str(self.output_path.parent if self.output_path else self.selected_file.parent)
        initial_file = self.output_path.name if self.output_path else f"{self.selected_file.name}.kres"
        chosen = pick_save_file(
            parent=self,
            title="Simpan Arsip Terkompresi",
            initialdir=initial_dir,
            initialfile=initial_file,
            defaultextension=".kres",
            filetypes=[("KompresKu Archive", "*.kres"), ("All Files", "*.*")],
        )
        if chosen:
            self.output_path = Path(chosen)
            self._update_output_display()

    def _start_compress(self) -> None:
        if self.is_running:
            return
        if self.selected_file is None or not self.selected_file.exists():
            messagebox.showwarning("Peringatan", "Silakan pilih berkas terlebih dahulu.")
            return

        target = self.output_path or (self.selected_file.parent / f"{self.selected_file.name}.kres")
        if target.resolve() == self.selected_file.resolve():
            messagebox.showerror("Error", "Lokasi output tidak boleh menimpa berkas sumber.")
            return

        if target.exists():
            ConfirmModal(
                self,
                title="Timpa Berkas Output?",
                message=f"Berkas '{target.name}' sudah ada di lokasi tujuan. Timpa berkas yang ada?",
                confirm_text="Timpa",
                cancel_text="Batal",
                danger=False,
                on_confirm=lambda: self._execute_compress(target),
            )
            return

        self._execute_compress(target)

    def _execute_compress(self, target: Path) -> None:
        assert self.selected_file is not None
        self._set_busy(True)
        self.file_status_badge.set_status("Memproses", tone="info")
        self.result_strip.reset()
        self.result_strip.grid()

        algo = self.algo_var.get()
        src = self.selected_file

        def _worker() -> None:
            try:
                stats = compress_file(
                    src,
                    str(target),
                    algorithm=algo,
                    progress_callback=lambda p, msg: safe_after(self, self._on_progress, p, msg),
                )
                safe_after(self, self._on_success, stats)
            except Exception as exc:
                safe_after(self, self._on_error, src.name, algo, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.is_running = busy
        state = "disabled" if busy else "normal"
        self.change_btn.configure(state=state)
        self.clear_btn.configure(state=state)
        self.output_btn.configure(state=state)
        self.compress_btn.configure(state=state)
        self.algo_seg.configure(state=state)

    def _on_progress(self, value: float, message: str) -> None:
        self.progress_bar.set(value)
        self.status_label.configure(text=message, text_color=PALETTE["text_secondary"])

    def _on_success(self, stats: CompressionStats) -> None:
        self._set_busy(False)
        self.progress_bar.set(1.0)
        self.file_status_badge.set_status("Selesai", tone="success")
        self.status_label.configure(
            text=f"Kompresi selesai · Penghematan ruang {stats.space_saving:.2f}%",
            text_color=PALETTE["success"],
        )
        self.result_strip.update_stats(stats, is_decompression=False)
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
        if self.notify_callback:
            self.notify_callback(f"Berhasil mengompresi {stats.file_name}", "success")

    def _on_error(self, file_name: str, algo: str, error_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(0)
        self.file_status_badge.set_status("Gagal", tone="error")
        self.status_label.configure(text=f"Gagal: {error_msg}", text_color=PALETTE["error"])
        self.result_strip.grid_remove()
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
        if self.notify_callback:
            self.notify_callback("Kompresi gagal dijalankan", "error")
        messagebox.showerror("Kompresi Gagal", error_msg)
