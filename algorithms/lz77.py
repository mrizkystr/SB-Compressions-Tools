"""Implementasi manual algoritma LZ77 berbasis sliding window.

Cara kerja:
- Menggunakan search buffer (sliding window, default 4096 byte) dan lookahead buffer.
- Mendeteksi urutan byte berulang menggunakan indeks trigram (3-byte) agar pencarian cepat.
- Menghasilkan token `LZ77Token(offset, length, next_byte)`:
  - Token literal: `(0, 0, byte)` ketika tidak ada kecocokan minimal 3 byte.
  - Token kecocokan (match): `(offset, length, next_byte)` di mana `next_byte` bernilai
    `None` jika kecocokan berakhir tepat di akhir data (EOF).
- Serialisasi biner mengemas token literal berurutan agar data acak tidak membengkak.
"""

from __future__ import annotations

import struct
from collections import defaultdict, deque
from typing import Deque, Dict, List, NamedTuple, Optional

DEFAULT_WINDOW_SIZE = 4096
MIN_MATCH = 3
MAX_MATCH = 130  # 3..130 dikodekan pada 7 bit (0..127) bersama flag 0x80
MAX_LITERAL_BATCH = 126  # header 0x02..0x7F merepresentasikan 1..126 literal

_TAG_MATCH_EOF = 0x01


class LZ77Token(NamedTuple):
    """Representasi satu token LZ77."""

    offset: int
    length: int
    next_byte: Optional[int]


def tokenize(
    data: bytes,
    window_size: int = DEFAULT_WINDOW_SIZE,
    max_match: int = MAX_MATCH,
) -> List[LZ77Token]:
    """Mengubah data mentah menjadi daftar token LZ77.

    Args:
        data: Data asli dalam bentuk bytes.
        window_size: Ukuran sliding window (1..65535 byte).
        max_match: Panjang kecocokan maksimum per token (3..130).

    Returns:
        Daftar objek LZ77Token.
    """
    if not (1 <= window_size <= 65535):
        raise ValueError("window_size harus berada di antara 1 dan 65535.")
    if not (MIN_MATCH <= max_match <= MAX_MATCH):
        raise ValueError(f"max_match harus berada di antara {MIN_MATCH} dan {MAX_MATCH}.")

    n = len(data)
    if n == 0:
        return []

    tokens: List[LZ77Token] = []
    # Simpan maks 32 posisi terakhir untuk setiap prefix 3-byte agar kompleksitas tetap O(N)
    trigrams: Dict[bytes, Deque[int]] = defaultdict(lambda: deque(maxlen=32))

    pos = 0
    while pos < n:
        best_offset = 0
        best_len = 0

        if pos + MIN_MATCH <= n:
            key = data[pos : pos + MIN_MATCH]
            candidates = trigrams.get(key)
            if candidates:
                min_pos = max(0, pos - window_size)
                max_possible_len = min(max_match, n - pos)

                # Iterasi dari kandidat terdekat (paling baru) agar offset sekecil mungkin
                for cand in reversed(candidates):
                    if cand < min_pos:
                        break
                    # Periksa cepat byte ke-best_len sebelum menghitung panjang penuh
                    if best_len >= MIN_MATCH and data[cand + best_len] != data[pos + best_len]:
                        # Tetap cek dari awal hanya jika perlu; namun cepatnya cek ujung dulu
                        # Catatan: cand + best_len aman karena cand < pos dan best_len <= n - pos?
                        # Tunggu: cand + best_len bisa >= pos (overlap), tetap < n karena pos + best_len < n!
                        continue

                    match_len = 0
                    while (
                        match_len < max_possible_len
                        and data[cand + match_len] == data[pos + match_len]
                    ):
                        match_len += 1

                    if match_len > best_len:
                        best_len = match_len
                        best_offset = pos - cand
                        if best_len == max_possible_len:
                            break

        if best_len >= MIN_MATCH:
            has_next = pos + best_len < n
            next_b = data[pos + best_len] if has_next else None
            tokens.append(LZ77Token(best_offset, best_len, next_b))

            advance = best_len + (1 if has_next else 0)
            # Daftarkan trigram di sepanjang rentang yang baru dilewati
            end_index = min(pos + advance, n - MIN_MATCH + 1)
            for idx in range(pos, end_index):
                trigrams[data[idx : idx + MIN_MATCH]].append(idx)
            pos += advance
        else:
            tokens.append(LZ77Token(0, 0, data[pos]))
            if pos + MIN_MATCH <= n:
                trigrams[data[pos : pos + MIN_MATCH]].append(pos)
            pos += 1

    return tokens


