#!/usr/bin/env python3
"""
Oficina do Ygg Hub (roda no GitHub Actions).
1. Pede a ficha do trabalho ao worker (links temporários do R2 pra baixar e subir).
2. Baixa o material, faz o trabalho e sobe o resultado direto no R2.
3. Avisa o worker no fim, com o resumo ou o erro.
Teste local: OFICINA_BASE=http://127.0.0.1:8811 OFICINA_TRABALHO=<id> OFICINA_CHAVE=<chave> python oficina_runner/rodar.py
"""
import json
import os
import subprocess
import sys
import time
import traceback
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
BASE = os.environ["OFICINA_BASE"].rstrip("/")
TID = os.environ["OFICINA_TRABALHO"]
CHAVE = os.environ["OFICINA_CHAVE"]
TRAB = Path(os.environ.get("OFICINA_PASTA") or "trabalho").resolve()


def pedir(metodo, url, corpo=None, tipo="application/json", tentativas=4):
    for t in range(tentativas):
        try:
            dados = corpo if isinstance(corpo, (bytes, type(None))) else json.dumps(corpo).encode()
            req = urllib.request.Request(url, data=dados, method=metodo, headers={"Content-Type": tipo, "User-Agent": "ygg-oficina"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception:
            if t == tentativas - 1:
                raise
            time.sleep(10 * (t + 1))  # o Render dorme e leva ~1 min pra acordar


def baixar(url, destino):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ygg-oficina"}), timeout=300) as r, open(destino, "wb") as fh:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            fh.write(b)


def subir(arquivo, url, tipo):
    tam = Path(arquivo).stat().st_size
    with open(arquivo, "rb") as fh:
        req = urllib.request.Request(url, data=fh, method="PUT", headers={"Content-Type": tipo, "Content-Length": str(tam)})
        with urllib.request.urlopen(req, timeout=300) as r:
            r.read()
    return tam


def sh(*cmd, cwd=None):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(cmd[1] if cmd[0].startswith('python') else cmd[0]).name} falhou: {(r.stderr or r.stdout)[-800:]}")
    return r.stdout


def palavras_whisper(trecho, inicio):
    """Transcrição palavra a palavra do trecho (faster-whisper small, CPU). Tempos absolutos do episódio."""
    import numpy as np
    from faster_whisper import WhisperModel
    # o áudio vai como array: o leitor de arquivo do faster-whisper quebra com o PyAV novo
    bruto = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(trecho), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                           capture_output=True, check=True).stdout
    audio = np.frombuffer(bruto, dtype=np.float32)
    m = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, language="pt", word_timestamps=True, vad_filter=True)
    out = []
    for s in segs:
        for w in s.words or []:
            if w.word.strip():
                out.append({"start": round(inicio + w.start, 2), "end": round(inicio + w.end, 2), "text": w.word.strip()})
    return out


def _inicio(arq):
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=start_time", "-of", "csv=p=0", str(arq)],
                             capture_output=True, text=True, timeout=60).stdout.strip()
        return float(out or 0)
    except Exception:
        return 0.0


def montar_trecho(partes, ini, fim, saida):
    """2.228: o Render manda só os bytes de [ini, fim] de cada faixa (vídeo e áudio do YouTube, sem recodificar).
    Aqui sai o trecho exato, com o mesmo corte que o Render fazia (cada faixa a partir do próprio início), codificado
    com folga de CPU. Mesmo resultado de antes: trecho.mp4 começando em ini."""
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    for x in partes:
        arq = TRAB / x["arq"]
        args += ["-ss", f"{max(0.0, ini - _inicio(arq)):.3f}", "-i", str(arq)]
    vi = next((i for i, x in enumerate(partes) if x.get("v")), None)
    ai = next((i for i, x in enumerate(partes) if x.get("a")), None)
    if vi is None:
        raise RuntimeError("partes sem faixa de vídeo")
    args += ["-t", f"{fim - ini:.2f}", "-map", f"{vi}:v:0"] + (["-map", f"{ai}:a:0"] if ai is not None else [])
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
             "-movflags", "+faststart", str(saida)]
    subprocess.run(args, check=True)
    for x in partes:
        (TRAB / x["arq"]).unlink(missing_ok=True)


