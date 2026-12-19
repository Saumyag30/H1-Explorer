import pytest

from h1explorer.core.io.filename import parse_name

CASES = [
    ("Observation3_55deg_33degNorth_7_01pmIST.2026-10-27T13_31_45_621.sdriq", "Observation3", 55, 33, "sky", "2026-10-27T13:31:45.621Z"),
    ("Observation3_55deg_129degNorth_7_39pmIST_HOTCAL.2026-10-27T14_09_21_019.sdriq", "Observation3", 55, 129, "hot", "2026-10-27T14:09:21.019Z"),
    ("Observation3_55deg_129degNorth_7_36pmIST_COLD_cal.2026-10-27T14_06_56_946.sdriq", "Observation3", 55, 129, "cold", "2026-10-27T14:06:56.946Z"),
    ("Observation2_50deg_289degNorth_6_45pmIST_COLD_CAL.2026-10-24T13_15_02_100.sdriq", "Observation2", 50, 289, "cold", "2026-10-24T13:15:02.100Z"),
    ("Observation3_55deg_33degNorth_7_01pmIST.2026-10-27T13_31_45_621.SDRIQ", "Observation3", 55, 33, "sky", "2026-10-27T13:31:45.621Z"),
]


@pytest.mark.parametrize("name,prefix,alt,az,role,t", CASES)
def test_examples(name, prefix, alt, az, role, t):
    r = parse_name(name)
    assert (r["prefix"], r["alt"], r["az"], r["role"], r["name_time"]) == (prefix, alt, az, role, t)
    assert r["el_rule_applied"] is False


def test_elevation_over_90():
    r = parse_name("Observation2_100deg_289degNorth_x.2026-10-24T13_15_02_100.sdriq")
    assert r["alt"] == 80 and r["az"] == 289 and r["el_rule_applied"] and r["el_raw"] == 100


def test_unparsable_and_south_not_accepted():
    assert parse_name("random_file.sdriq") is None
    assert parse_name("Observation2_50deg_289degSouth_x.2026-10-24T13_15_02_100.sdriq") is None


def test_decimal_angles_and_directory_in_path():
    r = parse_name("D:/RadioAstronomy Observations/Observation3_55.5deg_33.25degNorth_a.2026-10-27T13_31_45_621.sdriq")
    assert (r["alt"], r["az"]) == (55.5, 33.25)
