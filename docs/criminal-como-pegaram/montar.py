"""MONTAGEM TRAVADA do Perfil Criminal · Como pegaram (vertical: Reels, Shorts, TikTok).
Uso: python3 docs/criminal-como-pegaram/montar.py <pasta> [--estilo 3d|radar] [--partes N]

A pasta traz dados.json (formato de dados-exemplo.json) e voz.mp3 (a narração inteira na voz oficial, eleven_v4 pelo
POST /voz do worker, terminando em "Todo crime deixa rastro. A gente segue.").
Dois estilos, os dois aprovados pelo Leandro em 11/12/2026:
  3d    (PADRÃO) bonecos 3D em cenário noir (three.js), do teste Como pegaram Nº 01 refeito no motor zach-d-films.
  radar (opção)  sala em wireframe varrida por radar, silhuetas azuis, digitais em vermelho (teste Opuscar v4).
O estilo vem de --estilo, senão do campo estilo do dados.json, senão 3d. Os dois fecham com a foto do perfil e o slogan.
Sai: <pasta>/como-pegaram.mp4, <pasta>/capa.jpg, <pasta>/quadros.jpg (12 quadros pra conferir) e <pasta>/molde.json.
Para com "MOLDE: ..." (código 2) se faltar dado, se a voz não fechar com o slogan ou se o navegador der erro.
"""
import json
import multiprocessing as mp
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FPS = 30
MOLDES = {"3d": "criminal-como-pegaram-3d-v1", "radar": "criminal-como-pegaram-radar-v1"}
TELA = {"3d": (720, 1280), "radar": (1080, 1920)}
# campos que cada tipo de cena exige (além de t0, dur e loc)
TIPOS = {
    "cidade_noite": (), "local_crime": (), "detetive_chega": (), "impasse": (), "pista": (), "multidao": (),
    "investigador": ("nome", "cargo"), "arquivo": (), "medidas": ("rotulos",), "quadro": ("titulo", "linhas"),
    "ficha": (), "confronto": (), "busca": (), "positivo": ("nome",), "prisao": ("nome",), "pista_final": (),
}
# duração mínima por tipo: o tempo que a ação principal da cena leva pra acontecer (Codex #153)
DUR_MIN = {"pista": 3.5, "impasse": 3.5, "detetive_chega": 3.0, "investigador": 2.5, "arquivo": 2.5, "medidas": 4.0, "ficha": 3.0,
           "confronto": 5.6, "positivo": 2.5, "prisao": 3.0, "quadro": 2.5, "busca": 2.0}
OBJETOS = ("vidro", "documento", "celular")
SLOGAN = ("todo crime deixa rastro", "a gente segue")


def erro(m):
    print("MOLDE: " + m, file=sys.stderr)
    sys.exit(2)


