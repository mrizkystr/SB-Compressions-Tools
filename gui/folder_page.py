"""Halaman Kompres Folder (banyak file & subfolder) ke satu arsip .kres."""

from __future__ import annotations

import threading
from collections import Counter
from pathlib import Path
from tkinter import messagebox
from typing import Callable, List, Optional, Tuple

import customtkinter as ctk

from core.folder_handler import compress_folder
from gui.components import (
    ALGO_OPTIONS,
    ALGO_SHORT_DESC,
    PALETTE,
    RADIUS,
    ConfirmModal,
    ResultSummaryStrip,
    SectionHeader,
    SurfacePanel,
    pick_directory,
    pick_save_file,
    safe_after,
    ui_font,
)
from gui.icons import get_icon
from utils.file_utils import collect_folder_entries, format_size
from utils.history import HistoryManager
from utils.statistics import CompressionStats


class FolderCompressionPage(ctk.CTkScrollableFrame):
    """Halaman untuk memindai struktur folder, memilih algoritma, dan mengompres ke .kres."""

    def __init__(
        self,
        master,
        history_manager: HistoryManager,
        notify_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.history_manager = history_manager
        self.notify_callback = notify_callback
        self.selected_folder: Optional[Path] = None
        self.output_path: Optional[Path] = None
        self.is_running = False

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        self._sync_state_view()

    def _build_ui(self) -> None:
        SectionHeader(
            self,
            title="Kompres Folder",
            subtitle="Arsipkan direktori beserta seluruh subfolder menjadi satu berkas .kres.",
        ).grid(row=0, column=0, sticky="ew", pady=(0, 16))

        # Top Folder Picker Bar
        picker_bar = SurfacePanel(self)
        picker_bar.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        picker_bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            picker_bar,
            text="",
            image=get_icon("folder", PALETTE["accent"], 16),
        ).grid(row=0, column=0, padx=(14, 10), pady=10)

        self.folder_path_lbl = ctk.CTkLabel(
            picker_bar,
            text="Belum ada folder dipilih",
            font=ui_font(12, mono=True),
            text_color=PALETTE["text_muted"],
            anchor="w",
        )
        self.folder_path_lbl.grid(row=0, column=1, sticky="ew", padx=(0, 10))

        self.browse_btn = ctk.CTkButton(
            picker_bar,
            text="Pilih Folder",
            image=get_icon("folder", PALETTE["text_primary"], 14),
            compound="left",
            width=126,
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

        # Empty State
        self.empty_panel = SurfacePanel(self)
        self.empty_panel.grid(row=2, column=0, sticky="ew")
        self.empty_panel.grid_columnconfigure(0, weight=1)

        empty_inner = ctk.CTkFrame(self.empty_panel, fg_color="transparent")
        empty_inner.grid(row=0, column=0, pady=48, padx=24)

        icon_holder = ctk.CTkFrame(
            empty_inner,
            width=44,
            height=44,
            corner_radius=RADIUS["lg"],
            fg_color=PALETTE["bg_surface_alt"],
        )
        icon_holder.pack(pady=(0, 14))
        icon_holder.grid_propagate(False)
        ctk.CTkLabel(
            icon_holder,
            text="",
            image=get_icon("folder", PALETTE["text_secondary"], 20),
        ).place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            empty_inner,
            text="Pilih direktori untuk diarsipkan",
            font=ui_font(15, "bold"),
            text_color=PALETTE["text_primary"],
        ).pack()

        ctk.CTkLabel(
            empty_inner,
            text="Struktur subfolder, jumlah berkas, dan distribusi tipe file akan dipratinjau sebelum kompresi.",
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
        ).pack(pady=(4, 16))

        ctk.CTkButton(
            empty_inner,
            text="Pilih Folder Sumber",
            width=162,
            height=34,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            text_color="#FFFFFF",
            command=self.trigger_browse,
        ).pack()

        # Workspace (ketika folder sudah dipilih)
        self.workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace.grid(row=2, column=0, sticky="ew")
        self.workspace.grid_columnconfigure(0, weight=1)

        # 1. Summary Strip (Folder name, files/dirs, total size, file types)
        summary_panel = SurfacePanel(self.workspace)
        summary_panel.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        summary_panel.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="fld_sum")

        self._s_name = self._make_sum_cell(summary_panel, 0, "FOLDER")
        self._s_count = self._make_sum_cell(summary_panel, 1, "ISI DIREKTORI")
        self._s_size = self._make_sum_cell(summary_panel, 2, "TOTAL UKURAN", mono=True)
        self._s_types = self._make_sum_cell(summary_panel, 3, "TIPE BERKAS UTAMA", mono=True)

        # 2. Split 2-Column Body: Left Folder Tree, Right Settings & Action
        split = ctk.CTkFrame(self.workspace, fg_color="transparent")
        split.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        split.grid_columnconfigure(0, weight=5, uniform="fld_split")
        split.grid_columnconfigure(1, weight=6, uniform="fld_split")

        # Left: Compact Folder Tree Preview
        tree_panel = SurfacePanel(split)
        tree_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tree_panel.grid_columnconfigure(0, weight=1)
        tree_panel.grid_rowconfigure(2, weight=1)

        tree_head = ctk.CTkFrame(tree_panel, fg_color="transparent")
        tree_head.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 8))
        tree_head.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            tree_head,
            text="Struktur Folder",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.tree_count_lbl = ctk.CTkLabel(
            tree_head,
            text="",
            font=ui_font(11, mono=True),
            text_color=PALETTE["text_muted"],
            anchor="e",
        )
        self.tree_count_lbl.grid(row=0, column=1, sticky="e")

        ctk.CTkFrame(tree_panel, height=1, fg_color=PALETTE["border"]).grid(row=1, column=0, sticky="ew")

        self.tree_box = ctk.CTkTextbox(
            tree_panel,
            height=220,
            corner_radius=0,
            fg_color=PALETTE["bg_surface_alt"],
            border_width=0,
            font=ui_font(12, mono=True),
            text_color=PALETTE["text_secondary"],
            wrap="none",
        )
        self.tree_box.grid(row=2, column=0, sticky="nsew", padx=8, pady=8)
        self.tree_box.configure(state="disabled")

        # Right: Settings & Action
        cfg_panel = SurfacePanel(split)
        cfg_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        cfg_panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            cfg_panel,
            text="Pengaturan Kompresi",
            font=ui_font(12, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 8))

        ctk.CTkFrame(cfg_panel, height=1, fg_color=PALETTE["border"]).grid(row=1, column=0, sticky="ew")

        cfg_body = ctk.CTkFrame(cfg_panel, fg_color="transparent")
        cfg_body.grid(row=2, column=0, sticky="ew", padx=16, pady=12)
        cfg_body.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            cfg_body,
            text="Algoritma",
            font=ui_font(11, "bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.algo_var = ctk.StringVar(value=ALGO_OPTIONS[0])
        self.algo_seg = ctk.CTkSegmentedButton(
            cfg_body,
            values=ALGO_OPTIONS,
            variable=self.algo_var,
            height=30,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            selected_color=PALETTE["accent"],
            selected_hover_color=PALETTE["accent_hover"],
            unselected_color=PALETTE["bg_surface_alt"],
            unselected_hover_color=PALETTE["bg_hover"],
            text_color=PALETTE["text_primary"],
            command=lambda name: self.algo_desc_lbl.configure(text=ALGO_SHORT_DESC.get(name, "")),
        )
        self.algo_seg.grid(row=1, column=0, sticky="ew")

        self.algo_desc_lbl = ctk.CTkLabel(
            cfg_body,
            text=ALGO_SHORT_DESC[ALGO_OPTIONS[0]],
            font=ui_font(11),
            text_color=PALETTE["text_muted"],
            anchor="w",
            wraplength=340,
            justify="left",
        )
        self.algo_desc_lbl.grid(row=2, column=0, sticky="w", pady=(6, 12))

        ctk.CTkLabel(
            cfg_body,
            text="Lokasi Output (.kres)",
            font=ui_font(11, "bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).grid(row=3, column=0, sticky="w", pady=(0, 6))

        out_row = ctk.CTkFrame(cfg_body, fg_color="transparent")
        out_row.grid(row=4, column=0, sticky="ew", pady=(0, 14))
        out_row.grid_columnconfigure(0, weight=1)

        self.output_entry = ctk.CTkEntry(
            out_row,
            height=30,
            corner_radius=RADIUS["md"],
            font=ui_font(11, mono=True),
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
            width=72,
            height=30,
            corner_radius=RADIUS["md"],
            font=ui_font(11, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self._choose_output,
        )
        self.output_btn.grid(row=0, column=1)

        self.compress_btn = ctk.CTkButton(
            cfg_body,
            text="Kompres Folder",
            image=get_icon("compress", "#FFFFFF", 15),
            compound="left",
            height=36,
            corner_radius=RADIUS["md"],
            font=ui_font(13, "bold"),
            fg_color=PALETTE["accent"],
            hover_color=PALETTE["accent_hover"],
            text_color="#FFFFFF",
            command=self._start_compress_folder,
        )
        self.compress_btn.grid(row=5, column=0, sticky="ew", pady=(0, 10))

        self.progress_bar = ctk.CTkProgressBar(
            cfg_body,
            height=6,
            corner_radius=3,
            fg_color=PALETTE["bg_surface_alt"],
            progress_color=PALETTE["accent"],
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=6, column=0, sticky="ew")

        self.status_label = ctk.CTkLabel(
            cfg_body,
            text="Folder siap dikompresi.",
            font=ui_font(11),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.status_label.grid(row=7, column=0, sticky="w", pady=(6, 0))

        # 3. Result Strip
        self.result_strip = ResultSummaryStrip(self.workspace, heading="Hasil Kompresi Folder")
        self.result_strip.grid(row=2, column=0, sticky="ew")
        self.result_strip.grid_remove()

    def _make_sum_cell(self, parent, col: int, title: str, mono: bool = False) -> ctk.CTkLabel:
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=0, column=col, sticky="ew", padx=14, pady=12)
        ctk.CTkLabel(
            box,
            text=title,
            font=ui_font(10, "bold"),
            text_color=PALETTE["text_muted"],
            anchor="w",
        ).pack(anchor="w")
        val = ctk.CTkLabel(
            box,
            text="—",
            font=ui_font(13, "bold", mono=mono),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        val.pack(anchor="w", pady=(2, 0))
        return val

    def _sync_state_view(self) -> None:
        if self.selected_folder is None:
            self.workspace.grid_remove()
            self.empty_panel.grid()
        else:
            self.empty_panel.grid_remove()
            self.workspace.grid()

    def trigger_browse(self) -> None:
        if self.is_running:
            return
        folder_path = pick_directory(parent=self, title="Pilih Folder untuk Dikompres")
        if folder_path:
            self.load_folder(Path(folder_path))

    def load_folder(self, path: Path) -> None:
        if self.is_running:
            return
        if not path.exists() or not path.is_dir():
            messagebox.showerror("Error", "Folder yang dipilih tidak valid.")
            return

        try:
            dirs, files = collect_folder_entries(path)
            total_bytes = sum(f.stat().st_size for f, _ in files)
        except Exception as exc:
            messagebox.showerror("Error", f"Gagal memindai folder:\n{exc}")
            return

        self.selected_folder = path
        self.output_path = path.parent / f"{path.name}.kres"

        disp_path = str(path) if len(str(path)) <= 76 else "…" + str(path)[-73:]
        self.folder_path_lbl.configure(text=disp_path, text_color=PALETTE["text_primary"])

        folder_disp = path.name if len(path.name) <= 22 else path.name[:19] + "…"
        self._s_name.configure(text=folder_disp)
        self._s_count.configure(text=f"{len(files)} file · {len(dirs)} subfolder")
        self._s_size.configure(text=format_size(total_bytes))

        ext_counts = Counter((f.suffix.lower() or "bin") for f, _ in files)
        top_types = ", ".join(f"{ext} ({cnt})" for ext, cnt in ext_counts.most_common(3)) or "Kosong"
        self._s_types.configure(text=top_types)

        self._populate_tree_preview(path, dirs, files)
        self._update_output_display()

        self.progress_bar.set(0)
        self.status_label.configure(
            text=f"Siap mengompresi {len(files)} berkas.",
            text_color=PALETTE["text_secondary"],
        )
        self.result_strip.grid_remove()
        self._sync_state_view()

    def _populate_tree_preview(
        self,
        root: Path,
        dirs: List[str],
        files: List[Tuple[Path, str]],
    ) -> None:
        lines: List[str] = [f"{root.name}/"]
        max_lines = 180

        for d in dirs[:60]:
            depth = d.count("/") + 1
            indent = "  " * depth
            name = d.rsplit("/", 1)[-1]
            lines.append(f"{indent}▸ {name}/")

        remaining_slots = max(10, max_lines - len(lines))
        for full_f, rel in files[:remaining_slots]:
            depth = rel.count("/") + 1
            indent = "  " * depth
            name = rel.rsplit("/", 1)[-1]
            try:
                sz = format_size(full_f.stat().st_size)
            except OSError:
                sz = "?"
            lines.append(f"{indent}· {name}  ({sz})")

        total_items = len(dirs) + len(files)
        shown_items = min(len(dirs), 60) + min(len(files), remaining_slots)
        if total_items > shown_items:
            lines.append(f"\n  … dan {total_items - shown_items} item lainnya")

        self.tree_count_lbl.configure(text=f"{total_items} item")
        self.tree_box.configure(state="normal")
        self.tree_box.delete("1.0", "end")
        self.tree_box.insert("1.0", "\n".join(lines))
        self.tree_box.configure(state="disabled")

    def _update_output_display(self) -> None:
        if self.output_path is None:
            return
        self.output_entry.configure(state="normal")
        self.output_entry.delete(0, "end")
        self.output_entry.insert(0, str(self.output_path))
        self.output_entry.configure(state="readonly")

    def _choose_output(self) -> None:
        if self.is_running or self.selected_folder is None:
            return
        initial_dir = str(self.output_path.parent if self.output_path else self.selected_folder.parent)
        initial_file = self.output_path.name if self.output_path else f"{self.selected_folder.name}.kres"
        chosen = pick_save_file(
            parent=self,
            title="Simpan Arsip Folder (.kres)",
            initialdir=initial_dir,
            initialfile=initial_file,
            defaultextension=".kres",
            filetypes=[("KompresKu Archive", "*.kres"), ("All Files", "*.*")],
        )
        if chosen:
            self.output_path = Path(chosen)
            self._update_output_display()

    def _start_compress_folder(self) -> None:
        if self.is_running:
            return
        if self.selected_folder is None or not self.selected_folder.exists():
            messagebox.showwarning("Peringatan", "Silakan pilih folder terlebih dahulu.")
            return

        target = self.output_path or (self.selected_folder.parent / f"{self.selected_folder.name}.kres")

        # Cegah menaruh file output di dalam folder yang dikompresi
        try:
            target.resolve().relative_to(self.selected_folder.resolve())
            messagebox.showerror(
                "Lokasi Tidak Valid",
                "File arsip .kres tidak boleh disimpan di dalam folder yang sedang dikompresi.",
            )
            return
        except ValueError:
            pass

        if target.exists():
            ConfirmModal(
                self,
                title="Timpa Berkas Output?",
                message=f"Arsip '{target.name}' sudah ada di lokasi tujuan. Timpa arsip yang ada?",
                confirm_text="Timpa",
                cancel_text="Batal",
                danger=False,
                on_confirm=lambda: self._execute_compress_folder(target),
            )
            return

        self._execute_compress_folder(target)

    def _execute_compress_folder(self, target: Path) -> None:
        assert self.selected_folder is not None
        self._set_busy(True)
        self.result_strip.reset()
        self.result_strip.grid()

        algo = self.algo_var.get()
        src_dir = self.selected_folder

        def _worker() -> None:
            try:
                stats = compress_folder(
                    src_dir,
                    str(target),
                    algorithm=algo,
                    progress_callback=lambda p, msg: safe_after(self, self._on_progress, p, msg),
                )
                safe_after(self, self._on_success, stats)
            except Exception as exc:
                safe_after(self, self._on_error, src_dir.name, algo, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_busy(self, busy: bool) -> None:
        self.is_running = busy
        state = "disabled" if busy else "normal"
        self.browse_btn.configure(state=state)
        self.output_btn.configure(state=state)
        self.compress_btn.configure(state=state)
        self.algo_seg.configure(state=state)

    def _on_progress(self, value: float, message: str) -> None:
        self.progress_bar.set(value)
        self.status_label.configure(text=message, text_color=PALETTE["text_secondary"])

    def _on_success(self, stats: CompressionStats) -> None:
        self._set_busy(False)
        self.progress_bar.set(1.0)
        self.status_label.configure(
            text=f"Berhasil mengompresi {stats.file_count} file · Hemat {stats.space_saving:.2f}%",
            text_color=PALETTE["success"],
        )
        self.result_strip.update_stats(stats, is_decompression=False)
        self.history_manager.add_entry(
            operation="Kompres Folder",
            file_name=f"{stats.file_name} ({stats.file_count} file)",
            algorithm=stats.algorithm,
            original_size=stats.original_size,
            result_size=stats.compressed_size,
            compression_ratio=stats.compression_ratio,
            space_saving=stats.space_saving,
            elapsed_time=stats.elapsed_time,
            status=stats.status,
        )
        if self.notify_callback:
            self.notify_callback(f"Folder {stats.file_name} selesai dikompresi", "success")

    def _on_error(self, folder_name: str, algo: str, error_msg: str) -> None:
        self._set_busy(False)
        self.progress_bar.set(0)
        self.status_label.configure(text=f"Gagal: {error_msg}", text_color=PALETTE["error"])
        self.result_strip.grid_remove()
        self.history_manager.add_entry(
            operation="Kompres Folder",
            file_name=folder_name,
            algorithm=algo,
            original_size=0,
            result_size=0,
            compression_ratio=0.0,
            space_saving=0.0,
            elapsed_time=0.0,
            status="Gagal",
        )
        if self.notify_callback:
            self.notify_callback("Kompresi folder gagal", "error")
        messagebox.showerror("Kompresi Folder Gagal", error_msg)
