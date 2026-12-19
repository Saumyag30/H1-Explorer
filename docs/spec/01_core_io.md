# 01 Core: file reading, file names, instrument profile, session scan

Package: `h1explorer.core.io`

## 1. Reader plugin interface (io/base.py)
```
class IQReader(Protocol):
    name: str                                  # "sdriq"
    extensions: tuple[str, ...]                # (".sdriq",)
    def sniff(path) -> bool                    # cheap check (extension + magic/size)
    def read_header(path, hints: ReaderHints) -> IQHeader
    def iter_chunks(path, header, chunk_samples: int) -> Iterator[np.ndarray]   # complex64, scaled to [-1, 1)
    def clip_fraction(path, header, max_chunks=10) -> float                    # fraction of samples at full scale
```
- Registry: `READERS = {"sdriq": SdriqReader(), ...}`. A reader is chosen by `sniff`, or forced by the user per file.
- `ReaderHints` carries values a format cannot store (sample rate, centre frequency, start time, dtype) taken from the instrument profile or the user.
- All readers stream with `np.memmap` and never load a whole file. Close the memmap explicitly when done (Windows keeps files locked otherwise).
- A trailing partial chunk is dropped (same as current code) and the number of dropped samples is reported in provenance.

## 2. Readers
### 2.1 sdriq (version 1, required)
Port `read_header` and `iter_iq_chunks` from `hi_rotation.py` unchanged:
- 32-byte little-endian header `<IQQIII>`: uint32 sample rate, uint64 centre frequency (Hz), uint64 start timestamp, uint32 sample size in bits, uint32 filler, uint32 CRC32 of the first 28 bytes.
- Timestamp: ms if the value is above 1e11, else seconds (SDRangel changed this at 6.16.2).
- 16-bit samples are int16; 24-bit samples are stored in int32 containers and scaled by 1/8388608; 16-bit scaled by 1/32768.
- `n_samples = (filesize - 32) // (2 * bytes_per_component)`.
- If `(filesize - 32)` is not a multiple of the sample size, add flag TRUNCATED_FILE.

### 2.2 raw_iq (version 1, simple)
Headerless interleaved I/Q: dtypes cu8 (rtl-sdr, offset 127.5), cs8, cs16, cf32. Sample rate, centre frequency and start time come from hints or a sidecar JSON file with the same base name. Time source is "filename" or "user".

### 2.3 sigmf (version 1.1)
Read `.sigmf-meta` (JSON: `core:sample_rate`, `captures[0].core:frequency`, `captures[0].core:datetime`, `core:datatype`) and memory-map `.sigmf-data`. Only the first capture segment in v1.1; warn if there are more.

