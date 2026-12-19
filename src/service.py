import io
import json
import re
import time
import uuid
from datetime import UTC, datetime

from databricks.sdk.errors import NotFound

import engine as e


def uid():
    return uuid.uuid4().hex


def now():
    return datetime.now(UTC).isoformat()


def fingerprint(config):
    return e.digest(json.dumps(config, sort_keys=True).encode())


class Store:
    def __init__(self, client, volume, user, job):
        if not user:
            raise PermissionError()
        self.w = client
        self.user = user.lower()
        self.root = (
            volume
            if volume.startswith("/Volumes/")
            else "/Volumes/" + volume.replace(".", "/")
        )
        self.job = job

    def write(self, path, data):
        full = self.root + "/" + path
        self.w.files.create_directory(full.rsplit("/", 1)[0])
        payload = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.w.files.upload(full, io.BytesIO(payload), overwrite=False)

    def read(self, path):
        with self.w.files.download(self.root + "/" + path).contents as stream:
            return stream.read()

    def get(self, path):
        try:
            return json.loads(self.read(path))
        except NotFound:
            return None

    def dirs(self, path=""):
        return [
            item.name
            for item in self.w.files.list_directory_contents(
                (self.root + "/" + path).rstrip("/")
            )
            if item.is_directory and re.fullmatch("[0-9a-f]{32}", item.name)
        ]

    def projects(self):
        for p in self.dirs():
            obj = self.get(p + "/project.json")
            if obj and self.user in obj["members"]:
                yield p, obj

    def create(self, name, source, target, reviewer, observer):
        members = {self.user: ["Analista"]}
        for email, role in [(reviewer, "Revisor"), (observer, "Observador")]:
            if email.strip():
                members.setdefault(email.strip().lower(), []).append(role)
        if (
            not all(x.strip() for x in (name, source, target, reviewer))
            or reviewer.strip().lower() == self.user
        ):
            raise ValueError("Preencha os dados e indique outro revisor.")
        p = uid()
        self.write(
            p + "/project.json",
            dict(
                name=name,
                source=source,
                target=target,
                members=members,
                user=self.user,
                utc=now(),
                contract=e.VERSION,
            ),
        )
        return p

    def require(self, p, *roles):
        if not re.fullmatch("[a-f0-9]{32}", p):
            raise PermissionError()
        obj = self.get(p + "/project.json")
        if not obj or not set(roles).intersection(obj["members"].get(self.user, [])):
            raise PermissionError()

    def event(self, path, action, **info):
        self.write(
            path + "/audit/" + uid() + ".json",
            dict(user=self.user, utc=now(), action=action, path=path, **info),
        )

    def save(self, p, raw, columns, parent):
        self.require(p, "Analista")
        if parent and parent not in self.dirs(p):
            raise ValueError("Versão desconhecida")
        e.parse(raw)
        if columns:
            e.project(raw, columns)
        path = p + "/" + uid()
        self.write(path + "/input.csv", raw)
        self.write(
            path + "/config.json",
            dict(
                version=e.VERSION,
                checksum=e.digest(raw),
                columns=columns,
                editors=[self.user],
                utc=now(),
                parent=parent,
            ),
        )
        self.event(path, "Edição" if parent else "Importação")
        return path

    def transition(self, path, action, reason=""):
        p, v = path.split("/")
        if not re.fullmatch("[a-f0-9]{32}", v):
            raise PermissionError()
        self.require(
            p, "Analista" if action in ("Simulada", "Em revisão") else "Revisor"
        )
        c = self.get(path + "/config.json")
        record = dict(
            action=action, user=self.user, utc=now(), hash=fingerprint(c), reason=reason
        )
        if action == "Simulada":
            raw = self.read(path + "/input.csv")
            if e.digest(raw) != c["checksum"] or c["version"] != e.VERSION:
                raise ValueError("Crie nova versão")
            record["sample"] = e.simulate(e.project(raw, c["columns"]))
            file = "simulation"
        elif action == "Em revisão":
            if (self.get(path + "/simulation.json") or {}).get("hash") != record[
                "hash"
            ]:
                raise ValueError("Simule primeiro")
            file = "submit"
        else:
            if action not in ("Aprovada", "Devolvida") or self.user in c["editors"]:
                raise PermissionError()
            if action == "Devolvida" and not reason.strip():
                raise ValueError("Informe o motivo")
            if (self.get(path + "/submit.json") or {}).get("hash") != record["hash"]:
                raise ValueError("Envie para revisão")
            file = "decision"
        self.write(path + "/" + file + ".json", record)
        self.event(path, action)

    def launch(self, path, previous=None):
        p, v = path.split("/")
        self.require(p, "Analista")
        if v not in self.dirs(p):
            raise PermissionError()
        c = self.get(path + "/config.json")
        d = self.get(path + "/decision.json") or {}
        e.approved(c, d)
        key = e.digest((path + str(previous)).encode())
        folder = path + "/" + key[:32]
        if previous and self.status(path + "/" + previous)["state"] != "Falhou":
            raise ValueError("Tentativa ainda ativa")
        if not self.get(folder + "/request.json"):
            self.write(
                folder + "/request.json",
                dict(user=self.user, utc=now(), previous=previous),
            )
        if not self.get(folder + "/run.json"):
            run = self.w.jobs.run_now(
                job_id=self.job,
                job_parameters={"request": folder},
                idempotency_token=key,
            )
            self.write(folder + "/run.json", dict(id=run.run_id))
            self.event(path, "Execução", run=run.run_id)
        return folder

    def status(self, folder):
        if not re.fullmatch("[a-f0-9]{32}(/[a-f0-9]{32}){2}", folder):
            raise PermissionError()
        self.require(folder.split("/")[0], "Analista", "Revisor", "Observador")
        run = self.w.jobs.get_run(self.get(folder + "/run.json")["id"])
        state = run.state
        result = (
            self.get(folder + "/result.json")
            if state.result_state and state.result_state.value == "SUCCESS"
            else None
        )
        return dict(
            id=run.run_id,
            start=run.start_time,
            end=run.end_time,
            state="Concluída"
            if result
            else "Falhou"
            if state.result_state
            else "Em andamento"
            if run.start_time
            else "Na fila",
            result=result,
        )

    def download(self, folder, kind, inspect=False):
        self.require(
            folder.split("/")[0],
            *(
                ["Analista", "Revisor"]
                if inspect and kind == "invalid"
                else ["Analista"]
            ),
        )
        stats = self.status(folder)["result"]
        if not stats or kind not in ("valid", "invalid"):
            raise PermissionError()
        data = self.read(folder + "/" + kind + ".csv")
        if e.digest(data) != stats[kind + "_hash"]:
            raise ValueError("Arquivo inconsistente")
        return data

    def ask(self, path, model, payload):
        self.require(path.split("/")[0], "Analista", "Revisor")
        start = time.monotonic()
        response = self.w.api_client.do(
            "POST",
            "/serving-endpoints/" + model + "/invocations",
            body={
                "messages": [{"role": "user", "content": payload}],
                "max_tokens": 800,
                "response_format": {"type": "json_object"},
            },
        )
        self.event(
            path,
            "IA",
            model=model,
            tokens=response.get("usage", {}).get("total_tokens"),
            seconds=time.monotonic() - start,
        )
        return json.loads(response["choices"][0]["message"]["content"])
