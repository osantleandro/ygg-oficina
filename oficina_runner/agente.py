#!/usr/bin/env python3
"""
Rodada de agente do Ygg Hub (Thor ou Brokk) na oficina do GitHub.
1. Pede a ficha ao worker (prompt, modelo, orçamento e as duas chaves, que ficam só na memória desta máquina).
2. Baixa os docs do manual da coleção docs do Hub pra pasta docs/.
3. Roda o Claude Code com o prompt e devolve ao worker o resumo e o custo.
Teste local: OFICINA_CLAUDE="python3 fake_claude.py" OFICINA_BASE=... OFICINA_TRABALHO=... OFICINA_CHAVE=... python3 oficina_runner/agente.py
"""
import base64
import json
import os
import shlex
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = os.environ["OFICINA_BASE"].rstrip("/")
TID = os.environ["OFICINA_TRABALHO"]
CHAVE = os.environ["OFICINA_CHAVE"]
RAIZ = Path(os.environ.get("OFICINA_RAIZ") or Path(__file__).resolve().parent.parent)
LIMITE_S = int(os.environ.get("OFICINA_LIMITE_S") or 4 * 3600 + 1800)


def pedir(metodo, url, corpo=None, cab=None, tentativas=4):
    for t in range(tentativas):
        try:
            dados = None if corpo is None else json.dumps(corpo).encode()
            req = urllib.request.Request(url, data=dados, method=metodo,
                                         headers={"Content-Type": "application/json", "User-Agent": "ygg-oficina", **(cab or {})})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception:
            if t == tentativas - 1:
                raise
            time.sleep(10 * (t + 1))


def main():
    fim_url = f"{BASE}/oficina/{TID}/{CHAVE}/fim"
    ficha = json.loads(pedir("GET", f"{BASE}/oficina/{TID}/{CHAVE}"))
    seg = ficha.get("segredos") or {}
    for v in seg.values():
        if v:
            print(f"::add-mask::{v}", flush=True)
    p = ficha["params"]
    worker = ficha.get("worker") or BASE
    try:
        docs = json.loads(pedir("GET", f"{worker}/db/docs", cab={"x-ygg-token": seg.get("YGG_TOKEN", "")}))["docs"]
        pasta = RAIZ / "docs"
        pasta.mkdir(exist_ok=True)
        for x in docs:
            d = x["data"]
            txt = base64.b64decode(d["b64"]).decode() if d.get("b64") else d.get("conteudo", "")
            (pasta / Path(d["nome"]).name).write_text(txt, encoding="utf-8")
        print(f"{len(docs)} docs baixados", flush=True)
        env = {**os.environ, **seg, "WORKER_URL": worker}
        cmd = shlex.split(os.environ.get("OFICINA_CLAUDE") or "claude") + [
            "-p", "--model", p.get("modelo") or "claude-sonnet-5-5", "--output-format", "json",
            "--dangerously-skip-permissions", "--max-budget-usd", str(p.get("orcamento") or 5)]
        r = subprocess.run(cmd, input=p["prompt"], capture_output=True, text=True, env=env, cwd=str(RAIZ), timeout=LIMITE_S)
        saida = (r.stdout or "").strip()
        try:
            res = json.loads(saida.splitlines()[-1] if saida else "{}")
        except ValueError:
            res = {}
        info = {"custo_usd": res.get("total_cost_usd") or 0, "turnos": res.get("num_turns"),
                "resumo": str(res.get("result") or "")[:2000], "tipo_fim": res.get("subtype")}
        ok = r.returncode == 0 and not res.get("is_error")
        if not ok and not info["resumo"]:
            info["resumo"] = (r.stderr or saida)[-800:]
        if res.get("subtype") == "error_max_budget_usd":
            info["resumo"] = f"Parei no orçamento da rodada (US$ {p.get('orcamento')}). " + info["resumo"]
        pedir("POST", fim_url, {"ok": ok, "info": info, "erro": "" if ok else info["resumo"][:500]})
        print(json.dumps({k: info[k] for k in ("custo_usd", "turnos", "tipo_fim")}), flush=True)
        sys.exit(0 if ok else 1)
    except subprocess.TimeoutExpired:
        pedir("POST", fim_url, {"ok": False, "erro": "A rodada passou do tempo máximo da oficina."})
        sys.exit(1)
    except Exception as e:
        try:
            pedir("POST", fim_url, {"ok": False, "erro": str(e)[:500]})
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
