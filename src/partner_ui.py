import io
import json
import os
import uuid
import zipfile
from datetime import UTC, datetime

import streamlit as st

import engine
import partners as bp


def money(value):
    return "R$ " + f"{value:,}".replace(",", ".")


def package(plan, history, run):
    buffer = io.BytesIO()
    views = plan["visoes"]
    children = plan["dependentes"]
    tables = {
        "01_criar": [m for m in plan["mestres"] if m["bp"].startswith("NOVO-")],
        "02_visoes": [v for v in views if v["ação"] in ("Criar", "Ampliar")],
        "03_dependentes": [c for c in children if c["bp"]],
        "pendencias": [v for v in views if v["ação"] == "Reter"],
        "dependentes_retidos": [c for c in children if not c["bp"]],
        "origem_destino": plan["vinculos"],
        "diagnostico": plan["mestres"],
        "plano": views,
        "decisoes": history,
        "origens": bp.fixture()[0],
    }
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, rows in tables.items():
            if rows:
                z.writestr(
                    name + ".csv",
                    engine.encode([list(rows[0]), *[list(r.values()) for r in rows]]),
                )
        z.writestr(
            "controle.json",
            json.dumps(
                dict(
                    versao=bp.VERSION,
                    job=run,
                    hash=bp.signature(plan),
                    totais=bp.metrics(plan),
                ),
                ensure_ascii=False,
                indent=2,
            ),
        )
    return buffer.getvalue()


