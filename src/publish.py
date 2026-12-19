# Databricks notebook source
# ruff: noqa: F821
import json
from datetime import datetime, timezone
from pathlib import Path

import partners
from snapshot import snapshot

choices = json.loads(dbutils.widgets.get("choices"))
verified = partners.verify(spark, choices)
rows = snapshot(
    choices, dbutils.widgets.get("execution"), datetime.now(timezone.utc).isoformat()
)
if rows[0]["versao"] != verified["hash"]:
    raise ValueError("Versão inconsistente")
folder = Path(dbutils.widgets.get("root"))
folder.mkdir(exist_ok=True)
file = folder / (rows[0]["execucao"] + ".json")
with file.open("x") as stream:
    stream.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
print(verified)
