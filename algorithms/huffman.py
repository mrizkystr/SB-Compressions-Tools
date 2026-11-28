"""Implementasi manual algoritma Huffman Coding menggunakan Tree dan Priority Queue.

Langkah kompresi:
1. Hitung frekuensi kemunculan setiap nilai byte (0..255).
2. Bangun Huffman Tree dari bawah ke atas menggunakan min-heap (`heapq`).
3. Hasilkan kode biner (panjang bervariasi) untuk setiap byte dari tree.
4. Enkode seluruh byte menjadi aliran bit dan kemas ke dalam bytes.
5. Simpan metadata frekuensi beserta ukuran asli agar Huffman Tree dapat
   dibangun ulang secara identik saat dekompresi.
"""

from __future__ import annotations

import heapq
import struct
from collections import Counter
from typing import Dict, Optional, Tuple

# Mapping lebar byte frekuensi agar metadata tetap ringkas pada file kecil maupun besar
_FREQ_FORMATS = {
    1: "B",
    2: "H",
    4: "I",
    8: "Q",
}


class HuffmanNode:
    """Node pada pohon biner Huffman."""

    __slots__ = ("freq", "symbol", "left", "right")

    def __init__(
        self,
        freq: int,
        symbol: Optional[int] = None,
        left: Optional["HuffmanNode"] = None,
        right: Optional["HuffmanNode"] = None,
    ) -> None:
        self.freq = freq
        self.symbol = symbol
        self.left = left
        self.right = right

    @property
    def is_leaf(self) -> bool:
        return self.symbol is not None


def count_frequencies(data: bytes) -> Dict[int, int]:
    """Menghitung frekuensi setiap byte (0..255) pada data."""
    return dict(Counter(data))


def build_huffman_tree(freq_map: Dict[int, int]) -> Optional[HuffmanNode]:
    """Membangun Huffman Tree secara deterministik menggunakan Priority Queue (`heapq`).

    Args:
        freq_map: Dictionary berisi pasangan {nilai_byte: frekuensi}.

    Returns:
        Root node dari Huffman Tree, atau None jika freq_map kosong.
    """
    if not freq_map:
        return None

    # Heap berisi tuple (frekuensi, id_pengurut, node) agar perbandingan tie-break
    # selalu deterministik dan tidak membandingkan objek HuffmanNode secara langsung.
    heap: list[Tuple[int, int, HuffmanNode]] = []
    for symbol, freq in sorted(freq_map.items()):
        if freq > 0:
            heapq.heappush(heap, (freq, symbol, HuffmanNode(freq=freq, symbol=symbol)))

    if not heap:
        return None

    next_internal_id = 256
    while len(heap) > 1:
        freq_left, _, left_node = heapq.heappop(heap)
        freq_right, _, right_node = heapq.heappop(heap)

        merged = HuffmanNode(
            freq=freq_left + freq_right,
            symbol=None,
            left=left_node,
            right=right_node,
        )
        heapq.heappush(heap, (merged.freq, next_internal_id, merged))
        next_internal_id += 1

    return heap[0][2]


def generate_codes(root: Optional[HuffmanNode]) -> Dict[int, Tuple[int, int]]:
    """Menghasilkan tabel kode Huffman dari tree dalam format {byte: (kode_int, panjang_bit)}.

    Menyimpan (kode_int, panjang_bit) memungkinkan proses pengemasan bit yang jauh
    lebih cepat daripada penggabungan string biner berulang kali.
    """
    if root is None:
        return {}

    codes: Dict[int, Tuple[int, int]] = {}

    # Kasus khusus: file hanya terdiri dari 1 jenis byte unik
    if root.is_leaf:
        assert root.symbol is not None
        codes[root.symbol] = (0, 1)
        return codes

    def _traverse(node: HuffmanNode, code_int: int, bit_len: int) -> None:
        if node.is_leaf:
            assert node.symbol is not None
            codes[node.symbol] = (code_int, bit_len)
            return
        if node.left is not None:
            _traverse(node.left, code_int << 1, bit_len + 1)
        if node.right is not None:
            _traverse(node.right, (code_int << 1) | 1, bit_len + 1)

    _traverse(root, 0, 0)
    return codes


def generate_code_strings(root: Optional[HuffmanNode]) -> Dict[int, str]:
    """Menghasilkan representasi string biner kode Huffman (berguna untuk inspeksi/debugging)."""
    codes = generate_codes(root)
    return {sym: format(code_int, f"0{bit_len}b") for sym, (code_int, bit_len) in codes.items()}


def serialize_metadata(original_size: int, freq_map: Dict[int, int]) -> bytes:
    """Menyerialisasi ukuran asli dan tabel frekuensi menjadi metadata biner ringkas."""
    if original_size == 0 or not freq_map:
        return b""

    max_freq = max(freq_map.values())
    if max_freq <= 0xFF:
        width = 1
    elif max_freq <= 0xFFFF:
        width = 2
    elif max_freq <= 0xFFFFFFFF:
        width = 4
    else:
        width = 8

    fmt = _FREQ_FORMATS[width]
    items = sorted(freq_map.items())
    buf = bytearray(struct.pack("<QHB", original_size, len(items), width))
    entry_fmt = f"<B{fmt}"
    for symbol, freq in items:
        buf.extend(struct.pack(entry_fmt, symbol, freq))
    return bytes(buf)


