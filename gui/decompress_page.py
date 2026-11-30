"""Halaman Ekstrak Arsip (.kres) dengan inspektor metadata dan verifikasi SHA-256."""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import messagebox
from typing import Callable, Optional

import customtkinter as ctk

from core.archive_format import (
    MODE_FOLDER,
    MODE_SINGLE_FILE,
    KresArchiveInfo,
    inspect_archive,
)
from core.decompressor import decompress_archive
from gui.components import (
    PALETTE,
    RADIUS,
    SectionHeader,
    StatusBadge,
    SurfacePanel,
    open_file_location,
    pick_directory,
    pick_open_file,
    pick_save_file,
    safe_after,
    ui_font,
)
from gui.icons import get_icon
from utils.file_utils import format_size
from utils.history import HistoryManager
from utils.statistics import CompressionStats


class DecompressPage(ctk.CTkScrollableFrame):
    """Halaman inspeksi metadata arsip .kres dan ekstraksi lossless."""

    def __init__(
        self,
        master,
        history_manager: HistoryManager,
        notify_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.notify_callback = notify_callback
        self.selected_archive: Optional[Path] = None
        self.archive_info: Optional[KresArchiveInfo] = None
        self.output_target: Optional[Path] = None
        self.is_running = False

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        self._sync_state_view()

    def _build_ui(self) -> None:
        SectionHeader(
            self,
            title="Ekstrak Arsip",
            subtitle="Periksa metadata arsip .kres, ekstrak berkas asli, dan verifikasi integritas SHA-256.",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        # Top Archive Selector Bar
        picker_bar = SurfacePanel(self)
        picker_bar.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        picker_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            picker_bar,
            text="",
            image=get_icon("file_archive", PALETTE["accent"], 16),
        ).grid(row=0, column=0, padx=(14, 10), pady=10)

        self.archive_path_lbl = ctk.CTkLabel(
            picker_bar,
            text="Belum ada arsip .kres dipilih",
            font=ui_font(12, mono=True),
            text_color=PALETTE["text_muted"],
            anchor="w",
        )
        self.archive_path_lbl.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        self.browse_btn = ctk.CTkButton(
            picker_bar,
            text="Pilih Arsip .kres",
            image=get_icon("extract", PALETTE["text_primary"], 14),
            compound="left",
            width=142,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self.trigger_browse,
        )
        self.browse_btn.grid(row=0, column=2, padx=(0, 10), pady=8)

        # Empty Inspector State
        self.empty_panel = SurfacePanel(self)
        self.empty_panel.grid(row=2, column=0, sticky="ew")
        self.empty_panel.grid_columnconfigure(0, weight=1)

        empty_inner = ctk.CTkFrame(self.empty_panel, fg_color="transparent")
        empty_inner.grid(row=0, column=0, pady=48, padx=24)

        badge_icon = ctk.CTkFrame(
            empty_inner,
            width=44,
            height=44,
            corner_radius=RADIUS["lg"],
            fg_color=PALETTE["bg_surface_alt"],
        )
        badge_icon.pack(pady=(0, 14))
        badge_icon.grid_propagate(False)
        ctk.CTkLabel(
            badge_icon,
            text="",
            image=get_icon("shield", PALETTE["text_secondary"], 20),
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            empty_inner,
            text="Inspektor Arsip .kres",
            font=ui_font(15, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack()

        ctk.CTkLabel(
            empty_inner,
            text="Pilih file .kres untuk melihat algoritma, ukuran asli, struktur isi, dan mengekstraknya.",
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
        ).pack(pady=(4, 16))

        ctk.CTkButton(
            empty_inner,
            text="Buka Arsip .kres",
            width=152,
            height=34,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            text_color="#FFFFFF",
            command=self.trigger_browse,
        ).pack()

        # Split Workspace (2 kolom: Kiri Metadata, Kanan Ekstraksi & Hasil)
        self.workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace.grid(row=2, column=0, sticky="ew")
        self.workspace.grid_columnconfigure(0, weight=5, uniform="ext_col")
        self.workspace.grid_columnconfigure(1, weight=6, uniform="ext_col")

        # --- Kolom Kiri: Informasi Arsip ---
        info_panel = SurfacePanel(self.workspace)
        info_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        info_panel.grid_columnconfigure(0, weight=1)

        info_head = ctk.CTkFrame(info_panel, fg_color="transparent")
        info_head.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))
        info_head.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            info_head,
            text="Informasi Arsip",
            font=ui_font(13, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.version_badge = StatusBadge(info_head, ".kres v1", tone="accent")
        self.version_badge.grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(info_panel, height=1, fg_color=PALETTE["border"]).grid(row=1, column=0, sticky="ew")

        meta_body = ctk.CTkFrame(info_panel, fg_color="transparent")
        meta_body.grid(row=2, column=0, sticky="ew", padx=16, pady=10)
        meta_body.grid_columnconfigure(1, weight=1)

        self._meta_vals: dict[str, ctk.CTkLabel] = {}
        meta_fields = [
            ("mode", "Mode Arsip"),
            ("algo", "Algoritma"),
            ("orig_name", "Nama Asli"),
            ("orig_size", "Ukuran Asli"),
            ("arc_size", "Ukuran Arsip"),
            ("ratio", "Rasio Arsip"),
            ("integrity", "Integritas"),
        ]
        for idx, (key, label) in enumerate(meta_fields):
            ctk.CTkLabel(
                meta_body,
                text=label,
                font=ui_font(12),
                text_color=PALETTE["text_secondary"],
                anchor="w",
            ).grid(row=idx, column=0, sticky="w", pady=5, padx=(0, 12))

            val_lbl = ctk.CTkLabel(
                meta_body,
                text="—",
                font=ui_font(12, "bold", mono=(key in {"orig_size", "arc_size", "ratio"})),
                text_color=PALETTE["text_primary"],
                anchor="e",
            )
            val_lbl.grid(row=idx, column=1, sticky="e", pady=5)
            self._meta_vals[key] = val_lbl

        # --- Kolom Kanan: Target, Opsi & Eksekusi ---
        right_col = ctk.CTkFrame(self.workspace, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_col.grid_columnconfigure(0, weight=1)

        extract_panel = SurfacePanel(right_col)
        extract_panel.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        extract_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            extract_panel,
            text="Konfigurasi Ekstraksi",
            font=ui_font(13, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 10))

        ctk.CTkFrame(extract_panel, height=1, fg_color=PALETTE["border"]).grid(row=1, column=0, sticky="ew")

        form_body = ctk.CTkFrame(extract_panel, fg_color="transparent")
        form_body.grid(row=2, column=0, sticky="ew", padx=16, pady=14)
        form_body.grid_columnconfigure(0, weight=1)

        self.target_title_lbl = ctk.CTkLabel(
            form_body,
            text="Direktori / File Tujuan",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.target_title_lbl.grid(row=0, column=0, sticky="w", pady=(0, 6))

        target_row = ctk.CTkFrame(form_body, fg_color="transparent")
        target_row.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        target_row.grid_columnconfigure(0, weight=1)

        self.target_entry = ctk.CTkEntry(
            target_row,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, mono=True),
            fg_color=PALETTE["bg_surface_alt"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_secondary"],
            state="readonly",
        )
        self.target_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.target_btn = ctk.CTkButton(
            target_row,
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
        self.target_btn.grid(row=0, column=1)

        # Opsi ekstraksi
        self.open_after_var = ctk.BooleanVar(value=False)
        self.open_after_chk = ctk.CTkCheckBox(
            form_body,
            text="Buka folder tujuan setelah ekstraksi selesai",
            variable=self.open_after_var,
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            border_color=PALETTE["border_hover"],
            corner_radius=4,
            checkbox_width=16,
            checkbox_height=16,
        )
        self.open_after_chk.grid(row=2, column=0, sticky="w", pady=(0, 14))

        self.decompress_btn = ctk.CTkButton(
            form_body,
            text="Ekstrak Sekarang",
            image=get_icon("extract", "#FFFFFF", 15),
            compound="left",
            height=36,
            corner_radius=RADIUS["md"],
            font=ui_font(13, "bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            text_color="#FFFFFF",
            command=self._start_decompress,
        )
        self.decompress_btn.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        self.progress_bar = ctk.CTkProgressBar(
            form_body,
            height=6,
            corner_radius=3,
            fg_color=PALETTE["bg_surface_alt"],
            progress_color=PALETTE["accent"],
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=4, column=0, sticky="ew")

        self.status_label = ctk.CTkLabel(
            form_body,
            text="Siap mengekstrak arsip.",
            font=ui_font(11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.status_label.grid(row=5, column=0, sticky="w", pady=(6, 0))

        # Panel Hasil Ekstraksi
        self.result_panel = SurfacePanel(right_col)
        self.result_panel.grid(row=1, column=0, sticky="ew")
        self.result_panel.grid_columnconfigure(0, weight=1)
        self.result_panel.grid_remove()

        res_inner = ctk.CTkFrame(self.result_panel, fg_color="transparent")
        res_inner.grid(row=0, column=0, sticky="ew", padx=16, pady=12)
        res_inner.grid_columnconfigure(0, weight=1)

        res_top = ctk.CTkFrame(res_inner, fg_color="transparent")
        res_top.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        res_top.grid_columnconfigure(0, weight=1)

        self.res_title_lbl = ctk.CTkLabel(
            res_top,
            text="Ekstraksi Berhasil",
            font=ui_font(13, "bold"),
            text_color=PALETTE["success"],
            anchor="w",
        )
        self.res_title_lbl.grid(row=0, column=0, sticky="w")

        self.res_time_lbl = ctk.CTkLabel(
            res_top,
            text="",
            font=ui_font(11, mono=True),
            text_color=PALETTE["text_muted"],
            anchor="e",
        )
        self.res_time_lbl.grid(row=0, column=1, sticky="e")

        self.res_detail_lbl = ctk.CTkLabel(
            res_inner,
            text="",
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
            wraplength=380,
            justify="left",
        )
        self.res_detail_lbl.grid(row=1, column=0, sticky="w", pady=(0, 10))

        self.open_folder_btn = ctk.CTkButton(
            res_inner,
            text="Buka Folder Tujuan",
            image=get_icon("external", PALETTE["text_primary"], 14),
            compound="left",
            width=154,
            height=30,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self._open_result_folder,
        )
        self.open_folder_btn.grid(row=2, column=0, sticky="w")
        self._last_output_path = ""

    def _sync_state_view(self) -> None:
        if self.selected_archive is None or self.archive_info is None:
            self.workspace.grid_remove()
            self.empty_panel.grid()
        else:
            self.empty_panel.grid_remove()
            self.workspace.grid()

    def trigger_browse(self) -> None:
        if self.is_running:
            return
        file_path = pick_open_file(
            parent=self,
            title="Pilih Arsip .kres",
            filetypes=[("KompresKu Archive", "*.kres"), ("All Files", "*.*")],
        )
        if file_path:
            self.load_file(Path(file_path))

    def load_file(self, path: Path) -> None:
        if self.is_running:
            return
        try:
            info = inspect_archive(path)
        except Exception as exc:
            messagebox.showerror("Arsip Tidak Valid", f"Gagal membaca metadata arsip:\n{exc}")
            return

        self.selected_archive = path
        self.archive_info = info

        disp_path = str(path) if len(str(path)) <= 76 else "…" + str(path)[-73:]
        self.archive_path_lbl.configure(text=disp_path, text_color=PALETTE["text_primary"])
        self.version_badge.set_status(f".kres v{info.version}", tone="accent")

        mode_str = (
            "File Tunggal"
            if info.mode == MODE_SINGLE_FILE
            else f"Folder ({info.file_count} file, {info.dir_count} subfolder)"
        )
        ratio = (info.archive_size / info.original_size * 100.0) if info.original_size > 0 else 0.0
        orig_name_disp = info.display_name if len(info.display_name) <= 28 else info.display_name[:25] + "…"

        self._meta_vals["mode"].configure(text=mode_str)
        self._meta_vals["algo"].configure(text=info.algorithm_name)
        self._meta_vals["orig_name"].configure(text=orig_name_disp)
        self._meta_vals["orig_size"].configure(text=format_size(info.original_size))
        self._meta_vals["arc_size"].configure(text=format_size(info.archive_size))
        self._meta_vals["ratio"].configure(text=f"{ratio:.1f}%")
        self._meta_vals["integrity"].configure(text="SHA-256 Aktif", text_color=PALETTE["success"])

        if info.mode == MODE_SINGLE_FILE:
            self.target_title_lbl.configure(text="Berkas Tujuan")
            self.output_target = path.parent / info.display_name
        else:
            self.target_title_lbl.configure(text="Direktori Tujuan Ekstraksi")
            self.output_target = path.parent

        self._update_target_display()
        self.progress_bar.set(0)
        self.status_label.configure(
            text=f"Arsip siap diekstrak ({info.algorithm_name}).",
            text_color=PALETTE["text_secondary"],
        )
        self.result_panel.grid_remove()
        self._sync_state_view()

    def _update_target_display(self) -> None:
        if self.output_target is None:
            return
        self.target_entry.configure(state="normal")
        self.target_entry.delete(0, "end")
        self.target_entry.insert(0, str(self.output_target))
        self.target_entry.configure(state="readonly")

    def _choose_output(self) -> None:
        if self.is_running or self.archive_info is None or self.selected_archive is None:
            return
        info = self.archive_info
        if info.mode == MODE_SINGLE_FILE:
            ext = info.original_ext
            filetypes = [("Original File", f"*{ext}"), ("All Files", "*.*")] if ext else [("All Files", "*.*")]
            chosen = pick_save_file(
                parent=self,
                title="Simpan File Hasil Dekompresi",
                initialdir=str(self.output_target.parent if self.output_target else self.selected_archive.parent),
                initialfile=info.display_name,
                defaultextension=ext,
                filetypes=filetypes,
            )
        elif info.mode == MODE_FOLDER:
            chosen = pick_directory(
                parent=self,
                title="Pilih Folder Tujuan Ekstraksi",
                initialdir=str(self.output_target or self.selected_archive.parent),
            )
        else:
            return

        if chosen:
            self.output_target = Path(chosen)
            self._update_target_display()

    def _start_decompress(self) -> None:
        if self.is_running:
            return
        if self.selected_archive is None or self.archive_info is None or self.output_target is None:
            messagebox.showwarning("Peringatan", "Silakan pilih file arsip .kres terlebih dahulu.")
            return

        self._set_busy(True)
        self.result_panel.grid_remove()

        src = self.selected_archive
        target = str(self.output_target)
        info = self.archive_info
        mode_label = "Dekompres File" if info.mode == MODE_SINGLE_FILE else "Dekompres Folder"

        def _worker() -> None:
            try:
                stats = decompress_archive(
                    src,
                    target,
                    progress_callback=lambda p, msg: safe_after(self, self._on_progress, p, msg),
                )
                safe_after(self, self._on_success, stats, mode_label)
            except Exception as exc:
                safe_after(self, self._on_error, info.display_name, info.algorithm_name, mode_label, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.is_running = busy
        state = "disabled" if busy else "normal"
        self.browse_btn.configure(state=state)
        self.target_btn.configure(state=state)
        self.decompress_btn.configure(state=state)
        self.open_after_chk.configure(state=state)

    def _on_progress(self, value: float, message: str) -> None:
        self.progress_bar.set(value)
        self.status_label.configure(text=message, text_color=PALETTE["text_secondary"])

    def _on_success(self, stats: CompressionStats, mode_label: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(1.0)
        self.status_label.configure(
            text="Ekstraksi selesai · Checksum SHA-256 terverifikasi identik.",
            text_color=PALETTE["success"],
        )

        self._last_output_path = stats.output_path or ""
        time_str = f"{stats.elapsed_time * 1000:.0f} ms" if stats.elapsed_time < 1.0 else f"{stats.elapsed_time:.2f} dtk"
        self.res_time_lbl.configure(text=time_str)
        count_info = f"{stats.file_count} berkas" if stats.file_count > 1 else stats.file_name
        self.res_detail_lbl.configure(
            text=f"{count_info} ({format_size(stats.compressed_size)}) diekstrak ke:\n{self._last_output_path}"
        )
        self.result_panel.grid()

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
        if self.notify_callback:
            self.notify_callback(f"Berhasil mengekstrak {stats.file_name}", "success")
        if self.open_after_var.get() and self._last_output_path:
            open_file_location(self._last_output_path)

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
        if self.notify_callback:
            self.notify_callback("Ekstraksi arsip gagal", "error")
        messagebox.showerror("Dekompresi Gagal", error_msg)

    def _open_result_folder(self) -> None:
        if self._last_output_path:
            open_file_location(self._last_output_path)
