"""Sistem desain, palet warna charcoal modern, dan komponen UI reusable untuk KompresKu."""

from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import unquote, urlparse

import customtkinter as ctk

from gui.icons import get_icon
from utils.file_utils import format_size
from utils.statistics import CompressionStats

# Palet warna tema gelap charcoal (terinspirasi Linear, VS Code, Arc)
PALETTE = {
    "bg_app": "#0D0D10",
    "bg_sidebar": "#111115",
    "bg_topbar": "#0F0F13",
    "bg_surface": "#16161B",
    "bg_surface_alt": "#1C1C22",
    "bg_hover": "#202028",
    "bg_active_nav": "#1B1B24",
    "border": "#24242D",
    "border_hover": "#343442",
    "accent": "#7C6AF2",
    "accent_hover": "#6B58E5",
    "accent_muted": "#221E38",
    "success": "#22C55E",
    "success_bg": "#132319",
    "warning": "#EAB308",
    "warning_bg": "#252012",
    "error": "#EF4444",
    "error_bg": "#291416",
    "info": "#60A5FA",
    "info_bg": "#141F2E",
    "text_primary": "#F4F4F6",
    "text_secondary": "#9A9AA6",
    "text_muted": "#636370",
}

RADIUS = {
    "sm": 4,
    "md": 6,
    "lg": 8,
}

ALGO_OPTIONS = ["Huffman", "LZ77", "RLE"]

ALGO_SHORT_DESC = {
    "Huffman": "Optimal untuk teks & data dengan distribusi frekuensi byte tidak merata.",
    "LZ77": "Sliding window — efektif untuk pola berulang seperti kode sumber & log.",
    "RLE": "Run-Length Encoding — cepat untuk byte beruntun identik atau gambar sederhana.",
}


def ui_font(size: int = 13, weight: str = "normal", mono: bool = False) -> ctk.CTkFont:
    """Factory font konsisten untuk seluruh antarmuka."""
    if mono:
        return ctk.CTkFont(family="monospace", size=size, weight=weight)
    return ctk.CTkFont(size=size, weight=weight)


def open_file_location(path_str: str) -> None:
    """Membuka file manager pada lokasi file/folder yang diberikan."""
    target = Path(path_str)
    try:
        folder = str(target) if target.is_dir() else str(target.parent)
        system = platform.system()
        if system == "Linux":
            subprocess.Popen(["xdg-open", folder])
        elif system == "Darwin":
            subprocess.Popen(["open", folder])
        elif system == "Windows":
            os.startfile(folder)  # type: ignore[attr-defined]
    except Exception:
        pass


def parse_clipboard_path(raw: str) -> Optional[Path]:
    """Mengurai teks clipboard (path biasa atau URI file://) menjadi Path jika valid."""
    text = raw.strip().strip('"').strip("'")
    if not text:
        return None
    first_line = text.splitlines()[0].strip()
    if first_line.startswith("file://"):
        parsed = urlparse(first_line)
        candidate = Path(unquote(parsed.path))
    else:
        candidate = Path(first_line).expanduser()
    try:
        if candidate.exists():
            return candidate
    except OSError:
        return None
    return None


class SurfacePanel(ctk.CTkFrame):
    """Permukaan panel datar dengan border tipis 1px dan sudut terkendali."""

    def __init__(
        self,
        master,
        fg_color: Optional[str] = None,
        border_color: Optional[str] = None,
        corner_radius: int = RADIUS["lg"],
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            fg_color=fg_color or PALETTE["bg_surface"],
            border_width=1,
            border_color=border_color or PALETTE["border"],
            corner_radius=corner_radius,
            **kwargs,
        )


class SectionHeader(ctk.CTkFrame):
    """Header halaman ringkas dengan judul, deskripsi, dan slot aksi opsional."""

    def __init__(self, master, title: str, subtitle: str) -> None:
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self,
            text=title,
            font=ui_font(20, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            self,
            text=subtitle,
            font=ui_font(12),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))


