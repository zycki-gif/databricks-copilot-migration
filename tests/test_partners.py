import io
import json
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

import partners as bp
from partner_ui import package


def test_grains_and_reproducibility():
    rows, existing, children = bp.fixture()
    p = bp.resolve(rows, existing, children, {})
    assert len(p["mestres"]) == 240 and len(p["vinculos"]) == 420
    assert len(p["conflitos"]) == 13 and len(p["visoes"]) == 340
    assert bp.metrics(p) == {
        "Criar": 161,
        "Ampliar": 66,
        "Manter": 39,
        "Reter": 74,
        "Exposição": 2702349,
    }
    assert bp.signature(p) == bp.signature(
        bp.resolve(rows[::-1], existing, children[::-1], {})
    )
    assert len(p["dependentes"]) == 601
    with pytest.raises(ValueError):
        bp.resolve(rows + rows[:1], existing, children, {})
    with pytest.raises(ValueError):
        bp.resolve(rows, existing, children, {"DOC-0180": "AR-0002"})


def test_role_specific_and_fallback():
    p = bp.resolve(*bp.fixture(), {})
    actions = {
        v["papel"]: v["ação"] for v in p["visoes"] if v["documento"] == "DOC-0028"
    }
    assert actions == {"Cliente": "Criar", "Fornecedor": "Reter"}
    m = next(m for m in p["mestres"] if m["documento"] == "DOC-0026")
    assert m["fonte_endereco"] == "AR-0026" and m["eleito"] != "AR-0026"
    assert all(not c["bp"] for c in p["dependentes"] if c["motivo"])
    assert any(c["motivo"] == "Sem cadastro de origem" for c in p["dependentes"])
    assert all(
        v["ação"] == "Reter" for v in p["visoes"] if v["documento"] == "DOC-0180"
    )
    chosen = bp.resolve(*bp.fixture(), {"DOC-0180": "AR-0180"})
    assert bp.metrics(chosen)["Exposição"] == 2548916
    assert {v["ação"] for v in chosen["visoes"] if v["documento"] == "DOC-0180"} == {
        "Manter",
        "Ampliar",
    }
    with ZipFile(io.BytesIO(package(chosen, [], 1))) as z:
        assert json.loads(z.read("controle.json"))["hash"] == bp.signature(chosen)
        assert b"CT-SEM-VINCULO" not in z.read("03_dependentes.csv")
        assert b"CT-SEM-VINCULO" in z.read("dependentes_retidos.csv")
        assert b"BP-0180" not in z.read("01_criar.csv")


def test_app_conflict_and_mismatch():
    app = AppTest.from_string(
        """
from types import SimpleNamespace as NS
from unittest.mock import Mock
from partner_ui import show
jobs=Mock()
jobs.run_now.return_value.run_id=123
jobs.get_run.return_value=NS(tasks=[NS(run_id=456)],state=NS(result_state=NS(value="SUCCESS")))
jobs.get_run_output.return_value.notebook_output=NS(truncated=False,result="{}")
show(NS(jobs=jobs),1)
""",
        default_timeout=15,
    ).run()
    assert not app.exception
    app.button[0].click().run()
    assert app.warning
    app.radio[0].set_value("AR-0180")
    app.selectbox[1].select("Contrato conferido")
    app.button[0].click().run()
    assert not app.exception and app.metric[3].value == "71"
    app.button[-1].click().run()
    assert app.error and not app.get("download_button")


def test_spark_reconciliation():
    from pyspark.sql import SparkSession

    spark = (
        SparkSession.builder.master("local[2]")
        .config("spark.sql.shuffle.partitions", "3")
        .getOrCreate()
    )
    try:
        choices = {"DOC-0180": "AR-0180"}
        result = bp.verify(spark, choices)
        assert result["hash"] == bp.signature(bp.resolve(*bp.fixture(), choices))
        assert result["metrics"]["Reter"] == 71
    finally:
        spark.stop()
