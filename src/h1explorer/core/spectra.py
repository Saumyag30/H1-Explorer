"""FFT spectra and RFI-resistant averaging (spec 02 sections 1-2.2, 2.4).

Ported from hi_rotation.dynamic_spectrum / robust_average. Spectra are linear power in arbitrary
units, fftshifted, ascending in absolute frequency (so velocity descends along the array).
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy.signal import get_window

from h1explorer.core.cache import Cache, file_content_key, make_key
from h1explorer.core.flags import make_flag
from h1explorer.core.io.base import IQReader
from h1explorer.core.io.profile import InstrumentProfile
from h1explorer.core.models import Flag, IQHeader
from h1explorer.core.provenance import make_provenance

Progress = Callable[[float, str], None]

# Settings that change the FFT itself; everything else (RFI, masks) is cheap and must not invalidate the cache.
FFT_FIELDS = ("nfft", "window", "overlap", "chunk_s", "remove_chunk_mean", "time_range_s")

RFI_HIGH_FRACTION = 0.10     # RFI_HIGH when more than this fraction of cells was clipped (spec 02 / 00 section 7)


class Cancelled(Exception):
    """Raised when a job's cancel event is set."""


class SpectraSettings(BaseModel):
    nfft: int = Field(2048, ge=256, le=65536, title="FFT length", description="FFT length (power of 2). 2048 at 2.4 MS/s = 1.17 kHz = 0.25 km/s per channel.")
    window: Literal["hann", "blackman", "hamming", "rect"] = Field("hann", title="FFT window", description="FFT window.")
    overlap: float = Field(0.5, ge=0.0, le=0.75, title="Segment overlap", description="Welch overlap fraction.")
    chunk_s: float = Field(1.0, ge=0.1, le=10.0, title="Time per row (s)", description="Seconds per spectrum before the time average.")
    remove_chunk_mean: bool = Field(True, title="Remove static DC", description="Subtract each chunk's mean IQ before the FFT (removes the static DC offset).")
    rfi_nsigma: float = Field(4.0, ge=2.0, le=10.0, title="Interference threshold (σ)", description="Robust-sigma threshold for dropping chunks and clipping cells.")
    rfi_row_reject: bool = Field(True, title="Drop bursts", description="Drop whole chunks with broadband bursts.")
    rfi_cell_clip: bool = Field(True, title="Clip single cells", description="Clip single (chunk, channel) cells.")
    edge_fraction: float = Field(0.11, ge=0.0, le=0.3, title="Band edge removed", description="Fraction of the band dropped at each end (filter roll-off).")
    dc_mask_khz: float = Field(45.0, ge=0.0, le=300.0, title="DC mask half-width (kHz)", description="Half-width excluded around the centre frequency, kHz.")
    dc_mode: Literal["mask", "interpolate"] = Field("mask", title="DC handling", description="mask: exclude the DC region. interpolate: fill it with a quadratic fitted to its neighbours.")
    spurs_khz: list[tuple[float, float]] = Field(default_factory=list, title="Spur ranges (kHz)", description="Extra (low, high) offsets from the centre frequency to exclude, kHz.")
    time_range_s: tuple[float, float] | None = Field(None, title="Time range (s)", description="Use only this part of the file (start, end), seconds from the file start.")

    @classmethod
    def from_profile(cls, p: InstrumentProfile) -> "SpectraSettings":
        return cls(edge_fraction=p.receiver.edge_fraction, dc_mask_khz=p.receiver.dc_mask_khz,
                   spurs_khz=[tuple(s) for s in p.receiver.spurs_khz])

    def fft_subset(self) -> dict:
        d = self.model_dump()
        return {k: d[k] for k in FFT_FIELDS}


@dataclass
class DynSpec:
    freqs: np.ndarray      # (nfft,) absolute Hz, ascending
    times: np.ndarray      # (n_chunks,) s from file start (chunk centres)
    spec: np.ndarray       # (n_chunks, nfft) float32 linear power


def make_window(name: str, nfft: int) -> np.ndarray:
    """Periodic (DFT-even) windows, the standard for spectral estimation (as scipy.signal.welch uses)."""
    return get_window("boxcar" if name == "rect" else name, nfft, fftbins=True).astype(np.float32)


