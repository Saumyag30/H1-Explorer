"""Synthetic .sdriq writers for tests.

write_sdriq_raw: exact samples, for reader tests.
write_synthetic_sky: port of write_sdriq() from hi_rotation_curve/tests/synthetic_test.py
(rippled bandpass, DC offset, receiver temperature, optional RFI burst); the caller supplies
the brightness-temperature profile as a function of absolute frequency, so no astropy is needed here.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np

FS = 2_400_000
FC = 1_420_000_000


def pack_header(fs: int, fc: int, ts: int, bits: int, bad_crc: bool = False) -> bytes:
    hdr = struct.pack("<IQQII", fs, fc, ts, bits, 0)
    crc = zlib.crc32(hdr) & 0xFFFFFFFF
    if bad_crc:
        crc ^= 0xFFFF
    return hdr + struct.pack("<I", crc)


def write_sdriq_raw(path: Path, iq_int: np.ndarray, *, fs=FS, fc=FC, ts_ms=1_793_107_244_285, bits=16,
                    bad_crc=False, extra_bytes=0) -> None:
    """iq_int: complex-valued array of integers (real = I, imag = Q)."""
    dtype = np.int16 if bits == 16 else np.int32
    out = np.empty(2 * len(iq_int), dtype=dtype)
    out[0::2] = iq_int.real
    out[1::2] = iq_int.imag
    with open(path, "wb") as f:
        f.write(pack_header(fs, fc, ts_ms, bits, bad_crc))
        f.write(out.tobytes())
        f.write(b"\0" * extra_bytes)


def bandpass(f_off, fs=FS):
    x = f_off / (fs / 2)
    roll = 0.5 * (1 - np.tanh((np.abs(x) - 0.9) / 0.03))
    return (1 + 0.25 * np.cos(2 * np.pi * 3.3 * x) + 0.1 * x) * roll


def write_synthetic_sky(path: Path, ts_ms: int, t_of_freq, *, dur=4.0, t_rx=60.0, rfi=False, seed=1,
                        fs=FS, fc=FC) -> None:
    rng = np.random.default_rng(seed)
    n_block = 2 ** 20
    n_total = int(dur * fs) // n_block * n_block
    f_off = np.fft.fftfreq(n_block, 1 / fs)
    psd = bandpass(f_off, fs) * (t_rx + t_of_freq(fc + f_off))
    amp = np.sqrt(psd)
    k = 6.0                                     # counts scale, identical for every file (same gain)
    with open(path, "wb") as f:
        f.write(pack_header(fs, fc, ts_ms, 16))
        for i in range(n_total // n_block):
            w = rng.standard_normal(n_block) + 1j * rng.standard_normal(n_block)
            x = np.fft.ifft(w * amp) * np.sqrt(n_block) * k
            x += 40 + 25j                       # DC offset
            if rfi and i == 3:
                x[1000:60000] *= 30             # broadband burst
            out = np.empty(2 * n_block, dtype=np.int16)
            out[0::2] = np.clip(np.round(x.real), -32768, 32767)
            out[1::2] = np.clip(np.round(x.imag), -32768, 32767)
            f.write(out.tobytes())
