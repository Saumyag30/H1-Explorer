from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from h1explorer.core.io import default_profile, group_by_prefix, scan_folder, select_calibrators
from tests.synth import write_sdriq_raw

PROFILE = default_profile()


def ms(iso):
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp() * 1000)


def fname(prefix, alt, az, tag, t):
    s = t.replace(":", "_").replace(".", "_")
    return f"{prefix}_{alt}deg_{az}degNorth_{tag}.{s}.sdriq"


def write(d: Path, prefix, alt, az, tag, t_iso, secs=1.0, fs=2_400_000, fc=1_420_000_000, **kw):
    # t_iso like 2026-10-27T13:20:44.285 ; file written with a header time equal to it
    n = int(secs * fs)
    iq = np.zeros(n, dtype=complex)
    p = d / fname(prefix, alt, az, tag, t_iso)
    write_sdriq_raw(p, iq, fs=fs, fc=fc, ts_ms=ms(t_iso), **kw)
    return p


def build(tmp_path):
    write(tmp_path, "Observation3", 74, 10, "a", "2026-10-27T13:20:44.285")
    write(tmp_path, "Observation3", 60, 33, "b", "2026-10-27T13:29:57.000")
    write(tmp_path, "Observation3", 30, 44, "c_COLD_cal", "2026-10-27T14:06:56.946")
    write(tmp_path, "Observation3", 30, 44, "d_HOTCAL", "2026-10-27T14:09:21.019")
    write(tmp_path, "Observation2", 50, 289, "e", "2026-10-24T13:00:00.000")


def test_scan_roles_flags_groups(tmp_path):
    build(tmp_path)
    skipped = []
    es = scan_folder(tmp_path, PROFILE, skipped=skipped)
    assert len(es) == 5 and skipped == []
    roles = sorted(e.role for e in es)
    assert roles == ["cold", "hot", "sky", "sky", "sky"]
    g = group_by_prefix(es)
    assert set(g) == {"Observation2", "Observation3"} and len(g["Observation3"]) == 4
    # all test files are 1 s long: SHORT_FILE for each (default minimum 20 s)
    assert all(any(f.code == "SHORT_FILE" for f in e.flags) for e in es)
    assert all(e.alt_deg is not None for e in es)


def test_short_file_threshold_and_ids(tmp_path):
    build(tmp_path)
    es = scan_folder(tmp_path, PROFILE, min_duration_s=0.5)
    assert not any(f.code == "SHORT_FILE" for e in es for f in e.flags)
    assert len({e.id for e in es}) == 5
    assert [e.id for e in es] == [e.id for e in scan_folder(tmp_path, PROFILE, min_duration_s=0.5)]


def test_elevation_over_90_time_mismatch_crc_unparsed(tmp_path):
    write(tmp_path, "Observation2", 100, 289, "x", "2026-10-24T13:15:02.100", bad_crc=True)
    # header time 10 s after the name's time
    p = write(tmp_path, "Observation2", 50, 10, "y", "2026-10-24T13:15:02.100")
    p.unlink()
    write_sdriq_raw(p, np.zeros(2_400_000, dtype=complex), ts_ms=ms("2026-10-24T13:15:12.100"))
    (tmp_path / "weird_name.sdriq").write_bytes(p.read_bytes())
    es = {Path(e.path).name.split(".")[0]: e for e in scan_folder(tmp_path, PROFILE)}
    codes = lambda e: {f.code for f in e.flags}
    x = es["Observation2_100deg_289degNorth_x"]
    assert {"ELEVATION_OVER_90_APPLIED", "CRC_FAIL"} <= codes(x) and x.alt_deg == 80 and x.az_deg == 289
    assert "TIME_MISMATCH" in codes(es["Observation2_50deg_10degNorth_y"])
    w = es["weird_name"]
    assert "NAME_UNPARSED" in codes(w) and w.role == "unknown" and w.alt_deg is None


def test_center_freq_and_rate_differ(tmp_path):
    write(tmp_path, "O", 50, 1, "a", "2026-10-27T13:00:00.000")
    write(tmp_path, "O", 50, 2, "b", "2026-10-27T13:01:00.000")
    write(tmp_path, "O", 50, 3, "c", "2026-10-27T13:02:00.000", fc=1_419_500_000)
    write(tmp_path, "O", 50, 4, "d", "2026-10-27T13:03:00.000", fs=1_200_000)
    es = scan_folder(tmp_path, PROFILE)
    by = {e.name_fields["az"]: {f.code for f in e.flags} for e in es}
    assert "CENTER_FREQ_DIFFERS" in by[3] and "SAMPLE_RATE_DIFFERS" in by[4]
    assert "CENTER_FREQ_DIFFERS" not in by[1] and "SAMPLE_RATE_DIFFERS" not in by[1]


def test_select_calibrators_nearest_to_middle(tmp_path):
    write(tmp_path, "O", 74, 10, "a", "2026-10-27T13:00:00.000")
    write(tmp_path, "O", 74, 20, "b", "2026-10-27T14:00:00.000")      # sky middle = 13:30:00.5
    write(tmp_path, "O", 30, 44, "c_COLD_cal", "2026-10-27T12:00:00.000")
    write(tmp_path, "O", 30, 44, "c2_COLD_cal", "2026-10-27T13:25:00.000")
    write(tmp_path, "O", 30, 44, "d_HOTCAL", "2026-10-27T15:00:00.000")
    es = scan_folder(tmp_path, PROFILE)
    sel = select_calibrators(es)
    cold = next(e for e in es if e.id == sel.cold_id)
    assert "c2_COLD" in cold.path and len(sel.cold_candidates) == 2
    codes = {f.code for f in sel.flags}
    assert "MULTIPLE_COLD" in codes and "CAL_FAR_IN_TIME" in codes     # hot is 1 h after the last sky file
    assert sel.hot_id is not None and "NO_HOT" not in codes


def test_missing_calibrators(tmp_path):
    write(tmp_path, "O", 74, 10, "a", "2026-10-27T13:00:00.000")
    sel = select_calibrators(scan_folder(tmp_path, PROFILE))
    assert {f.code for f in sel.flags} == {"NO_HOT", "NO_COLD"} and sel.hot_id is None


def test_unreadable_file_is_reported_not_fatal(tmp_path):
    write(tmp_path, "O", 74, 10, "a", "2026-10-27T13:00:00.000")
    (tmp_path / "bad.sdriq").write_bytes(b"\0" * 40)          # header with sample size 0
    skipped = []
    es = scan_folder(tmp_path, PROFILE, skipped=skipped)
    assert len(es) == 1 and len(skipped) == 1 and "bad.sdriq" in str(skipped[0][0])
