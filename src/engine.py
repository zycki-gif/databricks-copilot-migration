import csv
import hashlib
import io
import json
import re
from collections import Counter

FIELDS = ["customer_id", "legal_name", "tax_id", "state", "payment_days"]
HEADERS = ["COD_CLIENTE", "RAZAO_SOCIAL", "DOC_TESTE", "UF", "PRAZO"]
RULES = [
    "Texto obrigatório e único",
    "Remover espaços externos e exigir nome",
    "Remover pontos e traços e exigir 14 dígitos",
    "Maiúsculas e UF brasileira v1",
    "Inteiro de 0 a 365",
]
ERRORS = {
    "MISSING_ID": 0,
    "DUPLICATE_ID": 0,
    "MISSING_NAME": 1,
    "INVALID_TAX_ID": 2,
    "INVALID_STATE": 3,
    "INVALID_PAYMENT_DAYS": 4,
}
VERSION = "Clientes v1 / UF v1 / regras v1"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse(data: bytes) -> tuple[list[str], list[list[str]]]:
    if len(data) > 50_000_000:
        raise ValueError("Arquivo acima de 50 MB")
    text = data.decode("utf-8-sig")
    if not text.strip():
        raise ValueError("Arquivo vazio")
    reader = csv.reader(
        io.StringIO(text, newline=""),
        delimiter=";"
        if text.splitlines()[0].count(";") > text.splitlines()[0].count(",")
        else ",",
        strict=True,
    )
    h = next(reader)
    if len(h) != len(set(h)):
        raise ValueError("Cabeçalhos repetidos")
    if not all(x.strip() for x in h):
        raise ValueError("Preencha todos os cabeçalhos")
    rows = list(reader)
    if not rows:
        raise ValueError("Arquivo sem registros")
    if any(len(r) != len(h) for r in rows):
        raise ValueError("Confira o número de colunas")
    return h, rows


def encode(rows) -> bytes:
    s = io.StringIO(newline="")
    csv.writer(s).writerows(rows)
    return s.getvalue().encode()


def sample(fixed=False) -> bytes:
    rows = []
    for i in range(1000):
        rows.append(
            [
                str(i if not 950 <= i < 970 else 950 + (i - 950) // 2).zfill(5),
                " " if 970 <= i < 985 else f" Cliente {i} ",
                "123" if not fixed and 920 <= i < 950 else "00.000.000000000",
                "XX" if i >= 985 else "sp",
                "-1" if i >= 995 else "30",
            ]
        )
    return encode([HEADERS, *rows])


def project(data: bytes, columns: list[str]) -> list[list[str]]:
    h, rows = parse(data)
    if len(columns) != 5 or len(set(columns)) != 5:
        raise ValueError("Selecione cinco colunas diferentes")
    indices = [h.index(c) for c in columns]
    return [[r[i] for i in indices] for r in rows]


def validator():
    def validate(row, count):
        key, name, tax, state, days = row
        name = name.strip()
        tax = tax.replace(".", "").replace("-", "")
        state = state.upper()
        errors = []
        if not key.strip():
            errors.append("MISSING_ID")
        if count > 1:
            errors.append("DUPLICATE_ID")
        if not name:
            errors.append("MISSING_NAME")
        if not re.fullmatch("[0-9]{14}", tax):
            errors.append("INVALID_TAX_ID")
        if state not in [
            "AC",
            "AL",
            "AP",
            "AM",
            "BA",
            "CE",
            "DF",
            "ES",
            "GO",
            "MA",
            "MT",
            "MS",
            "MG",
            "PA",
            "PB",
            "PR",
            "PE",
            "PI",
            "RJ",
            "RN",
            "RS",
            "RO",
            "RR",
            "SC",
            "SP",
            "SE",
            "TO",
        ]:
            errors.append("INVALID_STATE")
        days = days.lstrip("0") or ("0" if days else "")
        if not re.fullmatch("[0-9]{1,3}", days) or int(days) > 365:
            errors.append("INVALID_PAYMENT_DAYS")
        return [key, name, tax, state, days, ",".join(errors)]

    return validate


def simulate(rows):
    rows = rows[:100]
    counts = Counter(r[0] for r in rows)
    return [validator()(r, counts[r[0]]) for r in rows]


def distributed(spark, rows):
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    df = spark.createDataFrame(
        [(i, *r) for i, r in enumerate(rows, 1)], ["line", *FIELDS]
    )
    n = F.count("*").over(Window.partitionBy("customer_id"))
    check = F.udf(validator(), "array<string>")
    return [
        (r.line, r.result)
        for r in df.select("line", check(F.array(*FIELDS), n).alias("result"))
        .orderBy("line")
        .toLocalIterator()
    ]


def reconcile(rows, result):
    if [i for i, _ in result] != list(range(1, len(rows) + 1)):
        raise ValueError("Falha de reconciliação")
    good = [FIELDS]
    bad = [["line", *FIELDS, "errors"]]
    counts: Counter[str] = Counter()
    for i, r in result:
        if r[-1]:
            bad.append([i, *rows[i - 1], r[-1]])
            counts.update(r[-1].split(","))
        else:
            good.append(r[:-1])
    if len(good) + len(bad) - 2 != len(rows):
        raise ValueError("Total inconsistente")
    return (
        {
            "total": len(rows),
            "valid": len(good) - 1,
            "invalid": len(bad) - 1,
            "errors": dict(counts),
        },
        encode(good),
        encode(bad),
    )


def approved(config, decision):
    if (
        config["version"] != VERSION
        or decision.get("action") != "Aprovada"
        or decision["user"] in config["editors"]
        or decision["hash"] != digest(json.dumps(config, sort_keys=True).encode())
    ):
        raise ValueError("Exige aprovação independente desta versão")
