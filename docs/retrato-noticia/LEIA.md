# Retrato do Poder: vídeo narrado no brandbook V2 (aprovado pelo Leandro em 08-09/12/2026)

Exemplo aprovado: `exemplo-maioridade.html` (PEC da maioridade penal aprovada na comissão especial em 08/12/2026, 75 s com a
vinheta, voz Leo Antonio eleven_v4). O Leandro: "gostei do retrato, esse é o nível que quero". Depois mandou o Brandbook V2
(direção 03 "Documental contemporânea") e o vídeo foi refeito nele; esta pasta já está no brandbook.

## Brandbook V2 (resumo do que vale no vídeo)
- Paleta: Carvão #111111 (fundo), Marfim #F1E8D8 (cartões, texto claro), Vermelho #C42822 (intervenções, destaque),
  Grafite #383838 (texto em cartão), Cinza #929292 (texto ainda não falado).
- Fontes: **Anton** (títulos, chamadas, cartões, nomes, capa e thumbnail) e **Manrope** (legenda, créditos, dados, subtítulos).
  Arquivos em `fontes/` (woff2). Nada de Playfair, Courier ou Caveat: o padrão "papel de arquivo" sépia foi aposentado.
- Fotografia: preto e branco, alto contraste, grão discreto. Fundo de cena = foto real do lugar (Câmara, Senado, Congresso,
  Casa Branca, ONU...) desfocada e escurecida, com `FOTO DE FUNDO: autor / acervo` no topo. Foto de pessoa em P&B no polaroide
  marfim com nome em Anton e crédito em Manrope.
- Composição: colagem documental (prints reais colados com fita, cartões marfim com faixa vermelha, papel rasgado vermelho e
  marfim na vinheta), grid firme, intervenção em vermelho (tarja vermelha com texto em Anton marfim no lugar da anotação à mão).
- Evitar: montagem que sugira culpa, estética conspiratória, símbolo partidário. Mesmo rigor com todos os lados.
- Assinatura no fim: logo + @retrato_poder + "Por trás do poder, há sempre uma história."

## Estrutura do vídeo (1 notícia, 65 a 90 s, nunca abaixo de 61 s)
1. `vinheta.html` (1,8 s) na frente: papel rasgado entra, flash marfim, logo com tremida, RETRATO em Anton, DO PODER em tarja
   vermelha; som de whoosh + impacto (ffmpeg: anoisesrc rosa filtrado + sine 55 Hz + ruído marrom no 0,5 s).
2. Abertura em 3 s com o fato mais forte em Anton gigante ("16 ANOS.") + tarja ("QUALQUER CRIME").
3. Blocos numerados em ticket marfim (I, II, III: o fato, o outro lado, a conta / o que vem). Toda afirmação e todo número entram
   com o PRINT REAL da fonte (matéria, documento oficial), marca-texto vermelho translúcido sincronizado com a fala e
   `VEÍCULO · DD/MM/AAAA` embaixo. Sem fonte real, o número não entra.
4. Pessoa citada = polaroide P&B com crédito da foto. Número = cartão marfim com faixa vermelha e número em Anton.
5. Fecho com pergunta curta na tela (Anton, palavra-chave em vermelho) e assinatura.
- Legenda: tira marfim, Manrope 800, blocos de até 4 palavras; palavra já falada em carvão, a falar em cinza, palavra-chave em
  vermelho sublinhada.
- Brasil E mundo: o Retrato não é só sobre o Brasil (Leandro, 09/12). Geopolítica, eleições e guerras lá fora entram com o mesmo
  peso; fala estrangeira traduzida e atribuída.
- Tom (brandbook): direto, investigativo e acessível; começar por pergunta ou fato. Sem indignação fabricada, sem certeza sem
  evidência, sem adjetivo partidário. Alegação sempre atribuída a quem fez.

## Como o exemplo é montado
`render(t)` desenha o quadro do tempo t (1080x1920). `S` = cenas {a, b, bg, els:[...]}; tipos de elemento: big, carimbo (tarja),
mao (intervenção vermelha), ticket, numcard, logo, pol (polaroide), print. `PR` = prints com a caixa de cada destaque; `PAL` =
palavras da voz com tempo (/voz palavras.json). Mídias em `midia/` (prints, fotos, fundos, logo, grão).
`node render.js 30 <duração> saida.mp4 exemplo-maioridade.html`; vinheta: `node render.js 30 1.8 vinheta.mp4 vinheta.html`.
Depois: voz com loudnorm I=-14 TP=-1.5, concat vinheta + vídeo (mesmo fps, 44,1 kHz estéreo).

## MOLDE TRAVADO (2.258, regra do Leandro em 09/12/2026)
Copie o exemplo e troque SÓ os dados (textos, fotos, prints, números, tempos da voz). O bloco `<style>` fica igual ao do
exemplo: fonte, cor, tamanho, posição, vinheta e animação não mudam. As fontes vêm do repositório (a pasta `fontes/` daqui: copie junto), nunca da máquina.
Antes de renderizar: `python3 docs/molde_confere.py retrato-noticia-v2 <arquivo.html>`. Passou: grave no post `molde: "retrato-noticia-v2"`.
Sem esse campo o worker não deixa o vídeo ir pra Aguardando aprovação.

