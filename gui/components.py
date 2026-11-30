"""Sistem desain Soft Light / Modern Neutral, komponen UI reusable untuk KompresKu."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tkinter
from pathlib import Path
from tkinter import filedialog
from typing import Callable, List, Optional, Tuple
from urllib.parse import unquote, urlparse

import customtkinter as ctk

from gui.icons import get_icon
from utils.file_utils import format_size
from utils.statistics import CompressionStats

# Palet warna Soft Light Modern Neutral Desktop
PALETTE = {
    "bg_app": "#E9EAF0",
    "bg_sidebar": "#DCDDE5",
    "bg_topbar": "#F4F4F7",
    "bg_surface": "#FFFFFF",
    "bg_surface_alt": "#F4F4F7",
    "bg_hover": "#ECEDF3",
    "bg_active_nav": "#EAE8FC",
    "border": "#D9DAE2",
    "border_hover": "#B8BAC8",
    "accent": "#7165E8",
    "accent_hover": "#5D51D6",
    "accent_muted": "#ECEAFD",
    "success": "#2F9E5A",
    "success_bg": "#EBF7F0",
    "warning": "#C07C1A",
    "warning_bg": "#FDF3E3",
    "error": "#C43030",
    "error_bg": "#FDEAEA",
    "info": "#2563EB",
    "info_bg": "#EBF1FD",
    "text_primary": "#292B35",
    "text_secondary": "#707381",
    "text_muted": "#9EA1B0",
}

RADIUS = {
    "sm": 6,
    "md": 8,
    "lg": 10,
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


def safe_after(widget: ctk.CTkBaseClass, callback: Callable, *args) -> None:
    """Menjadwalkan callback ke thread UI secara aman hanya jika widget masih hidup."""
    try:
        if widget.winfo_exists():
            widget.after(0, callback, *args)
    except (RuntimeError, tkinter.TclError):
        pass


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


def _clean_linux_env() -> dict[str, str]:
    """Menghapus variabel lingkungan GTK/Snap (mis. VS Code Snap) agar zenity sistem berjalan normal."""
    env = os.environ.copy()
    for var in (
        "GSETTINGS_SCHEMA_DIR",
        "GTK_PATH",
        "GTK_EXE_PREFIX",
        "GIO_MODULE_DIR",
        "GTK_IM_MODULE_FILE",
        "LOCPATH",
        "XDG_DATA_DIRS",
    ):
        orig = f"{var}_VSCODE_SNAP_ORIG"
        if orig in env:
            if env[orig]:
                env[var] = env[orig]
            else:
                env.pop(var, None)
        elif "/snap/" in env.get(var, ""):
            env.pop(var, None)
    return env


def _run_zenity_dialog(
    title: str,
    mode: str,
    initialdir: Optional[str] = None,
    initialfile: Optional[str] = None,
    filetypes: Optional[List[Tuple[str, str]]] = None,
) -> Optional[str]:
    """Menjalankan dialog berkas native GTK/Portal via zenity di Linux.

    Mengembalikan string path (atau '' jika dibatalkan), atau None jika zenity tidak tersedia/gagal.
    """
    if platform.system() != "Linux":
        return None
    zenity_bin = shutil.which("zenity")
    if not zenity_bin:
        return None

    cmd = [zenity_bin, "--file-selection", "--modal", f"--title={title}"]
    if mode == "directory":
        cmd.append("--directory")
    elif mode == "save":
        cmd.append("--save")

    base_dir = Path(initialdir) if initialdir else Path.home()
    if mode == "save" and initialfile:
        cmd.append(f"--filename={base_dir / initialfile}")
    elif base_dir.exists():
        cmd.append(f"--filename={str(base_dir).rstrip('/')}/")

    if filetypes and mode != "directory":
        for label, pattern in filetypes:
            pat = "*" if pattern == "*.*" else pattern
            cmd.append(f"--file-filter={label} | {pat}")

    try:
        res = subprocess.run(cmd, env=_clean_linux_env(), capture_output=True, text=True, check=False)
    except OSError:
        return None

    if res.returncode == 0:
        return res.stdout.strip()
    if res.returncode == 1:
        return ""
    return None


def _resolve_live_toplevel(parent):
    """Mengembalikan toplevel aktif dari parent, atau None jika parent tidak diberikan/sudah dihancurkan."""
    if parent is None:
        return tkinter._default_root
    try:
        if not parent.winfo_exists():
            return None
        top = parent.winfo_toplevel()
        if top is not None and top.winfo_exists():
            return top
    except tkinter.TclError:
        return None
    return None


def _safe_tk_filedialog(dialog_fn: Callable, parent, **kwargs) -> str:
    """Menjalankan fallback tkinter.filedialog dengan parent aktif dan aman terhadap teardown."""
    top = _resolve_live_toplevel(parent)
    if top is None:
        return ""
    try:
        top.update_idletasks()
        kwargs["parent"] = top
        return dialog_fn(**kwargs) or ""
    except tkinter.TclError:
        return ""


def pick_open_file(
    parent=None,
    title: str = "Pilih Berkas",
    initialdir: Optional[str] = None,
    filetypes: Optional[List[Tuple[str, str]]] = None,
) -> str:
    """Membuka dialog pilih berkas native (zenity di Linux, fallback ke Tk filedialog)."""
    if parent is not None and _resolve_live_toplevel(parent) is None:
        return ""
    native = _run_zenity_dialog(title=title, mode="open", initialdir=initialdir, filetypes=filetypes)
    if native is not None:
        return native
    kwargs: dict = {"title": title, "initialdir": initialdir or str(Path.home())}
    if filetypes is not None:
        kwargs["filetypes"] = filetypes
    return _safe_tk_filedialog(filedialog.askopenfilename, parent, **kwargs)


def pick_save_file(
    parent=None,
    title: str = "Simpan Berkas",
    initialdir: Optional[str] = None,
    initialfile: Optional[str] = None,
    defaultextension: str = "",
    filetypes: Optional[List[Tuple[str, str]]] = None,
) -> str:
    """Membuka dialog simpan berkas native (zenity di Linux, fallback ke Tk filedialog)."""
    if parent is not None and _resolve_live_toplevel(parent) is None:
        return ""
    native = _run_zenity_dialog(
        title=title,
        mode="save",
        initialdir=initialdir,
        initialfile=initialfile,
        filetypes=filetypes,
    )
    if native is not None:
        if native and defaultextension and not Path(native).suffix:
            return f"{native}{defaultextension}"
        return native
    kwargs: dict = {
        "title": title,
        "initialdir": initialdir or str(Path.home()),
        "defaultextension": defaultextension,
    }
    if initialfile is not None:
        kwargs["initialfile"] = initialfile
    if filetypes is not None:
        kwargs["filetypes"] = filetypes
    return _safe_tk_filedialog(filedialog.asksaveasfilename, parent, **kwargs)


def pick_directory(
    parent=None,
    title: str = "Pilih Folder",
    initialdir: Optional[str] = None,
) -> str:
    """Membuka dialog pilih folder native (zenity di Linux, fallback ke Tk filedialog)."""
    if parent is not None and _resolve_live_toplevel(parent) is None:
        return ""
    native = _run_zenity_dialog(title=title, mode="directory", initialdir=initialdir)
    if native is not None:
        return native
    kwargs: dict = {"title": title, "initialdir": initialdir or str(Path.home())}
    return _safe_tk_filedialog(filedialog.askdirectory, parent, **kwargs)


class SurfacePanel(ctk.CTkFrame):
    """Permukaan panel dengan border tipis 1px dan corner radius bersih."""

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
    """Header halaman ringkas dengan judul, deskripsi."""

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
    """Badge status kecil dan bersih."""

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
    """Panel hasil kompresi/ekstraksi ringkas dengan metrik sejajar."""

    def __init__(self, master, heading: str = "Hasil Operasi") -> None:
        super().__init__(master)
        self.grid_columnconfigure(0, weight=1)
        self._current_output_path: str = ""

        # Header baris atas
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 10))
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
        metrics = ctk.CTkFrame(self, fg_color=PALETTE["bg_surface_alt"])
        metrics.grid(row=2, column=0, sticky="ew")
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
            cell.grid(row=0, column=idx, sticky="ew", padx=16, pady=12)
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
    """Dialog konfirmasi bergaya desktop modern."""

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

        cancel_btn = ctk.CTkButton(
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
        )
        cancel_btn.pack(side="right", padx=(8, 0))

        confirm_bg = PALETTE["error"] if danger else PALETTE["accent"]
        confirm_hover = "#A02020" if danger else PALETTE["accent_hover"]
        confirm_btn = ctk.CTkButton(
            btn_row,
            text=confirm_text,
            width=105,
            height=32,
            corner_radius=RADIUS["md"],
            font=ui_font(12, "bold"),
            fg_color=confirm_bg,
            hover_color=confirm_hover,
            text_color="#FFFFFF",
            command=self._handle_confirm,
        )
        confirm_btn.pack(side="right")

        self.bind("<Escape>", lambda _e: self.destroy())
        self.lift()
        self.focus_force()
        confirm_btn.focus_set()

    def _handle_confirm(self) -> None:
        self.destroy()
        if self.on_confirm:
            self.on_confirm()

    def destroy(self) -> None:
        try:
            self.grab_release()
        except Exception:
            pass
        super().destroy()


class ToastNotification(ctk.CTkFrame):
    """Notifikasi toast compact di pojok kanan bawah jendela."""

    def __init__(self, master) -> None:
        super().__init__(
            master,
            fg_color=PALETTE["bg_surface"],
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
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        try:
            if self.winfo_exists():
                self.place_forget()
        except tkinter.TclError:
            pass


def _darken_hex(color: str, factor: float = 0.88) -> str:
    """Menggelapkan warna hex sedikit untuk feedback visual saat tombol ditekan."""
    if not isinstance(color, str) or not color.startswith("#") or len(color) != 7:
        return color
    try:
        r = max(0, min(255, int(int(color[1:3], 16) * factor)))
        g = max(0, min(255, int(int(color[3:5], 16) * factor)))
        b = max(0, min(255, int(int(color[5:7], 16) * factor)))
        return f"#{r:02x}{g:02x}{b:02x}"
    except ValueError:
        return color


_INTERACTION_POLISH_INSTALLED = False


def install_desktop_interaction_polish() -> None:
    """Menambahkan cursor pointer di Linux, press feedback, dan fokus keyboard pada widget interaktif."""
    global _INTERACTION_POLISH_INSTALLED
    if _INTERACTION_POLISH_INSTALLED:
        return
    _INTERACTION_POLISH_INSTALLED = True

    orig_btn_set_cursor = ctk.CTkButton._set_cursor
    orig_btn_bindings = ctk.CTkButton._create_bindings

    def _btn_set_cursor(self: ctk.CTkButton) -> None:
        orig_btn_set_cursor(self)
        if not self._cursor_manipulation_enabled:
            return
        is_enabled = self._state == tkinter.NORMAL and self._command is not None
        if sys.platform.startswith("linux"):
            cur = "hand2" if is_enabled else "arrow"
            try:
                self.configure(cursor=cur)
                if getattr(self, "_canvas", None) is not None:
                    self._canvas.configure(cursor=cur)
                if getattr(self, "_text_label", None) is not None:
                    self._text_label.configure(cursor=cur)
                if getattr(self, "_image_label", None) is not None:
                    self._image_label.configure(cursor=cur)
            except tkinter.TclError:
                pass
        try:
            tkinter.Frame.configure(self, takefocus=1 if is_enabled else 0)
        except tkinter.TclError:
            pass

    def _btn_create_bindings(self: ctk.CTkButton, sequence: Optional[str] = None) -> None:
        orig_btn_bindings(self, sequence=sequence)
        if sequence is not None:
            return

        def _on_press(_event=None) -> None:
            if self._state != tkinter.NORMAL or self._command is None:
                return
            base = self._hover_color if self._hover_color is not None else self._fg_color
            if base == "transparent":
                base = PALETTE["bg_hover"]
            resolved = self._apply_appearance_mode(base)
            pressed = _darken_hex(resolved, 0.90)
            try:
                self._canvas.itemconfig("inner_parts", outline=pressed, fill=pressed)
                if self._text_label is not None:
                    self._text_label.configure(bg=pressed)
                if self._image_label is not None:
                    self._image_label.configure(bg=pressed)
            except tkinter.TclError:
                pass

        def _on_release_restore(_event=None) -> None:
            if self._state != tkinter.NORMAL:
                return
            if getattr(self, "_mouse_inside", False):
                self._on_enter()
            else:
                self._on_leave()

        def _on_focus_in(_event=None) -> None:
            if self._state != tkinter.NORMAL or self._command is None:
                return
            if not hasattr(self, "_focus_saved_border"):
                self._focus_saved_border = (self._border_width, self._border_color)
            try:
                self.configure(
                    border_width=max(2, self._focus_saved_border[0]),
                    border_color=PALETTE["accent"],
                )
            except tkinter.TclError:
                pass

        def _on_focus_out(_event=None) -> None:
            saved = getattr(self, "_focus_saved_border", None)
            if saved is not None:
                try:
                    self.configure(border_width=saved[0], border_color=saved[1])
                except tkinter.TclError:
                    pass

        def _on_key_activate(_event=None) -> None:
            if self._state == tkinter.NORMAL and self._command is not None:
                self._command()

        targets = [self._canvas]
        if self._text_label is not None:
            targets.append(self._text_label)
        if self._image_label is not None:
            targets.append(self._image_label)
        for target in targets:
            target.bind("<ButtonPress-1>", _on_press, add="+")
            target.bind("<ButtonRelease-1>", _on_release_restore, add="+")

        self.bind("<FocusIn>", _on_focus_in, add="+")
        self.bind("<FocusOut>", _on_focus_out, add="+")
        self.bind("<Return>", _on_key_activate, add="+")
        self.bind("<space>", _on_key_activate, add="+")

    ctk.CTkButton._set_cursor = _btn_set_cursor  # type: ignore[method-assign]
    ctk.CTkButton._create_bindings = _btn_create_bindings  # type: ignore[method-assign]

    # CTkCheckBox cursor & keyboard support di Linux
    orig_chk_set_cursor = ctk.CTkCheckBox._set_cursor

    def _chk_set_cursor(self: ctk.CTkCheckBox) -> None:
        orig_chk_set_cursor(self)
        if not self._cursor_manipulation_enabled:
            return
        if sys.platform.startswith("linux"):
            cur = "hand2" if self._state == tkinter.NORMAL else "arrow"
            try:
                self._canvas.configure(cursor=cur)
                if self._text_label is not None:
                    self._text_label.configure(cursor=cur)
            except tkinter.TclError:
                pass
        try:
            tkinter.Frame.configure(self, takefocus=1 if self._state == tkinter.NORMAL else 0)
        except tkinter.TclError:
            pass

    ctk.CTkCheckBox._set_cursor = _chk_set_cursor  # type: ignore[method-assign]

    # CTkOptionMenu cursor support di Linux
    orig_opt_init = ctk.CTkOptionMenu.__init__
    orig_opt_cfg = ctk.CTkOptionMenu.configure

    def _opt_sync_cursor(self: ctk.CTkOptionMenu) -> None:
        if not sys.platform.startswith("linux") or not self._cursor_manipulation_enabled:
            return
        cur = "hand2" if self._state == tkinter.NORMAL else "arrow"
        try:
            self.configure(cursor=cur)
            if getattr(self, "_canvas", None) is not None:
                self._canvas.configure(cursor=cur)
            if getattr(self, "_text_label", None) is not None:
                self._text_label.configure(cursor=cur)
        except tkinter.TclError:
            pass

    def _opt_init(self: ctk.CTkOptionMenu, *args, **kwargs) -> None:
        orig_opt_init(self, *args, **kwargs)
        _opt_sync_cursor(self)

    def _opt_cfg(self: ctk.CTkOptionMenu, require_redraw: bool = False, **kwargs):
        state_changed = "state" in kwargs
        res = orig_opt_cfg(self, require_redraw=require_redraw, **kwargs)
        if state_changed:
            _opt_sync_cursor(self)
        return res

    ctk.CTkOptionMenu.__init__ = _opt_init  # type: ignore[method-assign]
    ctk.CTkOptionMenu.configure = _opt_cfg  # type: ignore[method-assign]


install_desktop_interaction_polish()
