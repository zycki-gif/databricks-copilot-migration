"""Synthetic acquisition rehearsal. No external tables or customer identifiers."""

import hashlib
import json
from collections import defaultdict

CUSTOMER = "Cliente"
VENDOR = "Fornecedor"
VERSION = "BP-1"
PREFIX = "demo-bp-v1:"
REASONS = ["Contrato conferido", "Confirmação comercial", "Cadastro fiscal conferido"]


def fixture():
    rows = []
    existing = {}
    children = []
    for i in range(1, 241):
        doc = f"DOC-{i:04}"
        name = ["Serra", "Aurora", "Estrela", "Horizonte", "Riacho"][
            i % 5
        ] + f" Distribuição {i}"
        roles = [CUSTOMER] if i % 3 else [VENDOR]
        if i % 4 == 0:
            roles = [CUSTOMER, VENDOR]
        if i % 5 == 0:
            existing[doc] = {"bp": f"BP-{i:04}", "papel": roles[0], "empresa": "Sul"}
        for j, role in enumerate(roles):
            company = "Sul" if j == 0 else "Leste"
            source = "Comercial" if role == CUSTOMER else "Compras"
            rid = f"{source[:2]}-{i:04}-{j}"
            row = dict(
                documento=doc,
                origem=source,
                id=rid,
                papel=role,
                empresa=company,
                nome=name,
                validado=True,
                revisao="2026-05-10",
                endereco="" if i % 13 == 0 else f"Rua das Flores, {i} · Curitiba PR",
                email="" if i % 11 == 0 else f"contato{i}@example.test",
                banco="Pendente" if i % 7 == 0 else "Confirmado",
                pedidos_brl=1000 + ((i * 1379 + j * 913) % 88000),
            )
            rows.append(row)
            children.append(dict(id=f"CT-{rid}", tipo="Contato", pai=rid))
            if role == CUSTOMER:
                children.append(dict(id=f"LE-{rid}", tipo="Entrega", pai=rid))
        if i % 2 == 0:
            tie = i % 18 == 0
            extra = {
                **rows[-len(roles)],
                "id": f"AR-{i:04}",
                "origem": "Arquivo regional",
                "nome": name + " Regional",
                "validado": tie,
                "revisao": "2026-05-10" if tie else "2026-05-18",
                "empresa": "Leste" if i % 6 == 0 else "Sul",
                "pedidos_brl": 500 + i * 31,
                "endereco": f"Alameda do Sol, {i} · Londrina PR"
                if i % 26 == 0 or tie
                else "",
            }
            rows.append(extra)
            children.append(
                dict(id=f"CT-AR-{i:04}", tipo="Contato", pai=str(extra["id"]))
            )
    children.append(dict(id="CT-SEM-VINCULO", tipo="Contato", pai="AUSENTE"))
    return rows, existing, children


