"""
Série: um vídeo longo vira N partes em 9:16 (Reels, TikTok, Shorts) e os trechos da thread do X.

- Corte: a duração é dividida em N e cada corte cai no fim de frase mais perto (transcrição do whisper).
- Vertical "automático por tipo":
    * se veio vertical.mp4 (vídeo do nosso motor, renderizado de novo em 9:16), as partes saem dele;
    * se não, recorte 9:16 que segue o rosto (detector do OpenCV) e, sem rosto, o que se mexe na tela.
- Em cada parte: selo "PARTE i/N" no alto e, no fim, "CONTINUA NA PARTE i+1".
"""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

VW, VH = 1080, 1920


def duracao(arq):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(arq)],
                                capture_output=True, text=True, check=True).stdout.strip())


def escolher_cortes(ws, dur, n):
    """ws = [{start, end, text}]. Devolve [(ini, fim)] com n partes, cortando em fim de frase."""
    alvo = dur / n
    fins_frase, pausas = [], []
    for i, w in enumerate(ws):
        prox = ws[i + 1]["start"] if i + 1 < len(ws) else dur
        gap = prox - w["end"]
        if w["text"].rstrip().endswith((".", "?", "!", "…")) and gap > 0.15:
            fins_frase.append((w["end"] + min(gap, 0.6) / 2))
        elif gap > 0.45:
            pausas.append(w["end"] + min(gap, 0.6) / 2)
    cortes = [0.0]
    for k in range(1, n):
        ideal = k * alvo
        janela = 0.35 * alvo
        cand = [t for t in fins_frase if abs(t - ideal) <= janela and t > cortes[-1] + 0.4 * alvo]
        if not cand:
            cand = [t for t in pausas if abs(t - ideal) <= janela and t > cortes[-1] + 0.4 * alvo]
        cortes.append(min(cand, key=lambda t: abs(t - ideal)) if cand else ideal)
    cortes.append(dur)
    return [(round(cortes[i], 2), round(cortes[i + 1], 2)) for i in range(n)]


def texto_do_trecho(ws, a, b):
    return " ".join(w["text"] for w in ws if w["start"] >= a - 0.05 and w["end"] <= b + 0.05).strip()


# ---------- recorte que segue rosto ou ação ----------
_CASC = None


def _rostos(cinza):
    global _CASC
    if _CASC is None:
        try:
            _CASC = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        except Exception:
            _CASC = False
        if _CASC is not False and _CASC.empty():
            _CASC = False  # sem o modelo de rosto: segue só a ação
    if _CASC is False:
        return ()
    return _CASC.detectMultiScale(cinza, scaleFactor=1.15, minNeighbors=6, minSize=(40, 40))


def rastrear(arq, a, b, passo=0.25):
    """Centro x (0..1) do recorte ao longo do trecho, amostrado a cada `passo` s e suavizado."""
    cap = cv2.VideoCapture(str(arq))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    xs, ts, ant = [], [], None
    t = a
    while t < b:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        if not ok:
            break
        peq = cv2.resize(fr, (480, int(480 * fr.shape[0] / fr.shape[1])))
        cinza = cv2.cvtColor(peq, cv2.COLOR_BGR2GRAY)
        f = _rostos(cinza)
        if len(f):
            x, y, w, h = max(f, key=lambda r: r[2] * r[3])
            cx = (x + w / 2) / peq.shape[1]
        else:
            ener = cv2.Laplacian(cinza, cv2.CV_32F) ** 2
            if ant is not None:
                ener = ener + 4 * cv2.absdiff(cinza, ant).astype(np.float32) ** 2
            col = ener.sum(0)
            cx = float((col * np.arange(len(col))).sum() / max(col.sum(), 1e-6)) / len(col)
        ant = cinza
        xs.append(cx)
        ts.append(t)
        t += passo
    cap.release()
    if not xs:
        return lambda tt: 0.5
    xs = np.array(xs)
    k = 9
    pad = np.pad(xs, (k // 2, k // 2), mode="edge")
    med = np.array([np.median(pad[i:i + k]) for i in range(len(xs))])
    suave = med.copy()
    for i in range(1, len(suave)):  # câmera que anda devagar
        suave[i] = suave[i - 1] + np.clip(med[i] - suave[i - 1], -0.035, 0.035)
    ts = np.array(ts)
    return lambda tt: float(np.interp(tt, ts, suave))


# ---------- selos ----------
def _fonte(tam):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, tam)
        except Exception:
            pass
    return ImageFont.load_default()


def selo(txt, tam=40, fundo=(20, 18, 18, 210), cor=(240, 232, 214, 255)):
    f = _fonte(tam)
    w = int(f.getlength(txt)) + 44
    im = Image.new("RGBA", (w, tam + 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, tam + 29], radius=10, fill=fundo)
    d.text((22, 13), txt, font=f, fill=cor)
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGBA2BGRA)


