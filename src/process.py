# Databricks notebook source
# ruff: noqa: F821
import json
import re
import time
from pathlib import Path

import engine as e
import partners

start = time.time()
request = dbutils.widgets.get("request")
if request.startswith(partners.PREFIX):
    choices = json.loads(request.removeprefix(partners.PREFIX))
    dbutils.notebook.exit(json.dumps(partners.verify(spark, choices)))
elif request == "smoke":
    outputs = []
    for fixed in (False, True):
        rows = e.project(e.sample(fixed), e.HEADERS)
        stats, good, bad = e.reconcile(rows, e.distributed(spark, rows))
        outputs.append(
            {"stats": stats, "valid": good.decode(), "invalid": bad.decode()}
        )
        print(stats)
        assert (
            stats["valid"] == (950 if fixed else 920)
            and stats["errors"]["INVALID_STATE"] == 15
        )
        assert (
            sum(stats["errors"].values()) == (55 if fixed else 85) and b"00042," in good
        )
    dbutils.notebook.exit(json.dumps(outputs))
else:
    if not re.fullmatch("[a-f0-9]{32}/[a-f0-9]{32}/[a-f0-9]{32}", request):
        raise ValueError("ID inválido")
    path = Path(dbutils.widgets.get("root")) / request

    def load(p):
        return json.loads(p.read_bytes())

    members = load(path.parent.parent / "project.json")["members"]
    config = load(path.parent / "config.json")
    review = load(path.parent / "decision.json")
    attempt = load(path / "request.json")
    e.approved(config, review)
    if (
        "Revisor" not in members[review["user"]]
        or "Analista" not in members[attempt["user"]]
    ):
        raise PermissionError()
    raw = (path.parent / "input.csv").read_bytes()
    if e.digest(raw) != config["checksum"]:
        raise ValueError("Checksum inválido")
    rows = e.project(raw, config["columns"])
    stats, good, bad = e.reconcile(rows, e.distributed(spark, rows))
    for name, data in [("valid.csv", good), ("invalid.csv", bad)]:
        with (path / name).open("xb") as f:
            f.write(data)
    stats.update(
        seconds=time.time() - start,
        request=request,
        valid_hash=e.digest(good),
        invalid_hash=e.digest(bad),
    )
    with (path / "result.json").open("xb") as f:
        f.write(json.dumps(stats).encode())
    print(stats)