def corte(ficha):
    p = ficha["params"]
    trecho = TRAB / "trecho.mp4"
    ini, fim = float(p["inicio"]), float(p["fim"])
    if p.get("partes") and not trecho.exists():
        montar_trecho(p["partes"], ini, fim, trecho)
    info = {"transcricao": "legenda do episódio"}
    trans = p.get("transcricao") or []
    if p.get("whisper", True) and not p.get("sem_legenda"):
        try:
            ws = palavras_whisper(trecho, ini)
            if len(ws) >= 8:
                trans, info["transcricao"] = ws, "palavra a palavra (whisper)"
                for troca in p.get("corrigir") or []:  # nomes que o whisper erra: [["Rafinha", "Raphinha"]]
                    for w in trans:
                        if w["text"].strip(".,!?").lower() == str(troca[0]).lower():
                            w["text"] = w["text"].replace(w["text"].strip(".,!?"), troca[1])
        except Exception as e:
            info["whisper_erro"] = str(e)[:200]
    (TRAB / "transcricao.json").write_text(json.dumps(trans, ensure_ascii=False), encoding="utf-8")
    base = [sys.executable, str(AQUI / "ygg_corte.py"), "--trecho", str(trecho), "--transcricao", str(TRAB / "transcricao.json"),
            "--inicio", f"{ini:.2f}", "--fim", f"{fim:.2f}", "--credito", p.get("credito") or "", "--perfil", p.get("perfil") or "entrelinhas",
            "--saida", str(TRAB / "corte.mp4")]
    logo = TRAB / "logo.png" if (TRAB / "logo.png").exists() else AQUI / "marca" / f"logo-{p.get('perfil') or 'entrelinhas'}.png"
    if logo.exists() and not p.get("sem_logo"):
        base += ["--logo", str(logo)]
    for flag in ("sem_legenda", "sem_selo", "sem_final"):
        if p.get(flag):
            base.append("--" + flag.replace("_", "-"))
    saida = None
    if p.get("plano"):
        (TRAB / "plano.json").write_text(json.dumps(p["plano"], ensure_ascii=False), encoding="utf-8")
        try:
            saida = sh(*base, "--broll", str(TRAB / "plano.json"), "--layout", p.get("layout") or "painel")
        except Exception as e:  # plano com problema: sai em tela cheia e o Hub fica sabendo
            info["painel_erro"] = ((getattr(e, "stderr", "") or "").strip() or str(e))[-600:]
            print("painel falhou:", info["painel_erro"], flush=True)
    if saida is None:
        saida = sh(*base)
    linhas = [x for x in saida.strip().splitlines() if x.startswith("{")]
    info["render"] = json.loads(linhas[-1]) if linhas else {}
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(TRAB / "corte.mp4"), "-vf", "scale='if(gt(iw,ih),640,-2)':'if(gt(iw,ih),-2,640)'",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-maxrate", "550k", "-bufsize", "1100k", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(TRAB / "previa.mp4"))
    meio = max(0.5, min(5.0, (fim - ini) / 2))
    sh("ffmpeg", "-y", "-loglevel", "error", "-ss", f"{meio:.2f}", "-i", str(TRAB / "corte.mp4"), "-frames:v", "1", "-vf", "scale=540:-2",
       "-q:v", "4", str(TRAB / "quadro.jpg"))
    arqs = {"original": TRAB / "corte.mp4", "previa": TRAB / "previa.mp4", "quadro": TRAB / "quadro.jpg"}
    if p.get("partes"):
        arqs["trecho"] = trecho  # 2.228: volta pro R2 como o trecho limpo do corte
    return info, arqs


def serie(ficha):
    """2.77: vídeo longo vira N partes 9:16 (e os trechos da thread do X)."""
    sys.path.insert(0, str(AQUI))
    import serie as S
    return S.rodar(TRAB, ficha["params"], palavras_whisper)


TRABALHOS = {"corte": corte, "serie": serie}


def main():
    TRAB.mkdir(parents=True, exist_ok=True)
    fim_url = f"{BASE}/oficina/{TID}/{CHAVE}/fim"
    try:
        ficha = json.loads(pedir("GET", f"{BASE}/oficina/{TID}/{CHAVE}"))
    except Exception as e:
        print("Não consegui a ficha do trabalho:", e)
        sys.exit(1)
    try:
        for nome, url in ficha["entradas"].items():
            baixar(url, TRAB / nome)
        info, arquivos = TRABALHOS[ficha["tipo"]](ficha)
        enviados = {}
        for nome, s in ficha["saidas"].items():
            if nome in arquivos and Path(arquivos[nome]).exists():
                enviados[nome] = subir(arquivos[nome], s["url"], s["tipo"])
        info["bytes"] = enviados
        pedir("POST", fim_url, {"ok": True, "info": info})
        print(json.dumps(info, ensure_ascii=False))
    except Exception as e:
        print(traceback.format_exc())
        try:
            pedir("POST", fim_url, {"ok": False, "erro": str(e)[:500]})
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
