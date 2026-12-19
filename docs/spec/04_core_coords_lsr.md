# 04 Core: coordinates, LSR, beam footprint, Sun and Moon

Modules: `core/coords.py`, `core/lsr.py`, `core/sky.py`

## 1. Settings model `PointingSettings`
| Field | Default | Help |
| --- | --- | --- |
| time_reference | "mid" | Use mid-recording time (start + duration/2) for coordinates and LSR |
| refraction | false | pressure = 0. Refraction is < 0.05 deg above 20 deg altitude, irrelevant for a 20 deg beam |
| pointing_offset_alt_deg / az_deg | profile (0, 0) | Mechanical offset of the horn, from a drift scan |
| lsr_frame | "lsrk" | lsrk = 20 km/s toward B1900 (18h, +30), J2000 18h03m50.25s +30d00m16.8s (l 56.16, b +22.76); used by Clemens, LAB, HI4PI. lsrd = Schoenrich et al. 2010 (U,V,W) = (11.1, 12.24, 7.25) |
| track_during_file | false | If true, also compute l,b at start and end to show the drift during the file |

## 2. Functions
- `pointing_to_sky(alt, az, time, site) -> SkyCoord(ICRS)`: port of `hi_rotation.pointing_to_sky` (AltAz with pressure 0, then ICRS, returned without obstime). Apply the pointing offset before converting.
- `sky_summary(coord, time, site) -> dict`: RA (h:m:s and deg), Dec, l, b, plus the intermediate values the UI shows: local sidereal time, hour angle, airmass.
- `lsr_correction(coord, time, site, frame) -> LsrResult`: port of `hi_rotation.lsr_correction`. Return the parts separately: barycentric correction (Earth rotation + orbit) and solar motion term, plus total. v_LSR = v_topo + total.
- `drift_track(alt, az, t_start, t_end, n=20)`: l,b along the recording, because a fixed horn sweeps the sky at 15 deg/hour times cos(dec). Show this on the sky.
- `beam_footprint(coord, hpbw_deg, n=72)`: circle of radius hpbw/2 on the sphere (great-circle offsets), returned in both ICRS and Galactic for drawing. Also the 2 x HPBW first-null ring (approximate) as a dashed outline.
- `bodies(time, site)`: Sun and Moon alt/az and ICRS from astropy's built-in ephemeris (offline). Flags SUN_IN_BEAM / MOON_IN_BEAM when the separation from the pointing is less than HPBW.
- `horizon_grid`, `galactic_plane_altaz(time, site)`: for the horizon view (11).
- `tangent_range(l)`: whether 0 < l < 90 or 270 < l < 360 (tangent method possible), and R_t = R0 |sin l| for the chosen constants.

## 3. Flags
LOW_ALTITUDE (< 20 deg), SUN_IN_BEAM, MOON_IN_BEAM, OFF_PLANE (|b| > 10 for sky files), COLD_FIELD_LOW_LAT (|b| < 30 for the cold file), OUTSIDE_TANGENT_RANGE (info here, matters in 06), IERS_STALE.

## 4. Offline time data (important)
astropy tries to download IERS-A tables for UT1-UTC and polar motion. The app must never do that:
- At startup: `astropy.utils.iers.conf.auto_download = False` and `conf.auto_max_age = None`; rely on `astropy-iers-data` (installed with astropy, pinned in pyproject).
- If the observation time is later than the bundled table, astropy falls back to predictions or zero; the effect on l,b is far below 0.01 deg and on the LSR below 0.01 km/s at this beam size. Show IERS_STALE as info only, with that explanation.
- Updating the IERS table is a manual "Update time data" button that only runs when the user presses it (allowed to use the network).

## 5. Acceptance values (Observation3, from REVIEW_AND_CONSTANTS.md, mid time = start + 33 s)
| alt/az | UTC start 2026-10-27 | l | b | LSRK correction |
| --- | --- | --- | --- | --- |
| 74 / 10 | 13:20:44 | 87.5 | -0.8 | +3.30 |
| 60 / 33 | 13:29:57 | 104.6 | -5.4 | +5.34 |
| 30 / 44 | 13:44:48 | 137.7 | -8.0 | +9.64 |
| 55 / 129 (cold) | 14:06:56 | 86.2 | -50.6 | -15.14 |
Tests must reproduce these to 0.1 deg and 0.05 km/s. Also check the LSRK result against astropy's own LSRK frame to 0.01 km/s (already done once for hi_rotation.py).
