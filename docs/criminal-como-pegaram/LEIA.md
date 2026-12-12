# Perfil Criminal · vertical (Como pegaram, Caso em partes) · MOLDE TRAVADO (2.303)

Decisão do Leandro em 11/12/2026: o vídeo vertical do Perfil Criminal (Reels, Shorts, TikTok) sai por padrão no
**estilo 3D com bonecos** (teste Como pegaram Nº 01, caso Scheffer, refeito no motor zach-d-films: "Ficou bom").
O **estilo radar** (teste Opuscar v4: sala em wireframe varrida por radar, silhuetas azuis) fica como **opção**.
O vídeo longo do YouTube continua como é hoje e não usa este molde.

| Estilo | Molde gravado no post | Quando |
|---|---|---|
| `3d` (padrão) | `criminal-como-pegaram-3d-v1` | Sempre, se o pedido não disser outra coisa |
| `radar` | `criminal-como-pegaram-radar-v1` | Só quando o pedido vier com `estilo: "radar"` (quem pede escolhe; o Thor não troca) |

Os dois terminam igual: foto do perfil no círculo vermelho, "Todo crime deixa rastro." / "A gente segue.",
`PERFIL CRIMINAL · COMO PEGARAM · Nº NN`, `@perfilcriminalbr` e as fontes. A voz é a oficial (eleven_v4 pelo `POST /voz`)
e fala o slogan no fim: o script recusa voz que não fecha com ele.

## Como montar
1. Roteiro no padrão do Como pegaram (data e lugar primeiro, impasse com 1 número, pergunta-chave, técnica em até 3 passos,
   captura num gesto pequeno, nome só no fim; sem rosto, sem sangue, "RECONSTITUIÇÃO ILUSTRATIVA" já vem na tela).
2. Voz pelo worker (`POST /voz`, voz do pedido, eleven_v4), terminando em "Todo crime deixa rastro. A gente segue.".
3. Na pasta do pedido, `voz.mp3` + `dados.json` no formato de `dados-exemplo.json`:
   - `numero` ("07"), `serie` (opcional, padrão "Como pegaram"; ex.: "Caso em partes · Parte 2"), `estilo` ("3d"/"radar"),
     `epoca` ("antiga" = chapéu-coco e quepe; "moderna" = sem chapéu), `objeto` da pista ("vidro", "documento", "celular"),
     `fontes` (texto curto, sai no encerramento), `ficha` ({titulo, campos[4], caixas[4]}: a ficha do arquivo do caso);
   - `cenas`: 6 a 22, coladas (`t0` de uma = fim da anterior), cada uma com `tipo`, `t0`, `dur` (2 a 12 s; pista, impasse e confronto pedem mais: o mínimo de cada tipo está em DUR_MIN no montar.py) e `loc`
     (a linha de data/lugar no topo; `\n` quebra a linha). `fade: true` entra mergulhando no preto. `vitima: true` só quando
     o roteiro pede (boneco caído, sem rosto, sem sangue);
   - `fecho_t0` = fim da última cena; `total` = fecho_t0 + 4 a 10 s; `fecho_l1`/`fecho_l2` = segundos depois do fecho_t0
     em que a voz diz "Todo crime deixa rastro." e "A gente segue.";
   - `palavras`: [palavra, ini, fim] da voz inteira (tempos do /voz). Palavra-chave entre `*asteriscos*` sai em vermelho na
     legenda. O script agrupa em blocos de até 3 palavras.
4. `python3 docs/criminal-como-pegaram/montar.py <pasta>` (o estilo vem do dados.json; `--estilo radar` força).
   Sai `como-pegaram.mp4` (1080x1920, 30 fps, loudnorm -14), `capa.jpg`, `quadros.jpg` (12 quadros: confira com Read) e
   `molde.json`. Se faltar algo ele para com "MOLDE: ..." e não entrega.
5. No post: o vídeo nos criativos e o campo `molde` do molde.json (sem ele o worker não deixa ir pra Aguardando aprovação).

## Tipos de cena (os únicos que existem)
| tipo | O que mostra | Campos além de loc |
|---|---|---|
| `cidade_noite` | rua à noite, postes, passantes | |
| `local_crime` | o cômodo revirado visto de cima | `vitima`, `objeto` |
| `detetive_chega` | o investigador entra e olha a sala | `vitima` |
| `impasse` | corredor escuro, interrogações vermelhas | |
| `pista` | a lanterna acha o objeto e as marcas aparecem | `objeto`, `marcas` (false = sem digitais) |
| `multidao` | a cidade inteira de cima, ponto vermelho pulando ("quem é o dono?") | |
| `investigador` | quem resolve, na mesa, com nome e cargo no topo | `nome`, `cargo`, `barba` |
| `arquivo` | corredor de gavetas, uma sai | |
| `medidas` | homem de braços abertos com até 4 medidas | `rotulos` [1 a 4] |
| `quadro` | painel com título e até 4 linhas (banco de dados, árvore, número) | `titulo`, `linhas` [1 a 4] |
| `ficha` | close na ficha do arquivo | (usa `ficha`) |
| `confronto` | as 4 marcas da ficha ligadas às do objeto | |
| `busca` | ficha por ficha, relógio correndo | |
| `positivo` | a ficha com o nome e o carimbo | `nome`, `carimbo` (padrão POSITIVO) |
| `prisao` | o preso (sem rosto) entre dois policiais | `nome`, `subtitulo` |
| `pista_final` | o objeto girando no pedestal, antes do encerramento | `objeto` |

## Arquivos
- `tres/`: o motor 3D (three.js 0.187 empacotado em `vendor/three.min.js`, MIT) e as cenas em `src/cenas.js`.
- `radar/index.html`: o estilo radar (canvas 2D), lendo o mesmo dados.json.
- `fontes/`: Montserrat 300/700 e JetBrains Mono 500 (OFL). `tres/logo-criminal.png`: a foto do perfil (brandbook V1).
- Render 3D: WebGL por software (SwiftShader) em 3 processos. Medido na nuvem (4 núcleos): ver o PR.
