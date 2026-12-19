import csv
import os
from datetime import UTC, datetime

import streamlit as st
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import DatabricksError

import engine as e
import partner_ui
from copilot import explain, suggest
from demo import demo
from service import Store

st.set_page_config(page_title="LakeShift AI", layout="wide")
st.title("LakeShift AI")


def main():
    user = st.context.headers.get("X-Forwarded-Email")
    if not user:
        st.error("Abra pelo Databricks Apps com sua conta.")
        return
    s = Store(WorkspaceClient(), os.environ["VOLUME"], user, int(os.environ["JOB_ID"]))
    st.sidebar.write(user)
    mode = st.sidebar.radio(
        "Área", ["Projetos", "Demonstração individual", "Parceiros · BP"]
    )
    if mode == "Parceiros · BP":
        partner_ui.show(s.w, s.job)
        return
    st.caption("Migração de clientes  /  Dados sintéticos  /  " + e.VERSION)
    if mode == "Demonstração individual":
        demo(s.w, s.job)
        return
    with st.sidebar.expander("Novo projeto"), st.form("project"):
        name = st.text_input("Projeto")
        source = st.text_input("ERP de origem", "Legado")
        target = st.text_input("ERP de destino", "Clientes v1")
        reviewer = st.text_input("E-mail de outro revisor")
        observer = st.text_input("E-mail do observador (opcional)")
        if st.form_submit_button("Criar projeto"):
            s.create(name, source, target, reviewer, observer)
            st.rerun()
    projects = dict(s.projects())
    if not projects:
        st.info("Crie um projeto na barra lateral ou solicite acesso ao responsável.")
        return
    p = st.sidebar.selectbox(
        "Projeto",
        list(projects),
        format_func=lambda x: projects[x]["name"] + " · " + x[:6],
    )
    obj = projects[p]
    roles = obj["members"][s.user]
    analyst = "Analista" in roles
    review = "Revisor" in roles
    st.subheader(obj["source"] + " → " + obj["target"])
    configs = {v: s.get(p + "/" + v + "/config.json") for v in s.dirs(p)}
    versions = sorted(
        [v for v in configs if configs[v]],
        key=lambda v: configs[v]["utc"],
        reverse=True,
    )
    v = (
        st.selectbox(
            "Versão · UTC",
            versions,
            format_func=lambda x: configs[x]["utc"][:19] + " · " + x[:8],
            key=p + str(len(versions)),
        )
        if versions
        else None
    )
    if analyst:
        with st.expander("Importar lote ou corrigir versão", expanded=not versions):
            fixed = st.checkbox("Usar exemplo com 30 documentos corrigidos")
            st.download_button(
                "Baixar exemplo sintético", e.sample(fixed), "clientes.csv"
            )
            upload = st.file_uploader("CSV UTF-8 · até 50 MB", type="csv")
            if st.button("Importar", disabled=upload is None) and upload is not None:
                raw_upload = upload.getvalue()
                headers, _ = e.parse(raw_upload)
                previous = configs[v]["columns"] if v else []
                s.save(
                    p, raw_upload, previous if set(previous) <= set(headers) else [], v
                )
                st.rerun()
    if not v:
        return
    path = p + "/" + v
    c = configs[v]
    decision = s.get(path + "/decision.json")
    submitted = s.get(path + "/submit.json")
    sim = s.get(path + "/simulation.json")
    st.info((decision or submitted or sim or {"action": "Rascunho"})["action"])

    def ask(prompt):
        return s.ask(path, os.environ["MODEL"], prompt)

    if analyst or review:
        raw = s.read(path + "/input.csv")
        h, rows = e.parse(raw)
        with st.expander(f"Entrada · {len(rows)} registros"):
            st.text(c["checksum"])
            st.dataframe([dict(zip(h, r)) for r in rows[:20]])
            st.table(
                [
                    dict(
                        coluna=x,
                        nulos=sum(r[i] == "" for r in rows),
                        distintos=len({r[i] for r in rows}),
                    )
                    for i, x in enumerate(h)
                ]
            )
        if analyst:
            with st.expander("Mapeamento · Clientes v1", expanded=not c["columns"]):
                if st.button("Sugerir com IA"):
                    try:
                        st.session_state[path] = suggest(h, ask)
                    except Exception:
                        st.warning("IA indisponível. Selecione as colunas manualmente.")
                suggestions = st.session_state.get(path, suggest(h))
                cols = []
                for i, f in enumerate(e.FIELDS):
                    val, why = suggestions.get(
                        f, (None, "Sem correspondência inequívoca")
                    )
                    if c["columns"] and path not in st.session_state:
                        val, why = c["columns"][i], "Versão salva"
                    cols.append(
                        st.selectbox(
                            f + " · " + e.RULES[i],
                            [None, *h],
                            index=h.index(val) + 1 if val else 0,
                            format_func=lambda x: x or "Obrigatório · escolher",
                            help=why,
                            key=path + f + str(val),
                        )
                    )
                    st.caption(why)
                if st.button("Salvar nova versão", disabled=None in cols):
                    s.save(p, raw, cols, v)
                    st.rerun()
            if c["columns"] and not sim and st.button("Simular"):
                s.transition(path, "Simulada")
                st.rerun()
        if sim:
            st.table(
                [
                    {"Origem": x, "Destino": f, "Regra": r}
                    for x, f, r in zip(c["columns"], e.FIELDS, e.RULES)
                ]
            )
            st.caption(
                "Primeiras 100 linhas, no máximo. Duplicidades verificadas apenas na amostra."
            )
            st.dataframe(
                [
                    {
                        "linha": i,
                        "antes": str(rows[i - 1]),
                        **dict(zip(e.FIELDS + ["motivos"], r)),
                    }
                    for i, r in enumerate(sim["sample"], 1)
                ]
            )
            if analyst and not submitted and st.button("Enviar para revisão"):
                s.transition(path, "Em revisão")
                st.rerun()
            if review and submitted and not decision:
                reason = st.text_input("Justificativa obrigatória para devolver")
                for action in ("Aprovada", "Devolvida"):
                    if st.button("Aprovar" if action == "Aprovada" else "Devolver"):
                        s.transition(path, action, reason)
                        st.rerun()
            if decision:
                st.write(decision["reason"])
    attempts = {a: s.get(path + "/" + a + "/request.json") for a in s.dirs(path)}
    latest = max(attempts, key=lambda a: attempts[a]["utc"]) if attempts else None
    ready = analyst and decision and decision["action"] == "Aprovada"
    if (
        ready
        and (not latest or not s.get(path + "/" + latest + "/run.json"))
        and st.button("Executar versão aprovada")
    ):
        s.launch(path, attempts[latest]["previous"] if latest else None)
        st.rerun()
    st.button("Atualizar estado")
    for a in sorted(attempts, key=lambda x: attempts[x]["utc"], reverse=True):
        folder = path + "/" + a
        if not s.get(folder + "/run.json"):
            continue
        run = s.status(folder)
        st.subheader(f"Execução {run['id']} · {run['state']}")
        st.caption(
            " → ".join(
                datetime.fromtimestamp(run[k] / 1000, UTC).isoformat()
                if run[k]
                else "…"
                for k in ("start", "end")
            )
        )
        if (
            ready
            and a == latest
            and run["state"] == "Falhou"
            and st.button("Tentar novamente")
        ):
            s.launch(path, a)
            st.rerun()
        stats = run["result"]
        if not stats:
            continue
        for col, label, value in zip(
            st.columns(4),
            ["Válidos", "Rejeitados", "Aprovação", "Processamento"],
            [
                stats["valid"],
                stats["invalid"],
                f"{stats['valid'] / stats['total']:.1%}",
                f"{stats['seconds']:.1f} s",
            ],
        ):
            col.metric(label, value)
        st.write("Ocorrências", sum(stats["errors"].values()), stats["errors"])
        if c["parent"]:
            prior = p + "/" + c["parent"]
            for old in s.dirs(prior):
                prev = s.get(prior + "/" + old + "/result.json")
                if prev and s.status(prior + "/" + old)["result"]:
                    st.write("Variação de válidos", stats["valid"] - prev["valid"])
        if analyst or review:
            with st.expander("Investigar rejeições"):
                selected_reason = st.selectbox(
                    "Motivo", [None, *stats["errors"]], key=a + "r"
                )
                field = st.selectbox("Coluna", [None, *e.FIELDS], key=a + "f")
                line = st.number_input(
                    "Linha de origem (0 para todas)", min_value=0, key=a + "l"
                )
                if st.button("Consultar", key=a + "q"):
                    _, bad = e.parse(s.download(folder, "invalid", True))
                    st.dataframe(
                        [
                            dict(
                                linha=r[0],
                                coluna=e.FIELDS[i],
                                valor=r[i + 1],
                                erro=k,
                                orientação=e.RULES[i],
                            )
                            for r in bad
                            for k in r[-1].split(",")
                            for i in [e.ERRORS[k]]
                            if (not selected_reason or k == selected_reason)
                            and (not line or int(r[0]) == line)
                            and (not field or field == e.FIELDS[i])
                        ]
                    )
            q = st.text_input("Quantas linhas têm UF inválida?", key=a + "question")
            if st.button("Perguntar", key=a + "ask", disabled=not q):
                st.session_state[a + "answer"] = explain(q, stats, ask)
            if a + "answer" in st.session_state:
                st.write(run["id"], st.session_state[a + "answer"])
        if analyst:
            for kind in ("valid", "invalid"):
                if st.button("Preparar " + kind + ".csv", key=a + kind):
                    data = s.download(folder, kind)
                    s.event(path, "Exportação", run=run["id"], file=kind)
                    st.download_button("Baixar " + kind, data, kind + ".csv")
    with st.expander("Auditoria desta versão"):
        events = [
            s.get(x.path[len(s.root) + 1 :])
            for x in s.w.files.list_directory_contents(s.root + "/" + path + "/audit")
        ]
        st.dataframe(sorted(events, key=lambda x: x["utc"]))


try:
    main()
except (ValueError, csv.Error) as exc:
    st.error(str(exc))
except PermissionError:
    st.error("Operação sem permissão.")
except DatabricksError as exc:
    st.error(
        f"Falha no Databricks ({exc.error_code}). Atualize e confira as permissões."
    )
