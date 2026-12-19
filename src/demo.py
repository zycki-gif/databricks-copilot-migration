import json
import os
import uuid

import streamlit as st

import engine as e
from copilot import explain, suggest


def demo(w, job):
    st.subheader("Demonstração individual")
    st.caption(
        "Somente exemplos sintéticos. A revisão é simulada e nenhum projeto ou aprovação é gravado. Os resultados ficam nesta sessão."
    )
    state = st.session_state
    if not state.get("demo_input"):
        if st.button("Importar exemplo de 1.000 clientes", type="primary"):
            state.demo_input = True
            st.rerun()
        return
    rows = e.project(e.sample(), e.HEADERS)
    st.success("1.000 clientes importados · Legado → Clientes v1")
    with st.expander("Prévia da entrada"):
        st.dataframe([dict(zip(e.HEADERS, r)) for r in rows[:20]])
    mapping = suggest(e.HEADERS)
    st.table(
        [
            {"Origem": mapping[f][0], "Destino": f, "Regra": rule}
            for f, rule in zip(e.FIELDS, e.RULES)
        ]
    )
    if not state.get("demo_sample"):
        if st.button("Aceitar mapeamento e simular", type="primary"):
            state.demo_sample = e.simulate(rows)
            st.rerun()
        return
    with st.expander(
        "Simulação · 100 linhas · duplicidade apenas na amostra",
        expanded=not state.get("demo_run"),
    ):
        st.dataframe(
            [dict(zip(e.FIELDS + ["Motivos"], r)) for r in state.demo_sample],
            height=160,
        )
    if not state.get("demo_run"):
        st.info("O teste executa os lotes original e corrigido no Lakeflow Job.")
        if st.button("Simular revisão e executar teste", type="primary"):
            token = state.setdefault("demo_token", uuid.uuid4().hex)
            state.demo_run = w.jobs.run_now(
                job_id=job, job_parameters={"request": "smoke"}, idempotency_token=token
            ).run_id
            st.rerun()
        return
    run_id = state.demo_run
    st.write(f"Execução de teste {run_id}")
    if "demo_results" not in state:
        run = w.jobs.get_run(run_id)
        if not run.state.result_state:
            st.info("Processando os dois lotes no Databricks…")
            st.button("Atualizar estado")
            return
        if run.state.result_state.value != "SUCCESS":
            st.error("O teste falhou. Confira a execução no Databricks.")
            if st.button("Nova tentativa"):
                del state.demo_run, state.demo_token
                st.rerun()
            return
        output = w.jobs.get_run_output(run.tasks[0].run_id).notebook_output
        if not output or not output.result or output.truncated:
            st.error("Resultado indisponível ou incompleto.")
            return
        state.demo_results = json.loads(output.result)
    st.table(
        [
            {
                "Lote": name,
                "Válidos": r["stats"]["valid"],
                "Rejeitados": r["stats"]["invalid"],
                "Erros": sum(r["stats"]["errors"].values()),
                "Aprovação": f"{r['stats']['valid'] / r['stats']['total']:.0%}",
            }
            for name, r in zip(
                ["Original", "30 documentos corrigidos"], state.demo_results
            )
        ]
    )
    fixed = st.checkbox("Investigar e exportar lote corrigido")
    data = state.demo_results[int(fixed)]
    stats = data["stats"]
    with st.expander("Motivos de rejeição"):
        st.table([{"Motivo": k, "Ocorrências": v} for k, v in stats["errors"].items()])
        h, bad = e.parse(data["invalid"].encode())
        st.dataframe([dict(zip(h, row)) for row in bad])

    def ask(prompt):
        result = w.api_client.do(
            "POST",
            "/serving-endpoints/" + os.environ["MODEL"] + "/invocations",
            body={
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {"type": "json_object"},
                "max_tokens": 800,
            },
        )
        return json.loads(result["choices"][0]["message"]["content"])

    q = st.text_input("Assistente", "Quantas linhas têm UF inválida?")
    if st.button("Perguntar"):
        state.demo_answer = (fixed, q, explain(q, stats, ask))
    if state.get("demo_answer", ())[:2] == (fixed, q):
        st.info(state.demo_answer[2])
    for kind, title in [("valid", "válidos"), ("invalid", "rejeitados")]:
        st.download_button(
            "Baixar " + title,
            data[kind].encode(),
            f"demo-{int(fixed) + 1}-{kind}.csv",
            "text/csv",
            on_click="ignore",
        )