def _norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    return re.sub(r"[^a-z ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def confere(d):
    if not re.fullmatch(r"\d{2,3}", str(d.get("numero") or "")):
        erro('numero é o número do episódio com 2 dígitos (ex.: "07")')
    if not isinstance(d.get("serie", ""), str) or len(d.get("serie", "")) > 28:
        erro('serie é o nome do quadro na tela (padrão "Como pegaram"; ex.: "Caso em partes · Parte 2"), até 28 letras')
    if d.get("epoca", "antiga") not in ("antiga", "moderna"):
        erro('epoca é "antiga" (até ~1950: chapéu-coco, quepe) ou "moderna"')
    if d.get("objeto", "vidro") not in OBJETOS:
        erro(f"objeto da pista é um de {OBJETOS}")
    c = d.get("cenas") or []
    if not 6 <= len(c) <= 22:
        erro(f"são de 6 a 22 cenas (veio {len(c)})")
    fim = 0.0
    for i, x in enumerate(c):
        tipo = x.get("tipo")
        if tipo not in TIPOS:
            erro(f'cena {i}: tipo "{tipo}" não existe no molde. Tipos: {", ".join(TIPOS)}')
        if not isinstance(x.get("t0"), (int, float)) or not isinstance(x.get("dur"), (int, float)) or not 1.2 <= x["dur"] <= 12:
            erro(f"cena {i}: t0/dur inválidos (dur até 12 s)")
        if abs(x["t0"] - fim) > 0.06:
            erro(f"cena {i}: começa em {x['t0']} mas a anterior termina em {fim:.2f} (as cenas são coladas, sem buraco)")
        if x["dur"] < DUR_MIN.get(tipo, 2.0):
            erro(f"cena {i} ({tipo}): dura no mínimo {DUR_MIN.get(tipo, 2.0)} s pra ação da cena aparecer (veio {x['dur']})")
        fim = x["t0"] + x["dur"]
        if not isinstance(x.get("loc", ""), str):
            erro(f"cena {i}: loc é texto (a linha de lugar/data no topo)")
        for campo in TIPOS[tipo]:
            if not x.get(campo):
                erro(f"cena {i} ({tipo}): falta {campo}")
        if x.get("objeto") and x["objeto"] not in OBJETOS:
            erro(f"cena {i}: objeto é um de {OBJETOS}")
        if tipo == "quadro" and (not isinstance(x["linhas"], list) or not 1 <= len(x["linhas"]) <= 4):
            erro(f"cena {i}: linhas do quadro é uma lista de 1 a 4 textos")
        if tipo == "medidas" and (not isinstance(x["rotulos"], list) or not 1 <= len(x["rotulos"]) <= 4):
            erro(f"cena {i}: rotulos é uma lista de 1 a 4 textos")
    if abs(float(d.get("fecho_t0") or 0) - fim) > 0.06:
        erro(f"fecho_t0 ({d.get('fecho_t0')}) tem que ser o fim da última cena ({fim:.2f})")
    total = float(d.get("total") or 0)
    if not fim + 4 <= total <= fim + 10:
        erro(f"total ({total}) = fecho_t0 + 4 a 10 s de encerramento")
    if not 50 <= total <= 95:
        erro(f"o vídeo tem de 50 a 95 s (veio {total})")
    p = d.get("palavras")
    if not isinstance(p, list) or len(p) < 30 or not all(isinstance(w, list) and len(w) == 3 for w in p):
        erro("palavras é a lista [palavra, ini, fim] da voz inteira (do POST /voz)")
    if max(float(w[2]) for w in p) > total - 0.3:
        erro(f"a última palavra da voz termina depois do total ({total} s): aumente o total pra caber o slogan inteiro")
    fala_fim = _norm(" ".join(str(w[0]) for w in p if float(w[1]) >= fim - 0.3))
    if not all(s in fala_fim for s in SLOGAN):
        erro('a voz tem que fechar, depois de fecho_t0, com "Todo crime deixa rastro. A gente segue."')


def legendas(palavras, cortes):
    """Blocos de até 3 palavras (ou 22 letras), quebrando em pontuação e na troca de cena. *palavra* = vermelho."""
    out, bloco = [], []

    def fecha(fim):
        if bloco:
            out.append([round(bloco[0][1], 2), " ".join(w[0] for w in bloco), round(fim, 2)])
            bloco.clear()

    for i, w in enumerate(palavras):
        w = [str(w[0]), float(w[1]), float(w[2])]
        if bloco and any(bloco[0][1] < c <= w[1] for c in cortes):
            fecha(bloco[-1][2] + 0.15)
        bloco.append(w)
        texto = " ".join(x[0] for x in bloco).replace("*", "")
        prox = palavras[i + 1] if i + 1 < len(palavras) else None
        pausa = prox is None or float(prox[1]) - w[2] > 0.45
        if len(bloco) >= 3 or len(texto) >= 22 or re.search(r"[.,?!:;…]\*?$", w[0]) or pausa:
            fecha(w[2] + (0.35 if pausa else 0.0) if prox is None or pausa else float(prox[1]))
    return out


class _Silencio(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def servidor(raiz):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Silencio, directory=str(raiz)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def grava_parte(url, estilo, n0, n1, saida):
    from playwright.sync_api import sync_playwright
    w, h = TELA[estilo]
    gl = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] if estilo == "3d" else []
    erros = []
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                           "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-r", str(FPS), str(saida)], stdin=subprocess.PIPE)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None, args=gl)
        p = b.new_page(viewport={"width": w, "height": h})
        p.on("pageerror", lambda e: erros.append(str(e)))
        p.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
        p.goto(url)
        if estilo == "3d":
            p.wait_for_function("() => window.renderAt && window.ready", timeout=120000)
            p.evaluate("() => window.ready")
        else:
            p.wait_for_function("() => window.ready === true", timeout=120000)
        fn = "t => window.renderAt(t)" if estilo == "3d" else "t => window.render(t)"
        for n in range(n0, n1):
            p.evaluate(fn, n / FPS)
            if erros:
                break
            ff.stdin.write(p.screenshot(type="jpeg", quality=92, clip={"x": 0, "y": 0, "width": w, "height": h}))
        b.close()
    ff.stdin.close()
    if ff.wait() != 0:
        erros.append("ffmpeg falhou em " + saida.name)
    return erros[:3]