def serialize_tokens(tokens: List[LZ77Token]) -> bytes:
    """Mengemas daftar token LZ77 ke format biner yang efisien."""
    if not tokens:
        return b""

    out = bytearray()
    literal_buf = bytearray()

    def _flush_literals() -> None:
        if not literal_buf:
            return
        idx = 0
        total = len(literal_buf)
        while idx < total:
            chunk_len = min(MAX_LITERAL_BATCH, total - idx)
            # Header 0x02..0x7F menandakan blok literal dengan panjang = header - 1
            out.append(chunk_len + 1)
            out.extend(literal_buf[idx : idx + chunk_len])
            idx += chunk_len
        literal_buf.clear()

    for offset, length, next_byte in tokens:
        if offset == 0 and length == 0:
            if next_byte is None:
                raise ValueError("Token literal LZ77 harus memiliki next_byte.")
            literal_buf.append(next_byte)
        else:
            _flush_literals()
            if next_byte is not None:
                out.append(0x80 | (length - MIN_MATCH))
                out.extend(struct.pack("<HB", offset, next_byte))
            else:
                out.append(_TAG_MATCH_EOF)
                out.extend(struct.pack("<HB", offset, length))

    _flush_literals()
    return bytes(out)


def deserialize_tokens(compressed: bytes) -> List[LZ77Token]:
    """Membaca kembali daftar token LZ77 dari stream biner."""
    if not compressed:
        return []

    tokens: List[LZ77Token] = []
    n = len(compressed)
    i = 0

    while i < n:
        header = compressed[i]
        i += 1

        if header & 0x80:
            # Match dengan next_byte
            if i + 3 > n:
                raise ValueError("Data LZ77 rusak: token match terpotong.")
            length = (header & 0x7F) + MIN_MATCH
            offset, next_byte = struct.unpack_from("<HB", compressed, i)
            i += 3
            tokens.append(LZ77Token(offset, length, next_byte))
        elif header == _TAG_MATCH_EOF:
            # Match di akhir file tanpa next_byte
            if i + 3 > n:
                raise ValueError("Data LZ77 rusak: token match EOF terpotong.")
            offset, length = struct.unpack_from("<HB", compressed, i)
            i += 3
            tokens.append(LZ77Token(offset, length, None))
        elif 0x02 <= header <= 0x7F:
            # Batch literal
            count = header - 1
            if i + count > n:
                raise ValueError("Data LZ77 rusak: blok literal terpotong.")
            for b in compressed[i : i + count]:
                tokens.append(LZ77Token(0, 0, b))
            i += count
        else:
            raise ValueError(f"Data LZ77 rusak: tag header tidak dikenal ({header:#x}).")

    return tokens


def detokenize(tokens: List[LZ77Token]) -> bytes:
    """Merekonstruksi data asli dari daftar token LZ77."""
    if not tokens:
        return b""

    out = bytearray()
    for offset, length, next_byte in tokens:
        if offset == 0 and length == 0:
            if next_byte is None:
                raise ValueError("Token literal LZ77 tidak valid (next_byte kosong).")
            out.append(next_byte)
        else:
            if offset <= 0 or offset > len(out):
                raise ValueError(
                    f"Data LZ77 rusak: offset {offset} tidak valid untuk ukuran buffer {len(out)}."
                )
            start = len(out) - offset
            # Salin byte per byte agar mendukung kecocokan tumpang-tindih (overlapping)
            for idx in range(length):
                out.append(out[start + idx])
            if next_byte is not None:
                out.append(next_byte)

    return bytes(out)


def compress(data: bytes, window_size: int = DEFAULT_WINDOW_SIZE) -> bytes:
    """Mengompresi data byte menggunakan algoritma LZ77.

    Args:
        data: Data asli dalam bentuk bytes.
        window_size: Ukuran sliding window (default 4096 byte).

    Returns:
        Data terkompresi dalam bentuk bytes.
    """
    if not data:
        return b""
    tokens = tokenize(data, window_size=window_size)
    return serialize_tokens(tokens)


def decompress(compressed: bytes) -> bytes:
    """Mendekompresi data hasil LZ77 kembali ke data asli.

    Args:
        compressed: Data terkompresi dalam bentuk bytes.

    Returns:
        Data asli hasil dekompresi.
    """
    if not compressed:
        return b""
    tokens = deserialize_tokens(compressed)
    return detokenize(tokens)
