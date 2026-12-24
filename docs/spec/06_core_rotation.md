# 06 Core: rotation curve methods

Package: `core/rotation/` (tangent.py, outer.py, montecarlo.py, references.py)

## 1. Constants (core/constants.py)
| Key | R0 (kpc) | V0 (km/s) | Source |
| --- | --- | --- | --- |
| clemens85 | 8.5 | 220 | Clemens 1985 Table 3, IAU 1985 values (default for the Clemens comparison) |
| clemens85_10 | 10.0 | 250 | Clemens 1985 Table 3, first column |
| reid19 | 8.15 | 236 | Reid et al. 2019, fit A5 |
| eilers19 | 8.122 | 229 | Eilers et al. 2019 |
| custom | user | user | |
`lsr_peculiar_kms` (dV): default 0; 7 reproduces Clemens's corrected curve (LSR moves 7 km/s faster than circular).
Rule shown in UI: compare points only with a reference curve computed with the same constants (mixing gives an offset of 16 sin l km/s by itself).

## 2. Method registry
```
class RotationMethod(Protocol):
    key: str; title: str; valid_l: list[tuple[float, float]]; references: list[str]
    settings_model: type[BaseModel]
    def run(pointings: list[PointingSpectrum], constants, settings) -> MethodResult
```
The UI lists only methods valid for the selected l values, and explains why others are greyed out.

## 3. Tangent point, threshold edge (`tangent_threshold`)
Port of `terminal_velocity_threshold`. Valid 0 < l < 90 and 270 < l < 360, |b| < 10.
Settings: level = threshold_sigma x rms (default 5), min_run 3 channels, v_range (-20, 250) (mirror for quadrant IV).
Shown: the spectrum with the level line, the scanned run, the interpolated crossing.
Note in the UI: threshold edges sit beyond the true terminal velocity by an amount that depends on level and line width (synthetic test: about +10 km/s on a 7 km/s edge).

## 4. Tangent point, erfc edge (`tangent_erfc`)
Port of `terminal_velocity_erfc` and cell 7 of v3: T(v) = A/2 erfc((v - v0)/(sqrt(2) s)) + c, fitted in v_guess +/- halfwidth (30), guess from the threshold edge. Bounds: s in (1, 40). Returns v0, its error, s, A.
McClure-Griffiths and Dickey 2016.
Flags: DC_IN_FIT_WINDOW (DC mask overlaps the fit window: the result is unreliable, as at l = 21, 36 in Observation2), EDGE_FIT_FAILED, SIGMA_AT_BOUND, THRESHOLD_ERFC_DISAGREE (> 10 km/s).

## 5. Tangent to rotation (both methods)
Port of `tangent_point_rotation`:
- Quadrant I: R = R0 sin l, Theta = V_t + (V0 + dV) sin l.
- Quadrant IV: R = R0 |sin l|, Theta = -V_t + (V0 + dV) |sin l|.
- Errors: sigma_R = R0 |cos l| sigma_l; sigma_Theta^2 = sigma_Vt^2 + (V0 cos l sigma_l)^2, sigma_l = profile pointing_error_deg.
Info flags: BEAM_SMEARING (20 deg beam; edge widths 15-26 km/s seen in Observation2), NEAR_L90 (l > 80: R close to R0, little leverage). Recommended l range for the main curve: 25-75 (shown as a shaded band; user can override).

## 6. Outer Galaxy, tracer distances (`outer_tracers`)
Port of obs3 v2 cells 8-11. Valid 90 < l < 270 (and usable elsewhere if the user insists, with a warning).
- Catalogues (bundled, read-only, cited): Method 2 masers Xu et al. 2023 Table 1 (d = 1/parallax); Method 1 Russeil 2003 Table 3 stellar distances (`method1_tracers.csv`). User may switch each on or off. Not in 0.1.0: the Russeil table and its two settings were taken out until A&A answers whether it may be redistributed (13 section 7). The masers-only results equal the v2 notebook run without that file.
- Association: objects within beam_half_deg (10) of the pointing; skip |v_cat| < min_abs_vcat (15, local gas); nearest H I component (05) within match_kms (15).
- R and Theta: R^2 = R0^2 + d^2 cos^2 b - 2 R0 d cos b cos l; Theta = (R/R0)(v/(sin l cos b) + V0).
- Monte Carlo (montecarlo.py): n_mc 4000, seed fixed (1) and shown; distance from parallax (Method 2) or from d and e_d (Method 1, default 20 % if missing); velocity from fit error combined in quadrature with v_random_kms (7). Report median and 16/84 percentiles.
- One point per pointing per component per method: pool equal numbers of samples from each associated object (they share one measured velocity, so they are not independent). Show individual objects as optional faint points.
- Also compute Theta from the catalogue velocity alone (Theta_cat) for comparison.
- Flagged components drawn hollow and excluded from summaries.
Settings shown with these defaults and their reasons (copy the notebook comments into help text).

## 7. Reference curves (references.py)
- Clemens 1985 piecewise polynomials for (8.5, 220) and (10, 250): port `_CLEMENS` and `clemens1985` exactly; constant 234.88 (or 264.76) beyond 1.6 R0.
- Eilers et al. 2019: Theta = 229 - 1.7 (R - 8.122), valid 5-25 kpc (draw dashed outside).
- Reid et al. 2019: the two-parameter universal curve of Persic, Salucci & Stel (1996) with a2 = 0.96, a3 = 1.62, R0 = 8.15 kpc (their fit A5 and Appendix B). Confirmed against their Table 4: 237.16, 236.23 and 223.92 km/s at 6.75, 8.00 and 20.00 kpc.
Each curve object: key, label, constants it belongs to, valid R range, citation.

## 8. Later methods (registry placeholders, not v1)
- HI4PI forward model (D3 option A): needs user-supplied HI4PI tiles; smooth to the 20 deg beam and compare spectra.
- Beam-smearing correction of effective l.
- Kinematic distance tool (explicitly labelled "not a measurement").

## 9. Results table columns
pointing, l, b, method, v_t or v_HI (+err), sigma, R (+err), Theta (+err), Theta - reference for each curve, flags, constants key. Same columns in CSV export.

## 10. Acceptance
- Synthetic test: erfc edges 59.5-59.8 for true 60 km/s; threshold edges 69-70.
- Real Observation2 v3 run: erfc V_t within 4 km/s of Clemens at l = 47-69 (as recorded in memory) when run with the v3 settings.
- obs3 v2 outputs (`obs3_outer_per_pointing.csv`) reproduced to 0.1 km/s with the same seed.
