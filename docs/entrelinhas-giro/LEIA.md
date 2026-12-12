# Entrelinhas: Giro Esportivo v2 (aprovado pelo Leandro em 08/12/2026)

Exemplo aprovado: `exemplo-giro.html` (Giro de 08/12, 80 s, voz Nassif v4) + `vinheta.html` (5 s, v2 de luz aprovada em 11/12) na frente.
O Leandro gostou da versão Nassif v4 e pediu a vinheta curta de identidade no começo.

## Estrutura
1. VINHETA (5 s, `vinheta.html`, v2 aprovada em 11/12/2026): três rastros de luz (brasa e osso) em espiral, flash com
   onda de choque, logo (logo-entrelinhas-alpha.png) entrando com tremida e brilho, ENTRELINHAS letra a letra e o slogan
   "O QUE O PLACAR NÃO CONTA." digitado em mono; sai com um rastro na diagonal. Whoosh + impacto + whoosh no som. Sem voz.
2. ABERTURA (~3 s): "Giro Esportivo, <dia da semana>, <dia> de <mês>." Faixas, logo, "Giro / Esportivo" e a data em mono.
3. NOTÍCIAS (5 a 7, da mais forte pra mais fraca), cada uma com 1 a 3 frases (o fato, o número, o que muda):
   - foto real de quem é a notícia ocupando o topo (até y 1200), com zoom lento e degradê pro preto;
   - contador `0N / 0T` no canto e a marca do Entrelinhas;
   - tag do clube ou competição (faixa laranja inclinada);
   - manchete curta EM MAIÚSCULAS, palavra-chave em laranja, palavra por palavra;
   - número em cartão quando houver (ex.: "R$ 392 MI" com rótulo "DÉFICIT ATÉ OUTUBRO");
   - `FONTE · VEÍCULO` no topo em toda notícia;
   - transição: faixa laranja varrendo a tela na troca de notícia, flash leve na entrada.
4. FECHO (~3,5 s): "Esse foi o Giro Esportivo. Amanhã tem mais." Logo grande, "Amanhã, 22h, tem mais." e @SC_ENTRELINHAS.
- Legenda em blocos de 6 palavras na parte de baixo, palavra falada em destaque (fundo osso), já ditas em osso, futuras apagadas.
- Barra de progresso laranja embaixo.
- Paleta: preto #08080A, laranja #F55D18, osso #F0E6DD. Fontes: Inter Display Black itálico e JetBrains Mono.

## Voz
- "Nassif - Sports Commentary", modelo eleven_v4, estabilidade 0.5, roteiro inteiro numa chamada só (POST /voz).
- Nome difícil: grafia falada no texto da voz ("Báqui"), grafia oficial na legenda e na tela ("Bachi").
- Todo texto em português; fala estrangeira traduzida.

## Como montar (MOLDE TRAVADO, 2.258)
O desenho é `molde.html` (o exemplo aprovado com os dados por fora). Ninguém edita o molde nem cria outro HTML pra um Giro.
1. Na pasta do pedido, escreva `dados.json` no formato de `dados-exemplo.json`:
   - `data_tela`: "QUARTA · 09 DEZ 2026"; `total`: fim da última cena em segundos (sem a vinheta);
   - `cenas`: a 1ª `{"tipo":"ab"}`, depois 5 a 7 notícias, a última `{"tipo":"fim"}`. Cada cena tem `t0`, `dur`,
     `palavras` ([palavra, ini, fim] da voz, tempo do corpo, sem a vinheta) e `fonte` (veículo; null na abertura e no fim);
   - notícia: `img` (arquivo da foto na pasta), `tag`, `man` (manchete palavra por palavra, a palavra-chave entre
     `*asteriscos*`), `num` opcional `["R$ 392 MI","DÉFICIT ATÉ OUTUBRO"]`, `pos` (enquadramento da foto, ex. "50% 15%"), `ts` (tamanho da tag, 100 a 128).
2. Ponha na pasta a voz inteira (`voz.mp3`) e as fotos citadas em `img`.
3. Rode `python3 docs/entrelinhas-giro/montar.py <pasta>`. Ele confere os dados, carrega as fontes de `docs/fontes`, grava a
   vinheta (5 s) e o corpo, põe o som (whoosh + impacto + voz, loudnorm -14) e entrega `giro.mp4`, `capa.jpg` e
   `molde.json`. Se faltar algo, ele para com "MOLDE: ..." e não entrega.
4. No post: o vídeo nos criativos e o campo `molde: "entrelinhas-giro-v2"` (sem ele o worker não deixa ir pra Aguardando aprovação).