class StatusBadge(ctk.CTkFrame):
    """Badge status kecil dan bersih tanpa warna mencolok berlebihan."""

    def __init__(
        self,
        master,
        text: str,
        tone: str = "neutral",
    ) -> None:
        tone_map = {
            "success": (PALETTE["success_bg"], PALETTE["success"]),
            "error": (PALETTE["error_bg"], PALETTE["error"]),
            "warning": (PALETTE["warning_bg"], PALETTE["warning"]),
            "info": (PALETTE["info_bg"], PALETTE["info"]),
            "accent": (PALETTE["accent_muted"], PALETTE["accent"]),
            "neutral": (PALETTE["bg_surface_alt"], PALETTE["text_secondary"]),
        }
        bg, fg = tone_map.get(tone, tone_map["neutral"])
        super().__init__(master, fg_color=bg, corner_radius=RADIUS["sm"], border_width=0)
        self.label = ctk.CTkLabel(
            self,
            text=text,
            font=ui_font(11, "bold"),
            text_color=fg,
        )
        self.label.pack(padx=8, pady=2)

    def set_status(self, text: str, tone: str = "neutral") -> None:
        tone_map = {
            "success": (PALETTE["success_bg"], PALETTE["success"]),
            "error": (PALETTE["error_bg"], PALETTE["error"]),
            "warning": (PALETTE["warning_bg"], PALETTE["warning"]),
            "info": (PALETTE["info_bg"], PALETTE["info"]),
            "accent": (PALETTE["accent_muted"], PALETTE["accent"]),
            "neutral": (PALETTE["bg_surface_alt"], PALETTE["text_secondary"]),
        }
        bg, fg = tone_map.get(tone, tone_map["neutral"])
        self.configure(fg_color=bg)
        self.label.configure(text=text, text_color=fg)


class ResultSummaryStrip(SurfacePanel):
    """Panel hasil kompresi/ekstraksi ringkas dengan metrik monospace sejajar."""

    def __init__(self, master, heading: str = "Hasil Operasi") -> None:
        super().__init__(master)
        self.grid_columnconfigure(0, weight=1)
        self._current_output_path: str = ""

        # Header baris atas
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 10))
        top.grid_columnconfigure(0, weight=1)

        self.heading_label = ctk.CTkLabel(
            top,
            text=heading,
            font=ui_font(13, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.heading_label.grid(row=0, column=0, sticky="w")

        self.status_badge = StatusBadge(top, "Menunggu", tone="neutral")
        self.status_badge.grid(row=0, column=1, sticky="e")

        # Hairline pemisah
        ctk.CTkFrame(self, height=1, fg_color=PALETTE["border"]).grid(row=1, column=0, sticky="ew")

        # Grid metrik 4 kolom
        metrics = ctk.CTkFrame(self, fg_color="transparent")
        metrics.grid(row=2, column=0, sticky="ew", padx=16, pady=12)
        metrics.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="res_col")

        self._cells: dict[str, ctk.CTkLabel] = {}
        specs = [
            ("original_size", "Ukuran Asli"),
            ("compressed_size", "Ukuran Hasil"),
            ("space_saving", "Penghematan"),
            ("elapsed_time", "Waktu Proses"),
        ]
        for idx, (key, title) in enumerate(specs):
            cell = ctk.CTkFrame(metrics, fg_color="transparent")
            cell.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 8, 0))
            ctk.CTkLabel(
                cell,
                text=title,
                font=ui_font(11),
                text_color=PALETTE["text_muted"],
                anchor="w",
            ).pack(anchor="w")
            val_lbl = ctk.CTkLabel(
                cell,
                text="—",
                font=ui_font(13, "bold", mono=True),
                text_color=PALETTE["text_primary"],
                anchor="w",
            )
            val_lbl.pack(anchor="w", pady=(2, 0))
            self._cells[key] = val_lbl

        # Hairline + baris output
        ctk.CTkFrame(self, height=1, fg_color=PALETTE["border"]).grid(row=3, column=0, sticky="ew")

        out_row = ctk.CTkFrame(self, fg_color="transparent")
        out_row.grid(row=4, column=0, sticky="ew", padx=16, pady=10)
        out_row.grid_columnconfigure(0, weight=1)

        self.output_label = ctk.CTkLabel(
            out_row,
            text="Output: —",
            font=ui_font(12, mono=True),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self.output_label.grid(row=0, column=0, sticky="ew", padx=(0, 12))

        self.open_btn = ctk.CTkButton(
            out_row,
            text="Buka Folder",
            image=get_icon("external", PALETTE["text_primary"], 14),
            compound="left",
            width=116,
            height=30,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self._open_output,
        )
        self.open_btn.grid(row=0, column=1, sticky="e")
        self.open_btn.grid_remove()

    def _open_output(self) -> None:
        if self._current_output_path:
            open_file_location(self._current_output_path)

    def reset(self) -> None:
        for lbl in self._cells.values():
            lbl.configure(text="—", text_color=PALETTE["text_primary"])
        self.status_badge.set_status("Memproses", tone="info")
        self.output_label.configure(text="Output: —")
        self._current_output_path = ""
        self.open_btn.grid_remove()

    def update_stats(self, stats: CompressionStats, is_decompression: bool = False) -> None:
        self._cells["original_size"].configure(
            text=format_size(stats.original_size),
        )
        self._cells["compressed_size"].configure(
            text=format_size(stats.compressed_size),
        )

        if is_decompression:
            self._cells["space_saving"].configure(
                text=f"{stats.compression_ratio:.1f}% rasio",
                text_color=PALETTE["text_primary"],
            )
        else:
            saving_color = (
                PALETTE["success"]
                if stats.space_saving > 0
                else (PALETTE["warning"] if stats.space_saving == 0 else PALETTE["error"])
            )
            self._cells["space_saving"].configure(
                text=f"{stats.space_saving:.2f}%",
                text_color=saving_color,
            )

        time_str = f"{stats.elapsed_time * 1000:.0f} ms" if stats.elapsed_time < 1.0 else f"{stats.elapsed_time:.2f} dtk"
        self._cells["elapsed_time"].configure(text=time_str)

        ok = "Berhasil" in stats.status
        self.status_badge.set_status(stats.status, tone="success" if ok else "error")

        self._current_output_path = stats.output_path or ""
        prefix = "Hasil ekstraksi" if is_decompression else "Arsip tersimpan"
        display_path = self._current_output_path
        if len(display_path) > 72:
            display_path = "…" + display_path[-69:]
        self.output_label.configure(text=f"{prefix}: {display_path or '—'}")

        if self._current_output_path:
            self.open_btn.grid(row=0, column=1, sticky="e")
        else:
            self.open_btn.grid_remove()


class ConfirmModal(ctk.CTkToplevel):
    """Dialog konfirmasi bergaya desktop modern tanpa OS popup generik."""

    def __init__(
        self,
        master,
        title: str,
        message: str,
        confirm_text: str = "Konfirmasi",
        cancel_text: str = "Batal",
        danger: bool = False,
        on_confirm: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(master)
        self.on_confirm = on_confirm
        self.title(title)
        self.geometry("400x175")
        self.resizable(False, False)
        self.configure(fg_color=PALETTE["bg_surface"])
        self.transient(master.winfo_toplevel())
        self.grab_set()

        # Center relative to parent
        self.update_idletasks()
        parent = master.winfo_toplevel()
        px = parent.winfo_rootx() + (parent.winfo_width() - 400) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - 175) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            self,
            text=title,
            font=ui_font(15, "bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 6))

        ctk.CTkLabel(
            self,
            text=message,
            font=ui_font(13),
            text_color=PALETTE["text_secondary"],
            anchor="w",
            wraplength=360,
            justify="left",
        ).grid(row=1, column=0, sticky="nw", padx=20, pady=(0, 14))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 18))

        ctk.CTkButton(
            btn_row,
            text=cancel_text,
            width=90,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=PALETTE["bg_surface_alt"],
            hover_color=PALETTE["bg_hover"],
            border_width=1,
            border_color=PALETTE["border"],
            text_color=PALETTE["text_primary"],
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))

        confirm_bg = PALETTE["error"] if danger else PALETTE["accent"]
        confirm_hover = "#DC2626" if danger else PALETTE["accent_hover"]
        ctk.CTkButton(
            btn_row,
            text=confirm_text,
            width=105,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=confirm_bg,
            hover_color=confirm_hover,
            text_color=PALETTE["text_primary"],
            command=self._handle_confirm,
        ).pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self._handle_confirm())

    def _handle_confirm(self) -> None:
        self.destroy()
        if self.on_confirm:
            self.on_confirm()