def deserialize_metadata(metadata: bytes) -> Tuple[int, Dict[int, int]]:
    """Membaca kembali ukuran asli dan tabel frekuensi dari metadata biner."""
    if not metadata:
        return 0, {}

    header_size = struct.calcsize("<QHB")
    if len(metadata) < header_size:
        raise ValueError("Metadata Huffman rusak: header terlalu pendek.")

    original_size, num_unique, width = struct.unpack("<QHB", metadata[:header_size])
    if width not in _FREQ_FORMATS:
        raise ValueError(f"Metadata Huffman rusak: lebar frekuensi tidak valid ({width}).")

    fmt = _FREQ_FORMATS[width]
    entry_fmt = f"<B{fmt}"
    entry_size = struct.calcsize(entry_fmt)
    expected_len = header_size + num_unique * entry_size
    if len(metadata) != expected_len:
        raise ValueError("Metadata Huffman rusak: panjang tabel frekuensi tidak sesuai.")

    freq_map: Dict[int, int] = {}
    offset = header_size
    for _ in range(num_unique):
        symbol, freq = struct.unpack_from(entry_fmt, metadata, offset)
        freq_map[symbol] = freq
        offset += entry_size

    return original_size, freq_map


def compress(data: bytes) -> Tuple[bytes, bytes]:
    """Mengompresi data menggunakan Huffman Coding.

    Args:
        data: Data asli dalam bentuk bytes.

    Returns:
        Tuple (compressed_bytes, metadata_bytes).
    """
    if not data:
        return b"", b""

    freq_map = count_frequencies(data)
    root = build_huffman_tree(freq_map)
    codes = generate_codes(root)
    metadata = serialize_metadata(len(data), freq_map)

    # Kemas aliran bit ke dalam byte array menggunakan akumulator bit integer
    out = bytearray()
    bit_buf = 0
    bit_count = 0

    for byte in data:
        code_int, code_len = codes[byte]
        bit_buf = (bit_buf << code_len) | code_int
        bit_count += code_len

        while bit_count >= 8:
            bit_count -= 8
            out.append((bit_buf >> bit_count) & 0xFF)
            bit_buf &= (1 << bit_count) - 1

    # Sisakan padding bit nol di sebelah kanan untuk byte terakhir
    if bit_count > 0:
        out.append((bit_buf << (8 - bit_count)) & 0xFF)

    return bytes(out), metadata


def decompress(compressed: bytes, metadata: bytes) -> bytes:
    """Mendekompresi data Huffman menggunakan metadata untuk membangun ulang Huffman Tree.

    Args:
        compressed: Aliran bit terkompresi dalam bentuk bytes.
        metadata: Metadata tabel frekuensi dan ukuran asli.

    Returns:
        Data asli hasil dekompresi.

    Raises:
        ValueError: Jika metadata atau data terkompresi rusak/tidak valid.
    """
    if not metadata and not compressed:
        return b""

    original_size, freq_map = deserialize_metadata(metadata)
    if original_size == 0:
        return b""

    root = build_huffman_tree(freq_map)
    if root is None:
        raise ValueError("Data Huffman rusak: pohon Huffman tidak dapat dibangun.")

    # Kasus khusus: hanya 1 jenis byte unik
    if root.is_leaf:
        assert root.symbol is not None
        min_bytes = (original_size + 7) // 8
        if len(compressed) < min_bytes:
            raise ValueError("Data Huffman rusak: panjang payload terlalu pendek.")
        return bytes([root.symbol]) * original_size

    out = bytearray()
    node = root
    for byte in compressed:
        # Baca bit dari MSB (bit ke-7) ke LSB (bit ke-0)
        for shift in (7, 6, 5, 4, 3, 2, 1, 0):
            bit = (byte >> shift) & 1
            next_node = node.right if bit else node.left
            if next_node is None:
                raise ValueError("Data Huffman rusak: lintasan pohon tidak valid.")
            node = next_node
            if node.is_leaf:
                assert node.symbol is not None
                out.append(node.symbol)
                if len(out) == original_size:
                    return bytes(out)
                node = root

    raise ValueError("Data Huffman rusak: data terkompresi terpotong sebelum ukuran asli tercapai.")


def compress_standalone(data: bytes) -> bytes:
    """Menggabungkan metadata dan data terkompresi menjadi satu blob tunggal (untuk uji mandiri)."""
    compressed, metadata = compress(data)
    return struct.pack("<I", len(metadata)) + metadata + compressed


def decompress_standalone(blob: bytes) -> bytes:
    """Mendekompresi blob tunggal hasil `compress_standalone`."""
    if len(blob) < 4:
        raise ValueError("Blob Huffman rusak: header ukuran metadata hilang.")
    (meta_len,) = struct.unpack("<I", blob[:4])
    if 4 + meta_len > len(blob):
        raise ValueError("Blob Huffman rusak: metadata terpotong.")
    metadata = blob[4 : 4 + meta_len]
    compressed = blob[4 + meta_len :]
    return decompress(compressed, metadata)
