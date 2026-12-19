"""One synthetic row per document, role and company, paired with its baseline."""

import partners as bp


def snapshot(choices, execution, stamp):
    if not isinstance(choices, dict) or not all(
        isinstance(v, str) for v in choices.values()
    ):
        raise ValueError("Decisões inválidas")
    rows, existing, children = bp.fixture()
    plan = bp.resolve(rows, existing, children, choices)
    baseline = bp.resolve(rows, existing, children, {})

    def key(v):
        return v["documento"], v["papel"], v["empresa"]

    before = {key(v): v for v in baseline["visoes"]}
    version = bp.signature(plan)
    return [
        dict(
            execucao=str(execution),
            publicado_em=stamp,
            versao=version,
            documento=v["documento"],
            papel=v["papel"],
            empresa=v["empresa"],
            acao=v["ação"],
            acao_inicial=before[key(v)]["ação"],
            motivo=v["motivo"],
            pedidos_brl=v["pedidos_brl"],
        )
        for v in plan["visoes"]
    ]
