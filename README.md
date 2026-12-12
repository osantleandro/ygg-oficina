# ygg-oficina

Máquinas de montagem de vídeo do Ygg Saga (GitHub Actions). O worker do Saga dispara `agente.yml` (rodada do Thor/Brokk)
e `oficina.yml` (render de corte) aqui, com `GH_REPO=osantleandro/ygg-oficina` no Render.

- Nenhuma chave fica neste repo: cada trabalho busca a ficha no worker com a chave do trabalho (mascarada no log).
- `oficina_runner/` e `docs/` são uma cópia; a cada rodada o passo "Código atualizado do Saga" baixa a versão da main do worker.
- Se este repo recusar o disparo, o worker volta a usar os workflows do repo do worker.