### 2.4 wav_iq (later)
Two-channel WAV IQ (SDR# / SDRuno style); centre frequency from the `auxi` chunk if present, else hints.

Pre-averaged spectra (for example SDRangel Radio Astronomy plugin CSV, rtl_power) are a later "SpectrumSource" path that enters the pipeline after step 02. Leave a stub interface `SpectrumSource` with `read() -> (freqs, power, times)` but do not implement it in v1.

## 3. File-name parser (io/filename.py)
The current convention, from `run_analysis.py` and the notebooks:
```
<Prefix>_<elev>deg_<az>degNorth_<free text>[_HOTCAL|_COLD_cal|_COLD_CAL].<YYYY-MM-DD>T<HH>_<MM>_<SS>_<mmm>.sdriq
e.g. Observation3_55deg_33degNorth_7_01pmIST.2026-10-27T13_31_45_621.sdriq
     Observation2_50deg_289degNorth_6_45pmIST_COLD_CAL.2026-10-24T13_15_02_100.sdriq
```
- Parsing rules live in the instrument profile as a list of named regex patterns, so other users can add their own. The default pattern is:
  `(?P<prefix>[^_]+)_(?P<el>\d+(?:\.\d+)?)deg_(?P<az>\d+(?:\.\d+)?)degNorth_(?P<text>.*?)\.(?P<d>\d{4}-\d\d-\d\d)T(?P<h>\d\d)_(?P<m>\d\d)_(?P<s>\d\d)_(?P<ms>\d+)\.sdriq$`
- Role from `text`, case-insensitive: contains "HOT" -> hot; contains "COLD" -> cold; else sky.
- Azimuth is always from north through east (confirmed 2026-12-19: naming is always as in the existing files). Any other form is NAME_UNPARSED.
- Elevation above 90: altitude = 180 - el, azimuth unchanged, flag ELEVATION_OVER_90_APPLIED (info).
- If no pattern matches: role "unknown", flag NAME_UNPARSED, and the user types alt, az and role in the table (10, step 1).
- The name time is only a cross-check of the header time. Flag TIME_MISMATCH when they differ by more than 2 s.

## 4. Instrument profile (io/profile.py)
TOML file, validated by a pydantic model. Shipped default `data/profiles/horn_rsp1b_patiala.toml`:
```
[profile]
name = "Horn + RSP1B, Patiala"
[site]
lat_deg = 30.353333      # 30 21 12.0 N
lon_deg = 76.370778      # 76 22 14.8 E
height_m = 250
[antenna]
kind = "pyramidal horn 750 x 600 mm"
hpbw_deg = 20.0          # measured range about 19-21; to be replaced by drift-scan result
beam_shape = "gaussian"
pointing_offset_alt_deg = 0.0   # from the Sun drift scan when available
pointing_offset_az_deg = 0.0
pointing_error_deg = 2.0        # 1-sigma, used in error propagation
[receiver]
mode = "zero-IF"         # zero-IF means a DC spike at the centre frequency
reader = "sdriq"
edge_fraction = 0.11     # verified at 2.4 MS/s only
dc_mask_khz = 45.0       # from the Observation2 diagnostic
spurs_khz = []           # e.g. [[760, 860]] for Observation2; off by default
[calibration]
t_hot_k = 270.0          # ground, estimate (0.9 x 295 K + 0.1 x 10 K)
t_cold_k = 15.0          # high-latitude sky incl. CMB, continuum, atmosphere, spillover; estimate
hot_method = "ground"
cold_method = "high-latitude sky"
[filenames]
patterns = ["<default pattern above>"]
```
Each value has a `source` note in the file (comment) and the UI shows it.
Users can copy and edit the profile in the app (10, step 0). The profile used is copied into `session.json`.

## 5. Session scan (io/scan.py)
`scan_folder(data_dir, profile, recursive=False) -> list[FileEntry]`
1. List files with known extensions (case-insensitive) using pathlib. Do not follow symlinks.
2. For each: sniff reader, read header (fast, header only), parse name, apply el>90 rule, set role.
3. Compute flags: CRC_FAIL, TRUNCATED_FILE, NAME_UNPARSED, TIME_MISMATCH, SHORT_FILE (duration < 20 s default), CENTER_FREQ_DIFFERS / SAMPLE_RATE_DIFFERS (compared with the most common value among sky files), NO_HOT, NO_COLD, MULTIPLE_HOT/COLD, CAL_FAR_IN_TIME.
4. Group by prefix ("Observation2", "Observation3") so the user can pick one session from a folder holding several.
5. Default hot/cold choice when there are several: the one closest in time to the middle of the sky files (same rule as the v3 notebook). All candidates are listed for the user.
6. `clip_fraction` is computed lazily (only when the user opens the file detail), because it reads data.

Performance: scanning 50 files must take under 2 s (header reads only).

## 6. Tests
- Header parse of a synthetic 16-bit and 24-bit file; CRC good and bad.
- File-name parser: all example names above, a HOTCAL, a COLD_cal, a COLD_CAL, an el = 100 case, an unparsable name.
- Folder with two prefixes is grouped correctly.
- Hot/cold auto choice picks the nearest in time.
- Memmap released: the test deletes the file right after reading on Windows CI.
