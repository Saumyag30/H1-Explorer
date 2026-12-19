"""SDRangel .sdriq reader (spec 01 section 2.1). Ported from hi_rotation.read_header / iter_iq_chunks.

Header, 32 bytes little-endian ``<IQQIII``: uint32 sample rate, uint64 centre frequency (Hz),
uint64 start timestamp, uint32 sample size (bits), uint32 filler, uint32 CRC32 of the first 28 bytes.
"""

from __future__ import annotations

import os
import struct
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import numpy as np

from h1explorer.core.io.base import ReaderHints
from h1explorer.core.models import IQHeader

HEADER_BYTES = 32


def _bytes_per_component(bits: int, path: Path | str = "") -> int:
    if bits == 16:
        return 2
    if bits in (24, 32):
        return 4              # 24-bit samples are stored in 32-bit containers
    raise ValueError(f"{path}: unsupported sample size {bits}")


def timestamp_to_seconds(raw: int) -> float:
    """SDRangel >= 6.16.2 writes milliseconds, older versions seconds.
    A value above 1e11 cannot be seconds (that would be the year 5138)."""
    return raw / 1000.0 if raw > 1e11 else float(raw)


def _iso_utc(unix_seconds: float) -> str:
    dt = datetime.fromtimestamp(unix_seconds, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


class SdriqReader:
    name = "sdriq"
    extensions = (".sdriq",)

    def sniff(self, path: Path) -> bool:
        path = Path(path)
        return path.suffix.lower() in self.extensions and path.stat().st_size >= HEADER_BYTES

    def read_header(self, path: Path, hints: ReaderHints | None = None) -> IQHeader:
        path = Path(path)
        with open(path, "rb") as f:
            hdr = f.read(HEADER_BYTES)
        if len(hdr) < HEADER_BYTES:
            raise ValueError(f"{path}: shorter than the 32-byte header")
        sr, fc, ts, ssize, _filler, crc = struct.unpack("<IQQIII", hdr)
        crc_ok = (zlib.crc32(hdr[:28]) & 0xFFFFFFFF) == crc
        bpc = _bytes_per_component(ssize, path)
        n = (os.path.getsize(path) - HEADER_BYTES) // (2 * bpc)
        return IQHeader(sample_rate=float(sr), center_freq=float(fc),
                        start_time=_iso_utc(timestamp_to_seconds(ts)),
                        duration_s=n / sr, n_samples=n, bits=ssize, crc_ok=crc_ok,
                        time_source="header")

    def truncated_bytes(self, path: Path, header: IQHeader) -> int:
        """Bytes after the last whole complex sample (0 for a clean file)."""
        bpc = _bytes_per_component(header.bits)
        return (os.path.getsize(path) - HEADER_BYTES) % (2 * bpc)

    @staticmethod
    def _open_raw(path: Path, header: IQHeader):
        dtype = np.int16 if _bytes_per_component(header.bits) == 2 else np.int32
        raw = np.memmap(path, dtype=dtype, mode="r", offset=HEADER_BYTES,
                        shape=(header.n_samples * 2,))
        full_scale = 32768.0 if dtype == np.int16 else 8388608.0
        return raw, full_scale

    @staticmethod
    def _close(raw) -> None:
        # Windows keeps a file locked while it is mapped (spec 01 section 1).
        # Close explicitly if no array view still exports the buffer; otherwise the
        # mapping is released when the caller drops its last reference (CPython refcounting).
        mm = getattr(raw, "_mmap", None)
        if mm is not None:
            try:
                mm.close()
            except BufferError:
                pass

    def iter_chunks(self, path: Path, header: IQHeader, chunk_samples: int) -> Iterator[np.ndarray]:
        raw, full_scale = self._open_raw(Path(path), header)
        scale = 1.0 / full_scale
        try:
            for start in range(0, header.n_samples - chunk_samples + 1, chunk_samples):
                seg = np.asarray(raw[2 * start: 2 * (start + chunk_samples)], dtype=np.float32)
                iq = (seg[0::2] + 1j * seg[1::2]).astype(np.complex64)
                yield iq * np.float32(scale)
        finally:
            self._close(raw)
            del raw

    def clip_fraction(self, path: Path, header: IQHeader, max_chunks: int = 10) -> float:
        """Fraction of samples at full scale in the first `max_chunks` chunks of 1 s."""
        raw, full_scale = self._open_raw(Path(path), header)
        try:
            chunk = int(round(header.sample_rate))
            n_chunks = min(max_chunks, header.n_samples // chunk) if chunk > 0 else 0
            if n_chunks == 0:
                n_use = header.n_samples
            else:
                n_use = n_chunks * chunk
            seg = np.array(raw[: 2 * n_use])        # copy: no view of the map survives
            if seg.size == 0:
                return 0.0
            limit = int(full_scale) - 1                # 32767 or 8388607
            return float(np.count_nonzero(np.abs(seg.astype(np.int64)) >= limit) / seg.size)
        finally:
            self._close(raw)
            del raw