class ToastNotification(ctk.CTkFrame):
    """Notifikasi toast compact di pojok kanan bawah jendela."""

    def __init__(self, master) -> None:
        super().__init__(
            master,
            fg_color=PALETTE["bg_surface_alt"],
            border_width=1,
            border_color=PALETTE["border_hover"],
            corner_radius=RADIUS["lg"],
        )
        self._after_id: Optional[str] = None

        self.icon_label = ctk.CTkLabel(self, text="", width=16)
        self.icon_label.pack(side="left", padx=(12, 8), pady=9)

        self.msg_label = ctk.CTkLabel(
            self,
            text="",
            font=ui_font(12),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self.msg_label.pack(side="left", padx=(0, 14), pady=9)

    def show(self, message: str, tone: str = "info", duration_ms: int = 3400) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass

        color_map = {
            "success": ("check", PALETTE["success"]),
            "error": ("error", PALETTE["error"]),
            "info": ("shield", PALETTE["accent"]),
        }
        icon_name, color = color_map.get(tone, ("shield", PALETTE["accent"]))
        self.icon_label.configure(image=get_icon(icon_name, color, 15))
        self.msg_label.configure(text=message)
        self.place(relx=1.0, rely=1.0, x=-24, y=-20, anchor="se")
        self.lift()
        self._after_id = self.after(duration_ms, self.hide)

    def hide(self) -> None:
        self._after_id = None
        self.place_forget()
