"""Implementasi manual algoritma Run-Length Encoding (RLE) berbasis byte.

Mendukung data teks maupun biner secara lossless menggunakan format kontrol-byte:
- Bit ke-7 bernilai 1 (0x80..0xFF): run berulang, jumlah = (header & 0x7F) + 2 (2..129),
  diikuti oleh 1 byte nilai yang diulang.
- Bit ke-7 bernilai 0 (0x00..0x7F): run literal (tidak berulang), jumlah = header + 1 (1..128),
  diikuti oleh byte mentah sebanyak jumlah tersebut.

Pendekatan ini menjaga ukuran data acak/tidak berulang agar tidak membengkak 2x lipat.
"""

from __future__ import annotations

MAX_RUN_LENGTH = 129      # 2..129 dikodekan sebagai 0x80..0xFF
MAX_LITERAL_LENGTH = 128  # 1..128 dikodekan sebagai 0x00..0x7F


def compress(data: bytes) -> bytes:
    """Mengompresi data byte menggunakan algoritma RLE.

    Args:
        data: Data mentah dalam bentuk bytes.

    Returns:
        Data terkompresi dalam bentuk bytes.
    """
    if not data:
        return b""

    n = len(data)
    out = bytearray()
    i = 0

    while i < n:
        # Hitung panjang pengulangan byte yang sama berturut-turut mulai dari posisi i
        run_len = 1
        current_byte = data[i]
        while (
            i + run_len < n
            and run_len < MAX_RUN_LENGTH
            and data[i + run_len] == current_byte
        ):
            run_len += 1

        if run_len >= 2:
            # Simpan token run berulang: [0x80 | (run_len - 2)][byte_nilai]
            out.append(0x80 | (run_len - 2))
            out.append(current_byte)
            i += run_len
        else:
            # Kumpulkan byte literal hingga menemukan minimal 3 byte berulang
            # (berhenti pada run >= 3 agar blok literal tidak terpecah sia-sia untuk 2 byte)
            lit_start = i
            lit_len = 0
            while i < n and lit_len < MAX_LITERAL_LENGTH:
                # Cek apakah mulai posisi i ada 3 byte identik berturut-turut
                if (
                    i + 2 < n
                    and data[i] == data[i + 1] == data[i + 2]
                ):
                    break
                i += 1
                lit_len += 1

            # Jika loop berhenti tepat di awal run >= 3 namun lit_len masih 0 (tidak mungkin
            # karena sudah dicek run_len < 2), jaga keamanan agar selalu maju minimal 1 byte
            if lit_len == 0:
                lit_len = 1
                i += 1

            out.append(lit_len - 1)
            out.extend(data[lit_start : lit_start + lit_len])

    return bytes(out)


def decompress(compressed: bytes) -> bytes:
    """Mendekompresi data hasil algoritma RLE kembali ke data asli.

    Args:
        compressed: Data terkompresi dalam bentuk bytes.

    Returns:
        Data asli hasil dekompresi dalam bentuk bytes.

    Raises:
        ValueError: Jika data terkompresi rusak atau terpotong.
    """
    if not compressed:
        return b""

    n = len(compressed)
    out = bytearray()
    i = 0

    while i < n:
        header = compressed[i]
        i += 1

        if header & 0x80:
            # Token run berulang: 2..129 pengulangan dari 1 byte berikutnya
            count = (header & 0x7F) + 2
            if i >= n:
                raise ValueError("Data RLE rusak: byte nilai pengulangan hilang.")
            value = compressed[i]
            i += 1
            out.extend(bytes([value]) * count)
        else:
            # Token literal: 1..128 byte mentah berikutnya
            count = header + 1
            if i + count > n:
                raise ValueError("Data RLE rusak: data literal terpotong.")
            out.extend(compressed[i : i + count])
            i += count

    return bytes(out)
