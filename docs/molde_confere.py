"""CONFERE O MOLDE (2.258). Uso: python3 docs/molde_confere.py <molde> <arquivo.html do vídeo>

<molde> = retrato-noticia-v2 | entrelinhas-noticia-v1 | entrelinhas-giro-v2
Regra do Leandro (09/12/2026): vídeo do Retrato e do Entrelinhas sai no molde aprovado, sem redesenho. O HTML do vídeo
tem que ter o MESMO bloco <style> do exemplo aprovado (só os dados mudam: textos, fotos, tempos, números) e as fontes do
molde têm que carregar. Passou: grava molde.json ao lado do HTML e imprime o JSON. O post só vai pra
"Aguardando aprovação" com o campo molde preenchido com esse valor (o worker recusa sem ele).
"""
import json
import os
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MOLDES = {
    "retrato-noticia-v2": ("retrato-noticia/exemplo-maioridade.html", ["400 100px Anton", "800 40px Man"]),
    "entrelinhas-noticia-v1": ("entrelinhas-noticia/exemplo-corinthians.html", ['900 italic 100px "Inter Display"', '800 30px "JetBrains Mono"']),
    "entrelinhas-giro-v2": ("entrelinhas-giro/molde.html", ['900 italic 100px "Inter Display"', '800 30px "JetBrains Mono"']),
}


def erro(m):
    print("MOLDE: " + m, file=sys.stderr)
    sys.exit(2)


# O que é DADO no exemplo (muda a cada vídeo). Todo o resto do <script> (montagem das cenas, estilos em linha, animação,
# legenda, logo, barra, grão) tem que ser IGUAL ao do exemplo aprovado. Achado do Codex no #110: só comparar o <style>
# deixava passar um render() redesenhado.
DADOS = {
    "retrato-noticia-v2": [
        r"const PR\s*=.*?;\n", r"const PAL\s*=.*?;\n", r"const FIM\s*=.*?;\n", r"const S\s*=\s*\[.*?\n\];",
        r"\nPR\.\w+\.hl\s*=.*?;", r"const CRED\s*=\s*\{.*?\};", r"const KEY\s*=.*?;\n",
        r"(?<=RETRATO DO PODER · )[^<`]*", r"(?<='FOTO DE FUNDO: '\+\(q>0\.5\?)'[^']*':'[^']*'",
    ],
    # Notícia do dia: as cenas são coreografadas por notícia (corpo do render até "h+=FON;"). O que é fixo: as funções de
    # apoio, a legenda, a fonte, o clarão do corte, a barra de progresso e o grão.
    "entrelinhas-noticia-v1": [
        r"const W\s*=\s*\[.*?\];", r"const TOTAL\s*=\s*[\d.]+;", r"const REP\s*=\s*\[.*?\];\n",
        r"(?<=<b>FONTE</b> · )[^<]*", r"const CUTS\s*=\s*\[.*?\];",
        r"(?<=function render\(t\)\{let h='';).*?(?=\n h\+=FON;)",
    ],
    "entrelinhas-giro-v2": [r"window\.DADOS=[^\n]*", r"/\*DADOS\*/"],
}


def roteiro(s, mid):
    a, b = s.find("<script>"), s.rfind("</script>")
    if a < 0 or b < 0:
        return ""
    js = s[a:b]
    for rx in DADOS[mid]:
        js = re.sub(rx, "«dado»", js, flags=re.S)
    return re.sub(r"\s+", "", js)


def estilo(s):
    a, b = s.find("<style>"), s.find("</style>")
    if a < 0 or b < 0:
        return ""
    bloco = re.sub(r"url\((['\"]?)[^)'\"]*?/?(fontes/[^)'\"]+)\1\)", r"url(\2)", s[a:b])
    return re.sub(r"\s+", "", bloco)


def main():
    if len(sys.argv) < 3:
        erro("uso: molde_confere.py <molde> <arquivo.html>")
    mid, arq = sys.argv[1], Path(sys.argv[2]).resolve()
    if mid not in MOLDES:
        erro(f'molde desconhecido "{mid}" (use: {", ".join(MOLDES)})')
    if not arq.exists():
        erro(f"{arq} não existe")
    exemplo, fontes = MOLDES[mid]
    if estilo(arq.read_text(encoding="utf-8")) != estilo((AQUI / exemplo).read_text(encoding="utf-8")):
        erro(f"o <style> de {arq.name} não é o do molde aprovado ({exemplo}). Copie o exemplo e troque só os dados: "
             "fonte, cor, tamanho, posição e animação não mudam.")
    if roteiro(arq.read_text(encoding="utf-8"), mid) != roteiro((AQUI / exemplo).read_text(encoding="utf-8"), mid):
        erro(f"o <script> de {arq.name} mexe na montagem do molde aprovado ({exemplo}). Troque só os dados "
             "(textos, tempos, fotos, números das cenas); estilos em linha, animação, legenda e logo não mudam.")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        p = b.new_page(viewport={"width": 1080, "height": 1920})
        p.goto(arq.as_uri())
        ok = p.evaluate("async fs => { const r = []; for (const f of fs) r.push((await document.fonts.load(f)).length > 0); return r; }", fontes)
        b.close()
    for f, v in zip(fontes, ok):
        if not v:
            erro(f'a fonte "{f}" do molde não carregou: o HTML precisa apontar pras fontes do molde (docs/fontes/fontes.css ou a pasta fontes/ do Retrato)')
    info = {"molde": mid, "arquivo": arq.name, "fontes": "ok"}
    (arq.parent / "molde.json").write_text(json.dumps(info), encoding="utf-8")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