def dynamic_spectrum(reader: IQReader, path: Path, header: IQHeader, s: SpectraSettings,
                     progress: Progress | None = None, cancel: threading.Event | None = None) -> DynSpec:
    """Welch spectra for consecutive time chunks (spec 02 section 2.1).

    For each chunk: optional mean removal, frames of nfft with the given overlap, window, |FFT|^2
    averaged over frames, scaled by 1/sum(w^2) (so white noise of variance v gives a flat spectrum of v),
    fftshift. Memory: one chunk of IQ plus the output array. A trailing partial chunk is dropped.
    """
    nfft = s.nfft
    sr = header.sample_rate
    chunk = int(round(s.chunk_s * sr))
    chunk -= chunk % nfft
    if chunk < nfft:
        raise ValueError(f"chunk of {s.chunk_s} s is shorter than one FFT of {nfft} samples at {sr:g} S/s")
    win = make_window(s.window, nfft)
    norm = 1.0 / float(np.sum(win.astype(np.float64) ** 2))
    hop = max(1, int(round(nfft * (1.0 - s.overlap))))

    # Chunks are `chunk` samples long (a whole number of FFTs, so slightly under chunk_s); a chunk belongs to
    # time_range_s when its centre time lies inside it.
    n_all = header.n_samples // chunk
    centres = (np.arange(n_all) + 0.5) * chunk / sr
    if s.time_range_s is not None:
        t0, t1 = s.time_range_s
        if not 0 <= t0 < t1:
            raise ValueError("time_range_s must satisfy 0 <= start < end")
        wanted = (centres >= t0) & (centres < t1)
    else:
        wanted = np.ones(n_all, dtype=bool)
    total = max(1, int(wanted.sum()))

    out, times = [], []
    for i, iq in enumerate(reader.iter_chunks(path, header, chunk)):
        if i >= n_all or centres[i] >= (s.time_range_s[1] if s.time_range_s else np.inf):
            break
        if not wanted[i]:
            continue
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if s.remove_chunk_mean:
            iq = iq - iq.mean()
        frames = np.lib.stride_tricks.sliding_window_view(iq, nfft)[::hop]
        X = np.fft.fft(frames * win, axis=1)
        out.append(np.fft.fftshift(np.mean(np.abs(X) ** 2, axis=0) * norm).astype(np.float32))
        times.append(float(centres[i]))
        if progress:
            progress(len(out) / total, f"{Path(path).name}: chunk {len(out)} of {total}")
    if not out:
        raise ValueError(f"{path}: no complete chunk of {s.chunk_s} s in the selected time range")
    freqs = header.center_freq + np.fft.fftshift(np.fft.fftfreq(nfft, 1.0 / sr))
    return DynSpec(freqs=freqs, times=np.array(times), spec=np.array(out))


def cached_dynamic_spectrum(cache: Cache, reader: IQReader, path: Path, header: IQHeader, s: SpectraSettings,
                            progress: Progress | None = None, cancel: threading.Event | None = None) -> tuple[DynSpec, bool]:
    """dynamic_spectrum through the cache. Returns (spectra, cache_hit)."""
    key = make_key("spectra", [file_content_key(path)], s.fft_subset())
    hit = cache.load("spectra", key)
    if hit is not None:
        return DynSpec(hit["freqs"], hit["times"], hit["spec"]), True
    ds = dynamic_spectrum(reader, path, header, s, progress, cancel)
    prov = make_provenance(dynamic_spectrum, settings=s.fft_subset(), inputs={"file": Path(path).name},
                           formula=r"P(f)=\langle|\mathrm{FFT}(w\,x)|^2\rangle/\sum w^2",
                           references=["Welch1967"])
    cache.save("spectra", key, {"freqs": ds.freqs, "times": ds.times, "spec": ds.spec}, prov)
    return ds, False


@dataclass
class AvgSpec:
    mean: np.ndarray                 # (nfft,) RFI-clean time average
    rows_kept: np.ndarray            # (n_chunks,) bool
    clipped_per_channel: np.ndarray  # (nfft,) fraction of kept-chunk cells clipped
    clipped_per_row: np.ndarray      # (n_chunks,) fraction of cells clipped (1.0 for dropped rows)
    flagged_fraction: float          # fraction of all cells not used in the mean
    flags: list[Flag] = field(default_factory=list)


def robust_average(spec: np.ndarray, s: SpectraSettings, times: np.ndarray | None = None,
                   target: str | None = None) -> AvgSpec:
    """Average spectra over time, rejecting impulsive RFI (spec 02 section 2.2; port of hi_rotation.robust_average).

    Row rejection: chunks whose band-median power is more than nsigma robust sigmas from the median of all chunks.
    Cell clipping: per channel, cells more than nsigma robust sigmas from that channel's median over kept chunks.
    Robust sigma = 1.4826 x MAD.
    """
    n_rows, n_ch = spec.shape
    nsig = s.rfi_nsigma
    if s.rfi_row_reject:
        tp = np.median(spec, axis=1)
        mad = 1.4826 * np.median(np.abs(tp - np.median(tp))) + 1e-30
        rows = np.abs(tp - np.median(tp)) < nsig * mad
    else:
        rows = np.ones(n_rows, dtype=bool)
    sub = spec[rows]
    if s.rfi_cell_clip:
        med = np.median(sub, axis=0)
        sig = 1.4826 * np.median(np.abs(sub - med), axis=0) + 1e-30
        mask = np.abs(sub - med) < nsig * sig
    else:
        mask = np.ones(sub.shape, dtype=bool)
    mean = np.sum(np.where(mask, sub, 0.0), axis=0) / np.maximum(mask.sum(axis=0), 1)
    flagged = 1.0 - mask.sum() / spec.size
    per_row = np.ones(n_rows)
    per_row[rows] = 1.0 - mask.mean(axis=1)
    flags: list[Flag] = []
    dropped = int((~rows).sum())
    if dropped:
        when = f" at {', '.join(f'{t:.1f} s' for t in times[~rows])}" if times is not None else ""
        flags.append(make_flag("RFI_ROWS_DROPPED", f"{dropped} of {n_rows} chunks dropped{when}", target=target,
                               data={"dropped": dropped, "total": n_rows}))
    if flagged > RFI_HIGH_FRACTION:
        flags.append(make_flag("RFI_HIGH", f"{100 * flagged:.1f} % of cells were not used in the average", target=target,
                               data={"flagged_fraction": flagged}))
    return AvgSpec(mean=mean, rows_kept=rows, clipped_per_channel=1.0 - mask.mean(axis=0),
                   clipped_per_row=per_row, flagged_fraction=float(flagged), flags=flags)
