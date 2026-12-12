#!/usr/bin/env python3
"""
Ygg Cortes · renderiza um corte vertical (1080x1920) com legenda queimada, crédito, selo do perfil e card final.

Uso:
  python3 ygg_corte.py --trecho trecho.mp4 --transcricao legenda.json --inicio 754.2 --fim 812.9 \\
      --credito "Galvão Bueno no Charla Podcast #739, 04/07/2026" --saida corte.mp4 \\
      --perfil entrelinhas|retrato --logo logo.png [--modo auto|crop|blur] [--sem-legenda] [--sem-selo] [--sem-final]

--trecho       MP4 que o worker devolveu (/trecho/<job>?ini=..&fim=..), já começando em --inicio
--transcricao  JSON [{"start","end","text"}] com tempos ABSOLUTOS do episódio (legenda do worker ou Whisper)
--inicio/--fim tempos absolutos do corte no episódio (os mesmos usados no /trecho)
--logo         logo do perfil (PNG/JPG quadrado). Vira selo redondo no canto inferior esquerdo e card final.
               Baixe do Estúdio de Perfis (ver manual). Sem --logo, sai sem selo e sem card final.
--modo         auto/crop (padrão): tela cheia 9:16 seguindo o rosto de quem fala; sem rosto, recorta o centro.
               blur: vídeo inteiro com fundo desfocado (só quando pedirem)
Precisa: ffmpeg, Pillow; pip install "opencv-python-headless<5" (só pro modo auto)

v2 (11/11/2026): palavra falada na cor de destaque do perfil, selo do logo, card final de 1,6 s com o nome do perfil.
v4 (11/11/2026): a legenda desvia do rosto (abaixo do queixo se couber; senão acima da cabeça).
v3 (11/11/2026): tela cheia sempre; o recorte segue o rosto (fica parado, desliza em ajuste pequeno, corta seco em troca de câmera).
v7 (15/11/2026): escudo de clube liberado pelo Leandro: placar aceita escudo_casa/escudo_fora e há o tipo "escudo".
v6 (13/11/2026): com --broll o PADRÃO passa a ser o layout PAINEL (referência aprovada pelo Leandro em 13/11):
    em cima o painel com rótulo pequeno + CHAMADA grande (palavra-chave da cena) + o gráfico da cena (mapa, cartão, foto,
    placar, linha, lista); legenda da fala na costura; embaixo o convidado num card arredondado seguindo o rosto.
    Campos novos por cena no plano: "chamada" (1 a 3 palavras, a palavra-chave do que ele diz ali) e "kicker"
    (frase curta que leva até a chamada). Sem chamada, usa o rotulo. O gancho vira a chamada dos primeiros 4,5 s.
    --layout dividido volta pro v5 (convidado em cima, imagens embaixo).
v5 (12/11/2026): --broll plano.json liga a TELA DIVIDIDA (padrão Retrato do Poder, referência: cortes do Professor HOC):
    convidado em cima (1080x1000, segue o rosto), imagens do assunto embaixo (1080x920), legenda na emenda,
    caixa do gancho nos primeiros 4,5 s, selo e crédito no canto de cima.
    plano.json = {"gancho": "frase curta", "cenas": [{"ini": s_no_corte, "tipo": "mapa|cartao|imagem", "rotulo": "...", ...}]}
      mapa:   "destaque": ["IRN"] (códigos ADM0_A3), "foco": [lon1,lat1,lon2,lat2], "mundo": true, "zoom": 1.12,
              "pontos": [{"nome","lon","lat","lado":"dir|esq"}], "rotas": [[[lon,lat],...]], "rotular": true, "nomes": {"USA":"Estados Unidos"}
      cartao: "numero": "20%", "texto": "o que o número significa", "fonte": "EIA, jun. 2025"  (número sempre com fonte)
      imagem: "arquivo": "foto.jpg" (relativo ao plano), "movimento": "zoom|esq|dir", "credito": "Foto: Fulano / Unsplash"
      placar: "casa": "Brasil", "gols_casa": 1, "fora": "Alemanha", "gols_fora": 7, "detalhe": "Semifinal da Copa · 08/07/2014",
              "escudo_casa": "brasil.png", "escudo_fora": "alemanha.png" (opcionais, PNG com fundo transparente de preferência)
      escudo: "arquivo": "flamengo.png", "nome": "Flamengo", "texto": "frase curta opcional" (escudo grande no centro)
      linha:  "itens": [{"ano": "1964", "texto": "curto"}] (até 4)
      lista:  "titulo": "...", "itens": [{"nome": "...", "valor": "16"}] (até 5), "fonte": "..."
    --perfil entrelinhas usa a paleta e a fonte do Entrelinhas (Inter pesada, laranja); retrato usa Newsreader e vermelho.
    Cada cena vale do "ini" dela até o "ini" da próxima. Baixa sozinho o mapa (Natural Earth) e as fontes
    (Newsreader, JetBrains Mono) do GitHub na 1ª vez, em ~/.ygg_cortes. Precisa também: numpy, fonttools.
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

W, H = 1080, 1920
MAX_BYTES = 14 * 1024 * 1024  # cabe no limite de mídia do Ygg Hub
FINAL = 1.6        # segundos do card final
SELO = 116         # diâmetro do selo em px
SELO_BASE = 400    # distância do fundo do vídeo até a base do selo (acima da legenda do post e do @ no Instagram)
SELO_X = 52
SELO_TOPO_Y = 150   # v5 (tela dividida): selo no canto de cima, como o logo do HOC
SELO_TOPO_D = 96

# cores ASS em &HAABBGGRR. Paleta tirada do logo de cada perfil (manual: Identidade visual por perfil).
ESTILOS = {
    "entrelinhas": {"texto": "&H00DDE6F0", "destaque": "&H00185DF5", "credito_fundo": "&H66000000",
                    "fonte": "DejaVu Sans", "nome": "ENTRELINHAS", "arroba": "@sc_entrelinhas", "anel": (240, 230, 221)},
    "retrato": {"texto": "&H00F2F2F2", "destaque": "&H000000DE", "credito_fundo": "&H66000000",
                "fonte": "DejaVu Serif", "nome": "RETRATO DO PODER", "arroba": "@retrato_poder", "anel": (242, 242, 242)},
}


def sh(*cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:  # mostra a mensagem do ffmpeg, não só o código de saída
        raise RuntimeError(f"{Path(cmd[0]).name} saiu com {r.returncode}: {(r.stderr or r.stdout).strip()[-500:]}")
    return r


def duracao(path):
    return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path).stdout.strip())


def dimensoes(path):
    w, h = sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
              "-of", "csv=p=0:s=x", path).stdout.strip().split("x")
    return int(w), int(h)


def tem_audio(path):
    return bool(sh("ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", path).stdout.strip())


# ---------- legenda ----------

def palavras(segs, ini, fim):
    out = []
    for s in segs:
        if s["end"] <= ini or s["start"] >= fim:
            continue
        ws = s["text"].split()
        total = sum(len(w) + 1 for w in ws) or 1
        t = s["start"]
        for w in ws:
            d = (s["end"] - s["start"]) * (len(w) + 1) / total
            if t + d > ini and t < fim:
                out.append((max(t, ini) - ini, min(t + d, fim) - ini, w))
            t += d
    return out


def blocos(ws, max_pal=4, max_dur=1.8):
    out, cur = [], []
    for w in ws:
        if cur and (len(cur) >= max_pal or w[1] - cur[0][0] > max_dur or re.search(r"[.!?]$", cur[-1][2])):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def t_ass(s):
    cs = int(round(max(s, 0) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s_, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s_:02d}.{cs:02d}"


def limpo(t):
    return t.replace("{", "(").replace("}", ")").replace("\\", "/")


def gerar_ass(segs, ini, fim, credito, estilo, legenda_y, destino, final_ini=None, alinhamento=2, dividido=False, painel=False, v8=False):
    e = dict(ESTILOS[estilo])
    pos, tam, cred = "", 84, "Credito"
    calma = v8 or not (dividido or painel)  # v8 (Leandro, 04/12/2026: "os textos não podem ficar gritando"): legenda em minúscula
    cred_v = SELO_TOPO_Y + SELO_TOPO_D // 2 - 18
    if dividido:  # v5: legenda na emenda dos painéis, mais curta; crédito pequeno ao lado do selo nos 5 primeiros s
        pos, tam, cred = f"{{\\an5\\pos(540,{TOPO})}}", 70, "CreditoTopo"
        e["fonte"] = PAPEIS.get(estilo, PAPEIS["entrelinhas"])["legenda"]
    if painel:  # v6: legenda na costura entre o painel e o card do convidado; crédito no topo do card, ao lado do selo
        pos, tam = f"{{\\an5\\pos(540,{PAINEL_LEG_Y})}}", 48
        cred_v = CARD_Y + 30 + SELO_P // 2 - 18
    if v8:
        pos, tam, cred = f"{{\\an5\\pos(540,{V8_LEG_Y})}}", (58 if estilo == "retrato" else 54), "CreditoV8"
        e["fonte"] = PAPEIS.get(estilo, PAPEIS["entrelinhas"])["legenda8"]
    elif calma:
        tam = 64
    caixa = lambda t: t if calma else t.upper()
    tarja = estilo == "retrato" and calma  # palavra da vez em branco dentro de uma tarja vermelha escura
    ev = []
    bl = blocos(palavras(segs, ini, fim), max_pal=3 if dividido else 4)
    for i, b in enumerate(bl):
        fim_bloco = min(bl[i + 1][0][0] if i + 1 < len(bl) else b[-1][1], b[-1][1] + 0.4)
        # uma linha por palavra: o bloco inteiro na tela, a palavra da vez na cor de destaque
        for j, w in enumerate(b):
            a = w[0] if j else b[0][0]
            z = b[j + 1][0] if j + 1 < len(b) else fim_bloco
            if z - a < 0.02:
                continue
            if tarja:
                ativa = lambda x: f"{{\\3c&H00141496&\\bord14\\blur0}}{limpo(caixa(x[2]))}{{\\3c&H00000000&\\bord3}}"
            else:
                ativa = lambda x: f"{{\\c{e['destaque']}&}}{limpo(caixa(x[2]))}{{\\c{e['texto']}&}}"
            txt = " ".join((ativa(x) if k == j else limpo(caixa(x[2]))) for k, x in enumerate(b))
            ev.append(f"Dialogue: 0,{t_ass(a)},{t_ass(z)},Legenda,,0,0,0,,{pos}{txt}")
    if credito:
        ate = min(5.0, fim - ini) if dividido else fim - ini
        efeito = "{\\fad(200,400)}" if dividido else ""
        ev.append(f"Dialogue: 1,{t_ass(0)},{t_ass(ate)},{cred},,0,0,0,,{efeito}{limpo(credito)}")
    if v8 and e.get("arroba"):  # 2.154 (Leandro): o @ do perfil fica no topo o vídeo todo, até na ficha
        ev.append(f"Dialogue: 1,{t_ass(0)},{t_ass(fim - ini)},ArrobaV8,,0,0,0,,{{\\an4\\pos(118,68)}}{e['arroba']}")
    if final_ini is not None:
        ev.append(f"Dialogue: 2,{t_ass(final_ini + 0.25)},{t_ass(final_ini + FINAL + 1)},Final,,0,0,0,,{{\\fad(300,0)\\pos(540,1215)}}{e['nome']}")
    destino.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nScaledBorderAndShadow: yes\nWrapStyle: 0\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Legenda,{e['fonte']},{tam},{e['texto']},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,{3 if calma else (4 if painel else (6 if dividido else 7))},{2 if painel or calma else 0},{alinhamento},70,70,{legenda_y},1\n"
        f"Style: CreditoV8,{e['fonte']},21,&H00B4B9BE,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,9,560,40,40,1\n"
        f"Style: ArrobaV8,{e['fonte']},34,&H00C3C8CD,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,4,0,0,0,1\n"
        f"Style: CreditoTopo,{e['fonte']},28,&H00FFFFFF,&H000000FF,&H59000000,&H59000000,0,0,0,0,100,100,0,0,3,10,0,7,{(CARD_X + 30 + SELO_P + 20) if painel else (SELO_X + SELO_TOPO_D + 26)},60,{cred_v},1\n"
        f"Style: Credito,{e['fonte']},38,&H00FFFFFF,&H000000FF,{e['credito_fundo']},{e['credito_fundo']},0,0,0,0,100,100,0,0,3,14,0,8,90,90,150,1\n"
        f"Style: Final,{e['fonte']},58,{e['texto']},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,6,0,1,0,0,5,60,60,0,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n" + "\n".join(ev) + "\n",
        encoding="utf-8")


# ---------- logo ----------

def logo_redondo(src, diam, anel_cor, anel_px, destino):
    """Recorta o logo em círculo com anel fino, em RGBA, no tamanho final (2x e reduz, pra borda lisa)."""
    from PIL import Image, ImageDraw
    k = 4
    D = diam * k
    im = Image.open(src).convert("RGB")
    lado = min(im.size)
    im = im.crop(((im.width - lado) // 2, (im.height - lado) // 2, (im.width + lado) // 2, (im.height + lado) // 2))
    im = im.resize((D, D), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (D, D), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, D - 1, D - 1), fill=255)
    out = Image.new("RGBA", (D, D), (0, 0, 0, 0))
    out.paste(im, (0, 0), mask)
    if anel_px:
        ImageDraw.Draw(out).ellipse((0, 0, D - 1, D - 1), outline=anel_cor + (255,), width=anel_px * k)
    out.resize((diam, diam), Image.LANCZOS).save(destino)


# ---------- enquadramento ----------

def trilha_rosto(trecho, vw, vh, passo=0.25):
    """Segue o rosto principal: [(t, x_rel)] a cada `passo` s. Haar (frontal + alt2) filtrado por tom de pele,
    porque o Haar sozinho confunde objeto do cenário com rosto. Sem rosto em nenhum quadro, devolve []."""
    try:
        import cv2
    except ImportError:
        return []
    a = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    b = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
    if a.empty():
        return []
    cap = cv2.VideoCapture(trecho)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    salto = max(1, int(round(fps * passo)))
    sw, sh_ = 960, int(960 * vh / vw)
    pts, f = [], 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if f % salto == 0:
            ok, img = cap.retrieve()
            if not ok:
                break
            s_ = cv2.resize(img, (sw, sh_))
            g = cv2.equalizeHist(cv2.cvtColor(s_, cv2.COLOR_BGR2GRAY))
            cands = list(a.detectMultiScale(g, 1.1, 4, minSize=(sh_ // 12, sh_ // 12)))
            cands += list(b.detectMultiScale(g, 1.1, 4, minSize=(sh_ // 12, sh_ // 12)))
            melhor = None
            for x, y, w, h in cands:
                r = s_[y + h // 4:y + 3 * h // 4, x + w // 4:x + 3 * w // 4]
                if r.size == 0:
                    continue
                pele = cv2.inRange(cv2.cvtColor(r, cv2.COLOR_BGR2YCrCb), (0, 135, 85), (255, 180, 135)).mean() / 255
                if pele >= 0.55 and (melhor is None or w > melhor[1]):
                    melhor = ((x + w / 2) / sw, w, y / sh_, (y + h) / sh_)
            pts.append((f / fps, melhor))
        f += 1
    cap.release()
    tams = sorted(m[1] for _, m in pts if m)
    if not tams:
        return []
    mediana = tams[len(tams) // 2]
    # descarta o que é pequeno demais pra ser o rosto principal (mão, rosto ao fundo)
    bons = [m for _, m in pts if m and m[1] >= 0.5 * mediana]
    tops = sorted(m[2] for m in bons)
    bases = sorted(m[3] for m in bons)
    # caixa típica do rosto: topo no percentil 20 (o mais alto), base no 80 (o mais baixo), pra legenda não encostar
    trilha_rosto.caixa = (tops[int(len(tops) * 0.2)], bases[int(len(bases) * 0.8)]) if bons else None
    return [(t, (m[0] if m and m[1] >= 0.5 * mediana else None)) for t, m in pts]


def caminho_crop(trilha, vw, cw):
    """Transforma a trilha em expressão do crop do ffmpeg: fica parado enquanto o rosto se mexe pouco,
    desliza 0,5 s em mudança pequena e corta seco em mudança grande (troca de câmera)."""
    def cx(xr):
        return int(max(0, min(vw - cw, xr * vw - cw / 2)))
    xs = [x for _, x in trilha if x is not None]
    if not xs:
        return str(cx(0.5)), 0
    atual = xs[0]
    pend = None
    eventos = []  # (t, novo_x, suave)
    for t, x in trilha:
        if x is None or abs(x - atual) < 0.06:
            pend = None
            continue
        if pend and abs(x - pend[1]) < 0.06:
            novo = (pend[1] + x) / 2
            eventos.append((pend[0], novo, abs(novo - atual) < 0.18))
            atual, pend = novo, None
        else:
            pend = (t, x)
    expr = str(cx(atual if not eventos else xs[0]))
    # monta de trás pra frente: if(lt(t,T), antes, depois)
    pos = [cx(xs[0])] + [cx(e[1]) for e in eventos]
    expr = str(pos[-1])
    for k in range(len(eventos) - 1, -1, -1):
        t0, _, suave = eventos[k]
        a_, b_ = pos[k], pos[k + 1]
        if suave:
            meio = f"({a_}+({b_ - a_})*(t-{t0:.2f})/0.5)"
            expr = f"if(lt(t,{t0:.2f}),{a_},if(lt(t,{t0 + 0.5:.2f}),{meio},{expr}))"
        else:
            expr = f"if(lt(t,{t0:.2f}),{a_},{expr})"
    return expr, len(eventos)


def filtro_video(modo, vw, vh, trilha):
    if modo == "crop":
        cw = int(vh * 9 / 16) // 2 * 2
        if vw <= cw:  # já é vertical
            return f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1", 0.70, 0
        expr, n = caminho_crop(trilha, vw, cw)
        return f"[0:v]crop={cw}:{vh}:x='{expr}':y=0,scale={W}:{H},setsar=1", 0.70, n
    return (f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,"
            f"eq=brightness=-0.12[bg];[b]scale={W}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1"), 0.78, 0


# ---------- v5: tela dividida (convidado em cima, imagens do assunto embaixo) ----------
# Padrão de referência: cortes do Professor HOC. O convidado ocupa o painel de cima, o painel de baixo mostra
# mapa, número, foto ou cartão do que ele está dizendo naquele momento, a legenda fica na emenda.

TOPO = 1000            # altura do painel do convidado
BAIXO = H - TOPO       # 920: painel das imagens
FPS = 30
CX_PAINEL, CY_PAINEL = 540, 360   # centro da área útil do painel (o Instagram cobre a parte de baixo)
GEO_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson"
FONTES_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
NOMES_BR = {"Irão": "Irã", "Vietname": "Vietnã", "Quénia": "Quênia", "Arménia": "Armênia", "Polónia": "Polônia",
            "Roménia": "Romênia", "Eslovénia": "Eslovênia", "Macedónia do Norte": "Macedônia do Norte", "Países Baixos": "Holanda",
            "Azerbaijão": "Azerbaijão", "Bielorrússia": "Belarus", "Singapura": "Singapura", "Moscovo": "Moscou",
            "Iémen": "Iêmen", "Barém": "Bahrein", "Catar": "Catar", "Cazaquistão": "Cazaquistão", "Taiwan": "Taiwan",
            "Coreia do Sul": "Coreia do Sul", "Coreia do Norte": "Coreia do Norte", "República Checa": "República Tcheca",
            "Ruanda": "Ruanda", "Gronelândia": "Groenlândia", "Estónia": "Estônia", "Letónia": "Letônia", "Lituânia": "Lituânia"}

PALETAS = {  # (fundo/oceano, terra, borda, destaque, texto, apoio) em RGB
    "retrato": {"fundo": (9, 10, 13), "terra": (31, 33, 38), "borda": (64, 67, 74), "destaque": (222, 0, 0),
                "texto": (242, 242, 242), "apoio": (150, 152, 158)},
    "entrelinhas": {"fundo": (4, 4, 8), "terra": (34, 33, 32), "borda": (77, 73, 70), "destaque": (245, 93, 24),
                    "texto": (240, 230, 221), "apoio": (150, 145, 140)},
}


def baixar(url, destino):
    import urllib.request
    destino = Path(destino)
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as r:
            destino.write_bytes(r.read())
    return destino


# fontes por perfil: papel -> nome do arquivo. Retrato = Newsreader (serifada de jornal); Entrelinhas = Inter pesada (sem serifa forte).
PAPEIS = {"retrato": {"titulo": "Newsreader-Display", "texto": "Newsreader-Bold", "mono": "JetBrainsMono-SemiBold", "legenda": "Newsreader Bold",
                      "manchete": "Newsreader-Black", "rotulo": "YggOswald-SemiBold", "corpo": "YggInter-Bold", "legenda8": "Newsreader Bold"},
          "entrelinhas": {"titulo": "YggInter-Black", "texto": "YggInter-Bold", "mono": "JetBrainsMono-SemiBold", "legenda": "YggInter Black",
                          "manchete": "YggBebas", "rotulo": "YggOswald-SemiBold", "corpo": "YggInter-Bold", "legenda8": "YggInter Bold"}}


def fontes_v5(pasta, perfil="retrato"):
    """Baixa as fontes do perfil do Google Fonts no GitHub e fixa o peso (a fonte vem variável).
    Instala em ~/.fonts pro libass achar pelo nome. Devolve {papel: caminho}."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    todos = {"Newsreader-Bold": ("newsreader/Newsreader%5Bopsz,wght%5D.ttf", {"wght": 700, "opsz": 36}),
             "Newsreader-Display": ("newsreader/Newsreader%5Bopsz,wght%5D.ttf", {"wght": 500, "opsz": 72}),
             "JetBrainsMono-SemiBold": ("jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf", {"wght": 600}),
             "YggInter-Black": ("inter/Inter%5Bopsz,wght%5D.ttf", {"wght": 850, "opsz": 32}),
             "YggInter-Bold": ("inter/Inter%5Bopsz,wght%5D.ttf", {"wght": 700, "opsz": 24}),
             # v8 (04/12/2026)
             "YggBebas": ("bebasneue/BebasNeue-Regular.ttf", None),
             "Newsreader-Black": ("newsreader/Newsreader%5Bopsz,wght%5D.ttf", {"wght": 800, "opsz": 72}),
             "YggOswald-SemiBold": ("oswald/Oswald%5Bwght%5D.ttf", {"wght": 600})}
    papeis = PAPEIS.get(perfil, PAPEIS["entrelinhas"])
    pedidos = [(todos[n][0], todos[n][1], n) for n in dict.fromkeys(v for k, v in papeis.items() if not k.startswith("legenda"))]
    out = {}
    for caminho, eixo, nome in pedidos:
        final = pasta / f"{nome}.ttf"
        if not final.exists():
            from fontTools.ttLib import TTFont
            from fontTools.varLib import instancer
            var = baixar(FONTES_URL + caminho, pasta / caminho.split("/")[-1].replace("%5B", "[").replace("%5D", "]"))
            f = instancer.instantiateVariableFont(TTFont(str(var)), eixo) if eixo else TTFont(str(var))
            for r in f["name"].names:
                if r.nameID in (1, 4, 16):
                    r.string = nome.replace("-", " ")
                elif r.nameID in (2, 17):
                    r.string = "Regular"
                elif r.nameID == 6:
                    r.string = nome
            f.save(str(final))
        out[nome] = final
    fdir = Path.home() / ".fonts"
    fdir.mkdir(exist_ok=True)
    novo = False
    for p_ in out.values():
        if not (fdir / p_.name).exists():
            (fdir / p_.name).write_bytes(p_.read_bytes())
            novo = True
    if novo:
        subprocess.run(["fc-cache", "-f"], capture_output=True)
    return {k: out[v] for k, v in papeis.items() if not k.startswith("legenda")}


