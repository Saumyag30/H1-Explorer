# 02 Core: spectra, RFI rejection, masks, instrument diagnostic

Modules: `core/spectra.py`, `core/masks.py`, `core/diagnostics.py`

## 1. Settings model `SpectraSettings`
| Field | Default | Bounds | Help |
| --- | --- | --- | --- |
| nfft | 2048 | power of 2, 256-65536 | FFT length. 2048 at 2.4 MS/s = 1.17 kHz = 0.25 km/s per channel |
| window | "hann" | hann, blackman, hamming, rect | FFT window |
| overlap | 0.5 | 0-0.75 | Welch overlap |
| chunk_s | 1.0 | 0.1-10 | Seconds per spectrum before the time average |
| remove_chunk_mean | true | | Subtract each chunk's mean IQ before FFT (removes static DC) |
| rfi_nsigma | 4.0 | 2-10 | Robust-sigma threshold for dropping chunks and clipping cells |
| rfi_row_reject | true | | Drop whole chunks with broadband bursts |
| rfi_cell_clip | true | | Clip single (chunk, channel) cells |
| edge_fraction | profile (0.11) | 0-0.3 | Fraction of band dropped at each end (filter roll-off) |
| dc_mask_khz | profile (45) | 0-300 | Half-width excluded around the centre frequency |
| dc_mode | "mask" | mask, interpolate | Mask = exclude (v3 notebook). Interpolate = quadratic fill (hi_rotation.py, 6 kHz) |
| spurs_khz | profile ([]) | list of (lo, hi) offsets | Extra offset ranges to exclude |
| time_range_s | null | (start, end) | Use only part of the file |

## 2. Functions
### 2.1 `dynamic_spectrum(reader, path, header, s) -> DynSpec`
Port of `hi_rotation.dynamic_spectrum`. For each chunk: optional mean removal, frames of nfft with the given overlap, window, |FFT|^2 averaged, scaled by 1/sum(w^2), fftshift.
Returns `freqs (nfft,)` absolute Hz ascending, `times (n_chunks,)` s from start, `spec (n_chunks, nfft)` float32.
Must report progress through a callback `progress(fraction, message)` every chunk, and support cancellation via a `threading.Event`.
Memory: never more than one chunk of IQ plus the output array.

### 2.2 `robust_average(spec, s) -> AvgSpec`
Port of `hi_rotation.robust_average`:
- Row rejection: band median per chunk; drop chunks more than nsigma x 1.4826 x MAD from the median.
- Cell clipping: per channel median and MAD over kept chunks; ignore cells beyond nsigma.
- Returns mean power, `rows_kept` (bool per chunk), `cell_mask` summary (fraction clipped per channel, per chunk), and `flagged_fraction`.
- Flags: RFI_ROWS_DROPPED (info with count and times), RFI_HIGH (warning if > 10 % of cells clipped).

### 2.3 `build_masks(freqs, center_freq, sample_rate, s) -> Masks`
Returns separate boolean arrays so the UI can colour them: `edge_ok`, `dc_ok`, `spur_ok`, and `usable = edge_ok & dc_ok & spur_ok`. Port of `masks()` from the obs3 v2 notebook plus `clean_dc_and_edges` (for interpolate mode).

### 2.4 Cache
`(file id, file size, mtime, SpectraSettings subset that affects the FFT)` -> npz with freqs, times, spec (float32) and the robust average. Settings that only affect masks must not invalidate the FFT cache. Cache lives in `<workspace>/cache/spectra/`. A 66 s file at 2.4 MS/s should take about 10-20 s first time and under 0.5 s from cache (measure and record).

### 2.5 `clip_fraction` (from the reader) -> flag CLIPPING if above 0.01 %.

## 3. Instrument diagnostic (diagnostics.py)
Port of cell 5 of `rotationNew_v3.ipynb` (the "instrument or sky?" check). Inputs: hot and cold average spectra.
- `ratio = cold / savgol(hot, ~70 kHz, order 3)` on usable channels.
- Detect a step across DC: median ratio in [-200, -50] kHz vs [+50, +200] kHz; flag COLD_STEP_AT_DC when the difference is > 2 % (Observation3 showed about 10 %).
- Detect ripple: FFT of the detrended ratio over offsets +50 to +950 kHz; flag RIPPLE_DETECTED when a peak at period 10-50 kHz exceeds 1 % amplitude (Observation3: about 2.5 % at 15-20 kHz).
- Detect spurs: channels where |ratio - running median (31 ch)| > 6 robust sigma, grouped into ranges; suggest them as `spurs_khz` (user must accept; never applied automatically).
- Table: for each sky file, where the DC and each suggested spur fall in v_LSR (needs 04). Flag DC_IN_EMISSION when the DC lies inside the expected emission range for that l (05 section 3).

## 4. Outputs used by the UI
- Waterfall (time x frequency) per file, downsampled to at most 512 x 1024 for display, with dropped rows marked.
- Average spectrum (dB and linear), mask bands.
- Diagnostic ratio plot with step, ripple and spur annotations.

## 5. Tests
- Synthetic file with an RFI burst: the burst chunk is dropped; average within 0.5 % of truth.
- Mask widths match settings to one channel.
- Cache hit when only dc_mask_khz changes.
- Diagnostic finds the injected +810 kHz ripple and a 10 % step in the synthetic obs3 generator (`observation3/tests/make_synthetic_obs3.py`).
- Cancellation stops within one chunk.
