import pytest

from h1explorer.core.flags import REGISTRY, make_flag
from h1explorer.core.io.profile import bundled_profiles, default_profile
from h1explorer.core.models import Session
from h1explorer.core.provenance import make_provenance


def test_default_profile_values():
    p = default_profile()
    assert (p.site.lat_deg, p.site.height_m) == (pytest.approx(30 + 21 / 60 + 12 / 3600), 250)
    assert p.site.lon_deg == pytest.approx(76 + 22 / 60 + 14.8 / 3600)
    assert p.antenna.hpbw_deg == 20.0 and p.antenna.pointing_error_deg == 2.0
    assert (p.receiver.edge_fraction, p.receiver.dc_mask_khz, p.receiver.spurs_khz) == (0.11, 45.0, [])
    assert (p.calibration.t_hot_k, p.calibration.t_cold_k) == (270.0, 15.0)
    assert "horn_rsp1b_patiala" in bundled_profiles()
    # every source note refers to an existing field
    for key in p.sources:
        table, field = key.split(".")
        assert field in getattr(p, table).model_fields_set | set(type(getattr(p, table)).model_fields), key
    assert "estimate" in p.sources["calibration.t_hot_k"].lower()


def test_flag_registry_covers_spec_list():
    spec_codes = """CRC_FAIL NAME_UNPARSED TIME_MISMATCH SHORT_FILE CENTER_FREQ_DIFFERS SAMPLE_RATE_DIFFERS NO_HOT NO_COLD
    MULTIPLE_HOT MULTIPLE_COLD CAL_FAR_IN_TIME ELEVATION_OVER_90_APPLIED TRUNCATED_FILE LOW_ALTITUDE SUN_IN_BEAM
    MOON_IN_BEAM OFF_PLANE COLD_FIELD_LOW_LAT IERS_STALE RFI_HIGH RFI_ROWS_DROPPED DC_IN_EMISSION SPUR_IN_BAND CLIPPING
    GAIN_NONPOSITIVE TRX_OUTLIER COLD_STEP_AT_DC RIPPLE_DETECTED LOAD_TEMPS_ASSUMED BASELINE_TOO_SHORT
    BASELINE_OPPOSITE_SIDE_OF_DC BAND_CUTS_LINE SIGMA_AT_BOUND LOW_COVERAGE OUTSIDE_TANGENT_RANGE DC_IN_FIT_WINDOW
    EDGE_FIT_FAILED THRESHOLD_ERFC_DISAGREE BEAM_SMEARING NEAR_L90 OUTSIDE_OUTER_RANGE NO_ASSOCIATION""".split()
    assert set(spec_codes) == set(REGISTRY) and len(spec_codes) == 42


def test_make_flag_uses_registry():
    f = make_flag("CRC_FAIL", "x", target="t")
    assert (f.step, f.level, f.target) == ("observations", "warning", "t")
    assert make_flag("CRC_FAIL", "x", level="error").level == "error"
    with pytest.raises(KeyError):
        make_flag("NOPE", "x")


def test_provenance_and_session_roundtrip():
    pr = make_provenance(make_flag, settings={"a": 1}, references=["k"])
    assert pr.function == "h1explorer.core.flags.make_flag" and pr.finished is not None
    s = Session(app_version="0", data_dir="d", workspace_dir="w", profile=default_profile().model_dump())
    assert Session.model_validate_json(s.model_dump_json()) == s