def resolve(rows, existing, children, choices):
    groups = defaultdict(list)
    for r in rows:
        groups[r["documento"]].append(r)
    if not set(choices) <= set(groups):
        raise ValueError("Documento fora do lote")
    partners = []
    views = []
    links = []
    by_id = {}
    conflicts = {}
    for doc, group in sorted(groups.items()):
        ranked = sorted(
            group,
            key=lambda r: (
                not r["validado"],
                -int(r["revisao"].replace("-", "")),
                r["id"],
            ),
        )
        first = ranked[0]
        best = [
            r
            for r in ranked
            if (r["validado"], r["revisao"]) == (first["validado"], first["revisao"])
        ]
        conflict = len({r["nome"] for r in best}) > 1
        decision = choices.get(doc)
        if decision is not None:
            if not conflict or decision not in [r["id"] for r in best]:
                raise ValueError("Escolha fora do conflito")
            first = next(r for r in best if r["id"] == decision)
        if conflict:
            conflicts[doc] = best
        pending = conflict and decision is None
        rank = [first] + [r for r in ranked if r != first]
        master = {
            "documento": doc,
            "eleito": "" if pending else first["id"],
            "critério": "Conflito"
            if pending
            else "Manual"
            if decision
            else "Único"
            if len(group) == 1
            else "Validação e revisão",
            "nome": "" if pending else first["nome"],
        }
        for field in ("endereco", "email"):
            candidate = next((r for r in rank if r[field] and not pending), None)
            master[field] = candidate[field] if candidate else ""
            master["fonte_" + field] = candidate["id"] if candidate else ""
        current = existing.get(doc)
        target = current["bp"] if current else f"NOVO-{doc}"
        made = bool(current)
        for role, company in sorted({(r["papel"], r["empresa"]) for r in group}):
            subset = [r for r in group if (r["papel"], r["empresa"]) == (role, company)]
            issues = []
            if pending:
                issues.append("Identidade em disputa")
            elif not master["endereco"]:
                issues.append("Endereço ausente")
            if role == VENDOR and any(r["banco"] != "Confirmado" for r in subset):
                issues.append("Banco pendente")
            if role == CUSTOMER and not pending and not master["email"]:
                issues.append("E-mail ausente")
            if issues:
                action = "Reter"
            elif current and (current["papel"], current["empresa"]) == (role, company):
                action = "Manter"
            elif made:
                action = "Ampliar"
            else:
                action = "Criar"
            if not issues:
                made = True
            view = dict(
                documento=doc,
                bp=target if not issues else "",
                papel=role,
                empresa=company,
                ação=action,
                motivo=" · ".join(issues),
                pedidos_brl=sum(r["pedidos_brl"] for r in subset),
            )
            views.append(view)
            for r in sorted(subset, key=lambda item: item["id"]):
                link = dict(
                    view,
                    id=r["id"],
                    pedidos_brl=r["pedidos_brl"],
                    eleito=master["eleito"],
                )
                links.append(link)
                by_id[r["id"]] = link
        master["bp"] = target if made else ""
        partners.append(master)
    satellites = []
    for child in sorted(children, key=lambda item: item["id"]):
        parent = by_id.get(child["pai"])
        reason = "Sem cadastro de origem" if not parent else parent["motivo"]
        if parent and child["tipo"] == "Entrega" and parent["papel"] != CUSTOMER:
            reason = "Sem papel cliente"
        satellites.append(
            dict(child, bp=parent["bp"] if parent and not reason else "", motivo=reason)
        )
    if (
        len(by_id) != len(rows)
        or len({c["id"] for c in satellites}) != len(children)
        or sum(v["pedidos_brl"] for v in views) != sum(r["pedidos_brl"] for r in rows)
        or len({v["documento"] for v in views if v["ação"] == "Criar"})
        != sum(v["ação"] == "Criar" for v in views)
    ):
        raise ValueError("Falha na reconciliação")
    return dict(
        mestres=partners,
        visoes=views,
        vinculos=links,
        dependentes=satellites,
        conflitos=conflicts,
    )


def metrics(plan):
    views = plan["visoes"]
    return {
        **{
            action: sum(v["ação"] == action for v in views)
            for action in ("Criar", "Ampliar", "Manter", "Reter")
        },
        "Exposição": sum(v["pedidos_brl"] for v in views if v["ação"] == "Reter"),
    }


def signature(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def verify(spark, choices):
    import pyspark.sql.functions as F

    rows, existing, children = fixture()
    plan = resolve(rows, existing, children, choices)
    keys = ["documento", "papel", "empresa"]
    expected = (
        spark.createDataFrame(rows)
        .groupBy(*keys)
        .agg(F.sum("pedidos_brl").alias("pedidos_brl"))
    )
    actual = spark.createDataFrame(plan["visoes"]).select(*keys, "pedidos_brl")
    if expected.exceptAll(actual).unionByName(actual.exceptAll(expected)).count():
        raise ValueError("Pedidos divergentes por visão")
    return {"hash": signature(plan), "metrics": metrics(plan)}
