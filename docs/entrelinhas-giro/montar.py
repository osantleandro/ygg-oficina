"""MONTAGEM TRAVADA do Giro Esportivo v2 (2.258). Uso: python3 docs/entrelinhas-giro/montar.py <pasta>

A pasta traz dados.json (formato de dados-exemplo.json), voz.mp3 ou voz.wav (a narração inteira) e as fotos citadas
em cenas[].img. O desenho é o molde.html aprovado pelo Leandro em 08/12/2026: ninguém desenha outro.
Sai: <pasta>/giro.mp4, <pasta>/capa.jpg e <pasta>/molde.json ({"molde": "entrelinhas-giro-v2", ...}).
Para com "MOLDE: ..." (código 2) se faltar dado, foto ou voz, ou se as fontes do molde não carregarem.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
MOLDE, VINHETA, FPS = "entrelinhas-giro-v2", 5.0, 30  # vinheta v2 (luz) aprovada em 11/12/2026


def erro(m):
    print("MOLDE: " + m, file=sys.stderr)
    sys.exit(2)


def confere(d, pasta):
    c = d.get("cenas") or []
    if not d.get("data_tela"):
        erro('falta data_tela (ex.: "QUARTA · 09 DEZ 2026")')
    if not c or c[0].get("tipo") != "ab" or c[-1].get("tipo") != "fim":
        erro('a 1ª cena é {"tipo":"ab"} e a última {"tipo":"fim"}')
    nots = [x for x in c if not x.get("tipo")]
    if not 5 <= len(nots) <= 7:
        erro(f"são de 5 a 7 notícias (veio {len(nots)})")
    for i, x in enumerate(c):
        if not isinstance(x.get("palavras"), list) or not x["palavras"]:
            erro(f"cena {i}: falta palavras ([palavra, ini, fim] da voz)")
        if not isinstance(x.get("t0"), (int, float)) or not isinstance(x.get("dur"), (int, float)) or x["dur"] <= 0:
            erro(f"cena {i}: t0/dur inválidos")
        if x.get("tipo"):
            continue
        if not x.get("img") or not (pasta / x["img"]).exists():
            erro(f'cena {i}: foto "{x.get("img")}" não está na pasta')
        if not x.get("tag"):
            erro(f"cena {i}: falta tag (clube ou competição)")
        if not isinstance(x.get("man"), list) or not any(re.fullmatch(r"\*.+\*", str(w)) for w in x["man"]):
            erro(f"cena {i}: a manchete (man) precisa de uma palavra-chave entre *asteriscos*")
        if not x.get("fonte"):
            erro(f"cena {i}: falta fonte (veículo)")
        if x.get("num") and (not isinstance(x["num"], list) or len(x["num"]) != 2):
            erro(f'cena {i}: num é ["VALOR", "RÓTULO"]')
        x.setdefault("ts", 128)
        x.setdefault("pos", "50% 20%")
    fim = c[-1]
    if abs(float(d.get("total") or 0) - (fim["t0"] + fim["dur"])) > 0.6:
        erro(f'total ({d.get("total")}) não bate com o fim da última cena ({fim["t0"] + fim["dur"]:.2f})')


def pagina(pasta, arquivo, dados=None):
    s = (AQUI / arquivo).read_text(encoding="utf-8")
    s = s.replace("../fontes/fontes.css", (RAIZ / "docs" / "fontes" / "fontes.css").as_uri())
    if dados is not None:
        s = s.replace("/*DADOS*/", "window.DADOS=" + json.dumps(dados, ensure_ascii=False) + ";")
    saida = pasta / ("_" + arquivo)
    saida.write_text(s, encoding="utf-8")
    return saida


def grava(browser, html, dur, saida, mono):
    p = browser.new_page(viewport={"width": 1080, "height": 1920})
    p.goto(html.as_uri())
    f = p.evaluate("""async () => {
        const a = await document.fonts.load('900 italic 100px "Inter Display"');
        const b = await document.fonts.load('800 30px "JetBrains Mono"');
        await Promise.all([...document.images].map((i) => i.decode().catch(() => null)));
        return {inter: a.length, mono: b.length};
    }""")
    if not f["inter"] or (mono and not f["mono"]):
        erro("as fontes do molde (Inter Display / JetBrains Mono em docs/fontes) não carregaram")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(saida)], stdin=subprocess.PIPE)
    for k in range(round(dur * FPS)):
        p.evaluate("t => render(t)", k / FPS)
        ff.stdin.write(p.screenshot(type="jpeg", quality=90))
    ff.stdin.close()
    if ff.wait() != 0:
        erro("o ffmpeg falhou ao gravar " + saida.name)
    p.close()


def main():
    pasta = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    try:
        dados = json.loads((pasta / "dados.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        erro(f"dados.json ilegível: {e}")
    confere(dados, pasta)
    voz = next((pasta / f for f in ("voz.mp3", "voz.wav", "voz.m4a") if (pasta / f).exists()), None)
    if not voz:
        erro("falta a voz (voz.mp3 ou voz.wav) na pasta")
    dur_voz = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(voz)]))
    if dur_voz > float(dados["total"]) + 1.5:
        erro(f'a voz ({dur_voz:.1f} s) é maior que o total do dados.json ({dados["total"]} s)')
    logo = pasta / "logo-entrelinhas.png"
    if not logo.exists():
        shutil.copyfile(RAIZ / "oficina_runner" / "marca" / "logo-entrelinhas.png", logo)
    logo_v = pasta / "logo-entrelinhas-alpha.png"
    if not logo_v.exists():
        shutil.copyfile(RAIZ / "oficina_runner" / "marca" / "logo-entrelinhas-alpha.png", logo_v)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        grava(b, pagina(pasta, "vinheta.html"), VINHETA, pasta / "_v.mp4", True)
        grava(b, pagina(pasta, "molde.html", dados), float(dados["total"]), pasta / "_c.mp4", True)
        b.close()
    ms = int(VINHETA * 1000)
    # som da vinheta v2: whoosh dos rastros (0-1,45 s), impacto no flash (1,45 s) e whoosh da saída (4,25 s)
    sfx = ("anoisesrc=d=1.45:c=pink:a=0.6,bandpass=f=1800:w=1500,afade=t=in:d=1.2,afade=t=out:st=1.25:d=0.2,volume=0.9[w];"
           "sine=f=55:d=1.3,afade=t=out:st=0:d=1.3,adelay=1450|1450,volume=2.2[k];"
           "anoisesrc=d=0.6:c=pink:a=0.5,bandpass=f=2200:w=1600,afade=t=in:d=0.25,afade=t=out:st=0.3:d=0.3,adelay=4250|4250,volume=0.8[x];"
           "[w][k][x]amix=inputs=3:normalize=0[s]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pasta / "_v.mp4"), "-i", str(pasta / "_c.mp4"), "-i", str(voz),
                    "-filter_complex", f"[0:v][1:v]concat=n=2:v=1:a=0[v];{sfx};[2:a]adelay={ms}|{ms},apad[vz];"
                    "[s][vz]amix=inputs=2:normalize=0:duration=longest,loudnorm=I=-14:TP=-1.5[a]",
                    "-map", "[v]", "-map", "[a]", "-t", str(VINHETA + float(dados["total"])), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(pasta / "giro.mp4")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(VINHETA + 4.5), "-i", str(pasta / "giro.mp4"), "-frames:v", "1",
                    "-q:v", "2", str(pasta / "capa.jpg")], check=True)
    for f in ("_v.mp4", "_c.mp4", "_vinheta.html", "_molde.html"):
        (pasta / f).unlink(missing_ok=True)
    info = {"molde": MOLDE, "arquivo": "giro.mp4", "duracao": round(VINHETA + float(dados["total"]), 2),
            "noticias": len([c for c in dados["cenas"] if not c.get("tipo")]), "fontes": "ok"}
    (pasta / "molde.json").write_text(json.dumps(info), encoding="utf-8")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
