"""Ikon vektor minimal berbasis Pillow (CTkImage) untuk antarmuka KompresKu."""

from __future__ import annotations

import io
import tkinter as tk
import warnings
from pathlib import Path
from typing import Dict, Tuple, Union

import customtkinter as ctk
from PIL import Image, ImageDraw

try:
    from PIL import ImageTk as _ImageTk  # type: ignore[attr-defined]
    _HAS_IMAGETK = True
except ImportError:
    _HAS_IMAGETK = False

if not _HAS_IMAGETK:
    warnings.filterwarnings(
        "ignore",
        message=".*Given image is not CTkImage.*",
        category=UserWarning,
    )

_ICON_CACHE: Dict[Tuple[int, str, str, int], Union[ctk.CTkImage, tk.PhotoImage]] = {}


def _rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def _new_canvas(size: int, scale: int = 4) -> Tuple[Image.Image, ImageDraw.ImageDraw, int]:
    px = size * scale
    img = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    return img, draw, scale


def _finalize(img: Image.Image, size: int) -> Union[ctk.CTkImage, tk.PhotoImage]:
    resized = img.resize((size, size), Image.Resampling.LANCZOS)
    if _HAS_IMAGETK:
        return ctk.CTkImage(light_image=resized, dark_image=resized, size=(size, size))
    buf = io.BytesIO()
    resized.save(buf, format="PNG")
    return tk.PhotoImage(data=buf.getvalue())


