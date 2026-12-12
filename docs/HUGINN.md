# Huginn Python

## 2.35 (Claude): vídeo automático
- `huginn_video.py`. Para cada item em "buscar", o Claude (claude-haiku-5-5, chave do servidor, limite de 80 pedidos por hora do /ia) monta o `plano`: tipo (video ou imagem), `busca`, `duracao` e `momento`.
- Vídeo: busca no YouTube pelo yt-dlp ("ytsearch8", sem chave), o Claude escolhe pelo título, canal e duração, o worker prepara no modo leve, e o trecho sai da legenda (o Claude acha o segundo) ou do mapa de calor do YouTube. Vídeo de até duracao+2 s entra inteiro. Corte e entrega pelo caminho que já existia.
- Falhou: `adiar`: volta pra "buscar" com `tentar_em` = amanhã e o vídeo vai pra `evitar`. Na 3ª noite: estado "erro" e aviso no Hub (robo "Huginn"). Sem ação humana.
- Qualidade (antes de entregar): título com react, compilação, edit de fã, IA etc. é descartado na busca; o Claude prefere canal oficial e com muitas views; o corte precisa de 720p ou mais; e o Claude olha 3 quadros do corte (só cena e qualidade, sem identificar rosto) e reprova cena errada, imagem ruim, marca d'água grande, moldura, react ou texto por cima. Reprovou: outro vídeo na noite seguinte.
- Imagem: o `plano` já traz `busca` (termos prontos). A coleta de imagem continua em `candidatos()`; é a parte do GPT.
- POST /huginn/testar {descricao, cena?, perfil?, titulo?} (dono, só leitura): devolve o plano e o vídeo que seria escolhido.

## 2.34 (revisão do Claude, 15/11/2026)
- O Huginn NÃO muda mais o `status` do `pauta.json`. Quem marca "pronto" é o Brokk, depois de devolver o pedido pro Thor. Antes, a pauta virava "pronto" e o Brokk nunca retomava a peça.
- Gravação na coleção `huginn` igual ao Hermod e ao Mímir: `db_escrever` e o flush do worker. Nada de PUT no R2 segurando o DB_LOCK (travava o Hub a cada item).
- Uma pauta ilegível ou com item de nome inválido não derruba a conferência das outras; o problema aparece em `controle.erro` e na tela.
- Só entram na lista pautas em "aguardando_imagens" (e o ACERVO). Pautas já produzidas saem da lista.
- Mensagens de erro dizem o que houve (sem conexão, resposta HTTP, falha no processamento).
- Envio pelo celular espera até 90 s se uma rodada estiver em andamento, em vez de devolver 409 na hora.
- Tela Material pendente refeita no padrão do Hub: agrupada por pauta, "X de Y chegaram", estados em português, link de fonte (imagem ou trecho do YouTube) e envio de arquivo. Menu: Produção, abaixo de Pautas. Rota /material-pendente.

# Huginn Python — revisão antes de publicar

Branch de trabalho: `huginn`, baseada em `main` b9327be17015892acfdfdf6821b14fbf646038cd (Worker 2.33).
Hub de referência: `site-hub` 08d994e74ee5577025cf5588049692e2713cb727.
Nenhuma chave nova de IA. Nenhuma chamada OpenAI, Anthropic ou executor antigo.

## Entrega

- `huginn.py`: fila, busca, aprovação, processamento, upload, validação e relatórios.
- `app.py`: 11 linhas novas: inicialização, chamada no tick e despacho autenticado GET/POST.
- `Dockerfile`: copia o módulo junto do app.
- `patches/site-hub.patch`: mudanças pontuais para aplicar **sobre site-hub**, após revisão.
- `entrega-site/site/`: arquivos completos de referência da tela. Não substituir versões posteriores sem comparar.
- `tests/test_huginn.py`: testes locais isolados, sem rede nem gravação em produção.

As implementações de `/auth`, `/db`, `/ig`, `/tiktok`, `/ia`, Hermod e Mímir não foram alteradas. O teste compara AST das funções protegidas com a main de referência.
Não houve merge nem deploy. O robô inicia DESATIVADO. A main continua 2.33.

## Como funciona

O `/tick` existente inicia uma rodada curta em thread separada. Não existe cron novo.
Às 03:00 de Brasília (ou primeiro tick posterior), confere pautas de todos os perfis, incluindo pronto e ACERVO. Depois avança um item por tick. Solicitação manual também passa pelo tick.

Estado recuperável: coleção `huginn`, por `db_escrever`. O módulo confirma a gravação cifrada no R2 antes de iniciar efeitos externos. Usa DB_LOCK e retira suas gravações do flush assíncrono para não disputar com snapshots antigos do próprio Huginn. Não guardar tokens, cookies ou URLs assinadas na fila.

Documentos: `config`, `controle` e hash de pasta/nome para cada item. Estados: buscar, revisar, baixar, preparando, cortando, existente, entregue, dispensado, erro. Os locks/flags em memória servem somente à exclusão mútua. Após reiniciar, jobs temporários do downloader podem precisar ser recriados; fonte e tempos aprovados persistem. O arquivo final é preservado por listagem e PUT condicional `If-None-Match: *`.