def main():
    args, opc, pos = sys.argv[1:], {}, []
    i = 0
    while i < len(args):
        if args[i].startswith("--"):
            opc[args[i]] = args[i + 1] if i + 1 < len(args) else ""
            i += 2
        else:
            pos.append(args[i])
            i += 1
    pasta = Path(pos[0] if pos else ".").resolve()
    try:
        dados = json.loads((pasta / "dados.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        erro(f"dados.json ilegível: {e}")
    estilo = opc.get("--estilo") or dados.get("estilo") or "3d"
    if estilo not in MOLDES:
        erro('estilo é "3d" (padrão) ou "radar"')
    confere(dados)
    voz = next((pasta / f for f in ("voz.mp3", "voz.wav", "voz.m4a") if (pasta / f).exists()), None)
    if not voz:
        erro("falta a voz (voz.mp3) na pasta")
    dur_voz = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(voz)]))
    total = float(dados["total"])
    if dur_voz > total + 1.5:
        erro(f"a voz ({dur_voz:.1f} s) é maior que o total do dados.json ({total} s)")
    dados.update(estilo=estilo, legendas=legendas(dados["palavras"], [c["t0"] for c in dados["cenas"][1:]] + [dados["fecho_t0"]]))
    dados.setdefault("epoca", "antiga")
    dados.setdefault("objeto", "vidro")
    ficha = dados.get("ficha") or {}
    dados["cenas"] = [{"objeto": dados["objeto"], **ficha, **c} for c in dados["cenas"]]

    raiz = pasta / "_molde"
    shutil.rmtree(raiz, ignore_errors=True)
    shutil.copytree(AQUI, raiz, ignore=shutil.ignore_patterns("*.py", "*.md", "dados-exemplo.json", "__pycache__"))
    dir_html = raiz / ("tres" if estilo == "3d" else "radar")
    html = (dir_html / "index.html").read_text(encoding="utf-8")
    js = "window.DADOS=" + json.dumps(dados, ensure_ascii=False).replace("</", "<\\/") + ";"
    (dir_html / "_render.html").write_text(html.replace("/*DADOS*/", js), encoding="utf-8")
    srv = servidor(raiz)
    url = f"http://127.0.0.1:{srv.server_address[1]}/{dir_html.name}/_render.html"

    n = round(total * FPS)
    partes = max(1, min(int(opc.get("--partes") or min(3, max(1, (os.cpu_count() or 2) - 1))), 6))
    cortes = [round(n * i / partes) for i in range(partes + 1)]
    arqs = [pasta / f"_parte{i}.mp4" for i in range(partes)]
    with mp.get_context("spawn").Pool(partes) as pool:
        res = pool.starmap(grava_parte, [(url, estilo, cortes[i], cortes[i + 1], arqs[i]) for i in range(partes)])
    srv.shutdown()
    falhas = [e for r in res for e in r]
    if falhas:
        erro("o navegador deu erro na página do molde: " + " | ".join(falhas[:3]))
    (pasta / "_lista.txt").write_text("".join(f"file '{a.name}'\n" for a in arqs), encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(pasta / "_lista.txt"), "-i", str(voz),
                    "-filter_complex", "[1:a]apad,loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.84:level=false[a]", "-map", "0:v", "-map", "[a]", "-t", f"{total:.3f}",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(pasta / "como-pegaram.mp4")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "2.0", "-i", str(pasta / "como-pegaram.mp4"), "-frames:v", "1", "-q:v", "2",
                    str(pasta / "capa.jpg")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pasta / "como-pegaram.mp4"), "-vf",
                    f"fps=12/{total:.2f},scale=270:-1,tile=6x2", "-frames:v", "1", "-q:v", "3", str(pasta / "quadros.jpg")], check=True)
    for a in arqs + [pasta / "_lista.txt"]:
        a.unlink(missing_ok=True)
    shutil.rmtree(raiz, ignore_errors=True)
    info = {"molde": MOLDES[estilo], "estilo": estilo, "arquivo": "como-pegaram.mp4", "duracao": round(total, 2),
            "cenas": len(dados["cenas"]), "numero": dados["numero"]}
    (pasta / "molde.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