def merc(lat):
    import math
    lat = max(-82.0, min(82.0, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


class Paises:
    def __init__(self, cache):
        geo = json.loads(baixar(GEO_URL, Path(cache) / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8"))
        self.p = {}
        for f in geo["features"]:
            pr = f["properties"]
            g = f["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            cod = pr["ADM0_A3"]
            nome = pr.get("NAME_PT") or pr.get("NAME")
            item = self.p.setdefault(cod, {"nome": NOMES_BR.get(nome, nome), "polys": [], "rotulo": (pr.get("LABEL_X"), pr.get("LABEL_Y"))})
            item["polys"] += polys

    def bbox(self, cods):
        xs, ys = [], []
        for c in cods:
            for poly in self.p.get(c, {}).get("polys", []):
                for x, y in poly[0]:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return None
        # ignora pedaços muito longe (ilhas, Alasca): fica entre os percentis 3 e 97
        xs.sort(), ys.sort()
        n = len(xs)
        return [xs[int(n * .03)], ys[int(n * .03)], xs[int(n * .97) - 1], ys[int(n * .97) - 1]]


class Painel:
    """Uma cena do painel de baixo. frame(t) devolve PIL RGB BAIXOxW. t é o tempo dentro da cena."""
    def __init__(self, cena, ctx):
        self.c, self.ctx, self.dur = cena, ctx, cena["fim"] - cena["ini"]

    def frame(self, t):
        raise NotImplementedError


def _fonte(ctx, nome, tam):
    from PIL import ImageFont
    return ImageFont.truetype(str(ctx["fontes"][nome]), tam)


def _texto_espacado(d, xy, txt, f, cor, track=0, anchor="ls"):
    x, y = xy
    if anchor in ("ms", "mm"):
        x -= (sum(f.getlength(ch) for ch in txt) + track * (len(txt) - 1)) / 2
        anchor = "l" + anchor[1]
    for ch in txt:
        d.text((x, y), ch, font=f, fill=cor, anchor=anchor)
        x += f.getlength(ch) + track
    return x


def _suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class Mapa(Painel):
    """Mapa escuro com países destacados, pontos (estreitos, cidades) e rotas. Aproxima devagar.
    cena: {"tipo":"mapa","destaque":["IRN"],"foco":[lon1,lat1,lon2,lat2],"pontos":[{"nome","lon","lat"}],
           "rotas":[[[lon,lat],...]],"rotular":true,"nomes":{"IRN":"Irã"},"zoom":1.12,"mundo":false}"""
    def __init__(self, cena, ctx):
        super().__init__(cena, ctx)
        from PIL import Image, ImageDraw
        pais = ctx["paises"]
        pal = ctx["pal"]
        self.zf = float(cena.get("zoom", 1.12))
        dest = cena.get("destaque", [])
        if cena.get("mundo"):
            foco = [-170, -50, 175, 72]
        else:
            foco = cena.get("foco") or pais.bbox(dest) or [-170, -50, 175, 72]
            mx, my = (foco[2] - foco[0]) * 0.22 + 1.5, (foco[3] - foco[1]) * 0.22 + 1.5
            foco = [foco[0] - mx, foco[1] - my, foco[2] + mx, foco[3] + my]
        self.lon_c = (foco[0] + foco[2]) / 2
        self.my_c = (merc(foco[1]) + merc(foco[3])) / 2
        import math
        larg = math.radians(foco[2] - foco[0])
        alt = merc(foco[3]) - merc(foco[1])
        self.k = min(980 / larg, 520 / alt)  # px por radiano no fim da aproximação
        ss = 2
        cw, ch = int(W * self.zf) + 2, int(BAIXO * self.zf) + 2
        self.cw, self.ch = cw, ch
        self.ox, self.oy = CX_PAINEL * self.zf, CY_PAINEL * self.zf

        def proj(lon, lat):
            return ((math.radians(lon - self.lon_c)) * self.k + self.ox, (self.my_c - merc(lat)) * self.k + self.oy)
        self.proj = proj
        # região visível no começo (pra não desenhar o mundo inteiro à toa)
        vis_lon = (self.lon_c - math.degrees(self.ox / self.k) - 5, self.lon_c + math.degrees((cw - self.ox) / self.k) + 5)
        base = Image.new("RGB", (cw * ss, ch * ss), pal["fundo"])
        real = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
        db, dr = ImageDraw.Draw(base), ImageDraw.Draw(real)
        # grade discreta a cada 10°
        g = tuple(int(c * 0.6 + f * 0.4) for c, f in zip(pal["fundo"], pal["terra"]))
        for lon in range(-180, 181, 10):
            x = proj(lon, 0)[0] * ss
            db.line([(x, 0), (x, ch * ss)], fill=g, width=1)
        for lat in range(-80, 81, 10):
            y = proj(self.lon_c, lat)[1] * ss
            db.line([(0, y), (cw * ss, y)], fill=g, width=1)
        for cod, item in pais.p.items():
            for poly in item["polys"]:
                xs = [x for x, _ in poly[0]]
                if max(xs) < vis_lon[0] or min(xs) > vis_lon[1]:
                    continue
                pts = [(px * ss, py * ss) for px, py in (proj(x, y) for x, y in poly[0])]
                if len(pts) < 3:
                    continue
                db.polygon(pts, fill=pal["terra"], outline=pal["borda"])
                if cod in dest:
                    dr.polygon(pts, fill=pal["destaque"] + (225,), outline=(255, 120, 110, 255))
        self.base = base.resize((cw, ch), Image.LANCZOS)
        realce = Image.alpha_composite(base.convert("RGBA"), real).convert("RGB")
        self.realce = realce.resize((cw, ch), Image.LANCZOS)
        nomes = cena.get("nomes", {})
        self.rotulos = []
        if cena.get("rotular", True):
            for cod in dest:
                item = pais.p.get(cod)
                if item and item["rotulo"][0] is not None:
                    self.rotulos.append((nomes.get(cod, item["nome"]).upper(), proj(*item["rotulo"])))
        self.pontos = [(pt["nome"].upper(), proj(pt["lon"], pt["lat"]), pt.get("lado", "dir")) for pt in cena.get("pontos", [])]
        self.rotas = [[proj(x, y) for x, y in r] for r in cena.get("rotas", [])]

    def _janela(self, t):
        z = 1 / self.zf + (1 - 1 / self.zf) * _suave(t / max(self.dur, 0.1))
        esq, topo = self.ox - CX_PAINEL / z, self.oy - CY_PAINEL / z
        return z, esq, topo

    def frame(self, t):
        from PIL import Image, ImageDraw
        pal = self.ctx["pal"]
        z, esq, topo = self._janela(t)
        a = _suave((t - 0.25) / 0.6)
        img = Image.blend(self.base, self.realce, a) if a > 0 else self.base
        caixa = (max(0.0, esq), max(0.0, topo), min(float(self.cw), esq + W / z), min(float(self.ch), topo + BAIXO / z))
        img = img.resize((W, BAIXO), Image.BILINEAR, box=caixa)
        ov = Image.new("RGBA", (W * 2, BAIXO * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        def tela(p):
            return ((p[0] - esq) * z * 2, (p[1] - topo) * z * 2)
        # rotas: tracejado que se desenha
        for i, rota in enumerate(self.rotas):
            prog = _suave((t - 0.5 - 0.35 * i) / 2.2)
            if prog <= 0:
                continue
            pts = [tela(p) for p in rota]
            segs = []
            tot = 0
            for p0, p1 in zip(pts, pts[1:]):
                L = ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5
                segs.append((p0, p1, L))
                tot += L
            alvo, ac = tot * prog, 0
            traco, vao = 26, 16
            for p0, p1, L in segs:
                if ac >= alvo or L == 0:
                    break
                s = 0
                while s < L and ac + s < alvo:
                    e = min(s + traco, L, alvo - ac)
                    q0 = (p0[0] + (p1[0] - p0[0]) * s / L, p0[1] + (p1[1] - p0[1]) * s / L)
                    q1 = (p0[0] + (p1[0] - p0[0]) * e / L, p0[1] + (p1[1] - p0[1]) * e / L)
                    d.line([q0, q1], fill=pal["texto"] + (235,), width=7)
                    s += traco + vao
                ac += L
        fr = _fonte(self.ctx, "titulo", 2 * 38)
        for i, (nome, p) in enumerate(self.rotulos):
            al = int(255 * _suave((t - 0.7 - 0.15 * i) / 0.5))
            if al <= 0:
                continue
            x, y = tela(p)
            if not (2 * 230 < y < 2 * 640 and 2 * 90 < x < 2 * 990):  # fora da área útil: não rotula
                continue
            _texto_espacado(d, (x + 3, y + 3), nome, fr, (0, 0, 0, int(al * .8)), track=10, anchor="mm")
            _texto_espacado(d, (x, y), nome, fr, pal["texto"] + (al,), track=10, anchor="mm")
        fp = _fonte(self.ctx, "texto", 2 * 34)
        for i, (nome, p, lado) in enumerate(self.pontos):
            ap = _suave((t - 0.9 - 0.25 * i) / 0.4)
            if ap <= 0:
                continue
            x, y = tela(p)
            fase = ((t - 0.9 - 0.25 * i) % 1.6) / 1.6
            r = 2 * (12 + 34 * fase)
            d.ellipse((x - r, y - r, x + r, y + r), outline=pal["destaque"] + (int(220 * (1 - fase) * ap),), width=5)
            r0 = 2 * 10
            d.ellipse((x - r0, y - r0, x + r0, y + r0), fill=pal["destaque"] + (int(255 * ap),), outline=pal["texto"] + (int(255 * ap),), width=4)
            if nome:
                tx = x + 2 * 30 if lado == "dir" else x - 2 * 30
                anc = "lm" if lado == "dir" else "rm"
                d.text((tx + 3, y + 3), nome, font=fp, fill=(0, 0, 0, int(200 * ap)), anchor=anc)
                d.text((tx, y), nome, font=fp, fill=pal["texto"] + (int(255 * ap),), anchor=anc)
        ov = ov.resize((W, BAIXO), Image.LANCZOS)
        img = img.convert("RGBA")
        img.alpha_composite(ov)
        return img.convert("RGB")


class Cartao(Painel):
    """Número grande com o que ele significa e a fonte. cena: {"tipo":"cartao","numero":"20%","texto":"...","fonte":"EIA, 2025"}"""
    def frame(self, t):
        from PIL import Image, ImageDraw
        import textwrap
        pal = self.ctx["pal"]
        img = Image.new("RGB", (W, BAIXO), pal["fundo"])
        d = ImageDraw.Draw(img, "RGBA")
        num = str(self.c.get("numero", ""))
        m = re.match(r"^([^\d]*)(\d+(?:[.,]\d+)?)(.*)$", num)
        if m:  # conta do zero até o número em 0,9 s
            alvo = float(m.group(2).replace(",", "."))
            casas = len(m.group(2).split(",")[-1].split(".")[-1]) if re.search(r"[.,]", m.group(2)) else 0
            v = alvo * _suave(t / 0.9)
            txt_v = f"{v:.{casas}f}".replace(".", ",") if casas else f"{int(round(v))}"
            num = m.group(1) + txt_v + m.group(3)
        fn = _fonte(self.ctx, "titulo", 230)
        x0 = 96
        a = _suave(t / 0.35)
        d.rectangle((x0 - 40, 215, x0 - 30, 625), fill=pal["destaque"] + (int(255 * a),))
        d.text((x0, 410), num, font=fn, fill=pal["texto"] + (int(255 * a),), anchor="ls")
        ft = _fonte(self.ctx, "texto", 52)
        at = _suave((t - 0.45) / 0.5)
        dy = int(18 * (1 - at))
        for i, linha in enumerate(textwrap.wrap(self.c.get("texto", ""), 30)[:4]):
            d.text((x0, 490 + dy + i * 64), linha, font=ft, fill=pal["texto"] + (int(235 * at),), anchor="ls")
        if self.c.get("fonte"):
            fm = _fonte(self.ctx, "mono", 24)
            af = _suave((t - 0.9) / 0.5)
            _texto_espacado(d, (x0, 490 + 64 * min(4, len(textwrap.wrap(self.c.get("texto", ""), 30))) + 30),
                            ("FONTE: " + self.c["fonte"]).upper(), fm, pal["apoio"] + (int(255 * af),), track=3)
        return img


class Foto(Painel):
    """Foto com movimento lento (aproxima ou desliza) e tratamento na cor do perfil.
    cena: {"tipo":"imagem","arquivo":"porta-avioes.jpg","movimento":"zoom|esq|dir","credito":"Foto: ..."}
    Pessoas só com foto escolhida pelo Leandro (acervo Ygg · Imagens). Nunca buscar foto de gente famosa."""
    def __init__(self, cena, ctx):
        super().__init__(cena, ctx)
        from PIL import Image, ImageEnhance, ImageOps
        im = ImageOps.exif_transpose(Image.open(cena["arquivo"])).convert("RGB")
        esc = max(W * 1.18 / im.width, BAIXO * 1.18 / im.height)
        im = im.resize((int(im.width * esc) + 1, int(im.height * esc) + 1), Image.LANCZOS)
        im = ImageEnhance.Color(im).enhance(0.55)
        im = ImageEnhance.Brightness(im).enhance(0.82)
        im = ImageEnhance.Contrast(im).enhance(1.08)
        self.im = im

    def frame(self, t):
        from PIL import Image
        p = _suave(t / max(self.dur, 0.1))
        mov = self.c.get("movimento", "zoom")
        iw, ih = self.im.size
        if mov in ("esq", "dir"):
            w_, h_ = iw / 1.06, ih / 1.06
            x = (iw - w_) * (p if mov == "esq" else 1 - p)
            y = (ih - h_) / 2
        else:
            z = 1 + 0.10 * p
            w_, h_ = iw / 1.06 / z, ih / 1.06 / z
            x, y = (iw - w_) / 2, (ih - h_) * 0.45
        # mantém a proporção do painel
        if w_ / h_ > W / BAIXO:
            nw = h_ * W / BAIXO
            x += (w_ - nw) / 2
            w_ = nw
        else:
            nh = w_ * BAIXO / W
            y += (h_ - nh) / 2
            h_ = nh
        img = self.im.resize((W, BAIXO), Image.BILINEAR, box=(x, y, x + w_, y + h_))
        if self.c.get("credito"):
            from PIL import ImageDraw
            d = ImageDraw.Draw(img, "RGBA")
            fm = _fonte(self.ctx, "mono", 20)
            d.text((W - 40, 600), self.c["credito"].upper(), font=fm, fill=(235, 235, 235, 170), anchor="rs")
        return img


def _quebra(txt, f, larg):
    linhas, atual = [], ""
    for w_ in str(txt).split():
        if atual and f.getlength(atual + " " + w_) > larg:
            linhas.append(atual)
            atual = w_
        else:
            atual = (atual + " " + w_).strip()
    if atual:
        linhas.append(atual)
    return linhas


class Placar(Painel):
    """Placar de um jogo. cena: {"tipo":"placar","casa":"Brasil","gols_casa":1,"fora":"Alemanha","gols_fora":7,
    "detalhe":"Semifinal da Copa · 08/07/2014","escudo_casa":"brasil.png","escudo_fora":"alemanha.png"}.
    Escudos opcionais (liberados pelo Leandro em 15/11/2026): aparecem acima do número de cada lado."""
    def __init__(self, cena, ctx):
        super().__init__(cena, ctx)
        self.esc = {lado: _carrega_escudo(cena.get("escudo_" + lado), 150) for lado in ("casa", "fora")}

    def frame(self, t):
        from PIL import Image, ImageDraw
        pal = self.ctx["pal"]
        img = Image.new("RGB", (W, BAIXO), pal["fundo"])
        d = ImageDraw.Draw(img, "RGBA")
        a = _suave(t / 0.4)
        fg = _fonte(self.ctx, "titulo", 210)
        ft = _fonte(self.ctx, "texto", 50)
        tem_esc = any(self.esc.values())
        yb = 500 if tem_esc else 440
        for lado in ("casa", "fora"):
            e = self.esc[lado]
            if e is None:
                continue
            x = 300 if lado == "casa" else 780
            ae = _suave((t - 0.1 - (0 if lado == "casa" else 0.2)) / 0.45)
            if ae > 0:
                esc_ = 0.82 + 0.18 * ae
                im = e.resize((max(1, int(e.width * esc_)), max(1, int(e.height * esc_))), Image.LANCZOS)
                if ae < 1:
                    alfa = im.getchannel("A").point(lambda v: int(v * ae))
                    im.putalpha(alfa)
                img.paste(im, (int(x - im.width / 2), int(232 - im.height / 2)), im)
        for lado, nome, gols in (("casa", self.c.get("casa", ""), self.c.get("gols_casa", "")),
                                 ("fora", self.c.get("fora", ""), self.c.get("gols_fora", ""))):
            x = 300 if lado == "casa" else 780
            atraso = 0 if lado == "casa" else 0.25
            ag = _suave((t - 0.3 - atraso) / 0.4)
            dy = int(30 * (1 - ag))
            d.text((x, yb + dy), str(gols), font=fg, fill=pal["texto"] + (int(255 * ag),), anchor="ms")
            for i, ln in enumerate(_quebra(str(nome).upper(), ft, 400)[:2]):
                d.text((x, yb + 70 + 56 * i), ln, font=ft, fill=pal["texto"] + (int(235 * a),), anchor="ms")
        d.text((W // 2, yb - 40), "×", font=_fonte(self.ctx, "texto", 90), fill=pal["destaque"] + (int(255 * a),), anchor="ms")
        if self.c.get("detalhe"):
            fm = _fonte(self.ctx, "mono", 26)
            _texto_espacado(d, (W // 2, yb + 210), str(self.c["detalhe"]).upper(), fm, pal["apoio"] + (int(255 * _suave((t - 0.8) / 0.4)),), track=3, anchor="ms")
        return img


def _carrega_escudo(arq, lado_max):
    """Escudo de clube (PNG transparente ou JPG), ajustado pra caber num quadrado de lado_max px. None se não houver."""
    if not arq:
        return None
    from PIL import Image
    try:
        im = Image.open(arq).convert("RGBA")
    except Exception:
        return None
    bb = im.getchannel("A").getbbox()
    if bb:
        im = im.crop(bb)
    k = lado_max / max(im.width, im.height)
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)


class Escudo(Painel):
    """Escudo grande no centro com o nome do clube embaixo. cena: {"tipo":"escudo","arquivo":"flamengo.png","nome":"Flamengo",
    "texto":"frase curta opcional"}. Liberado pelo Leandro em 15/11/2026."""
    def __init__(self, cena, ctx):
        super().__init__(cena, ctx)
        self.e = _carrega_escudo(cena.get("arquivo"), 300)

    def frame(self, t):
        from PIL import Image, ImageDraw
        pal = self.ctx["pal"]
        img = Image.new("RGB", (W, BAIXO), pal["fundo"])
        d = ImageDraw.Draw(img, "RGBA")
        cx, cy = W // 2, 360
        # halo na cor de destaque atrás do escudo
        a = _suave(t / 0.5)
        for r, al in ((260, 18), (200, 26), (150, 34)):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=pal["destaque"] + (int(al * a),))
        if self.e is not None:
            p = _suave(t / 0.55)
            z = (0.86 + 0.14 * p) * (1 + 0.03 * _suave(t / max(self.dur, 0.1)))
            im = self.e.resize((max(1, int(self.e.width * z)), max(1, int(self.e.height * z))), Image.LANCZOS)
            if p < 1:
                im.putalpha(im.getchannel("A").point(lambda v: int(v * p)))
            img.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)
        ft = _fonte(self.ctx, "titulo", 64)
        an = _suave((t - 0.35) / 0.4)
        if self.c.get("nome"):
            _texto_espacado(d, (cx, cy + 230), str(self.c["nome"]).upper(), ft, pal["texto"] + (int(255 * an),), track=4, anchor="ms")
        if self.c.get("texto"):
            fm = _fonte(self.ctx, "mono", 26)
            at = _suave((t - 0.7) / 0.4)
            _texto_espacado(d, (cx, cy + 285), str(self.c["texto"]).upper(), fm, pal["apoio"] + (int(255 * at),), track=3, anchor="ms")
        return img


class Linha(Painel):
    """Linha do tempo, até 4 marcos que entram um a um. cena: {"tipo":"linha","itens":[{"ano":"1964","texto":"..."}]}"""
    def frame(self, t):
        from PIL import Image, ImageDraw
        pal = self.ctx["pal"]
        img = Image.new("RGB", (W, BAIXO), pal["fundo"])
        d = ImageDraw.Draw(img, "RGBA")
        itens = self.c.get("itens", [])[:4]
        if not itens:
            return img
        fa = _fonte(self.ctx, "titulo", 64)
        ft = _fonte(self.ctx, "texto", 38)
        passo = min(130, 470 // max(1, len(itens)))
        y0 = 230
        xl = 110
        intervalo = max(0.5, min(1.4, (self.dur - 0.8) / len(itens)))
        prog = _suave(t / (intervalo * len(itens)))
        d.line([(xl, y0 - 20), (xl, y0 - 20 + (passo * (len(itens) - 1) + 40) * prog)], fill=pal["apoio"] + (180,), width=3)
        for i, it in enumerate(itens):
            ai = _suave((t - 0.15 - intervalo * i) / 0.4)
            if ai <= 0:
                continue
            y = y0 + passo * i
            r = 11
            d.ellipse((xl - r, y - r, xl + r, y + r), fill=pal["destaque"] + (int(255 * ai),))
            d.text((xl + 40, y + 22), str(it.get("ano", "")), font=fa, fill=pal["destaque"] + (int(255 * ai),), anchor="ls")
            larg_ano = fa.getlength(str(it.get("ano", ""))) + 70
            for j, ln in enumerate(_quebra(it.get("texto", ""), ft, 960 - xl - larg_ano)[:2]):
                d.text((xl + larg_ano, y + 14 + 44 * j), ln, font=ft, fill=pal["texto"] + (int(235 * ai),), anchor="ls")
        return img


class Lista(Painel):
    """Ranking curto, até 5 linhas com barra proporcional. cena: {"tipo":"lista","titulo":"Maiores artilheiros da Copa",
    "itens":[{"nome":"Miroslav Klose","valor":"16"}],"fonte":"FIFA"}"""
    def frame(self, t):
        from PIL import Image, ImageDraw
        pal = self.ctx["pal"]
        img = Image.new("RGB", (W, BAIXO), pal["fundo"])
        d = ImageDraw.Draw(img, "RGBA")
        itens = self.c.get("itens", [])[:5]
        ft = _fonte(self.ctx, "texto", 40)
        fv = _fonte(self.ctx, "titulo", 52)
        fm = _fonte(self.ctx, "mono", 24)
        y = 215
        if self.c.get("titulo"):
            at = _suave(t / 0.35)
            _texto_espacado(d, (90, y), str(self.c["titulo"]).upper(), fm, pal["texto"] + (int(235 * at),), track=4)
            y += 50

        def num(v):
            m_ = re.search(r"\d+(?:[.,]\d+)?", str(v))
            return float(m_.group(0).replace(",", ".")) if m_ else None
        vals = [num(i.get("valor")) for i in itens]
        mx = max([v for v in vals if v is not None] or [1])
        for i, it in enumerate(itens):
            ai = _suave((t - 0.3 - 0.22 * i) / 0.4)
            if ai <= 0:
                continue
            yy = y + 78 * i
            d.text((90, yy + 44), f"{i + 1:02d}", font=fm, fill=pal["apoio"] + (int(255 * ai),), anchor="ls")
            d.text((150, yy + 44), str(it.get("nome", "")), font=ft, fill=pal["texto"] + (int(245 * ai),), anchor="ls")
            if vals[i] is not None:
                larg = int(560 * vals[i] / mx * _suave((t - 0.4 - 0.22 * i) / 0.7))
                d.rectangle((150, yy + 56, 150 + larg, yy + 62), fill=pal["destaque"] + (int(255 * ai),))
            d.text((990, yy + 48), str(it.get("valor", "")), font=fv, fill=pal["texto"] + (int(255 * ai),), anchor="rs")
        if self.c.get("fonte"):
            af = _suave((t - 1.2) / 0.4)
            _texto_espacado(d, (90, y + 78 * len(itens) + 40), ("FONTE: " + self.c["fonte"]).upper(), fm, pal["apoio"] + (int(255 * af),), track=3)
        return img


TIPOS = {"mapa": Mapa, "cartao": Cartao, "imagem": Foto, "placar": Placar, "linha": Linha, "lista": Lista, "escudo": Escudo}


def render_broll(plano, dur, perfil, pasta, destino):
    """Gera o vídeo do painel de baixo (W x BAIXO, 30 fps) a partir do plano de cenas."""
    import numpy as np
    from PIL import Image, ImageDraw
    pasta = Path(pasta)
    ctx = {"pal": PALETAS.get(perfil, PALETAS["retrato"]), "fontes": fontes_v5(pasta / "fontes", perfil)}
    cenas = sorted(plano["cenas"], key=lambda c: c["ini"])
    if any(c["tipo"] == "mapa" for c in cenas):
        ctx["paises"] = Paises(pasta / "geo")
    # cobre o corte inteiro: cada cena vai até a próxima; a primeira começa no 0 e a última vai até o fim
    for i, c in enumerate(cenas):
        c["ini"] = 0.0 if i == 0 else float(c["ini"])
        c["fim"] = float(cenas[i + 1]["ini"]) if i + 1 < len(cenas) else dur
    objs = [TIPOS[c["tipo"]](c, ctx) for c in cenas]
    pal = ctx["pal"]
    # textura: vinheta + grão (4 quadros que se revezam)
    yy, xx = np.mgrid[0:BAIXO, 0:W]
    dist = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - CY_PAINEL) / (BAIXO * 0.75)) ** 2)
    vinheta = np.clip(1.08 - 0.42 * dist ** 1.6, 0.45, 1.0)[..., None].astype(np.float32)
    rng = np.random.default_rng(7)
    graos = [rng.normal(0, 7, (BAIXO, W, 1)).astype(np.float32) for _ in range(4)]
    gancho = (plano.get("gancho") or "").upper().strip()
    fg = _fonte(ctx, "texto", 48)
    linhas_g = []
    if gancho:  # quebra o gancho em até 3 linhas de ~24 caracteres
        atual = ""
        for w_ in gancho.split():
            if atual and fg.getlength(atual + " " + w_) > 820:
                linhas_g.append(atual)
                atual = w_
            else:
                atual = (atual + " " + w_).strip()
        linhas_g.append(atual)
        linhas_g = linhas_g[:3]
    fm = _fonte(ctx, "mono", 26)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{BAIXO}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                             str(destino)], stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    k = 0
    for f in range(n):
        t = f / FPS
        while k + 1 < len(objs) and t >= cenas[k + 1]["ini"]:
            k += 1
        img = objs[k].frame(t - cenas[k]["ini"])
        d = ImageDraw.Draw(img, "RGBA")
        tl = t - cenas[k]["ini"]
        # etiqueta da cena (canto de cima), depois do gancho
        rot = (cenas[k].get("rotulo") or "").upper()
        if rot and not (linhas_g and t < 4.8):
            a = _suave((tl - 0.2) / 0.4)
            d.rectangle((60, 152, 74, 166), fill=pal["destaque"] + (int(255 * a),))
            _texto_espacado(d, (92, 168), rot, fm, pal["texto"] + (int(235 * a),), track=4)
        if linhas_g and t < 4.8:  # caixa do gancho, letra por letra, sai com fade
            tot = sum(len(x) for x in linhas_g)
            vis = int(tot * _suave((t - 0.15) / 1.3))
            a = 1 - _suave((t - 4.4) / 0.4)
            larg = max(fg.getlength(x) for x in linhas_g)
            x0, y0 = 60, 72
            h_ = 36 + 58 * len(linhas_g)
            d.rectangle((x0, y0, x0 + larg + 70, y0 + h_), fill=(0, 0, 0, int(225 * a)), outline=pal["texto"] + (int(200 * a),), width=3)
            d.rectangle((x0 + 3, y0 + 3, x0 + 13, y0 + h_ - 3), fill=pal["destaque"] + (int(255 * a),))
            usado = 0
            for i, ln in enumerate(linhas_g):
                parte = ln[:max(0, vis - usado)]
                usado += len(ln)
                d.text((x0 + 40, y0 + 64 + 58 * i), parte, font=fg, fill=pal["texto"] + (int(255 * a),), anchor="ls")
        arr = np.asarray(img, dtype=np.float32) * vinheta + graos[f % 4]
        proc.stdin.write(np.clip(arr, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
    return [{"tipo": c["tipo"], "ini": round(c["ini"], 2), "fim": round(c["fim"], 2), "rotulo": c.get("rotulo", "")} for c in cenas]


def emenda_png(destino, pal):
    """Faixa escura na emenda entre os painéis, onde a legenda fica."""
    import numpy as np
    from PIL import Image
    h = 260
    y = np.arange(h, dtype=np.float32)
    meio = 110
    a = np.where(y < meio, (y / meio) ** 1.6, (1 - (y - meio) / (h - meio)) ** 1.4) * 0.82
    arr = np.zeros((h, W, 4), dtype=np.uint8)
    arr[..., :3] = pal["fundo"]
    arr[..., 3] = (a[:, None] * 255).astype(np.uint8)
    Image.fromarray(arr, "RGBA").save(destino)
    return TOPO - meio


def main_dividido(a, segs):
    """v5: convidado em cima (segue o rosto), imagens do assunto embaixo, legenda na emenda, gancho no começo."""
    plano = json.loads(Path(a.broll).read_text(encoding="utf-8"))
    trecho = str(Path(a.trecho).resolve())
    vw, vh = dimensoes(trecho)
    dur = min(a.fim - a.inicio, duracao(trecho))
    pal = PALETAS.get(a.perfil, PALETAS["retrato"])
    logo = Path(a.logo).resolve() if a.logo else None
    selo = bool(logo) and not a.sem_selo
    final = bool(logo) and not a.sem_final
    total = dur + (FINAL if final else 0)
    audio = tem_audio(trecho)
    # painel de cima: recorte na proporção do painel (1080x1000), seguindo o rosto
    cw = int(vh * W / TOPO) // 2 * 2
    if vw > cw + 8:
        trilha = trilha_rosto(trecho, vw, vh)
        expr, mudancas = caminho_crop(trilha, vw, cw)
        topo_f = f"[0:v]fps={FPS},crop={cw}:{vh}:x='{expr}':y=0,scale={W}:{TOPO},setsar=1[top]"
    else:  # vídeo já vertical: corta o meio de cima
        mudancas = 0
        topo_f = f"[0:v]fps={FPS},scale={W}:{TOPO}:force_original_aspect_ratio=increase,crop={W}:{TOPO}:(iw-{W})/2:(ih-{TOPO})*0.35,setsar=1[top]"
    vbr = max(900_000, min(2_600_000, int(MAX_BYTES * 8 / max(total, 1)) - 160_000))
    pasta_cache = Path(plano.get("cache") or Path.home() / ".ygg_cortes")
    with tempfile.TemporaryDirectory() as tmp:
        tmpp = Path(tmp)
        # caminhos de foto relativos ao plano
        for c in plano["cenas"]:
            for chave in ("arquivo", "escudo_casa", "escudo_fora"):
                if c.get(chave):
                    c[chave] = str((Path(a.broll).resolve().parent / c[chave]).resolve())
        cenas = render_broll(plano, dur, a.perfil, pasta_cache, tmpp / "broll.mp4")
        y_emenda = emenda_png(tmpp / "emenda.png", pal)
        gerar_ass([] if a.sem_legenda else segs, a.inicio, a.inicio + dur, a.credito, a.perfil, 0,
                  tmpp / "leg.ass", final_ini=dur if final else None, alinhamento=5, dividido=True)
        entradas = ["-i", trecho, "-i", "broll.mp4", "-loop", "1", "-t", f"{total:.3f}", "-i", "emenda.png"]
        g = (topo_f + f";[1:v]setsar=1[bot];[top][bot]vstack=inputs=2[pilha];"
             f"[pilha][2:v]overlay=0:{y_emenda}:shortest=1,trim=duration={dur:.3f}")
        if final:
            g += (f",tpad=stop_mode=clone:stop_duration={FINAL},boxblur=luma_radius=24:luma_power=2:enable='gte(t,{dur:.3f})',"
                  f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:enable='gte(t,{dur:.3f})'")
        g += ",ass=leg.ass[base]"
        ult, n = "base", 3
        if selo:
            logo_redondo(logo, SELO_TOPO_D, ESTILOS[a.perfil]["anel"], 3, tmpp / "selo.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "selo.png"]
            g += (f";[{n}:v]format=rgba,colorchannelmixer=aa=0.95,fade=t=out:st={max(dur - 0.25, 0):.3f}:d=0.25:alpha=1[selo];"
                  f"[{ult}][selo]overlay=x={SELO_X}:y={SELO_TOPO_Y}:enable='lt(t,{dur:.3f})'[s{n}]")
            ult, n = f"s{n}", n + 1
        if final:
            logo_redondo(logo, 440, ESTILOS[a.perfil]["anel"], 4, tmpp / "final.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "final.png"]
            g += (f";[{n}:v]format=rgba,fade=t=in:st={dur:.3f}:d=0.35:alpha=1[fim];"
                  f"[{ult}][fim]overlay=x=(W-w)/2:y=(H-h)/2-90:enable='gte(t,{dur:.3f})'[s{n}]")
            ult, n = f"s{n}", n + 1
        mapa = ["-map", f"[{ult}]"]
        if audio:
            ga = f"[0:a]atrim=0:{dur:.3f},afade=t=out:st={max(dur - 0.3, 0):.3f}:d=0.3"
            ga += f",apad=pad_dur={FINAL}[aud]" if final else "[aud]"
            g += ";" + ga
            mapa += ["-map", "[aud]"]
        sh("ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", g, *mapa, "-t", f"{total:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", str(vbr), "-maxrate", str(int(vbr * 1.3)), "-bufsize", str(vbr * 2),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
           str(Path(a.saida).resolve()), cwd=tmp)
    tam = Path(a.saida).stat().st_size
    print(json.dumps({"saida": a.saida, "layout": "dividido", "mudancas_de_quadro": mudancas, "cenas": cenas,
                      "duracao": round(total, 2), "selo": selo, "final": final, "mb": round(tam / 1048576, 2)}, ensure_ascii=False))



# ---------- v6: layout PAINEL (13/11/2026) ----------
PAINEL_H = 1000          # painel de cima (chamada + gráfico)
PAINEL_LEG_Y = 1600      # 2.70 (Leandro, 19/11): legenda menor e mais baixa, no peito do convidado, longe do rosto (antes 1012, na costura)
CARD_X, CARD_Y, CARD_W, CARD_H, CARD_R = 22, 1060, 1036, 830, 30
SELO_P = 64
CONTEUDO_Y = 150         # o gráfico da cena (feito em 1080x920) desce pra abrir espaço pra chamada


def _quebra_px(txt, f, larg, maxl=3):
    return _quebra(txt, f, larg)[:maxl]


def render_painel(plano, dur, perfil, pasta, destino):
    """Painel de cima do layout v6: fundo com luz no alto, rótulo pequeno, CHAMADA grande e o gráfico da cena."""
    import numpy as np
    from PIL import Image, ImageDraw
    pasta = Path(pasta)
    ctx = {"pal": PALETAS.get(perfil, PALETAS["retrato"]), "fontes": fontes_v5(pasta / "fontes", perfil)}
    cenas = sorted(plano["cenas"], key=lambda c: c["ini"])
    if any(c["tipo"] == "mapa" for c in cenas):
        ctx["paises"] = Paises(pasta / "geo")
    for i, c in enumerate(cenas):
        c["ini"] = 0.0 if i == 0 else float(c["ini"])
        c["fim"] = float(cenas[i + 1]["ini"]) if i + 1 < len(cenas) else dur
    objs = [TIPOS[c["tipo"]](c, ctx) for c in cenas]
    pal = ctx["pal"]
    acc = pal["destaque"]
    # fundo: preto do perfil com luz da cor de destaque descendo do alto
    yy, xx = np.mgrid[0:PAINEL_H, 0:W].astype(np.float32)
    luz = np.exp(-(((xx - W / 2) / 360) ** 2 + ((yy + 60) / 430) ** 2))[..., None]
    fundo = np.array(pal["fundo"], np.float32) * (1 - 0.6 * luz) + np.array(acc, np.float32) * 0.42 * luz
    # máscara do gráfico: some em cima (onde fica a chamada) e embaixo (costura)
    m = np.ones((BAIXO, 1), np.float32)
    topo_fade = np.clip(np.arange(BAIXO) / 120.0, 0, 1)[:, None]
    base_fade = np.clip((BAIXO - 40 - np.arange(BAIXO)) / 160.0, 0, 1)[:, None]
    m = (m * topo_fade * base_fade)[..., None]
    rng = np.random.default_rng(7)
    graos = [rng.normal(0, 6, (PAINEL_H, W, 1)).astype(np.float32) for _ in range(4)]
    fk = _fonte(ctx, "mono", 25)
    gancho = (plano.get("gancho") or "").upper().strip()
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{PAINEL_H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                             str(destino)], stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    k = 0
    cache_ch = {}
    for f in range(n):
        t = f / FPS
        while k + 1 < len(objs) and t >= cenas[k + 1]["ini"]:
            k += 1
        tl = t - cenas[k]["ini"]
        conteudo = np.asarray(objs[k].frame(tl), dtype=np.float32)
        arr = fundo.copy()
        reg = arr[CONTEUDO_Y:CONTEUDO_Y + BAIXO]
        h_ = reg.shape[0]
        arr[CONTEUDO_Y:CONTEUDO_Y + h_] = reg * (1 - m[:h_]) + conteudo[:h_] * m[:h_]
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(img, "RGBA")
        # chamada: gancho nos primeiros 4,5 s; depois a chamada da cena
        if gancho and t < 4.6:
            kick, cham, t0, tam_max = "", gancho, 0.1, 76
            sai = 1 - _suave((t - 4.25) / 0.35)
        else:
            c = cenas[k]
            kick, cham, t0, tam_max = (c.get("kicker") or ""), (c.get("chamada") or c.get("rotulo") or ""), cenas[k]["ini"], 112
            sai = 1.0
            if k + 1 < len(cenas):
                sai = 1 - _suave((t - (cenas[k + 1]["ini"] - 0.15)) / 0.15)
        cham = cham.upper().strip()
        if cham:
            chave = (cham, tam_max)
            if chave not in cache_ch:
                tam = tam_max
                while tam > 46:
                    fc = _fonte(ctx, "titulo", tam)
                    linhas = _quebra(cham, fc, 980)
                    if len(linhas) <= (3 if tam_max < 100 else 2) and max(fc.getlength(x) for x in linhas) <= 980:
                        break
                    tam -= 4
                cache_ch[chave] = (fc, linhas, tam)
            fc, linhas, tam = cache_ch[chave]
            dt = t - t0
            ak = _suave((dt - 0.0) / 0.3) * sai
            y_base = 108
            if kick:
                _texto_espacado(d, (W // 2, y_base), ("— " + kick.upper() + " —"), fk, (150, 152, 158, int(255 * ak)), track=6, anchor="ms")
                y_base += 22
            alt = int(tam * 0.98)
            for li, ln in enumerate(linhas):
                y = y_base + alt * (li + 1)
                x = W / 2 - fc.getlength(ln) / 2
                for ci, ch in enumerate(ln):
                    p = _suave((dt - 0.04 - 0.028 * ci - 0.06 * li) / 0.38)
                    if p > 0:
                        oy = int((1 - p) * alt * 0.55)
                        d.text((x + 2, y + oy + 3), ch, font=fc, fill=(0, 0, 0, int(120 * p * sai)), anchor="ls")
                        d.text((x, y + oy), ch, font=fc, fill=pal["texto"] + (int(255 * p * sai),), anchor="ls")
                    x += fc.getlength(ch)
        arr = np.asarray(img, dtype=np.float32) + graos[f % 4]
        proc.stdin.write(np.clip(arr, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
    return [{"tipo": c["tipo"], "ini": round(c["ini"], 2), "fim": round(c["fim"], 2), "chamada": c.get("chamada") or c.get("rotulo", "")} for c in cenas]


def fundo_painel_png(destino, pal):
    """Fundo da tela inteira (atrás do card do convidado)."""
    import numpy as np
    from PIL import Image
    arr = np.zeros((H, W, 3), np.uint8)
    arr[:] = pal["fundo"]
    Image.fromarray(arr).save(destino)


def mascara_card_png(destino):
    from PIL import Image, ImageDraw
    k = 3
    im = Image.new("L", (CARD_W * k, CARD_H * k), 0)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, CARD_W * k - 1, CARD_H * k - 1), radius=CARD_R * k, fill=255)
    im.resize((CARD_W, CARD_H), Image.LANCZOS).save(destino)


def main_painel(a, segs):
    """v6: painel em cima (chamada + gráfico), legenda na costura, convidado embaixo num card arredondado."""
    plano = json.loads(Path(a.broll).read_text(encoding="utf-8"))
    trecho = str(Path(a.trecho).resolve())
    vw, vh = dimensoes(trecho)
    dur = min(a.fim - a.inicio, duracao(trecho))
    pal = PALETAS.get(a.perfil, PALETAS["retrato"])
    logo = Path(a.logo).resolve() if a.logo else None
    selo = bool(logo) and not a.sem_selo
    final = bool(logo) and not a.sem_final
    total = dur + (FINAL if final else 0)
    audio = tem_audio(trecho)
    # card do convidado: recorte na proporção do card, seguindo o rosto
    cw = int(vh * CARD_W / CARD_H) // 2 * 2
    if vw > cw + 8:
        trilha = trilha_rosto(trecho, vw, vh)
        expr, mudancas = caminho_crop(trilha, vw, cw)
        card_f = f"[0:v]fps={FPS},crop={cw}:{vh}:x='{expr}':y=0,scale={CARD_W}:{CARD_H},setsar=1[cv]"
    else:
        mudancas = 0
        card_f = (f"[0:v]fps={FPS},scale={CARD_W}:{CARD_H}:force_original_aspect_ratio=increase,"
                  f"crop={CARD_W}:{CARD_H}:(iw-{CARD_W})/2:(ih-{CARD_H})*0.3,setsar=1[cv]")
    vbr = max(900_000, min(2_600_000, int(MAX_BYTES * 8 / max(total, 1)) - 160_000))
    pasta_cache = Path(plano.get("cache") or Path.home() / ".ygg_cortes")
    with tempfile.TemporaryDirectory() as tmp:
        tmpp = Path(tmp)
        for c in plano["cenas"]:
            for chave in ("arquivo", "escudo_casa", "escudo_fora"):
                if c.get(chave):
                    c[chave] = str((Path(a.broll).resolve().parent / c[chave]).resolve())
        cenas = render_painel(plano, dur, a.perfil, pasta_cache, tmpp / "painel.mp4")
        fundo_painel_png(tmpp / "fundo.png", pal)
        mascara_card_png(tmpp / "mascara.png")
        gerar_ass([] if a.sem_legenda else segs, a.inicio, a.inicio + dur, a.credito, a.perfil, 0,
                  tmpp / "leg.ass", final_ini=dur if final else None, alinhamento=5, dividido=True, painel=True)
        entradas = ["-i", trecho, "-i", "painel.mp4", "-loop", "1", "-t", f"{total:.3f}", "-i", "fundo.png",
                    "-loop", "1", "-t", f"{total:.3f}", "-i", "mascara.png"]
        g = (card_f + ";[3:v]format=gray[mk];[cv][mk]alphamerge[cvr];"
             f"[2:v]format=rgb24[fd];[fd][1:v]overlay=0:0:shortest=0[p1];"
             f"[p1][cvr]overlay={CARD_X}:{CARD_Y}:shortest=0,trim=duration={dur:.3f}")
        if final:
            g += (f",tpad=stop_mode=clone:stop_duration={FINAL},boxblur=luma_radius=24:luma_power=2:enable='gte(t,{dur:.3f})',"
                  f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:enable='gte(t,{dur:.3f})'")
        g += ",ass=leg.ass[base]"
        ult, n = "base", 4
        if selo:
            logo_redondo(logo, SELO_P, ESTILOS[a.perfil]["anel"], 3, tmpp / "selo.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "selo.png"]
            g += (f";[{n}:v]format=rgba,colorchannelmixer=aa=0.95,fade=t=out:st={max(dur - 0.25, 0):.3f}:d=0.25:alpha=1[selo];"
                  f"[{ult}][selo]overlay=x={CARD_X + 30}:y={CARD_Y + 30}:enable='lt(t,{dur:.3f})'[s{n}]")
            ult, n = f"s{n}", n + 1
        if final:
            logo_redondo(logo, 440, ESTILOS[a.perfil]["anel"], 4, tmpp / "final.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "final.png"]
            g += (f";[{n}:v]format=rgba,fade=t=in:st={dur:.3f}:d=0.35:alpha=1[fim];"
                  f"[{ult}][fim]overlay=x=(W-w)/2:y=(H-h)/2-90:enable='gte(t,{dur:.3f})'[s{n}]")
            ult, n = f"s{n}", n + 1
        mapa = ["-map", f"[{ult}]"]
        if audio:
            ga = f"[0:a]atrim=0:{dur:.3f},afade=t=out:st={max(dur - 0.3, 0):.3f}:d=0.3"
            ga += f",apad=pad_dur={FINAL}[aud]" if final else "[aud]"
            g += ";" + ga
            mapa += ["-map", "[aud]"]
        sh("ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", g, *mapa, "-t", f"{total:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", str(vbr), "-maxrate", str(int(vbr * 1.3)), "-bufsize", str(vbr * 2),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
           str(Path(a.saida).resolve()), cwd=tmp)
    tam = Path(a.saida).stat().st_size
    print(json.dumps({"saida": a.saida, "layout": "painel", "mudancas_de_quadro": mudancas, "cenas": cenas,
                      "duracao": round(total, 2), "selo": selo, "final": final, "mb": round(tam / 1048576, 2)}, ensure_ascii=False))


# ---------- v8: layout PAINEL 2 (04/12/2026, referência aprovada pelo Leandro: cortes do @futcombechler) ----------
# Painel em cima (~46%) com rótulo, MANCHETE em duas cores e o gráfico da cena; linha na cor do perfil; quem fala em tela
# cheia embaixo, seguindo o rosto; legenda calma (minúscula) no peito. Tipos novos de cena: jogadores (cards com foto e
# nome), comparar (barras de blocos), ficha (quem fala em tela inteira com a ficha da pessoa citada por cima).
# Pedido do Leandro: "cuidado pros textos não ficarem gritando". Caixa alta só na manchete e no rótulo pequeno.
V8_PAINEL_H = 880         # altura do painel
V8_LINHA = 6              # linha na cor do perfil entre o painel e quem fala
V8_FALA_Y = V8_PAINEL_H + V8_LINHA
V8_FALA_H = H - V8_FALA_Y
V8_CONT_Y, V8_CONT_H = 318, 540   # área do gráfico dentro do painel
V8_LEG_Y = 1660           # legenda: no peito de quem fala


def _iniciais(nome):
    p = [x for x in str(nome or "").split() if x[:1].isalnum()]
    return ((p[0][:1] + (p[-1][:1] if len(p) > 1 else "")) if p else "?").upper()


def _foto_card(arquivo, w, h):
    """Foto recortada no tamanho do card (rosto em cima). Sem arquivo: None."""
    if not arquivo:
        return None
    try:
        from PIL import Image, ImageOps, ImageEnhance
        im = ImageOps.exif_transpose(Image.open(arquivo)).convert("RGB")
        im = ImageOps.fit(im, (w, h), Image.LANCZOS, centering=(0.5, 0.22))
        return ImageEnhance.Color(im).enhance(0.9)
    except Exception:
        return None


class Jogadores(Painel):
    """cena: {"tipo":"jogadores","itens":[{"nome":"Varela","arquivo":"hg-foto-01.jpg","destaque":true,"selo":"OK"}]} (1 a 4)"""
    nativo = True

    def __init__(self, cena, ctx):
        super().__init__(cena, ctx)
        from PIL import Image, ImageDraw
        pal = ctx["pal"]
        itens = [x for x in cena.get("itens") or [] if isinstance(x, dict) and x.get("nome")][:4] or [{"nome": cena.get("chamada") or "?"}]
        n = len(itens)
        gap = 28
        cw = min(300, int((W - 120 - gap * (n - 1)) / n))
        ch = min(V8_CONT_H - 30, int(cw * 1.42))
        x0 = (W - (n * cw + (n - 1) * gap)) // 2
        y0 = (V8_CONT_H - ch) // 2
        self.cards = []
        fn = _fonte(ctx, "rotulo", 34 if n < 4 else 28)
        fs = _fonte(ctx, "corpo", 26)
        for i, it in enumerate(itens):
            card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            m = Image.new("L", (cw, ch), 0)
            ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, ch - 1), 22, fill=255)
            foto = _foto_card(it.get("arquivo"), cw, ch)
            base = Image.new("RGB", (cw, ch), (38, 37, 36))
            if foto:
                base.paste(foto, (0, 0))
            d = ImageDraw.Draw(base, "RGBA")
            if not foto:
                fi = _fonte(ctx, "manchete", int(cw * 0.42))
                d.text((cw / 2, ch * 0.42), _iniciais(it["nome"]), font=fi, fill=(110, 105, 100), anchor="mm")
            for k in range(90):  # escurece a base pro nome
                d.line([(0, ch - 90 + k), (cw, ch - 90 + k)], fill=(8, 8, 10, int(230 * k / 90)))
            nome = str(it["nome"]).strip()
            while fn.getlength(nome.upper()) > cw - 20 and len(nome) > 3:
                nome = nome[:-1]
            d.text((cw / 2, ch - 22), nome.upper(), font=fn, fill=pal["texto"], anchor="ms")
            card.paste(base, (0, 0), m)
            dc = ImageDraw.Draw(card)
            cor = pal["destaque"] if it.get("destaque") else (90, 86, 82)
            dc.rounded_rectangle((1, 1, cw - 2, ch - 2), 22, outline=cor, width=4 if it.get("destaque") else 2)
            if it.get("selo"):
                tx = str(it["selo"])[:8]
                tw = fs.getlength(tx)
                dc.rounded_rectangle((cw - tw - 46, 14, cw - 14, 58), 20, fill=(30, 140, 70))
                dc.text((cw - 30 - tw / 2, 36), tx, font=fs, fill=(245, 245, 245), anchor="mm")
            self.cards.append((card, x0 + i * (cw + gap), y0))

    def frame(self, t):
        from PIL import Image
        img = Image.new("RGBA", (W, V8_CONT_H), (0, 0, 0, 0))
        for i, (card, x, y) in enumerate(self.cards):
            p = _suave((t - 0.12 * i) / 0.4)
            if p <= 0:
                continue
            c = card if p >= 1 else Image.blend(Image.new("RGBA", card.size, (0, 0, 0, 0)), card, p)
            img.alpha_composite(c, (x, int(y + (1 - p) * 40)))
        return img


class Comparar(Painel):
    """cena: {"tipo":"comparar","itens":[{"rotulo":"Hoje","valor":3},{"rotulo":"Ideal","valor":5,"bom":true}],"fonte":"..."}
    Até 3 linhas; valor inteiro de 0 a 12 vira blocos. Número sempre com fonte (se não for fala do convidado, o plano não sai)."""
    nativo = True

    def frame(self, t):
        from PIL import Image, ImageDraw
        pal = self.ctx["pal"]
        img = Image.new("RGBA", (W, V8_CONT_H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        itens = [x for x in self.c.get("itens") or [] if isinstance(x, dict)][:3]
        n = max(1, len(itens))
        alt = min(150, int((V8_CONT_H - 60 - 20 * (n - 1)) / n))
        y = (V8_CONT_H - 50 - (n * alt + (n - 1) * 20)) // 2
        fr, fv = _fonte(self.ctx, "rotulo", 28), _fonte(self.ctx, "manchete", int(alt * 0.62))
        for i, it in enumerate(itens):
            try:
                v = float(it.get("valor"))
            except (TypeError, ValueError):
                continue
            cor = (70, 190, 120) if it.get("bom") else ((230, 80, 60) if it.get("ruim") else pal["texto"])
            p = _suave((t - 0.15 * i) / 0.4)
            d.rounded_rectangle((90, y, W - 90, y + alt), 22, fill=(18, 17, 16, int(235 * p)), outline=(70, 66, 62, int(255 * p)), width=2)
            d.text((128, y + 20), str(it.get("rotulo") or "").upper()[:20], font=fr, fill=cor + (int(255 * p),), anchor="lt")
            txt = (f"{v:g}" if v == int(v) else f"{v:.1f}".replace(".", ","))
            d.text((128, y + alt - 16), txt, font=fv, fill=cor + (int(255 * p),), anchor="ls")
            blocos_n = int(max(0, min(12, round(v))))
            bw = min(86, int((W - 90 - 300 - 30) / max(blocos_n, 1)) - 14)
            for k in range(blocos_n):
                q = _suave((t - 0.15 * i - 0.06 * k - 0.2) / 0.25)
                if q <= 0:
                    continue
                bx = 300 + k * (bw + 14)
                d.rounded_rectangle((bx, y + alt / 2 - 34, bx + bw, y + alt / 2 + 34), 12, fill=pal["destaque"] + (int(255 * q),))
            y += alt + 20
        if self.c.get("fonte"):
            d.text((90, y + 6), "Fonte: " + str(self.c["fonte"])[:80], font=_fonte(self.ctx, "corpo", 24), fill=(150, 145, 140, 255), anchor="lt")
        return img


class Ficha(Painel):
    """cena: {"tipo":"ficha","nome":"Kauã Moraes","cargo":"Lateral-direito","pergunta":"Vai se firmar?","arquivo":"hg-foto-02.jpg"}
    Quem fala ocupa a tela inteira; a ficha da pessoa citada fica no alto. O painel fica escondido nessa cena."""
    nativo = True

    def frame(self, t):
        from PIL import Image
        return Image.new("RGBA", (W, V8_CONT_H), (0, 0, 0, 0))


def ficha_nome_linhas(nome, largura, fonte, d):
    """Nome da ficha cabendo na largura: 1 linha em 62 (ou menor até 50); se não couber, 2 linhas (até 40); por fim, reduz."""
    def larg(txt, f):
        return d.textlength(txt, font=f)
    for tam in (62, 56, 50):
        f = fonte(tam)
        if larg(nome, f) <= largura:
            return [nome], f
    pal = nome.split()
    if len(pal) > 1:
        for tam in (52, 46, 40):
            f = fonte(tam)
            cortes = sorted(range(1, len(pal)), key=lambda k: max(larg(" ".join(pal[:k]), f), larg(" ".join(pal[k:]), f)))
            k = cortes[0]
            l1, l2 = " ".join(pal[:k]), " ".join(pal[k:])
            if max(larg(l1, f), larg(l2, f)) <= largura:
                return [l1, l2], f
    tam = 50
    while tam > 24 and larg(nome, fonte(tam)) > largura:
        tam -= 2
    return [nome], fonte(tam)


def ficha_png(cena, ctx, destino):
    from PIL import Image, ImageDraw
    pal = ctx["pal"]
    im = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((60, 40, W - 60, 270), 30, fill=(10, 10, 12, 235))
    foto = _foto_card(cena.get("arquivo"), 160, 160)
    m = Image.new("L", (160, 160), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 159, 159), fill=255)
    if foto:
        im.paste(foto, (95, 75), m)
    else:
        d.ellipse((95, 75, 255, 235), fill=(40, 38, 36))
        d.text((175, 155), _iniciais(cena.get("nome")), font=_fonte(ctx, "manchete", 64), fill=(120, 115, 110), anchor="mm")
    d.ellipse((95, 75, 255, 235), outline=pal["destaque"], width=4)
    x = 285
    if cena.get("cargo"):
        d.text((x, 80), str(cena["cargo"]).upper()[:40], font=_fonte(ctx, "rotulo", 28), fill=(200, 195, 190), anchor="lt")
    tipo_f = "corpo" if ctx.get("perfil") == "entrelinhas" else "manchete"
    nome = str(cena.get("nome") or "").strip()[:48]
    largura = W - 90 - x
    linhas, fn = ficha_nome_linhas(nome, largura, lambda tam: _fonte(ctx, tipo_f, tam), d)
    if len(linhas) == 1:
        d.text((x, 172), linhas[0], font=fn, fill=pal["texto"], anchor="ls")
        y_perg = 200
    else:  # 07/12 (Leandro): "Fernando Henrique Cardoso" passava da tela; nome longo quebra em 2 linhas
        d.text((x, 150), linhas[0], font=fn, fill=pal["texto"], anchor="ls")
        d.text((x, 150 + int(fn.size * 1.05)), linhas[1], font=fn, fill=pal["texto"], anchor="ls")
        y_perg = 150 + int(fn.size * 1.05) + 14
    if cena.get("pergunta"):
        d.text((x, y_perg), str(cena["pergunta"])[:44], font=_fonte(ctx, "corpo", 30 if len(linhas) > 1 else 32), fill=(200, 195, 190), anchor="lt")
    im.save(destino)


TIPOS.update({"jogadores": Jogadores, "comparar": Comparar, "ficha": Ficha})


def _manchete(d, ctx, y, texto, destaque, tam_max, alpha=1.0, max_linhas=2):
    """Manchete em caixa alta, centrada, em até 2 linhas; a palavra de destaque (ou a última) na cor do perfil."""
    pal = ctx["pal"]
    txt = " ".join(str(texto or "").upper().split())
    if not txt:
        return y
    tam = tam_max
    while True:
        f = _fonte(ctx, "manchete", tam)
        linhas = _quebra(txt, f, 960)
        if (len(linhas) <= max_linhas and max(f.getlength(x) for x in linhas) <= 960) or tam <= 44:
            break
        tam -= 4
    alvo = set(str(destaque or "").upper().split()) or {txt.split()[-1]}
    alt = int(tam * (1.0 if ctx.get("perfil") == "entrelinhas" else 1.05))
    for ln in linhas[:max_linhas]:
        y += alt
        x = W / 2 - f.getlength(ln) / 2
        for w_ in ln.split(" "):
            cor = pal["destaque"] if w_ in alvo else pal["texto"]
            d.text((x + 2, y + 3), w_, font=f, fill=(0, 0, 0, int(110 * alpha)), anchor="ls")
            d.text((x, y), w_, font=f, fill=cor + (int(255 * alpha),), anchor="ls")
            x += f.getlength(w_ + " ")
    return y


def render_painel8(plano, dur, perfil, pasta, destino, logo=None):
    """Painel de cima do v8. Devolve a lista de cenas e as janelas de ficha [(ini, fim, cena)]."""
    import numpy as np
    from PIL import Image, ImageDraw
    pasta = Path(pasta)
    ctx = {"pal": PALETAS.get(perfil, PALETAS["retrato"]), "fontes": fontes_v5(pasta / "fontes", perfil), "perfil": perfil}
    cenas = sorted(plano["cenas"], key=lambda c: c["ini"])
    if any(c["tipo"] == "mapa" for c in cenas):
        ctx["paises"] = Paises(pasta / "geo")
    for i, c in enumerate(cenas):
        c["ini"] = 0.0 if i == 0 else float(c["ini"])
        c["fim"] = float(cenas[i + 1]["ini"]) if i + 1 < len(cenas) else dur
    objs = [TIPOS[c["tipo"]](c, ctx) for c in cenas]
    pal = ctx["pal"]
    acc = np.array(pal["destaque"], np.float32)
    # fundo: preto com brilho da cor do perfil vindo de baixo, no centro
    yy, xx = np.mgrid[0:V8_PAINEL_H, 0:W].astype(np.float32)
    luz = np.exp(-(((xx - W / 2) / 520) ** 2 + ((yy - V8_PAINEL_H * 0.62) / 360) ** 2))[..., None]
    fundo = np.array((9, 9, 11), np.float32) * (1 - 0.5 * luz) + acc * 0.30 * luz
    rng = np.random.default_rng(7)
    graos = [rng.normal(0, 5, (V8_PAINEL_H, W, 1)).astype(np.float32) for _ in range(4)]
    cab = Image.new("RGBA", (W, 120), (0, 0, 0, 0))  # selo + nome do perfil no canto
    if logo:
        try:
            lg = Image.open(logo).convert("RGBA").resize((64, 64))
            mk = Image.new("L", (64, 64), 0)
            ImageDraw.Draw(mk).ellipse((0, 0, 63, 63), fill=255)
            cab.paste(lg, (40, 36), mk)
            cab.save(pasta / "cab.png")  # 2.154: na ficha (tela cheia) o logo volta por cima do vídeo
        except Exception:
            pass
    fk = _fonte(ctx, "rotulo", 32)
    gancho = (plano.get("gancho") or "").strip()
    assunto = (plano.get("assunto") or "").strip()
    etiqueta = (plano.get("etiqueta") or "").strip()
    sub = (plano.get("subtitulo") or "").strip()
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{V8_PAINEL_H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                             str(destino)], stdin=subprocess.PIPE)
    n, k = int(round(dur * FPS)), 0
    abre = 4.6 if gancho else 0
    for f in range(n):
        t = f / FPS
        while k + 1 < len(objs) and t >= cenas[k + 1]["ini"]:
            k += 1
        img = Image.fromarray(np.clip(fundo + graos[f % 4], 0, 255).astype(np.uint8)).convert("RGBA")
        img.alpha_composite(cab)
        d = ImageDraw.Draw(img, "RGBA")
        if t < abre:  # abertura: assunto, manchete (o gancho), subtítulo e etiqueta
            a_ = _suave(t / 0.35) * (1 - _suave((t - abre + 0.35) / 0.35))
            y = 250
            if assunto:
                _texto_espacado(d, (W // 2, y), assunto.upper()[:40], fk, (220, 215, 210, int(255 * a_)), track=4, anchor="ms")
            y = _manchete(d, ctx, y + 14, gancho, plano.get("gancho_destaque"), 128, a_)
            if sub:
                d.text((W / 2, y + 70), sub[:60], font=_fonte(ctx, "corpo", 38), fill=(205, 200, 195, int(255 * a_)), anchor="ms")
                y += 70
            if etiqueta:
                fe = _fonte(ctx, "rotulo", 34)
                tw = fe.getlength(etiqueta[:24])
                d.rounded_rectangle((W / 2 - tw / 2 - 30, y + 40, W / 2 + tw / 2 + 30, y + 98), 29, fill=pal["destaque"] + (int(255 * a_),))
                d.text((W / 2, y + 69), etiqueta[:24], font=fe, fill=(255, 255, 255, int(255 * a_)), anchor="mm")
        else:
            c = cenas[k]
            dt = t - max(c["ini"], abre)
            sai = 1.0 if k + 1 >= len(cenas) else 1 - _suave((t - (cenas[k + 1]["ini"] - 0.15)) / 0.15)
            a_ = _suave(dt / 0.3) * sai
            if c.get("kicker"):
                _texto_espacado(d, (W // 2, 130), str(c["kicker"]).upper()[:40], fk, (220, 215, 210, int(255 * a_)), track=4, anchor="ms")
            _manchete(d, ctx, 150, c.get("chamada") or c.get("rotulo") or "", c.get("destaque_chamada"), 112, a_, max_linhas=1)
            conteudo = objs[k].frame(dt)
            if getattr(objs[k], "nativo", False):
                cont = conteudo.convert("RGBA")
            else:  # tipos antigos (1080x920): encolhe pra caber na área do gráfico, com as bordas sumindo
                arr = np.asarray(conteudo.convert("RGB"), np.float32)
                esc = V8_CONT_H / arr.shape[0]
                cont_rgb = Image.fromarray(arr.astype(np.uint8)).resize((int(W * esc), V8_CONT_H), Image.LANCZOS)
                mk = np.ones((V8_CONT_H, cont_rgb.width), np.float32)
                bx = np.clip(np.minimum(np.arange(cont_rgb.width), cont_rgb.width - 1 - np.arange(cont_rgb.width)) / 60.0, 0, 1)[None, :]
                by = np.clip(np.minimum(np.arange(V8_CONT_H), V8_CONT_H - 1 - np.arange(V8_CONT_H)) / 50.0, 0, 1)[:, None]
                cont = Image.new("RGBA", (W, V8_CONT_H), (0, 0, 0, 0))
                al = Image.fromarray((mk * bx * by * 255).astype(np.uint8))
                cont.paste(cont_rgb, ((W - cont_rgb.width) // 2, 0), al)
            if a_ < 1:
                cont.putalpha(Image.eval(cont.getchannel("A"), lambda v: int(v * a_)))
            img.alpha_composite(cont, (0, V8_CONT_Y))
        proc.stdin.write(np.asarray(img.convert("RGB")).tobytes())
    proc.stdin.close()
    proc.wait()
    fichas = []
    for i, c in enumerate(cenas):
        if c["tipo"] == "ficha":
            arq = pasta / f"ficha-{i}.png"
            ficha_png(c, ctx, arq)
            fichas.append((max(c["ini"], abre), c["fim"], str(arq)))
    resumo = [{"tipo": c["tipo"], "ini": round(c["ini"], 2), "fim": round(c["fim"], 2), "chamada": c.get("chamada") or c.get("rotulo", "")} for c in cenas]
    return resumo, fichas


def main_painel8(a, segs):
    """v8: painel em cima, linha na cor do perfil, quem fala em tela cheia embaixo; na cena ficha, quem fala ocupa a tela toda."""
    plano = json.loads(Path(a.broll).read_text(encoding="utf-8"))
    trecho = str(Path(a.trecho).resolve())
    vw, vh = dimensoes(trecho)
    dur = min(a.fim - a.inicio, duracao(trecho))
    pal = PALETAS.get(a.perfil, PALETAS["retrato"])
    logo = Path(a.logo).resolve() if a.logo else None
    final = bool(logo) and not a.sem_final
    total = dur + (FINAL if final else 0)
    audio = tem_audio(trecho)
    trilha = trilha_rosto(trecho, vw, vh) if vw / vh > 0.6 else []

    def recorte(alt, rot):
        cw = int(vh * W / alt) // 2 * 2
        if vw > cw + 8:
            expr, mud = caminho_crop(trilha, vw, cw) if trilha else (str((vw - cw) // 2), 0)
            return f"crop={cw}:{vh}:x='{expr}':y=0,scale={W}:{alt},setsar=1[{rot}]", mud
        return f"scale={W}:{alt}:force_original_aspect_ratio=increase,crop={W}:{alt}:(iw-{W})/2:(ih-{alt})*0.3,setsar=1[{rot}]", 0

    vbr = max(900_000, min(2_600_000, int(MAX_BYTES * 8 / max(total, 1)) - 160_000))
    pasta_cache = Path(plano.get("cache") or Path.home() / ".ygg_cortes")
    with tempfile.TemporaryDirectory() as tmp:
        tmpp = Path(tmp)
        for c in plano["cenas"]:
            for chave in ("arquivo", "escudo_casa", "escudo_fora"):
                if c.get(chave):
                    c[chave] = str((Path(a.broll).resolve().parent / c[chave]).resolve())
            for it in c.get("itens") or []:
                if isinstance(it, dict) and it.get("arquivo"):
                    it["arquivo"] = str((Path(a.broll).resolve().parent / it["arquivo"]).resolve())
        cenas, fichas = render_painel8(plano, dur, a.perfil, tmpp, tmpp / "painel.mp4", logo)
        gerar_ass([] if a.sem_legenda else segs, a.inicio, a.inicio + dur, a.credito, a.perfil, 0,
                  tmpp / "leg.ass", final_ini=dur if final else None, alinhamento=5, v8=True)
        baixo_f, mud = recorte(V8_FALA_H, "fala")
        cheio_f, _ = recorte(H, "cheio")
        entradas = ["-i", trecho, "-i", "painel.mp4"]
        # sem ficha não cria o [cheio]: saída solta no filtro derruba o ffmpeg (erro 234)
        g = (f"[0:v]fps={FPS},split=2[v0][v1];[v0]{baixo_f};[v1]{cheio_f};" if fichas else f"[0:v]fps={FPS},{baixo_f};")
        g += (
             f"color=c=0x{''.join(f'{x:02x}' for x in pal['destaque'])}:s={W}x{H}:r={FPS}:d={total:.3f}[fd];"
             f"[fd][1:v]overlay=0:0:shortest=0[p1];[p1][fala]overlay=0:{V8_FALA_Y}:shortest=0[p2]")
        ult = "p2"
        if fichas:
            jan = "+".join(f"between(t,{i:.2f},{f_:.2f})" for i, f_, _ in fichas)
            g += f";[{ult}][cheio]overlay=0:0:enable='{jan}'[p3]"
            ult, n = "p3", 2
            for i, f_, arq in fichas:
                entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", arq]
                g += (f";[{n}:v]format=rgba,fade=t=in:st={i:.2f}:d=0.3:alpha=1[fc{n}];"
                      f"[{ult}][fc{n}]overlay=0:110:enable='between(t,{i:.2f},{f_:.2f})'[q{n}]")
                ult, n = f"q{n}", n + 1
            if (tmpp / "cab.png").exists():
                entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "cab.png"]
                g += f";[{ult}][{n}:v]overlay=0:0:enable='{jan}'[k{n}]"
                ult, n = f"k{n}", n + 1
        else:
            n = 2
        g += f";[{ult}]trim=duration={dur:.3f}"
        if final:
            g += (f",tpad=stop_mode=clone:stop_duration={FINAL},boxblur=luma_radius=24:luma_power=2:enable='gte(t,{dur:.3f})',"
                  f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:enable='gte(t,{dur:.3f})'")
        g += ",ass=leg.ass[base]"
        ult = "base"
        if final:
            logo_redondo(logo, 440, ESTILOS[a.perfil]["anel"], 4, tmpp / "final.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "final.png"]
            g += (f";[{n}:v]format=rgba,fade=t=in:st={dur:.3f}:d=0.35:alpha=1[fim];"
                  f"[{ult}][fim]overlay=x=(W-w)/2:y=(H-h)/2-90:enable='gte(t,{dur:.3f})'[s{n}]")
            ult, n = f"s{n}", n + 1
        mapa = ["-map", f"[{ult}]"]
        if audio:
            ga = f"[0:a]atrim=0:{dur:.3f},afade=t=out:st={max(dur - 0.3, 0):.3f}:d=0.3"
            ga += f",apad=pad_dur={FINAL}[aud]" if final else "[aud]"
            g += ";" + ga
            mapa += ["-map", "[aud]"]
        sh("ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", g, *mapa, "-t", f"{total:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", str(vbr), "-maxrate", str(int(vbr * 1.3)), "-bufsize", str(vbr * 2),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
           str(Path(a.saida).resolve()), cwd=tmp)
    tam = Path(a.saida).stat().st_size
    print(json.dumps({"saida": a.saida, "layout": "painel8", "mudancas_de_quadro": mud, "cenas": cenas, "fichas": len(fichas),
                      "duracao": round(total, 2), "final": final, "mb": round(tam / 1048576, 2)}, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--trecho", required=True)
    p.add_argument("--transcricao", required=True)
    p.add_argument("--inicio", type=float, required=True)
    p.add_argument("--fim", type=float, required=True)
    p.add_argument("--credito", default="")
    p.add_argument("--saida", required=True)
    p.add_argument("--modo", choices=["auto", "crop", "blur"], default="auto")
    p.add_argument("--perfil", choices=list(ESTILOS), default="entrelinhas")
    p.add_argument("--logo", default="", help="logo do perfil: selo no canto e card final")
    p.add_argument("--sem-legenda", action="store_true", help="não queima a legenda falada (o crédito continua)")
    p.add_argument("--sem-selo", action="store_true")
    p.add_argument("--sem-final", action="store_true")
    p.add_argument("--broll", default="", help="plano de cenas (JSON): liga o layout com gráficos (padrão v6: painel)")
    p.add_argument("--layout", choices=["painel", "painel6", "dividido"], default="painel",
                   help="painel = v8 (padrão desde 04/12/2026), painel6 = v6 (card arredondado), dividido = v5")
    a = p.parse_args()

    segs = json.loads(Path(a.transcricao).read_text(encoding="utf-8"))
    if a.broll:
        return {"painel": main_painel8, "painel6": main_painel}.get(a.layout, main_dividido)(a, segs)
    trecho = str(Path(a.trecho).resolve())
    vw, vh = dimensoes(trecho)
    dur = min(a.fim - a.inicio, duracao(trecho))
    # v3: tela cheia de celular sempre. O quadro vertical segue o rosto; sem rosto, recorta o centro.
    # Fundo desfocado (blur) só com --modo blur.
    modo = "blur" if a.modo == "blur" else "crop"
    trilha = trilha_rosto(trecho, vw, vh) if modo == "crop" and vw / vh > 9 / 16 + 0.05 else []
    x = round(sum(v for _, v in trilha if v is not None) / max(1, sum(1 for _, v in trilha if v is not None)), 3) if trilha else None
    grafo, y_rel, mudancas = filtro_video(modo, vw, vh, trilha)
    logo = Path(a.logo).resolve() if a.logo else None
    selo = bool(logo) and not a.sem_selo
    final = bool(logo) and not a.sem_final
    legenda_y = int(H * (1 - y_rel))  # margem inferior em px
    if selo:  # a legenda fica sempre acima do selo
        legenda_y = max(legenda_y, SELO_BASE + SELO + 40)
    alinhamento = 2
    caixa = getattr(trilha_rosto, "caixa", None) if trilha else None
    if caixa and modo == "crop":
        # v4 (11/11/2026): a legenda nunca em cima do rosto. Duas linhas ocupam ~210 px.
        rosto_topo, rosto_base = int(caixa[0] * H), int(min(1.0, caixa[1] + 0.04) * H)  # +4%: queixo
        teto_baixo = H - legenda_y  # a linha de base mais baixa permitida (acima do selo)
        if rosto_base + 40 + 210 <= teto_baixo:
            legenda_y = H - max(rosto_base + 40 + 210, int(H * 0.62))  # logo abaixo do queixo
        elif rosto_topo - 40 - 210 >= 250:
            alinhamento, legenda_y = 8, max(250, rosto_topo - 40 - 210)  # acima da cabeça, abaixo do crédito
        else:
            legenda_y = H - teto_baixo  # rosto ocupa tudo: fica no padrão, o mais baixo possível
    total = dur + (FINAL if final else 0)
    audio = tem_audio(trecho)

    vbr = max(900_000, min(2_400_000, int(MAX_BYTES * 8 / max(total, 1)) - 160_000))
    with tempfile.TemporaryDirectory() as tmp:
        tmpp = Path(tmp)
        gerar_ass([] if a.sem_legenda else segs, a.inicio, a.inicio + dur, a.credito, a.perfil, legenda_y,
                  tmpp / "leg.ass", final_ini=dur if final else None, alinhamento=alinhamento)
        entradas = ["-i", trecho]
        g = grafo
        if final:  # congela o último quadro, desfoca e escurece só no card final
            g += (f",tpad=stop_mode=clone:stop_duration={FINAL},boxblur=luma_radius=24:luma_power=2:enable='gte(t,{dur:.3f})',"
                  f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.55:t=fill:enable='gte(t,{dur:.3f})'")
        g += ",ass=leg.ass[base]"
        ult = "base"
        n = 1
        if selo:
            logo_redondo(logo, SELO, ESTILOS[a.perfil]["anel"], 3, tmpp / "selo.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "selo.png"]
            g += (f";[{n}:v]format=rgba,colorchannelmixer=aa=0.92,fade=t=out:st={max(dur - 0.25, 0):.3f}:d=0.25:alpha=1[selo];"
                  f"[{ult}][selo]overlay=x={SELO_X}:y={H - SELO_BASE - SELO}:enable='lt(t,{dur:.3f})'[s{n}]")
            ult = f"s{n}"
            n += 1
        if final:
            logo_redondo(logo, 440, ESTILOS[a.perfil]["anel"], 4, tmpp / "final.png")
            entradas += ["-loop", "1", "-t", f"{total:.3f}", "-i", "final.png"]
            g += (f";[{n}:v]format=rgba,fade=t=in:st={dur:.3f}:d=0.35:alpha=1[fim];"
                  f"[{ult}][fim]overlay=x=(W-w)/2:y=(H-h)/2-90:enable='gte(t,{dur:.3f})'[s{n}]")
            ult = f"s{n}"
            n += 1
        mapa = ["-map", f"[{ult}]"]
        if audio:
            ga = f"[0:a]atrim=0:{dur:.3f},afade=t=out:st={max(dur - 0.3, 0):.3f}:d=0.3"
            ga += f",apad=pad_dur={FINAL}[aud]" if final else "[aud]"
            g += ";" + ga
            mapa += ["-map", "[aud]"]
        sh("ffmpeg", "-y", "-loglevel", "error", *entradas, "-filter_complex", g, *mapa, "-t", f"{total:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", str(vbr), "-maxrate", str(int(vbr * 1.3)), "-bufsize", str(vbr * 2),
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
           str(Path(a.saida).resolve()), cwd=tmp)
    tam = Path(a.saida).stat().st_size
    print(json.dumps({"saida": a.saida, "modo": modo, "rosto_x": x, "mudancas_de_quadro": mudancas, "legenda": ("acima do rosto" if alinhamento == 8 else "abaixo"), "rosto": caixa and [round(c, 2) for c in caixa], "duracao": round(total, 2), "selo": selo, "final": final,
                      "mb": round(tam / 1048576, 2)}))


if __name__ == "__main__":
    main()
