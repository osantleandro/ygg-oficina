# Animador do Ygg: imagem -> vídeo curto (~5 s, 9:16) com Wan 2.2 TI2V-5B, rodando na GPU do Modal.
# Publicado pela Action modal-deploy.yml. Chamadas por HTTPS (precisa de proxy token do Modal: Modal-Key / Modal-Secret):
#   POST /iniciar  {"imagem_b64": "...", "prompt": "...", "frames": 121, "passos": 30}  -> {"id": "fc-..."}
#   GET  /resultado?id=fc-...  -> 202 enquanto roda; 200 com o mp4 quando termina
import modal

app = modal.App("ygg-anima")
cache = modal.Volume.from_name("ygg-hf-cache", create_if_missing=True)
gpu_img = (modal.Image.debian_slim(python_version="3.11")
           .apt_install("ffmpeg")
           .pip_install("torch==2.5.1", "diffusers==0.35.1", "transformers==4.51.3", "accelerate", "ftfy",
                        "imageio[ffmpeg]", "sentencepiece", "pillow", "huggingface_hub[hf_transfer]")
           .env({"HF_HOME": "/cache", "HF_HUB_ENABLE_HF_TRANSFER": "1", "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"}))
web_img = modal.Image.debian_slim(python_version="3.11").pip_install("fastapi[standard]")
MODELO = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"


@app.cls(image=gpu_img, gpu="L40S", cpu=8.0, memory=49152, volumes={"/cache": cache}, timeout=1800, scaledown_window=120)
class Animador:
    @modal.enter()
    def carregar(self):
        import torch
        from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
        vae = AutoencoderKLWan.from_pretrained(MODELO, subfolder="vae", torch_dtype=torch.float32)
        self.pipe = WanImageToVideoPipeline.from_pretrained(MODELO, vae=vae, torch_dtype=torch.bfloat16)
        self.pipe.enable_model_cpu_offload()  # libera o transformer antes do VAE (decode em fp32 estoura 44 GB)
        self.pipe.vae.disable_tiling()
        cache.commit()

    @modal.method()
    def gerar(self, img_bytes: bytes, prompt: str, frames: int = 121, passos: int = 30) -> bytes:
        import io, tempfile
        from PIL import Image
        from diffusers.utils import export_to_video
        im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
        W, H = 704, 1280
        s = max(W / im.width, H / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)))
        l, t = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((l, t, l + W, t + H))
        neg = "text, watermark, distorted face, extra limbs, deformed hands, blurry, low quality, cartoonish, bright colors"
        try:
            out = self.pipe(image=im, prompt=prompt, negative_prompt=neg, height=H, width=W, num_frames=frames,
                            num_inference_steps=passos, guidance_scale=5.0).frames[0]
        except Exception as e:  # torch não existe no lado web: devolve só o texto
            raise RuntimeError(f"{type(e).__name__}: {str(e)[:800]}") from None
        f = tempfile.mktemp(suffix=".mp4")
        export_to_video(out, f, fps=24)
        return open(f, "rb").read()


@app.function(image=web_img)
@modal.asgi_app(requires_proxy_auth=True)
def api():
    import base64
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import Response, JSONResponse
    from pydantic import BaseModel

    web = FastAPI()

    class Pedido(BaseModel):
        imagem_b64: str
        prompt: str
        frames: int = 121
        passos: int = 30

    @web.post("/iniciar")
    def iniciar(p: Pedido):
        if not (17 <= p.frames <= 121) or not (10 <= p.passos <= 50):
            raise HTTPException(400, "frames 17-121, passos 10-50")
        call = Animador().gerar.spawn(base64.b64decode(p.imagem_b64), p.prompt, p.frames, p.passos)
        return {"id": call.object_id}

    @web.get("/resultado")
    def resultado(id: str):
        call = modal.FunctionCall.from_id(id)
        try:
            data = call.get(timeout=0)
        except TimeoutError:
            return JSONResponse({"estado": "rodando"}, status_code=202)
        except Exception as e:
            return JSONResponse({"estado": "erro", "erro": repr(e)[-1500:]}, status_code=500)
        return Response(data, media_type="video/mp4")

    return web