def get_icon(name: str, color: str = "#F4F4F6", size: int = 16) -> Union[ctk.CTkImage, tk.PhotoImage]:
    """Menghasilkan ikon anti-aliased dengan stroke bersih."""
    root_id = id(tk._default_root) if tk._default_root is not None else 0
    cache_key = (root_id, name, color, size)
    if cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]

    img, d, s = _new_canvas(size)
    c = _rgba(color)
    w = max(2, int(round(1.6 * s)))

    def p(x: float, y: float) -> Tuple[float, float]:
        return (x * s * (size / 16.0), y * s * (size / 16.0))

    if name == "logo":
        # Geometric KompresKu mark: rounded square + inward compression chevrons
        d.rounded_rectangle([p(1.5, 1.5), p(14.5, 14.5)], radius=3.5 * s * (size / 16.0), fill=_rgba("#7C6AF2"))
        white = _rgba("#F4F4F6")
        lw = max(2, int(round(1.7 * s)))
        d.line([p(5.2, 4.5), p(8.0, 7.1), p(10.8, 4.5)], fill=white, width=lw, joint="curve")
        d.line([p(5.2, 11.5), p(8.0, 8.9), p(10.8, 11.5)], fill=white, width=lw, joint="curve")
        d.line([p(4.5, 8.0), p(11.5, 8.0)], fill=_rgba("#D8D3FC"), width=max(2, int(round(1.2 * s))))

    elif name == "overview":
        # 4-square layout grid
        r = 1.2 * s * (size / 16.0)
        d.rounded_rectangle([p(2.2, 2.2), p(7.0, 7.0)], radius=r, outline=c, width=w)
        d.rounded_rectangle([p(9.0, 2.2), p(13.8, 7.0)], radius=r, outline=c, width=w)
        d.rounded_rectangle([p(2.2, 9.0), p(7.0, 13.8)], radius=r, outline=c, width=w)
        d.rounded_rectangle([p(9.0, 9.0), p(13.8, 13.8)], radius=r, outline=c, width=w)

    elif name == "compress":
        # Box/archive with downward arrow
        d.rounded_rectangle([p(2.5, 3.0), p(13.5, 13.5)], radius=1.6 * s * (size / 16.0), outline=c, width=w)
        d.line([p(8.0, 5.2), p(8.0, 10.6)], fill=c, width=w)
        d.line([p(5.6, 8.4), p(8.0, 10.8), p(10.4, 8.4)], fill=c, width=w, joint="curve")

    elif name == "extract":
        # Box/archive with upward arrow
        d.rounded_rectangle([p(2.5, 3.5), p(13.5, 13.5)], radius=1.6 * s * (size / 16.0), outline=c, width=w)
        d.line([p(8.0, 10.8), p(8.0, 5.2)], fill=c, width=w)
        d.line([p(5.6, 7.4), p(8.0, 5.0), p(10.4, 7.4)], fill=c, width=w, joint="curve")

    elif name == "folder":
        # Minimal folder outline
        d.polygon(
            [p(2.0, 3.5), p(6.2, 3.5), p(7.6, 5.0), p(14.0, 5.0), p(14.0, 12.8), p(2.0, 12.8)],
            outline=c,
            width=w,
        )

    elif name == "activity":
        # Clock / activity history
        d.ellipse([p(2.2, 2.2), p(13.8, 13.8)], outline=c, width=w)
        d.line([p(8.0, 4.8), p(8.0, 8.2), p(10.6, 9.8)], fill=c, width=w, joint="curve")

    elif name == "file":
        # Generic document outline with folded corner
        d.polygon([p(3.2, 2.0), p(10.0, 2.0), p(12.8, 4.8), p(12.8, 14.0), p(3.2, 14.0)], outline=c, width=w)
        d.line([p(9.8, 2.2), p(9.8, 5.0), p(12.6, 5.0)], fill=c, width=max(2, int(round(1.2 * s))))

    elif name == "file_text":
        d.polygon([p(3.2, 2.0), p(10.0, 2.0), p(12.8, 4.8), p(12.8, 14.0), p(3.2, 14.0)], outline=c, width=w)
        d.line([p(5.2, 7.2), p(10.8, 7.2)], fill=c, width=max(2, int(round(1.3 * s))))
        d.line([p(5.2, 9.6), p(10.8, 9.6)], fill=c, width=max(2, int(round(1.3 * s))))
        d.line([p(5.2, 11.8), p(8.6, 11.8)], fill=c, width=max(2, int(round(1.3 * s))))

    elif name == "file_code":
        d.polygon([p(3.2, 2.0), p(10.0, 2.0), p(12.8, 4.8), p(12.8, 14.0), p(3.2, 14.0)], outline=c, width=w)
        lw = max(2, int(round(1.3 * s)))
        d.line([p(6.4, 7.6), p(4.9, 9.2), p(6.4, 10.8)], fill=c, width=lw, joint="curve")
        d.line([p(9.6, 7.6), p(11.1, 9.2), p(9.6, 10.8)], fill=c, width=lw, joint="curve")

    elif name == "file_image":
        d.rounded_rectangle([p(2.4, 2.8), p(13.6, 13.2)], radius=1.5 * s * (size / 16.0), outline=c, width=w)
        d.ellipse([p(4.6, 5.0), p(6.4, 6.8)], fill=c)
        d.line([p(3.2, 11.8), p(6.6, 8.4), p(9.0, 10.6), p(10.8, 9.0), p(12.8, 11.8)], fill=c, width=w)

    elif name == "file_archive":
        d.rounded_rectangle([p(3.0, 2.2), p(13.0, 13.8)], radius=1.4 * s * (size / 16.0), outline=c, width=w)
        lw = max(2, int(round(1.4 * s)))
        d.line([p(8.0, 2.6), p(8.0, 10.5)], fill=c, width=lw)
        d.rectangle([p(6.6, 8.8), p(9.4, 11.6)], outline=c, width=lw)

    elif name == "search":
        d.ellipse([p(2.4, 2.4), p(10.6, 10.6)], outline=c, width=w)
        d.line([p(9.6, 9.6), p(13.6, 13.6)], fill=c, width=w)

    elif name == "refresh":
        d.arc([p(2.5, 2.5), p(13.5, 13.5)], start=35, end=315, fill=c, width=w)
        d.line([p(10.8, 2.8), p(13.4, 4.6), p(11.0, 6.8)], fill=c, width=w, joint="curve")

    elif name == "trash":
        d.line([p(2.8, 4.2), p(13.2, 4.2)], fill=c, width=w)
        d.line([p(6.0, 2.4), p(10.0, 2.4)], fill=c, width=w)
        d.rounded_rectangle([p(4.0, 4.2), p(12.0, 13.6)], radius=1.2 * s * (size / 16.0), outline=c, width=w)
        d.line([p(6.6, 6.8), p(6.6, 11.2)], fill=c, width=max(2, int(round(1.3 * s))))
        d.line([p(9.4, 6.8), p(9.4, 11.2)], fill=c, width=max(2, int(round(1.3 * s))))

    elif name == "check":
        d.line([p(3.0, 8.4), p(6.5, 11.8), p(13.0, 4.6)], fill=c, width=w, joint="curve")

    elif name == "error":
        d.line([p(3.6, 3.6), p(12.4, 12.4)], fill=c, width=w)
        d.line([p(12.4, 3.6), p(3.6, 12.4)], fill=c, width=w)

    elif name == "shield":
        d.polygon(
            [p(8.0, 2.0), p(13.2, 4.0), p(13.2, 8.4), p(8.0, 14.0), p(2.8, 8.4), p(2.8, 4.0)],
            outline=c,
            width=w,
        )
        d.line([p(5.6, 8.0), p(7.3, 9.8), p(10.6, 6.2)], fill=c, width=max(2, int(round(1.4 * s))), joint="curve")

    elif name == "chevron_right":
        d.line([p(6.0, 3.6), p(10.4, 8.0), p(6.0, 12.4)], fill=c, width=w, joint="curve")

    elif name == "plus":
        d.line([p(8.0, 3.0), p(8.0, 13.0)], fill=c, width=w)
        d.line([p(3.0, 8.0), p(13.0, 8.0)], fill=c, width=w)

    elif name == "external":
        d.line([p(6.4, 3.2), p(2.8, 3.2), p(2.8, 13.2), p(12.8, 13.2), p(12.8, 9.6)], fill=c, width=w)
        d.line([p(8.2, 7.8), p(13.2, 2.8)], fill=c, width=w)
        d.line([p(9.6, 2.8), p(13.2, 2.8), p(13.2, 6.4)], fill=c, width=w)

    result = _finalize(img, size)
    _ICON_CACHE[cache_key] = result
    return result


def icon_for_filename(filename: str) -> str:
    """Memilih nama ikon yang sesuai berdasarkan ekstensi berkas."""
    ext = Path(filename).suffix.lower()
    if ext in {".kres", ".zip", ".tar", ".gz", ".7z", ".rar"}:
        return "file_archive"
    if ext in {".py", ".js", ".ts", ".json", ".xml", ".html", ".css", ".c", ".cpp", ".rs", ".go", ".yaml", ".yml"}:
        return "file_code"
    if ext in {".txt", ".md", ".csv", ".log", ".ini", ".cfg", ".pdf", ".doc", ".docx"}:
        return "file_text"
    if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico"}:
        return "file_image"
    return "file"
