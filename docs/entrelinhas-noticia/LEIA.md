# Entrelinhas: uma notícia por vídeo (formato aprovado pelo Leandro em 08/12/2026)

Exemplo aprovado: `exemplo-corinthians.html` (rombo do Corinthians, 43 s, voz Nassif v4). O Leandro gostou do v2
("gostei"), depois de pedir alguns segundos a mais com tom mais informativo e investigativo.

## Regras do formato
- 1 notícia por vídeo. O 1º quadro já é a CAPA: foto real de fundo, tag do clube (faixa laranja), manchete EM MAIÚSCULAS
  com a palavra-chave em laranja, logo do Entrelinhas carimbado no canto e `FONTE · VEÍCULO · DD/MM` no topo. Sem vinheta separada,
  sem data falada.
- Algo muda na tela a cada 1 a 2 s: número que conta, barra que cresce ou encolhe, cartão que entra, tag nova.
- `FONTE · VEÍCULO · DD/MM` em TODAS as cenas.
- Legenda de 2 a 4 palavras, a palavra falada em fundo laranja; número falado vira número na legenda ("R$ 392 MILHÕES").
- Tom informativo e investigativo: gancho com o fato mais forte, contexto do número, a pergunta ("Onde a conta quebrou?"),
  as causas numeradas (1º, 2º), um dado de comparação calculado com números da própria fonte, e o estado atual.
- Fecho: "Manda pro seu amigo <torcedor do clube> que <ironia curta>".
- Voz: "Nassif - Sports Commentary", modelo eleven_v4, estabilidade 0.5 (POST /voz com o roteiro inteiro numa chamada).
  Nome difícil: escreva no roteiro da voz como se fala ("Báqui") e mantenha a grafia oficial na legenda ("Bachi").
- Foto real de toda pessoa citada; sem pessoa citada, foto do clube/estádio com crédito (ex.: Wikimedia Commons, CC BY-SA, crédito na capa).
- Paleta: preto #08080A, laranja #F55D18, osso #F0E6DD. Fontes: Inter Display Black itálico e JetBrains Mono.

## Como o exemplo é montado
`render(t)` desenha o quadro do tempo t em 1080x1920; `W` tem as palavras da voz com tempo ([palavra, ini, fim], de /voz palavras.json);
as cenas são ancoradas nos tempos das palavras. `render.js` tira um print por quadro no Playwright e manda pro ffmpeg
(`node render.js 30 <duração> saida.mp4 video.html`). Depois: áudio com loudnorm I=-14 TP=-1.5 e mux.

## MOLDE TRAVADO (2.258, regra do Leandro em 09/12/2026)
Copie o exemplo e troque SÓ os dados (textos, fotos, prints, números, tempos da voz). O bloco `<style>` fica igual ao do
exemplo: fonte, cor, tamanho, posição, vinheta e animação não mudam. As fontes vêm do repositório (`docs/fontes/fontes.css`: aponte pra ele), nunca da máquina.
Antes de renderizar: `python3 docs/molde_confere.py entrelinhas-noticia-v1 <arquivo.html>`. Passou: grave no post `molde: "entrelinhas-noticia-v1"`.
Sem esse campo o worker não deixa o vídeo ir pra Aguardando aprovação.