def show(w, job):
    st.subheader("Consolidação de parceiros")
    if os.getenv("PUBLISH_JOB"):
        st.sidebar.markdown("**Última publicação de BP**")
        for key, title in [
            ("BP_PIPELINE", "Pipeline SDP"),
            ("BP_DASHBOARD", "Painel executivo"),
            ("BP_GENIE", "Perguntar ao Genie"),
        ]:
            st.sidebar.link_button(title, w.config.host.rstrip("/") + os.environ[key])
        st.sidebar.caption(
            "Os links refletem a última versão publicada no workspace, que pode diferir da simulação em tela."
        )
    st.caption(
        "Aquisição da Distribuidora Leste pelo Grupo Sul · Ensaio de migração BP-1 · Dados fictícios"
    )
    state = st.session_state
    history = state.setdefault("bp_history", [])
    choices = {h["documento"]: h["escolha"] for h in history}
    rows, existing, children = bp.fixture()
    baseline = bp.resolve(rows, existing, children, {})
    plan = bp.resolve(rows, existing, children, choices)
    metrics = bp.metrics(plan)
    initial = bp.metrics(baseline)
    views = plan["visoes"]
    signature = bp.signature(plan)
    pending = {k: v for k, v in plan["conflitos"].items() if k not in choices}
    st.write(
        f"**{len(rows)} cadastros** de vendas, compras e arquivo regional → **{len(plan['mestres'])} parceiros** → **{len(views)} visões** por empresa e papel."
    )
    for col, label in zip(st.columns(5), metrics):
        change = metrics[label] - initial[label]
        exposure = label == "Exposição"
        col.metric(
            "Pedidos retidos" if exposure else label,
            money(metrics[label]) if exposure else metrics[label],
            change if change else None,
            delta_color="inverse" if label in ("Exposição", "Reter") else "normal",
        )
    st.caption(
        "Pedidos retidos representam o valor em aberto nas visões bloqueadas. As variações comparam a versão atual com o lote inicial."
    )
    work, trace, output = st.tabs(
        ["Resolver conflitos", "Investigar parceiro", "Reconciliar e exportar"]
    )
    with work:
        if pending:
            amounts = {
                d: sum(v["pedidos_brl"] for v in views if v["documento"] == d)
                for d in pending
            }
            st.markdown(f"#### {len(pending)} identidades em disputa")
            st.write(
                "Dois nomes têm a mesma validação e data de revisão. Confira os registros antes de eleger a origem do nome e do endereço."
            )
            doc = st.selectbox(
                "Prioridade por valor de pedidos",
                sorted(pending, key=lambda d: -amounts[d]),
                format_func=lambda d: f"{d} · {money(amounts[d])}",
            )
            candidates = pending[doc]
            st.dataframe(
                [
                    {
                        k: r[k]
                        for k in (
                            "id",
                            "origem",
                            "nome",
                            "endereco",
                            "empresa",
                            "papel",
                            "revisao",
                        )
                    }
                    for r in candidates
                ],
                hide_index=True,
            )
            with st.form("choose_" + doc):
                selected = st.radio(
                    "Cadastro de referência",
                    [r["id"] for r in candidates],
                    format_func=lambda x: next(
                        r["nome"] + " · " + r["origem"]
                        for r in candidates
                        if r["id"] == x
                    ),
                    index=None,
                )
                reason = st.selectbox("Justificativa simulada", bp.REASONS, index=None)
                if st.form_submit_button("Aplicar decisão", type="primary"):
                    if not selected or not reason:
                        st.warning("Escolha o cadastro e a justificativa.")
                    else:
                        history.append(
                            dict(
                                documento=doc,
                                escolha=selected,
                                motivo=reason,
                                utc=datetime.now(UTC).isoformat(),
                            )
                        )
                        st.rerun()
        else:
            st.success(
                "Todos os conflitos de identidade foram resolvidos. Confira as demais retenções."
            )
        if history:
            st.write(
                "Última decisão", history[-1]["documento"], "→", history[-1]["escolha"]
            )
            if st.button("Desfazer última decisão"):
                history.pop()
                st.rerun()
            st.dataframe(history, hide_index=True)
    with trace:
        st.write(
            "Um parceiro pode ter uma visão liberada e outra retida. O endereço é escolhido por inteiro. E-mail e endereço podem ter origens distintas."
        )
        actions = {
            m["documento"]: {
                v["ação"] for v in views if v["documento"] == m["documento"]
            }
            for m in plan["mestres"]
        }
        scope = st.selectbox(
            "Situação",
            ["Liberação parcial", "Todas", "Criar", "Ampliar", "Manter", "Reter"],
        )
        docs = [
            d
            for d, a in actions.items()
            if scope == "Todas"
            or scope in a
            or (scope == "Liberação parcial" and "Reter" in a and len(a) > 1)
        ]
        if docs:
            d = st.selectbox("Documento sintético", docs)
            st.write("Cadastros de origem")
            group = [r for r in rows if r["documento"] == d]
            st.dataframe(group, hide_index=True)
            st.write("Dados consolidados e procedência")
            st.dataframe(
                [m for m in plan["mestres"] if m["documento"] == d], hide_index=True
            )
            st.write("Ações por empresa e papel")
            st.dataframe([v for v in views if v["documento"] == d], hide_index=True)
            st.write("Contatos e locais de entrega")
            st.dataframe(
                [
                    c
                    for c in plan["dependentes"]
                    if c["pai"] in {r["id"] for r in group}
                ],
                hide_index=True,
            )
    with output:
        retained = [c for c in plan["dependentes"] if not c["bp"]]
        st.write(
            f"{len(plan['vinculos'])} origens rastreadas · {len(children) - len(retained)} dependentes liberados · {len(retained)} retidos"
        )
        st.dataframe([v for v in views if v["ação"] == "Reter"], hide_index=True)
        with st.expander("Dependentes retidos, inclusive sem vínculo"):
            st.dataframe(retained, hide_index=True)
        st.info(
            "O job confere o total de pedidos por parceiro, papel e empresa em Spark. Pendências ficam fora dos arquivos de carga. Este ensaio não grava projetos ou aprovações. As decisões duram só nesta sessão."
        )
        runs = state.setdefault("bp_runs", {})
        if signature not in runs:
            if st.button("Validar versão no Databricks", type="primary"):
                token = state.setdefault("bp_token_" + signature, uuid.uuid4().hex)
                runs[signature] = w.jobs.run_now(
                    job_id=job,
                    job_parameters={
                        "request": bp.PREFIX + json.dumps(choices, sort_keys=True)
                    },
                    idempotency_token=token,
                ).run_id
                st.rerun()
        else:
            run_id = runs[signature]
            st.write(f"Execução {run_id} · versão {signature[:10]}")
            if state.get("bp_verified") != signature:
                run = w.jobs.get_run(run_id)
                if not run.state.result_state:
                    st.button("Atualizar validação")
                    return
                if run.state.result_state.value != "SUCCESS":
                    st.error("Falha na validação. Consulte a execução.")
                    if st.button("Repetir validação"):
                        del runs[signature], state["bp_token_" + signature]
                        st.rerun()
                    return
                result = w.jobs.get_run_output(run.tasks[0].run_id).notebook_output
                if (
                    not result
                    or result.truncated
                    or not result.result
                    or json.loads(result.result)
                    != {"hash": signature, "metrics": metrics}
                ):
                    st.error(
                        "Resultado divergente ou incompleto. Exportação bloqueada."
                    )
                    return
                state.bp_verified = signature
            st.success(
                "Versão reconciliada. Confira as pendências antes de usar os arquivos de teste."
            )
            st.download_button(
                "Baixar pacote de simulação",
                package(plan, history, run_id),
                f"bp-{run_id}.zip",
                "application/zip",
                on_click="ignore",
            )

            if os.getenv("PUBLISH_JOB"):
                publish_version(w, choices, signature)


def publish_version(w, choices, signature):
    st.markdown("#### Atualizar painel e Genie")
    st.caption(
        "Publica as visões sintéticas desta versão no histórico compartilhado. O painel e o Genie passam a consultar a última publicação concluída."
    )
    state = st.session_state
    key = "publish_" + signature
    if key not in state:
        if st.button("Publicar esta versão no SDP"):
            token = state.setdefault(key + "_token", uuid.uuid4().hex)
            state[key] = w.jobs.run_now(
                job_id=int(os.environ["PUBLISH_JOB"]),
                job_parameters={"choices": json.dumps(choices, sort_keys=True)},
                idempotency_token=token,
            ).run_id
            st.rerun()
        return
    run = w.jobs.get_run(state[key])
    st.write(f"Publicação {state[key]} · versão {signature[:10]}")
    if not run.state.result_state:
        st.info("Aguardando a atualização das tabelas.")
        st.button("Consultar publicação")
    elif run.state.result_state.value == "SUCCESS":
        st.success(
            "Publicação concluída. Atualize o painel ou inicie uma conversa no Genie."
        )
    else:
        st.error("A publicação falhou. Confira a execução do job.")
        if st.button("Preparar nova publicação"):
            del state[key], state[key + "_token"]
            st.rerun()