def colar(fr, spr, x, y, alpha=1.0):
    h, w = spr.shape[:2]
    if x < 0 or y < 0 or x + w > fr.shape[1] or y + h > fr.shape[0]:
        return
    a = spr[..., 3:4].astype(np.float32) / 255 * alpha
    reg = fr[y:y + h, x:x + w]
    reg[:] = (reg * (1 - a) + spr[..., :3] * a).astype(np.uint8)


def render_parte(fonte, a, b, i, n, saida, vertical=False):
    """Lê o trecho, faz o 9:16 (ou usa o vertical pronto), põe os selos e grava com o áudio do trecho."""
    cap = cv2.VideoCapture(str(fonte))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    W0, H0 = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    track = None if vertical or W0 <= H0 else rastrear(fonte, a, b)
    cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000)
    s_parte = selo(f"PARTE {i}/{n}", 40)
    s_cont = selo(f"CONTINUA NA PARTE {i + 1}", 46, fundo=(168, 28, 26, 230)) if i < n else None
    pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{VW}x{VH}", "-r", f"{fps:.3f}",
                           "-i", "-", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(fonte), "-map", "0:v", "-map", "1:a?",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                           "-shortest", "-movflags", "+faststart", str(saida)], stdin=subprocess.PIPE)
    total = int((b - a) * fps)
    for k in range(total):
        ok, fr = cap.read()
        if not ok:
            break
        t = a + k / fps
        if track is not None:
            cw = int(H0 * 9 / 16)
            cx = track(t) * W0
            x0 = int(min(max(cx - cw / 2, 0), W0 - cw))
            fr = fr[:, x0:x0 + cw]
        if fr.shape[1] != VW or fr.shape[0] != VH:
            r = max(VW / fr.shape[1], VH / fr.shape[0])
            fr = cv2.resize(fr, (int(fr.shape[1] * r + 0.5), int(fr.shape[0] * r + 0.5)), interpolation=cv2.INTER_CUBIC)
            y0 = (fr.shape[0] - VH) // 2
            x0 = (fr.shape[1] - VW) // 2
            fr = np.ascontiguousarray(fr[y0:y0 + VH, x0:x0 + VW])
        colar(fr, s_parte, (VW - s_parte.shape[1]) // 2, 120, min(1, k / (0.3 * fps) + 0.01))
        if s_cont is not None and (b - t) < 2.2:
            colar(fr, s_cont, (VW - s_cont.shape[1]) // 2, VH // 2 - 40, min(1, (2.2 - (b - t)) / 0.3))
        pr.stdin.write(fr.tobytes())
    cap.release()
    pr.stdin.close()
    pr.wait()
    if pr.returncode:
        raise RuntimeError(f"ffmpeg falhou na parte {i}")


def rodar(trab, params, palavras_fn):
    trab = Path(trab)
    fonte = trab / "fonte.mp4"
    vert = trab / "vertical.mp4"
    n = max(2, min(10, int(params.get("partes") or 2)))
    dur = duracao(fonte)
    ws = palavras_fn(fonte, 0.0)
    cortes = escolher_cortes(ws, dur, n)
    plat = params.get("plataformas") or []
    vertical = vert.exists()
    arquivos, partes = {}, []
    for i, (a, b) in enumerate(cortes, 1):
        out = trab / f"parte{i}.mp4"
        render_parte(vert if vertical else fonte, a, b, i, n, out, vertical=vertical)
        q = trab / f"quadro{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{min(3.0, (b - a) / 2):.2f}", "-i", str(out), "-frames:v", "1",
                        "-vf", "scale=540:-2", "-q:v", "4", str(q)], check=True)
        arquivos[f"parte{i}"] = out
        arquivos[f"quadro{i}"] = q
        partes.append({"parte": i, "ini": a, "fim": b, "texto": texto_do_trecho(ws, a, b)})
    (trab / "serie.json").write_text(json.dumps({"partes": partes, "duracao": dur, "plataformas": plat,
                                                  "vertical": "motor" if vertical else "recorte"}, ensure_ascii=False), encoding="utf-8")
    arquivos["serie_json"] = trab / "serie.json"
    return {"partes": len(partes), "vertical": "motor" if vertical else "recorte", "duracao": round(dur, 1)}, arquivos
