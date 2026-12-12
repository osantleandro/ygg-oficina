# Mapa vivo do código (2.261)

- `mapa_codigo.py` lê o repositório e gera o grafo (áreas, arquivos, funções, rotas, agentes, automações, workflows e telas do site).
- O Dockerfile roda isso num estágio de build: cada deploy da main entrega `mapa.json.gz` + `mapa_fontes.json.gz` novos.
- O worker serve o mapa em `GET /mapa` e pelo conector Ygg Hub (`mapa_codigo` em partes, `mapa_trechos` com o código).
- A tela fica no Escritório (artefato "Ygg Digital · Escritório"), seção "Por dentro do Saga": `mapa.js` deste diretório
  é a cópia do que está publicado lá. Pergunta ao código usa o Claude da assinatura (capability `sample`), sem crédito da API.
- Rodar local: `python mapa_codigo.py . /tmp/mapa.json.gz`.