**Implantação suportada: uma instância do Worker, como hoje no Render Free.** Não existe coordenação distribuída para duas instâncias. Não editar a coleção huginn diretamente por `/db`; usar as rotas próprias. A coleção usa o mesmo modelo de banco em cache do Worker.

Relatórios e status são gravados com ETag/If-Match. Se outro agente alterar o JSON, a gravação falha em vez de sobrescrever. `_coleta.json` mantém os registros antigos e adiciona `huginn_python`, indexado pelo nome do item. O histórico legado não é apagado.

## O que é automático e o que precisa de fonte comprovada

A busca inicial implementada é Wikimedia Commons. Resultados são **candidatos**, nunca entregas automaticamente comprovadas. Não há pesquisa geral em Mercado Livre, identificação facial, reconhecimento de episódios ou verificação semântica por IA. Discogs continua responsabilidade da automação existente no Worker; nenhuma rota antiga foi alterada.

Uma pessoa pode conferir um candidato, informar uma fonte HTTPS direta ou aprovar um trecho YouTube pela tela. Depois, download, corte, validação, gravação e conclusão são automáticos. Também pode enviar JPG/PNG/WebP/MP4 do celular.

Para coleta sem intervenção em cada execução, o autor pode acrescentar a um item da pauta uma fonte e tempos **já conferidos**, mantendo arquivo/descricao:

```json
{
  "arquivo": "clipe-02",
  "descricao": "Descrição original preservada",
  "coleta": {
    "url": "https://www.youtube.com/watch?v=ID_DO_VIDEO",
    "tipo": "video",
    "ini": 30,
    "fim": 35,
    "audio": true,
    "confirmado": true
  }
}
```

Para imagem, `tipo: "imagem"`, URL direta e confirmado true; omitir tempos. Esse campo é autorização do autor, não resultado de busca. O robô não o insere sozinho. Mudança na descrição invalida a aprovação anterior. Não interpreta tempos ou nomes a partir de prosa.

Cortes aceitam até 180 s, segundo o Worker. Vídeos integrais maiores exigem upload ou fontes/partes explicitamente definidas; não há particionamento automático novo. O par legado Adrienne video-a/video-b é preservado. A escolha JSON de Ronaldo também. EN-02/EN-03 versos dispensados não são procurados.

Validação técnica: até 25 MiB por entrega, leitura real da imagem, limite de 25 MP, lado menor >=1000 para pessoa no ACERVO, ffprobe, decodificação ffmpeg, duração e áudio do corte, hash após releitura no R2 e listagem. Não comprova identidade, edição de disco, data, ausência de marca-d'água ou autenticidade: a confirmação humana/autor da pauta é indispensável para esses critérios. Não amplia imagens nem converte fotos em vídeo.

Fontes externas só recebem requisições sem credenciais; URLs privadas, com usuário/senha e parâmetros reconhecidos de assinatura são recusadas. Mantém proxy e TLS herdados. Para proteção adicional contra DNS rebinding, a implantação deve manter restrições de saída; a checagem DNS do módulo não substitui firewall. Nenhum token do Worker vai ao navegador ou à fonte; o Hub usa sua sessão existente.

## Rotas novas

Todas exigem a autenticação já existente. Usuários com perfis ocultos recebem 403 nesta primeira versão, evitando exposição de outros perfis.

- GET `/huginn/pendencias` e `/huginn/status`: fila e configuração persistidas.
- POST `/huginn/executar` `{}`: agenda nova conferência e execução manual.
- POST `/huginn/config` `{"ligado":true,"hora":"03:00"}`: somente dono.
- POST `/huginn/aprovar`: `{id,url,tipo,confirmado:true,ini?,fim?,audio?}`.
- POST `/huginn/enviar?id=...&confirmado=true`: arquivo bruto, máximo 25 MiB; nome/extensão inferidos e conferidos pelo servidor.

Não sobrescreve arquivos. Erros não geram ciclos infinitos: exigem revisão/nova aprovação. 202/fila de corte é espera normal; consultas distam pelo menos 20 s, normalmente um tick. Não cancela cortes de terceiros.

## Revisão e publicação posterior

1. Revisar o diff da branch huginn contra main atual. Se main avançou, integrar mudanças sem substituir app.py inteiro.
2. Executar `python -m unittest discover -s tests -v`, `python -m py_compile app.py huginn.py`.
3. Numa branch de revisão derivada de site-hub, executar `git apply --check patches/site-hub.patch` e aplicar o patch. Os caminhos internos são `site/index.html` e `site/hub-shim.js`.
4. Testar com ambiente/bucket de homologação: login, permissões, tick, busca Wikimedia, fonte aprovada, corte 202, upload, reinício e conflito ETag. A integração R2/Worker real **não foi testada nesta alteração**; não usar dados de produção para isso sem planejamento.
5. Só publicar após aprovação do proprietário. Manter desativado até Worker e Hub compatíveis estarem publicados. Então ligar “coleta às 03:00” em Material pendente.

Não há cobrança de IA. Render/R2/proxy mantêm seus custos e limites atuais. O serviço gratuito pode dormir/falhar; o tick retoma a fila, mas não é garantia de execução pontual às 03:00.
