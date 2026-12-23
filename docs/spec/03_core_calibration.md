# 03 Core: calibration

Module: `core/calibration.py`. Port of `smooth_gain`, `interpolate_over`, `remove_line_from_reference`, `make_calibration`, `calibrate` from `hi_rotation.py` and cell 6 of `rotationNew_v3.ipynb`.

## 1. Settings model `CalibrationSettings`
| Field | Default | Help |
| --- | --- | --- |
| t_hot_k | profile (270) | Brightness temperature of the hot load (ground). Estimate unless measured |
| t_cold_k | profile (15) | Temperature seen on the cold field (CMB 2.7 + continuum about 1 + atmosphere about 2.6 + spillover 5-10). Estimate |
| hot_file, cold_file | auto (nearest in time) | Which files are the loads |
| gain_smoothing_khz | 70 | Savitzky-Golay window for hot and cold before forming G (odd number of channels) |
| gain_smoothing_order | 3 | Savitzky-Golay order |
| remove_cold_hi | true | Interpolate the cold field's own local H I out of the cold reference |
| cold_hi_mask_kms | 40 | abs(v_LSR) range treated as local H I in the cold field |
| cold_hi_interp_order | 3 | Polynomial order across that gap, after dividing out the bandpass |
| cold_hi_pad_kms | 60 | Channels this far on each side of the gap set the polynomial (Observation3 v2: 60; Observation2 v3: 80) |
| dc_fill | "linear" | Only with spectra dc_mode = interpolate: the DC region of the calibrated sky spectrum is filled with a straight line (v3 notebook) |

## 2. Steps and formulas (show each formula in the UI)
1. Cold-field line removal: divide cold by smoothed hot (bandpass shape), interpolate the ratio across |v_LSR(cold)| < cold_hi_mask_kms with a polynomial, multiply back. Needs the cold file's LSR correction from 04.
2. Smooth hot and (cleaned) cold over gain_smoothing_khz on usable channels: band edges, DC mask and spur masks left out (Observation3 v2 notebook). Smoothing through the DC spike spreads it over about 35 kHz on each side.
3. Gain: G(f) = (P_hot - P_cold) / (T_hot - T_cold). Channels with G <= 0 become unusable, flag GAIN_NONPOSITIVE with count.
4. Receiver (+ spillover) temperature: T_rx(f) = P_cold / G - T_cold. Note in the UI: this is not T_sys.
5. Sky: T(f) = P_on / G - T_rx. Includes continuum, atmosphere and spillover; the baseline (05) removes them.

Outputs: G, T_rx per channel, median T_rx, Y factor = median(P_hot / P_cold), cold-reference before and after line removal, per-file calibrated T(f).

## 3. Flags
- LOAD_TEMPS_ASSUMED (info) whenever t_hot or t_cold equals the profile estimate; disappears when the user marks them as measured.
- TRX_OUTLIER (warning) if median T_rx is outside 30-500 K (Observation2 estimate was about 140 K with cold/hot about 0.38).
- COLD_STEP_AT_DC, RIPPLE_DETECTED (from 02 diagnostic) are repeated here because they affect calibration.
- CAL_FAR_IN_TIME (from 01).

## 4. Sensitivity panel (transparency feature)
Compute and show how results change when T_hot and T_cold move by +/-10 %: the kelvin scale changes, the erfc edge does not, the threshold edge moves slightly. Implementation: rerun step 3-5 on cached spectra with the perturbed values (cheap) and report the change of peak T and of the edges from 06.

## 5. Later (design hooks only)
- Hot/cold at both start and end of session: linear-in-time gain interpolation (`gain_model = "single" | "linear_in_time"`).
- Frequency switching: signal/reference pairs (signal 1419.5 MHz, reference 1418.5 MHz). Leave an enum value `"frequency_switched"` that raises NotImplemented with a clear message.

## 6. Tests
- Synthetic test from `tests/synthetic_test.py`: recovered T_rx within 1 K of 60 K.
- Cold-field 3 K local H I removed: residual below 0.1 K in the mask window.
- G <= 0 channels are flagged, not NaN-propagated silently.
