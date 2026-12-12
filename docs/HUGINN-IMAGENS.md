# Imagens automáticas via Brave — base 0023131 (2.35)

Esta alteração substitui somente a busca de imagens do Wikimedia no `huginn.py`.
Não altera `huginn_video.py`, `save()`, `concluir()`, `scan()`, o status das pautas,
a tela, o Dockerfile ou os outros serviços/robôs. Dois testes antigos que exigiam
revisão humana de imagens foram atualizados para o novo contrato. Os testes de
vídeo restantes são os mesmos.

## Fluxo

1. Reutiliza `d['plano']` com tipo `imagem` e `busca` pronta. Não chama IA para
   escolher/verificar imagens e não inventa outro termo se o plano está ausente.
   A criação prévia do plano pelo fluxo existente do Claude permanece inalterada.
2. Consulta `https://api.search.brave.com/res/v1/images/search` com
   `X-Subscription-Token` vindo de `BRAVE_API_KEY`. Não segue redirects da API.
3. Usa `properties.url` (original), `url` (página de origem) e `title` do resultado.
   Não usa o thumbnail de 500 px como entrega. Não busca a página de origem:
   a correspondência é feita no título OU nos termos do URL de origem retornado
   pelo próprio Brave, sem outra ferramenta.
4. Para `pessoa-` no ACERVO, exige todos os termos do nome, ignorando acentos e
   sufixo de revisão. Para os demais, exige os primeiros quatro termos distintos
   não genéricos compartilhados pela busca e pela descrição. Usa palavras inteiras,
   nunca substring (ex.: Filipe não é Filiperson). Sem assunto identificável, rejeita.
5. Pré-filtra dimensões anunciadas quando disponíveis. Baixa e mede o original:
   lado menor >=1000 px para `pessoa-` do ACERVO; >=720 px para os demais.
   Proporção largura/altura entre 1:2 e 16:9, inclusive. Considera orientação EXIF.
   Aceita JPG/PNG/WebP estático, até 25 MiB/25 MP, e verifica abertura/decodificação.
   Não amplia, recorta ou modifica o arquivo. A proporção aceita permite uso no
   layout do Reels, sem prometer que toda imagem já esteja em 9:16.
6. Link quebrado, arquivo corrompido ou fora dos critérios: próximo resultado.
   Imagem aprovada pelos filtros: chama `concluir()` existente, que preserva nome,
   verifica revisão/entrega anterior, salva condicionalmente e relê o R2.
   `_coleta.json` registra `fonte` e `pagina` junto dos dados existentes.
7. Sem resultado apto, chama `hv.adiar(...)`. A política existente tenta na noite
   seguinte e avisa na terceira. **O texto desse helper ainda menciona “vídeo”**;
   foi preservado porque `huginn_video.py` não pode ser alterado nesta tarefa.

Correspondência textual é uma heurística: não comprova por pixels identidade,
edição de disco, contexto histórico, texto legível ou ausência de marca-d'água.
A entrega automática segue os critérios especificados, sem aprovação humana.

## Limites e contabilidade

- Até **40 itens de imagem por noite**, **2 requisições Brave por item/noite**.
- Noite: começa no horário configurado (03:00 por padrão), em Brasília. O teto
  não reinicia à meia-noite, ao clicar em executar ou ao retomar o mesmo item.
- Primeira busca pede 20 resultados; a segunda, se necessária, amplia para 60
  usando exatamente a mesma busca. A API Images não oferece `offset`. Deduplica
  URLs antes de baixar; não refaz download de candidato já tentado na rodada.
- HTTP 401, 403 e 429 não gastam a segunda busca. Erros também contam como
  requisições tentadas, de forma conservadora; os contadores não são fatura.
- Reserva antes de chamar a API, via `save()` existente, no documento
  `huginn/brave_imagens`, e solicita o flush existente antes da requisição.
  Mantém o modelo de banco/instância única do Worker, sem reimplementar `save()`.
- `/huginn/status` e `/huginn/pendencias` incluem `brave_imagens`: noite, total
  de buscas, mapa de itens/contagens, última rodada e histórico de 30 noites.
- Sem `BRAVE_API_KEY`, imagens continuam em `buscar`, sem consultas ou tentativas
  consumidas. A fila ignora essas imagens para não bloquear vídeos.
- Cota diária atingida também não bloqueia vídeos; os itens restantes ficam
  para a próxima noite. Não usa serviço alternativo nem pede intervenção humana.

A chave só vai ao endpoint Brave; downloads de arquivos não recebem cabeçalhos
de autenticação do Brave ou do Worker. Proxy/TLS existentes são mantidos. O
limite financeiro mensal de US$5 informado pelo proprietário continua sendo
controlado na conta Brave; não se infere cobrança a partir dos contadores locais.

## Validação

`python -m unittest discover -s tests`

Testes usam respostas Brave e downloads locais simulados, sem chave real, gastos
ou escrita em produção. Incluem limites, reinício, filtro de assunto, dimensões
reais versus anunciadas, próximo resultado, segredo/redirect, ausência da chave,
relatório e proteção por comparação com o código base.

Referência do contrato consultada:
https://api-dashboard.search.brave.com/app/documentation/image-search/get-started

A chamada real com a chave do Render e o fluxo até R2 devem ser conferidos pelo
Claude antes de publicar. Esta entrega é apenas um commit na branch `huginn`.
