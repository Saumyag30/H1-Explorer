"""Flag code registry (spec 00 section 7) and a factory for Flag objects.

The code list and its step grouping come from the spec. The default severity
levels are display choices, not science: spec 00-06 fix them only for a few
codes (marked "spec" below); the rest are first assignments and may be changed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from h1explorer.core.models import Flag, Level, Step


@dataclass(frozen=True)
class FlagSpec:
    code: str
    step: Step
    level: Level
    title: str
    explanation: str
    action: str | None = None


def _r(code, step, level, title, explanation, action=None):
    return FlagSpec(code, step, level, title, explanation, action)


_SPECS = [
    # observations (spec 01)
    _r("CRC_FAIL", "observations", "warning", "Header CRC mismatch",
       "The CRC32 of the first 28 header bytes does not match the stored value, so the header may be corrupt."),
    _r("NAME_UNPARSED", "observations", "warning", "File name not understood",
       "No file-name pattern of the instrument profile matched. Enter alt, az and role by hand.",
       "Set alt, az and role"),
    _r("TIME_MISMATCH", "observations", "warning", "Header and file-name time differ",
       "The start time in the header and the UTC stamp in the file name differ by more than 2 s.",
       "Use header time"),
    _r("SHORT_FILE", "observations", "warning", "Short recording",
       "The recording is shorter than the minimum duration (default 20 s)."),
    _r("CENTER_FREQ_DIFFERS", "observations", "warning", "Centre frequency differs",
       "The centre frequency differs from the most common value among sky files."),
    _r("SAMPLE_RATE_DIFFERS", "observations", "warning", "Sample rate differs",
       "The sample rate differs from the most common value among sky files."),
    _r("NO_HOT", "observations", "error", "No hot-load file", "Calibration needs one hot (ground) file."),
    _r("NO_COLD", "observations", "error", "No cold-field file", "Calibration needs one cold (sky) file."),
    _r("MULTIPLE_HOT", "observations", "info", "Several hot-load files",
       "The one closest in time to the middle of the sky files is preselected; choose another if needed."),
    _r("MULTIPLE_COLD", "observations", "info", "Several cold-field files",
       "The one closest in time to the middle of the sky files is preselected; choose another if needed."),
    _r("CAL_FAR_IN_TIME", "observations", "warning", "Calibration far from the sky files",
       "The hot or cold file is more than 30 min from the sky files, so gain drift may matter."),
    _r("ELEVATION_OVER_90_APPLIED", "observations", "info", "Elevation above 90 deg",
       "The dish went over the zenith: altitude = 180 - elevation, azimuth is the direction the horn faces."),
    _r("TRUNCATED_FILE", "observations", "warning", "File size is not a whole number of samples",
       "The data part of the file is not a multiple of the sample size; the last partial sample is ignored."),
    # pointing (spec 04)
    _r("LOW_ALTITUDE", "pointing", "warning", "Low altitude", "Altitude below 20 deg: more ground pickup and atmosphere."),
    _r("SUN_IN_BEAM", "pointing", "warning", "Sun in the beam", "The Sun is closer to the pointing than the half-power beamwidth."),
    _r("MOON_IN_BEAM", "pointing", "warning", "Moon in the beam", "The Moon is closer to the pointing than the half-power beamwidth."),
    _r("OFF_PLANE", "pointing", "info", "Far from the Galactic plane", "|b| above 10 deg for a sky file."),
    _r("COLD_FIELD_LOW_LAT", "pointing", "warning", "Cold field near the plane",
       "|b| below 30 deg for the cold file: more Galactic emission in the reference."),
    _r("IERS_STALE", "pointing", "info", "Earth-orientation table is older than the observation",
       "Effect on l, b is far below 0.01 deg and on the LSR below 0.01 km/s at this beam size."),
    # spectra (spec 02)
    _r("RFI_HIGH", "spectra", "warning", "Much interference", "More than 10 % of the (time, channel) cells were clipped."),
    _r("RFI_ROWS_DROPPED", "spectra", "info", "Seconds dropped", "Whole chunks with broadband bursts were left out of the average."),
    _r("DC_IN_EMISSION", "spectra", "warning", "DC spike inside the emission range",
       "The zero-IF DC position falls inside the velocity range where H I is expected."),
    _r("SPUR_IN_BAND", "spectra", "warning", "Spur in the band", "A narrow-band spur lies inside the usable band."),
    _r("CLIPPING", "spectra", "warning", "ADC clipping", "More than 0.01 % of samples are at full scale."),
    # calibration (spec 03)
    _r("GAIN_NONPOSITIVE", "calibration", "warning", "Non-positive gain channels",
       "Channels where P_hot <= P_cold were made unusable."),
    _r("TRX_OUTLIER", "calibration", "warning", "Unusual receiver temperature",
       "Median T_rx outside 30-500 K."),
    _r("COLD_STEP_AT_DC", "calibration", "warning", "Cold/hot step at DC",
       "The cold/hot ratio differs across the DC by more than 2 %."),
    _r("RIPPLE_DETECTED", "calibration", "warning", "Ripple in the cold/hot ratio",
       "A periodic ripple (period 10-50 kHz) above 1 % amplitude was found."),
    _r("LOAD_TEMPS_ASSUMED", "calibration", "info", "Load temperatures are estimates",
       "T_hot and T_cold are the profile estimates, not measurements; they set the kelvin scale only."),
    # line (spec 05)
    _r("BASELINE_TOO_SHORT", "line", "warning", "Baseline window too short", "Less than 20 km/s of line-free channels."),
    _r("BASELINE_OPPOSITE_SIDE_OF_DC", "line", "warning", "Baseline across the DC",
       "The baseline uses channels on the other side of the DC from the emission, where a step may exist."),
    _r("BAND_CUTS_LINE", "line", "warning", "Band edge cuts the line",
       "Part of the expected emission range lies outside the recorded band."),
    _r("SIGMA_AT_BOUND", "line", "warning", "Component width at its limit",
       "The fitted sigma reached the upper bound, so the centre is unreliable."),
    _r("LOW_COVERAGE", "line", "warning", "Component partly not recorded",
       "Less than 90 % of the channels within +/-2 sigma are usable data."),
    # rotation (spec 06)
    _r("OUTSIDE_TANGENT_RANGE", "rotation", "info", "No tangent point",
       "The tangent-point method needs 0 < l < 90 or 270 < l < 360."),
    _r("DC_IN_FIT_WINDOW", "rotation", "warning", "DC inside the edge-fit window", "The edge fit is unreliable."),
    _r("EDGE_FIT_FAILED", "rotation", "warning", "Edge fit failed", "The erfc fit did not converge."),
    _r("THRESHOLD_ERFC_DISAGREE", "rotation", "warning", "Threshold and erfc edges disagree",
       "The two terminal velocities differ by more than 10 km/s."),
    _r("BEAM_SMEARING", "rotation", "info", "Beam smearing", "With a 20 deg beam the effective longitude is uncertain."),
    _r("NEAR_L90", "rotation", "info", "Near l = 90 deg", "R is close to R0: the tangent method has little leverage."),
    _r("OUTSIDE_OUTER_RANGE", "rotation", "warning", "Outside the outer-Galaxy range",
       "The catalogue-distance method is meant for 90 < l < 270."),
    _r("NO_ASSOCIATION", "rotation", "info", "No matching catalogue object",
       "No object with a known distance lies in the beam at the velocity of an H I component."),
]

REGISTRY: dict[str, FlagSpec] = {s.code: s for s in _SPECS}


def make_flag(code: str, message: str, *, level: Level | None = None, target: str | None = None,
              data: dict[str, Any] | None = None) -> Flag:
    """Create a Flag for a registered code; the step and default level come from the registry."""
    spec = REGISTRY[code]
    return Flag(code=code, level=level or spec.level, message=message, step=spec.step,
                target=target, data=data or {})
