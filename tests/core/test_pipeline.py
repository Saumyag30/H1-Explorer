import pytest

from h1explorer.core.pipeline import AUTO_RUN, DEPENDS_ON, STEP_ORDER, downstream, mark_stale


def test_graph_is_a_chain_in_order():
    assert set(DEPENDS_ON) == set(STEP_ORDER)
    for i, s in enumerate(STEP_ORDER[1:], 1):
        assert DEPENDS_ON[s] == (STEP_ORDER[i - 1],)


def test_downstream_and_stale():
    assert downstream("line") == ["rotation", "export"]
    assert downstream("export") == []
    st = {s: "ok" for s in STEP_ORDER}
    out = mark_stale(st, "line")
    assert [s for s in STEP_ORDER if out[s] == "stale"] == ["line", "rotation", "export"]
    assert out["spectra"] == "ok" and st["line"] == "ok"      # input not mutated
    with pytest.raises(KeyError):
        downstream("nope")


def test_spectra_never_auto_runs():
    assert "spectra" not in AUTO_RUN
