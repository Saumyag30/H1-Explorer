# 05 Core: velocity axis, baseline, smoothing, components

Modules: `core/line.py`, `core/components.py`

## 1. Settings model `LineSettings`
| Field | Default | Help |
| --- | --- | --- |
| baseline_mode | "auto" | auto = per-file window from its own centre frequency (obs3 v2). manual = user windows |
| emission_vrange_kms | by quadrant (section 3) | v_LSR range that may contain H I; never used for the baseline |
| baseline_same_side_of_dc | true | Take the baseline only on the same side of DC as the emission (Observation3 cold/hot showed a 10 % step across DC) |
| base_dc_gap_kms | 5 | Extra margin beyond the DC mask |
| min_baseline_kms | 20 | Flag BASELINE_TOO_SHORT below this |
| manual_windows_kms | [] | e.g. [(140, 170), (230, 290)] (proposed for 1419.5 MHz, not yet approved) |
| baseline_order | 1 | Polynomial order 0-5 |
| smooth_channels | 4 | Boxcar after calibration (4 x 0.25 = about 1 km/s) |
| rms_window | "baseline" | rms from baseline residuals |

## 2. Functions
- `velocity_axis(freqs, lsr_total) -> v_lsr`: v_topo = c (f0 - f)/f0, v_LSR = v_topo + correction (04). Also `v_of_dc` and the usable velocity range per file (print-out of obs3 cell 4).
- `choose_baseline_windows(v, usable, v_dc, s) -> list[(lo, hi)]`: auto mode per obs3 v2: all usable channels outside emission_vrange, on the same side of DC as the emission if requested, at least dc_mask + base_dc_gap away. Returns the windows and their total width.
- `subtract_baseline(v, T, fit_mask, order)`: polynomial fit on fit_mask; returns T_line, baseline, fit residual rms. Port of `hi_rotation.subtract_baseline`, but with windows given explicitly.
- `smooth(T, n)`: boxcar, masked channels excluded from the average (do not smear the DC gap into neighbours).
- `line_summary(v, T, ok)`: peak T and velocity, integrated intensity (K km/s) and implied column density N_H = 1.823e18 x integral T dv (optically thin, cm^-2), shown with that assumption stated.

## 3. Default emission range by quadrant
| l range | emission_vrange_kms | Source |
| --- | --- | --- |
| 0-83 | (-150, +200) | `hi_rotation.subtract_baseline` default (outer arms at high l to terminal velocity + 30) |
| 83-180 | (-150, +35) | obs3 v2 EMISSION_VRANGE (used there for l = 83-138); components are searched in (-160, +40), its FIT_VRANGE |
| 180-270 | (-50, +150) | placeholder, unverified (to confirm before use) |
| 270-360 | (-200, +150) | placeholder, unverified |
Per pointing override allowed in the UI.

## 4. Gaussian components (components.py)
Port of `decompose` and `flag_component` from obs3 v2 cell 7, used by the outer method (06) and optionally shown for any spectrum.
Settings: fit_vrange (-160, 40) for l 90-180, max_comp 5, min_peak_sigma 5, sigma_bounds (4, 40) km/s, decimate by smooth_channels (neighbouring smoothed channels are not independent), model selection by BIC; reject components with fewer than 3 data points within +/-sigma or amplitude > 1.5 x max + 3 rms.
Flags per component: SIGMA_AT_BOUND (sigma > 0.97 x upper bound), LOW_COVERAGE (< 90 % of +/-2 sigma usable), stored with the coverage value.
Reference: Haud 2000, A&A 364, 83 (Gaussian decomposition of H I profiles).

## 5. Flags
BASELINE_TOO_SHORT, BASELINE_OPPOSITE_SIDE_OF_DC (when the user turns off same-side), BAND_CUTS_LINE (emission range extends beyond the usable band; say by how much), DC_IN_EMISSION (from 02), plus component flags.

## 6. Tests
- Synthetic obs3 files: components at 0, -50, -95 km/s recovered within 2 km/s.
- Auto windows equal the obs3 v2 notebook output for the same synthetic files.
- Smoothing does not move a masked gap.
