import json
from difflib import SequenceMatcher

import engine as e

ALIASES = set(
    e.HEADERS
    + e.FIELDS
    + [
        "CNPJ",
        "ESTADO",
        "NOME",
        "CODIGO",
        "ID",
        "DIAS",
        "NOME_CLIENTE",
        "DOCUMENTO",
        "SIGLA_UF",
        "PRAZO_DIAS",
    ]
)


def suggest(headers, ask=None):
    result = {}
    for i, field in enumerate(e.FIELDS):
        scores = sorted(
            [
                (
                    max(
                        SequenceMatcher(None, h.upper(), name.upper()).ratio()
                        for name in (field, e.HEADERS[i])
                    ),
                    h,
                )
                for h in headers
            ],
            reverse=True,
        )
        if scores[0][0] >= 0.75 and (len(scores) == 1 or scores[0][0] > scores[1][0]):
            result[field] = (scores[0][1], f"Similaridade de nome {scores[0][0]:.0%}")
    if ask:
        allowed = [x for x in headers if x in ALIASES]
        answer = ask(
            "Map customer fields. Return only JSON object target to source string. No code. Omit uncertain fields. "
            + json.dumps([e.FIELDS, allowed])
        )
        if not isinstance(answer, dict) or any(
            k not in e.FIELDS or v not in allowed for k, v in answer.items()
        ):
            raise ValueError()
        for k, v in answer.items():
            result.setdefault(
                k, (v, "IA identificou equivalência semântica no cabeçalho")
            )
    return result


def explain(question, stats, ask):
    q = question.lower()
    topics = {
        "INVALID_STATE": ["uf", "estado"],
        "INVALID_TAX_ID": ["documento", "cnpj"],
        "INVALID_PAYMENT_DAYS": ["prazo"],
        "MISSING_NAME": ["nome", "razão"],
        "DUPLICATE_ID": ["duplic"],
    }
    matches = [
        k
        for k, words in topics.items()
        if any(w in q.split() or (w == "duplic" and w in q) for w in words)
    ]
    if len(matches) != 1 or not any(x in q for x in ("quant", "total", "número")):
        return "Sem evidência suficiente. Consulte a distribuição de erros."
    k = matches[0]
    count = stats["errors"].get(k, 0)
    try:
        answer = ask(
            "Convert this one-entry JSON dictionary into a JSON object with filter equal to the exact input key and count equal to its value. Return JSON only. "
            + json.dumps({k: count})
        )
        if answer != {"filter": k, "count": count}:
            raise ValueError()
        source = "IA verificada"
    except Exception:
        source = "Cálculo direto"
    return f"{source} · {k} · {count} linhas, incluindo registros com outros erros."
