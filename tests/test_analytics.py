import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from snapshot import snapshot


def test_published_grain_and_amounts():
    start = snapshot({}, 1, "2026-01-01T00:00:00Z")
    end = snapshot({"DOC-0180": "AR-0180"}, 2, "2026-01-02T00:00:00Z")
    assert (
        len({(r["documento"], r["papel"], r["empresa"]) for r in end})
        == len(end)
        == 340
    )
    assert len({r["documento"] for r in end}) == 240
    assert len({r["versao"] for r in end}) == 1
    assert start[0]["versao"] != end[0]["versao"]
    assert sum(r["acao"] == "Reter" for r in end) == 71
    assert sum(r["pedidos_brl"] for r in end if r["acao"] == "Reter") == 2548916
    for company, amount in [("Sul", 73220), ("Leste", 80213)]:
        assert (
            sum(
                r["pedidos_brl"]
                for r in end
                if r["empresa"] == company
                and r["acao_inicial"] == "Reter"
                and r["acao"] != "Reter"
            )
            == amount
        )
    assert all(r["acao"] == r["acao_inicial"] for r in start)
    with pytest.raises(ValueError):
        snapshot({"DOC-0180": None}, 3, "")
    with pytest.raises(ValueError):
        snapshot({"DOC-0180": "AR-0001"}, 3, "")


def test_board_queries_and_binding():
    dash = json.loads(Path("analytics/bp.lvdash.json").read_text())
    datasets = {d["name"]: "".join(d["queryLines"]) for d in dash["datasets"]}
    assert all("FROM gold_bp" in sql for sql in datasets.values())
    assert (
        dash["uiSettings"]["genieSpace"]["overrideId"]
        == "${resources.genie_spaces.bp_agent.id}"
    )
    for item in dash["pages"][0]["layout"]:
        for query in item["widget"].get("queries", []):
            assert query["query"]["datasetName"] in datasets


def test_publication_button(monkeypatch):
    monkeypatch.setenv("PUBLISH_JOB", "991")
    app = AppTest.from_string("""
from partner_ui import publish_version
from unittest.mock import Mock
import streamlit as st
if 'w' not in st.session_state:
    st.session_state.w=Mock()
w=st.session_state.w
w.jobs.run_now.return_value.run_id=12
w.jobs.get_run.return_value.state.result_state.value='SUCCESS'
publish_version(w,{"DOC-0180":"AR-0180"},"version")
""").run()
    assert not app.exception
    app.button[0].click().run()
    assert not app.exception and app.success
    request = app.session_state.w.jobs.run_now
    request.assert_called_once()
    assert request.call_args.kwargs["job_id"] == 991
    assert json.loads(request.call_args.kwargs["job_parameters"]["choices"]) == {
        "DOC-0180": "AR-0180"
    }
