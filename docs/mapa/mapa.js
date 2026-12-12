/* Mapa vivo do código do Saga, dentro do Escritório (2.261, 10/12/2026).
   Dados: o conector Ygg Hub (ferramentas mapa_codigo e mapa_trechos), que o worker gera a cada deploy da main.
   Sem o conector (ou antes do PR subir): a prévia em mapa.json / fontes.json, ao lado desta página.
   "Pergunte ao código": a busca escolhe os trechos e o Claude (assinatura de quem vê) explica.
   Toca na seção <section id="codigo"> e acrescenta "No código" na gaveta dos agentes. Não mexe no resto. */
{
const SRV = 'Ygg Hub';
const AREA_COR = {servidor:'#94a3b8',cortes:'#f97316',fotos:'#22d3ee',agentes:'#f2b33d',oficina:'#a78bfa',x:'#e5e7eb',redes:'#f472b6',celular:'#4ade80',encarte:'#fb7185',infra:'#60a5fa',front:'#facc15',outros:'#6b7180'};
const TIPO = {modulo:'Arquivo',classe:'Classe',funcao:'Função',rota:'Rota',agente:'Agente',fluxo:'Automação',workflow:'Workflow do GitHub',tela:'Tela do site',area:'Área'};
/* agente do Escritório -> o que ele é no código */
const FICHA = {
  thor:{ag:['Thor'],mods:['motor_claude.py','prompts_agentes.py','oficina_runner/agente.py']},
  sindri:{ag:['Sindri'],mods:['sindri.py','vigia.py','biblioteca.py']},
  huginn:{ag:['Huginn'],mods:['huginn.py','huginn_video.py','imagens_livres.py']},
  brokk:{ag:['Brokk'],mods:['oficina.py','quadros.py','oficina_runner/rodar.py','oficina_runner/ygg_corte.py']},
  kvasir:{ag:[],mods:[],rotas:['r:POST /voz','r:GET /vozes']},
  ratatosk:{ag:['Hermod'],mods:['vmosig.py','xcelular.py','celvideo.py','igconexao.py']},
  filax:{ag:[],mods:['xfila.py','xnotif.py','xconexao.py']},
  heimdall:{ag:['Heimdall'],mods:['vigia.py','encarte_radar.py']},
  mimir:{ag:['Mimir'],mods:['placar.py']},
  bragi:{ag:['Bragi'],mods:[]}, vidar:{ag:['Vidar'],mods:[]}, odin:{ag:['Odin'],mods:['gemini_odin.py']},
  saga:{ag:['Saga'],mods:['app.py','agentes.py','fluxos.py']}, arquiteto:{ag:[],mods:[],tudo:true}
};
const DO_CODIGO = {Thor:'thor',Sindri:'sindri',Huginn:'huginn',Brokk:'brokk',Hermod:'ratatosk',Heimdall:'heimdall',Mimir:'mimir',Bragi:'bragi',Vidar:'vidar',Odin:'odin',Saga:'saga'};

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const sa = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const hm = iso => { const d = new Date(iso); return isNaN(d) ? '' : d.toLocaleDateString('pt-BR',{day:'2-digit',month:'2-digit'}) + ' às ' + d.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit'}); };

let M = null, N = {}, OUT = {}, IN = {}, LIVE = false, FONTES = null, aviso = '';
let nav = {v:'mapa', n:'areas', id:null}, hist = [], ultima = null, conversa = [];

const css = document.createElement('style');
css.textContent = `
.cxm h2{font-size:26px;letter-spacing:-.02em;margin:24px 0 4px}
.cxm .sub{color:var(--mut);margin:0 0 14px;font-size:14px}
.cx-q{display:flex;gap:8px;flex-wrap:wrap}
.cx-q input{flex:1 1 240px;font:inherit;font-size:16px;color:var(--ink);background:#111319;border:1.5px solid #2a2d36;border-radius:12px;padding:12px 14px;min-height:48px}
.cx-q input:focus{outline:2px solid var(--def);outline-offset:1px}
.cx-b{all:unset;box-sizing:border-box;cursor:pointer;min-height:44px;padding:10px 16px;border-radius:12px;background:var(--saga);color:#1a1200;font-weight:700;font-size:15px;text-align:center}
.cx-b.g{background:var(--card2);color:var(--ink);border:1px solid #2a2d36;font-weight:600}
.cx-b.s{min-height:34px;padding:6px 12px;font-size:13px;border-radius:10px}
.cx-b:focus-visible,.cx-r:focus-visible,.cx-chip:focus-visible{outline:2px solid var(--def);outline-offset:2px}
.cx-sug{display:flex;flex-direction:column;gap:4px;margin-top:6px}
.cx-r{all:unset;box-sizing:border-box;cursor:pointer;display:flex;gap:10px;align-items:baseline;padding:9px 12px;border-radius:10px;background:var(--card);border:1px solid #23262f;width:100%}
.cx-r:hover{border-color:#4a4f5c}
.cx-r .k{font-size:11px;font-weight:700;color:var(--mut);flex:none;width:74px}
.cx-r .n{font-weight:700;font-size:14px;overflow-wrap:anywhere}
.cx-r .d{display:block;color:var(--mut);font-size:13px;margin-top:1px}
.cx-r .v{margin-left:auto;font-size:11.5px;color:var(--mut);white-space:nowrap;flex:none}
.cx-tabs{display:flex;gap:4px;margin:20px 0 10px;border-bottom:1px solid #2a2d36;overflow-x:auto}
.cx-tab{all:unset;cursor:pointer;padding:10px 14px;font-weight:700;font-size:14px;color:var(--mut);border-bottom:2px solid transparent;white-space:nowrap}
.cx-tab.on{color:var(--ink);border-color:var(--saga)}
.cx-fig{position:relative;height:clamp(340px,56vw,520px);background:#0e1015;border:1px solid #23262f;border-radius:16px;overflow:hidden}
.cx-fig svg{position:absolute;inset:0;width:100%;height:100%}
.cx-fig svg text{paint-order:stroke;stroke:#0e1015;stroke-width:4px;font-family:Inter,system-ui,sans-serif}
.cx-fig .ar{cursor:pointer}
.cx-fig .ar:hover circle.b{stroke-width:3}
.cx-bc{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:13px;color:var(--mut);margin:4px 0 12px}
.cx-bc button{all:unset;cursor:pointer;color:var(--def);font-weight:600}
.cx-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr));gap:10px}
.cx-card{all:unset;box-sizing:border-box;cursor:pointer;display:block;background:var(--card);border:1.5px solid #2a2d36;border-left:4px solid var(--c,#555);border-radius:12px;padding:12px 14px}
.cx-card:hover{border-color:#4a4f5c;border-left-color:var(--c)}
.cx-card h3{margin:0;font-size:15.5px;overflow-wrap:anywhere}
.cx-card p{margin:4px 0 0;color:var(--mut);font-size:13px;line-height:1.4}
.cx-card .f{display:flex;gap:10px;flex-wrap:wrap;margin-top:8px;font-size:12px;color:#b8bdc8}
.cx-bar{height:6px;border-radius:3px;background:var(--c);opacity:.7;margin-top:8px}
.cx-det{background:#111319;border:1px solid #2a2d36;border-radius:16px;padding:16px}
.cx-det h3{margin:0;font-size:20px;overflow-wrap:anywhere}
.cx-det .m{color:var(--mut);font-size:13px}
.cx-det p{margin:8px 0}
.cx-chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 12px}
.cx-chip{all:unset;cursor:pointer;box-sizing:border-box;font-size:12.5px;padding:5px 10px;border-radius:999px;background:var(--card2);border:1px solid #2f333d;overflow-wrap:anywhere}
.cx-chip:hover{border-color:#5a5f6c}
.cx-chip.ag{border-color:var(--saga);color:var(--saga)}
.cx-h{font-size:12.5px;font-weight:700;color:var(--mut);margin:14px 0 4px}
.cxm pre{background:#0a0b0f;border:1px solid #23262f;border-radius:10px;padding:10px 12px;overflow-x:auto;font:12.5px/1.5 ui-monospace,Menlo,monospace;color:#d6dae2;max-height:420px}
.cx-ans{background:#14161c;border:1.5px solid #3a3320;border-radius:16px;padding:16px;margin-top:12px}
.cx-ans .t{white-space:pre-wrap;font-size:15px;line-height:1.55}
.cx-ans code,.cx-det code{background:#22252e;border-radius:5px;padding:1px 5px;font-size:13px;overflow-wrap:anywhere}
.cx-ans details{border-top:1px solid #2a2d36;margin-top:10px;padding-top:8px}
.cx-ans summary{cursor:pointer;font-weight:700;font-size:14px;min-height:32px;display:flex;align-items:center}
.cx-flow{list-style:none;margin:8px 0 0;padding:0}
.cx-flow li{position:relative;padding:0 0 12px 34px}
.cx-flow li::before{content:attr(data-n);position:absolute;left:0;top:0;width:24px;height:24px;border-radius:50%;background:var(--saga);color:#1a1200;font-size:12px;font-weight:800;display:grid;place-items:center}
.cx-flow li::after{content:"";position:absolute;left:11px;top:26px;bottom:2px;width:2px;background:#3a3e49}
.cx-flow li:last-child::after{display:none}
.cx-msg{color:var(--mut);font-size:13px;margin-top:8px}
.cx-sp{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--saga);margin-right:8px;animation:cxp 1s infinite alternate}
@media(max-width:600px){.cx-r{flex-wrap:wrap}.cx-r>span:nth-child(2){flex:1 1 calc(100% - 90px)}.cx-r .v{flex-basis:100%;margin-left:84px;white-space:normal;overflow-wrap:anywhere}}
@keyframes cxp{from{opacity:.3}to{opacity:1}}
@media(prefers-reduced-motion:reduce){.cx-sp{animation:none}}
.cx-rt .mt{font:700 11px ui-monospace,Menlo,monospace;padding:2px 6px;border-radius:5px;background:#22252e;width:54px;text-align:center;flex:none}
.cx-ficha{margin-top:14px;border-top:1px solid #2a2d36;padding-top:12px}
.cx-ficha h3{font-size:13px;color:var(--mut);margin:0 0 6px}
`;
document.head.appendChild(css);

const sec = document.getElementById('codigo');
if (sec) {
sec.innerHTML = `<div class="pr cxm">
<h2>Por dentro do Saga</h2>
<p class="sub" id="cxSt">Carregando o mapa do código…</p>
<form class="cx-q" id="cxF" autocomplete="off"><input id="cxQ" type="search" placeholder="Pergunte ao código ou busque (ex.: como o Huginn acha as fotos?)" aria-label="Pergunte ao código"><button class="cx-b" type="submit">Perguntar</button></form>
<div class="cx-sug" id="cxSug"></div>
<div id="cxAns"></div>
<div class="cx-tabs" role="tablist"><button class="cx-tab on" data-v="mapa">Mapa</button><button class="cx-tab" data-v="rotas">Rotas</button><button class="cx-tab" data-v="mud">O que mudou</button></div>
<div id="cxB"></div></div>`;
}
const $ = id => document.getElementById(id);

function indexa() {
  N = {}; OUT = {}; IN = {};
  for (const n of M.nos) N[n.id] = n;
  for (const [a, b, t] of M.arestas) { (OUT[a] = OUT[a] || []).push([b, t]); (IN[b] = IN[b] || []).push([a, t]); }
}
const filhos = (id, t) => (OUT[id] || []).filter(x => !t || x[1] === t).map(x => N[x[0]]).filter(Boolean);
const pais = (id, t) => (IN[id] || []).filter(x => !t || x[1] === t).map(x => N[x[0]]).filter(Boolean);
const areaDe = n => n.area || 'outros';
const funcsDoMod = arq => M.nos.filter(n => (n.tipo === 'funcao' || n.tipo === 'classe') && n.arq === arq);

function status() {
  const el = $('cxSt'); if (!el || !M) return;
  const c = M.contagem || {};
  const quanto = `${c.modulo||0} arquivos, ${(c.funcao||0).toLocaleString('pt-BR')} funções, ${c.rota||0} rotas, ${c.agente||0} agentes, ${c.fluxo||0} automações e ${c.tela||0} telas do site, ligados por ${M.arestas.length.toLocaleString('pt-BR')} chamadas.`;
  el.textContent = (LIVE ? `Ao vivo pelo conector: versão ${M.no_ar || M.versao} no ar, mapa lido em ${hm(M.lido || M.gerado)}. ` :
    `Prévia do código da versão ${M.versao} (gerada em ${hm(M.gerado)}). ${aviso || 'Fica ao vivo quando o PR do mapa subir.'} `) + quanto;
}

/* ---------- busca local ---------- */
const PARE = new Set('a o e de da do das dos que como onde qual quais quando por pra para em no na nos nas um uma se os as ao isso esse essa este esta tem ter faz fazer funciona acontece com sem mais menos porque pq quem vai vem ele ela codigo saga'.split(' '));
function termos(q) { const ws = sa(q).match(/[a-z0-9_]{2,}/g) || []; const out = []; for (const w of ws) { if (PARE.has(w)) continue; out.push(w); if (w.length > 5 && w.endsWith('s')) out.push(w.slice(0, -1)); if (w.length > 6) out.push(w.slice(0, 6)); } return [...new Set(out)]; }
function buscaLocal(q, n = 8, corpo = false) {
  const ts = termos(q); if (!ts.length || !M) return [];
  const pts = [];
  for (const nd of M.nos) {
    if (nd.tipo === 'area') continue;
    const nome = sa(nd.nome), desc = sa(nd.desc), path = sa(nd.path);
    let s = 0;
    for (const w of ts) { if (nome.includes(w)) s += w.length > 3 ? 6 : 2; if (desc.includes(w)) s += 2.5; if (path.includes(w)) s += 4; }
    if (corpo && FONTES && nd.ini && (nd.tipo === 'funcao' || nd.tipo === 'classe') && FONTES[nd.arq]) {
      const txt = sa(linhas(nd.arq).slice(nd.ini - 1, Math.min(nd.fim || nd.ini, nd.ini + 400)).join('\n'));
      for (const w of ts) if (w.length > 3) { const c = txt.split(w).length - 1; if (c) s += Math.min(4, .8 + c * .4); }
      s /= 1 + Math.max(0, (nd.linhas || 0) - 120) / 400;
    }
    if (nd.tipo === 'modulo') s *= .6;
    if (s > 0) pts.push([s, nd]);
  }
  return pts.sort((a, b) => b[0] - a[0]).slice(0, n).map(x => x[1]);
}
const cacheLinhas = {};
function linhas(arq) { return cacheLinhas[arq] || (cacheLinhas[arq] = String(FONTES[arq] || '').split('\n')); }
function trechoLocal(nd, max = 120) {
  if (!FONTES || !nd.ini || !FONTES[nd.arq]) return '';
  const L = linhas(nd.arq), ini = nd.ini; let fim = Math.min(nd.fim || ini + 20, ini + max - 1);
  if (nd.tipo === 'rota') fim = Math.min(L.length, ini + 25);
  return L.slice(ini - 1, fim).map((l, k) => (ini + k) + ': ' + l).join('\n');
}
async function fontesLocais() { if (FONTES) return FONTES; const r = await fetch('fontes.json'); FONTES = await r.json(); return FONTES; }

/* código: pelo conector (ao vivo) ou pela prévia */
async function lerCodigo(ids, pergunta) {
  if (LIVE) {
    try { const r = await mcp.callTool(SRV, 'mapa_trechos', ids && ids.length ? {ids: ids.slice(0, 16)} : {pergunta}); return (r.payload && r.payload.itens) || []; }
    catch (e) { /* cai pra prévia */ }
  }
  await fontesLocais();
  const alvo = ids && ids.length ? ids.map(i => N[i]).filter(Boolean) : buscaLocal(pergunta, 14, true);
  let total = 0;
  return alvo.map(nd => { let c = trechoLocal(nd); if (total + c.length > 40000) c = c.slice(0, Math.max(0, 40000 - total)); total += c.length;
    return {id: nd.id, tipo: nd.tipo, nome: nd.nome, arq: nd.arq, ini: nd.ini, fim: nd.fim, desc: nd.desc, codigo: c, passos: nd.passos}; });
}

/* ---------- desenho ---------- */
function vai(n, id, empilha = true) { if (empilha) hist.push({...nav}); nav = {v: 'mapa', n, id}; tabs(); desenhar(); const t = $('cxB'); if (t && empilha) t.scrollIntoView({block: 'nearest', behavior: 'smooth'}); }
function abreNo(id) { const nd = N[id]; if (!nd) return; if (nd.tipo === 'area') vai('area', nd.area); else if (nd.tipo === 'modulo') vai('mod', nd.arq); else vai('no', id); }
function tabs() { document.querySelectorAll('.cx-tab').forEach(b => b.classList.toggle('on', b.dataset.v === nav.v)); }
function bc(partes) { return '<nav class="cx-bc">' + partes.map((p, i) => p[1] ? `<button data-go="${esc(p[1])}">${esc(p[0])}</button>` : `<span>${esc(p[0])}</span>`).join('<span>›</span>') + '</nav>'; }
function liga(el) {
  el.querySelectorAll('[data-go]').forEach(b => b.onclick = () => { const g = b.dataset.go; if (g === 'areas') vai('areas', null); else if (g.startsWith('area:')) vai('area', g.slice(5)); else if (g.startsWith('m:')) vai('mod', g.slice(2)); else abreNo(g); });
  el.querySelectorAll('[data-ficha]').forEach(b => b.onclick = () => { location.hash = '#' + b.dataset.ficha; });
  el.querySelectorAll('[data-perg]').forEach(b => b.onclick = () => { const q = $('cxQ'); q.value = b.dataset.perg; q.focus(); perguntar(b.dataset.perg); });
}
const chip = (nd, cls = '') => nd ? `<button class="cx-chip ${cls}" data-go="${esc(nd.id)}">${esc(nd.tipo === 'rota' ? nd.nome : nd.nome)}</button>` : '';
const row = nd => `<button class="cx-r" data-go="${esc(nd.id)}"><span class="k">${esc(TIPO[nd.tipo] || nd.tipo)}</span><span><span class="n">${esc(nd.nome)}</span>${nd.desc ? `<span class="d">${esc(nd.desc.slice(0, 140))}</span>` : ''}</span><span class="v">${nd.arq ? esc(nd.arq) + (nd.ini ? ':' + nd.ini : '') : ''}${nd.versao ? ' · 2.' + nd.versao : ''}</span></button>`;

function desenhar() {
  const B = $('cxB'); if (!B || !M) return;
  if (nav.v === 'rotas') return rotas(B);
  if (nav.v === 'mud') return mudancas(B);
  if (nav.n === 'areas') return areas(B);
  if (nav.n === 'area') return area(B, nav.id);
  if (nav.n === 'mod') return modulo(B, nav.id);
  return no(B, nav.id);
}

function contaAreas() {
  const A = {}, X = {};
  for (const n of M.nos) { if (n.tipo === 'area') continue; const a = areaDe(n); A[a] = A[a] || {f: 0, m: 0, r: 0}; if (n.tipo === 'funcao') A[a].f++; if (n.tipo === 'modulo') A[a].m++; if (n.tipo === 'rota') A[a].r++; if (n.tipo === 'tela') A[a].f++; }
  for (const [a, b, t] of M.arestas) { if (t !== 'chama' && t !== 'chama_rota' && t !== 'atende') continue; const x = N[a], y = N[b]; if (!x || !y) continue; const p = areaDe(x), q = areaDe(y); if (p === q) continue; const k = p < q ? p + '|' + q : q + '|' + p; X[k] = (X[k] || 0) + 1; }
  return {A, X};
}
let roArea = null;
function areas(B) {
  const {A, X} = contaAreas();
  const lista = M.nos.filter(n => n.tipo === 'area' && A[n.area] && (A[n.area].f || A[n.area].r));
  B.innerHTML = `<div class="cx-fig" id="cxFig"><svg role="img" aria-label="Áreas do código do Saga e as ligações entre elas"></svg></div>
  <p class="cx-msg">Cada círculo é uma área do código, do tamanho do que tem dentro. As linhas são chamadas de uma área pra outra: quanto mais grossa, mais ligadas. Toque numa área pra abrir.</p>
  <div class="cx-grid" style="margin-top:10px">${lista.map(n => `<button class="cx-card" style="--c:${AREA_COR[n.area]}" data-go="area:${esc(n.area)}"><h3>${esc(n.nome)}</h3><p>${esc(n.desc)}</p><div class="f">${n.area === 'front' ? `<span>${A[n.area].f} telas e funções que chamam o worker</span>` : `<span>${A[n.area].m} arquivos</span><span>${A[n.area].f} funções</span><span>${A[n.area].r} rotas</span>`}</div></button>`).join('')}</div>`;
  liga(B);
  const fig = $('cxFig'), s = fig.querySelector('svg');
  const draw = () => {
    const W = s.clientWidth, H = s.clientHeight; if (!W) return;
    const cx = W / 2, cy = H / 2, R = Math.min(W / 2 - 62, H / 2 - 60), mx = Math.max(...lista.map(n => A[n.area].f + A[n.area].r * 2));
    const pos = {}; lista.forEach((n, i) => { const a = -Math.PI / 2 + i * 2 * Math.PI / lista.length; pos[n.area] = [cx + R * Math.cos(a) * (W > H ? 1.18 : 1), cy + R * Math.sin(a)]; });
    const xm = Math.max(1, ...Object.values(X));
    let g = '';
    for (const [k, v] of Object.entries(X)) { const [p, q] = k.split('|'); if (!pos[p] || !pos[q]) continue; const [x1, y1] = pos[p], [x2, y2] = pos[q];
      g += `<path d="M${x1},${y1} Q${(x1 + x2) / 2 * .5 + cx * .5},${(y1 + y2) / 2 * .5 + cy * .5} ${x2},${y2}" fill="none" stroke="#5b6170" stroke-opacity="${.25 + .5 * v / xm}" stroke-width="${1 + 6 * Math.sqrt(v / xm)}"/>`; }
    for (const n of lista) { const [x, y] = pos[n.area]; g += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="${AREA_COR[n.area]}" stroke-opacity=".18" stroke-width="1"/>`; }
    g += `<circle cx="${cx}" cy="${cy}" r="${W < 520 ? 30 : 38}" fill="#1b1d24" stroke="var(--saga)" stroke-width="2.5"/><text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="var(--ink)" font-size="${W < 520 ? 14 : 17}" font-weight="800">Saga</text><text x="${cx}" y="${cy + 15}" text-anchor="middle" fill="var(--mut)" font-size="11">${esc(M.no_ar || M.versao)}</text>`;
    for (const n of lista) { const [x, y] = pos[n.area], v = A[n.area].f + A[n.area].r * 2, r = 12 + 22 * Math.sqrt(v / mx), cor = AREA_COR[n.area];
      const nome = W < 520 ? n.nome.replace(/ \(.*\)/, '').replace('Instagram, TikTok e YouTube', 'Redes').replace('Agentes e automações', 'Agentes').replace('Servidor e rotas', 'Servidor').replace('Site (app.yggsaga.com)', 'Site') : n.nome;
      const abaixo = y >= cy - 4;
      g += `<g class="ar" data-a="${esc(n.area)}" tabindex="0" role="button" aria-label="${esc(n.nome)}"><circle cx="${x}" cy="${y}" r="${r + 14}" fill="transparent"/><circle class="b" cx="${x}" cy="${y}" r="${r}" fill="${cor}" fill-opacity=".18" stroke="${cor}" stroke-width="2"/><text x="${x}" y="${y + 4}" text-anchor="middle" fill="${cor}" font-size="12" font-weight="800">${A[n.area].f}</text><text x="${x}" y="${abaixo ? y + r + 15 : y - r - 7}" text-anchor="middle" fill="var(--ink)" font-size="${W < 520 ? 11.5 : 13}" font-weight="700">${esc(nome)}</text></g>`; }
    s.innerHTML = g;
    s.querySelectorAll('.ar').forEach(e => { e.onclick = () => vai('area', e.dataset.a); e.onkeydown = ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); vai('area', e.dataset.a); } }; });
  };
  if (roArea) roArea.disconnect(); roArea = new ResizeObserver(draw); roArea.observe(s);
}

function area(B, a) {
  const an = N['area:' + a] || {nome: a, desc: ''}, cor = AREA_COR[a] || '#888';
  const mods = M.nos.filter(n => n.tipo === 'modulo' && n.area === a);
  const soltas = M.nos.filter(n => (n.tipo === 'funcao' || n.tipo === 'classe') && n.area === a && N['m:' + n.arq] && N['m:' + n.arq].area !== a);
  const rotasA = M.nos.filter(n => n.tipo === 'rota' && n.area === a);
  const outros = M.nos.filter(n => ['agente', 'fluxo', 'workflow', 'tela'].includes(n.tipo) && n.area === a);
  const mx = Math.max(1, ...mods.map(m => m.linhas || 0));
  B.innerHTML = bc([['Áreas', 'areas'], [an.nome]]) + `<p class="cx-msg" style="margin:-4px 0 12px">${esc(an.desc)}</p>
  ${mods.length ? `<div class="cx-grid">${mods.sort((x, y) => (y.linhas || 0) - (x.linhas || 0)).map(m => { const f = funcsDoMod(m.arq).length; return `<button class="cx-card" style="--c:${cor}" data-go="${esc(m.id)}"><h3>${esc(m.nome)}</h3><p>${esc((m.desc || '').slice(0, 150))}</p><div class="cx-bar" style="width:${Math.max(4, 100 * (m.linhas || 0) / mx)}%"></div><div class="f"><span>${(m.linhas || 0).toLocaleString('pt-BR')} linhas</span><span>${f} funções</span>${m.versao ? `<span>mexido na 2.${m.versao}</span>` : ''}${(m.agentes || []).map(g => `<span style="color:var(--saga)">${esc(g)}</span>`).join('')}</div></button>`; }).join('')}</div>` : ''}
  ${outros.length ? `<div class="cx-h">${a === 'front' ? 'Telas e funções do site' : 'Agentes, automações e workflows'}</div><div class="cx-sug">${outros.slice(0, 60).map(row).join('')}</div>` : ''}
  ${soltas.length ? `<div class="cx-h">Funções desta área dentro do app.py (${soltas.length})</div><div class="cx-sug">${soltas.slice(0, 40).map(row).join('')}</div>` : ''}
  ${rotasA.length ? `<div class="cx-h">Rotas (${rotasA.length})</div><div class="cx-sug cx-rt">${rotasA.map(rotaRow).join('')}</div>` : ''}`;
  liga(B);
}

function modulo(B, arq) {
  const m = N['m:' + arq]; if (!m) return vai('areas', null, false);
  const fs = funcsDoMod(arq).sort((x, y) => x.ini - y.ini);
  const ids = new Set(fs.map(f => f.id).concat(m.id));
  const sai = {}, entra = {};
  for (const f of fs) { for (const [b, t] of OUT[f.id] || []) { const y = N[b]; if (y && t === 'chama' && y.arq && y.arq !== arq) sai[y.arq] = (sai[y.arq] || 0) + 1; }
    for (const [a2, t] of IN[f.id] || []) { const x = N[a2]; if (x && (t === 'chama') && x.arq && x.arq !== arq) entra[x.arq] = (entra[x.arq] || 0) + 1; } }
  const rotasM = M.nos.filter(n => n.tipo === 'rota' && (IN[n.id] || []).some(([a2, t]) => t === 'trata' && N[a2] && N[a2].arq === arq) || n.tipo === 'rota' && (OUT[n.id] || []).some(([b, t]) => t === 'atende' && ids.has(b)));
  const ags = pais(m.id, 'usa');
  const ord = o => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 14);
  B.innerHTML = bc([['Áreas', 'areas'], [(N['area:' + m.area] || {}).nome || m.area, 'area:' + m.area], [arq]]) +
  `<div class="cx-det"><h3>${esc(arq)}</h3><div class="m">${(m.linhas || 0).toLocaleString('pt-BR')} linhas · ${fs.length} funções${m.versao ? ' · última mudança marcada: 2.' + m.versao : ''}</div><p>${esc(m.desc)}</p>
  ${ags.length ? `<div class="cx-h">Agentes que vivem aqui</div><div class="cx-chips">${ags.map(g => chip(g, 'ag')).join('')}</div>` : ''}
  ${ord(sai).length ? `<div class="cx-h">Chama</div><div class="cx-chips">${ord(sai).map(([a2, n]) => `<button class="cx-chip" data-go="m:${esc(a2)}">${esc(a2)} · ${n}</button>`).join('')}</div>` : ''}
  ${ord(entra).length ? `<div class="cx-h">É chamado por</div><div class="cx-chips">${ord(entra).map(([a2, n]) => `<button class="cx-chip" data-go="m:${esc(a2)}">${esc(a2)} · ${n}</button>`).join('')}</div>` : ''}
  <button class="cx-b g s" data-perg="${esc('O que o ' + arq + ' faz e com quem ele conversa?')}">Perguntar sobre este arquivo</button></div>
  ${rotasM.length ? `<div class="cx-h">Rotas que passam por aqui (${rotasM.length})</div><div class="cx-sug cx-rt">${rotasM.slice(0, 40).map(rotaRow).join('')}</div>` : ''}
  <div class="cx-h">Funções (${fs.length})</div><input id="cxFF" type="search" placeholder="Filtrar funções" style="font:inherit;font-size:16px;width:100%;color:var(--ink);background:#111319;border:1px solid #2a2d36;border-radius:10px;padding:9px 12px;margin-bottom:6px"><div class="cx-sug" id="cxFL"></div>`;
  const pinta = f => { const q = sa(f); $('cxFL').innerHTML = fs.filter(x => !q || sa(x.nome + ' ' + x.desc).includes(q)).slice(0, 150).map(row).join(''); liga($('cxFL')); };
  $('cxFF').oninput = e => pinta(e.target.value); pinta('');
  liga(B);
}

function no(B, id) {
  const nd = N[id]; if (!nd) return vai('areas', null, false);
  const chamaL = filhos(id, 'chama'), porL = pais(id, 'chama');
  const rts = nd.tipo === 'rota' ? [] : pais(id, 'atende').concat(filhos(id, 'trata'));
  const atende = nd.tipo === 'rota' ? filhos(id, 'atende') : [];
  const quemTrata = nd.tipo === 'rota' ? pais(id, 'trata') : [];
  const telas = nd.tipo === 'rota' ? pais(id, 'chama_rota') : filhos(id, 'chama_rota');
  const usa = filhos(id, 'usa'), fluxos = pais(id, 'passo'), passoAg = filhos(id, 'passo');
  const caminho = [['Áreas', 'areas'], [(N['area:' + areaDe(nd)] || {}).nome || areaDe(nd), 'area:' + areaDe(nd)]];
  if (nd.arq && N['m:' + nd.arq]) caminho.push([nd.arq, 'm:' + nd.arq]);
  caminho.push([nd.nome]);
  const fk = nd.tipo === 'agente' ? DO_CODIGO[nd.nome] : null;
  const lst = (t, arr) => arr.length ? `<div class="cx-h">${t} (${arr.length})</div><div class="cx-chips">${arr.slice(0, 40).map(x => chip(x, x.tipo === 'agente' ? 'ag' : '')).join('')}</div>` : '';
  B.innerHTML = bc(caminho) + `<div class="cx-det"><div class="m">${esc(TIPO[nd.tipo] || nd.tipo)}${nd.arq ? ' · ' + esc(nd.arq) + (nd.ini ? ', linha ' + nd.ini + (nd.fim && nd.fim !== nd.ini ? ' a ' + nd.fim : '') : '') : ''}${nd.versao ? ' · mexida na 2.' + nd.versao : ''}</div>
  <h3>${esc(nd.nome)}</h3>${nd.desc ? `<p>${esc(nd.desc)}</p>` : ''}
  ${fk && A_ESC()[fk] ? `<button class="cx-b g s" data-ficha="${esc(fk)}">Abrir a ficha no organograma</button>` : ''}
  ${nd.passos ? `<div class="cx-h">Passos</div><ol class="cx-flow">${nd.passos.filter(p => p.tipo !== 'ramo' || p.texto).map((p, i) => `<li data-n="${i + 1}" style="margin-left:${Math.min(3, p.nivel) * 14}px"><b>${esc(p.agente || p.tipo)}</b> ${esc(p.texto)}</li>`).join('')}</ol>` : ''}
  ${lst('Quem trata no código', quemTrata)}${lst('Faz o trabalho', atende)}${lst('Telas do site que chamam', telas)}${lst('Rotas', rts)}
  ${lst('Chama', chamaL)}${lst('É chamada por', porL)}${lst('Arquivos onde trabalha', usa)}${lst('Automações em que aparece', fluxos)}${lst('Agentes nos passos', passoAg)}
  <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">${nd.ini ? `<button class="cx-b g s" id="cxVer">Ver o código</button>` : ''}<button class="cx-b g s" data-perg="${esc('Como funciona ' + (nd.tipo === 'rota' ? 'a rota ' : '') + nd.nome + (nd.arq ? ' (' + nd.arq + ')' : '') + ' e o que ela aciona?')}">Perguntar sobre isso</button></div>
  <div id="cxCod"></div></div>`;
  liga(B);
  const ver = $('cxVer'); if (ver) ver.onclick = async () => { ver.disabled = true; $('cxCod').innerHTML = '<p class="cx-msg"><span class="cx-sp"></span>Lendo o código…</p>';
    try { const it = (await lerCodigo([id]))[0] || {}; $('cxCod').innerHTML = `<pre>${esc(it.codigo || 'Sem código pra mostrar.')}</pre>`; } catch (e) { $('cxCod').innerHTML = `<p class="cx-msg">Não consegui ler o código agora (${esc(e.message || e.code || e)}).</p>`; } ver.disabled = false; };
}
const A_ESC = () => { try { return JSON.parse(document.getElementById('dados').textContent).agentes || {}; } catch (e) { return {}; } };

const rotaRow = n => `<button class="cx-r" data-go="${esc(n.id)}"><span class="mt">${esc(n.metodo)}</span><span><span class="n">${esc(n.path)}</span>${n.desc ? `<span class="d">${esc(n.desc.slice(0, 150))}</span>` : ''}</span></button>`;
function rotas(B) {
  const todas = M.nos.filter(n => n.tipo === 'rota').sort((a, b) => a.path.localeCompare(b.path));
  B.innerHTML = `<p class="cx-msg" style="margin:0 0 8px">As ${todas.length} portas do worker: o site, os agentes e o conector chamam por aqui.</p><input id="cxRF" type="search" placeholder="Filtrar rotas (ex.: sindri, POST, fotos)" style="font:inherit;font-size:16px;width:100%;color:var(--ink);background:#111319;border:1px solid #2a2d36;border-radius:10px;padding:9px 12px;margin-bottom:8px"><div id="cxRL"></div>`;
  const pinta = q => { q = sa(q); const f = todas.filter(n => !q || sa(n.nome + ' ' + n.desc).includes(q)); const grupos = {};
    f.forEach(n => (grupos[areaDe(n)] = grupos[areaDe(n)] || []).push(n));
    $('cxRL').innerHTML = Object.entries(grupos).map(([a, l]) => `<div class="cx-h" style="color:${AREA_COR[a]}">${esc((N['area:' + a] || {}).nome || a)} (${l.length})</div><div class="cx-sug cx-rt">${l.map(rotaRow).join('')}</div>`).join('') || '<p class="cx-msg">Nenhuma rota com isso.</p>'; liga($('cxRL')); };
  $('cxRF').oninput = e => pinta(e.target.value); pinta('');
}
function noDaLinha(arq, ln) { let best = null; for (const n of M.nos) if (n.arq === arq && n.ini && n.ini <= ln && (n.fim || n.ini) >= ln && (n.tipo === 'funcao' || n.tipo === 'classe')) if (!best || (n.fim - n.ini) < (best.fim - best.ini)) best = n; return best || N['m:' + arq]; }
function mudancas(B) {
  const vs = (M.mudancas || []).slice(0, 25);
  B.innerHTML = `<p class="cx-msg" style="margin:0 0 8px">O que cada versão mexeu, pelas notas deixadas no próprio código. Toque numa nota pra ver a função.</p>` + vs.map(v => `<div class="pf" style="margin-bottom:10px"><h3>${esc(v.versao)}${v.titulo ? ' · ' + esc(v.titulo) : ''}</h3><p class="q">${v.arquivos.length} arquivo${v.arquivos.length > 1 ? 's' : ''}: ${esc(v.arquivos.slice(0, 6).join(', '))}${v.data ? ' · ' + esc(hm(v.data)) : ''}</p><div class="cx-sug">${v.notas.map(t => { const nd = noDaLinha(t.arq, t.linha); return `<button class="cx-r" data-go="${esc(nd ? nd.id : 'm:' + t.arq)}"><span class="k">${esc(t.arq.split('/').pop())}</span><span><span class="d" style="color:var(--ink)">${esc(t.texto)}</span></span><span class="v">${nd && nd.tipo !== 'modulo' ? esc(nd.nome) : 'linha ' + t.linha}</span></button>`; }).join('')}</div></div>`).join('');
  liga(B);
}

/* ---------- busca e pergunta ---------- */
let mcp = null, sample = null;
function sugere() {
  const q = $('cxQ').value, box = $('cxSug');
  if (!q.trim() || !M) { box.innerHTML = ''; return; }
  const r = buscaLocal(q, 6);
  box.innerHTML = r.map(row).join(''); liga(box);
}
function md(t) { return esc(t).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>'); }
function json(txt) { const s = String(txt || ''); const i = s.indexOf('{'), j = s.lastIndexOf('}'); if (i < 0 || j <= i) return null; try { return JSON.parse(s.slice(i, j + 1)); } catch (e) { return null; } }
let ctrl = null;
async function perguntar(q) {
  q = String(q || '').trim(); const box = $('cxAns'); if (!q || !box) return;
  $('cxSug').innerHTML = '';
  if (!sample) { try { sample = await window.claude?.use?.('sample'); } catch (e) { sample = null; } }
  if (!sample) { box.innerHTML = '<div class="cx-ans"><p class="t">A pergunta usa o Claude e só funciona com o Escritório aberto no Claude. A busca e o mapa abaixo funcionam aqui.</p></div>'; return; }
  if (ctrl) ctrl.abort(); ctrl = new AbortController();
  const passo = t => { box.innerHTML = `<div class="cx-ans"><p class="cx-msg" style="margin:0"><span class="cx-sp"></span>${esc(t)}</p></div>`; };
  passo('Procurando no código…');
  let ctx = [];
  try { ctx = await lerCodigo(null, q + ' ' + conversa.filter(m => m.role === 'user').slice(-2).map(m => m.content.split('\n').pop()).join(' ')); } catch (e) { ctx = []; }
  const lidos = new Set(ctx.map(c => c.id));
  const bloco = c => `### [${c.id}] ${c.tipo} ${c.nome} (${c.arq || ''}${c.ini ? ':' + c.ini : ''})\n${c.desc || ''}${c.passos ? '\n' + c.passos.map(p => '  '.repeat(p.nivel) + '- [' + p.tipo + '] ' + (p.agente || '') + ' ' + p.texto).join('\n') : ''}${c.codigo ? '\n```\n' + c.codigo + '\n```' : ''}`;
  const regras = `Você explica o código do Ygg Saga (worker em Python no Render, site app.yggsaga.com, oficina de vídeo no GitHub Actions, agentes com nomes nórdicos) pro Leandro, dono do produto, que não programa. Fale do que o código FAZ, em português do Brasil, frases curtas, sem travessão. Nomes de função e arquivo entre crases quando ajudam.
Use só o código que veio aqui ou que você ler com as ferramentas. Se não achar, diga que não achou e o que buscar. Nunca invente rota, função, horário ou regra.
Ferramentas: buscar(texto) lista nós do mapa por nome; ler_codigo(ids) traz o código de até 8 nós. Use no máximo 3 chamadas.
No fim responda SÓ com um JSON assim: {"resposta":"até ~12 linhas, pode ter lista curta","arquivos":["ids dos nós que importam, do mais importante pro menos"],"fluxo":[{"id":"id do nó","texto":"o que acontece nesse passo"}],"trechos":[{"id":"id","motivo":"por que vale ver"}]}. fluxo é o caminho em ordem (de onde parte, por onde passa, onde termina). Até 4 trechos. Copie os ids exatamente como vêm entre colchetes.`;
  const msg = `${regras}\n\nMapa: ${JSON.stringify(M.contagem)}. Áreas: ${M.nos.filter(n => n.tipo === 'area').map(n => n.nome).join(', ')}.\n\nTrechos que a busca escolheu:\n\n${ctx.map(bloco).join('\n\n').slice(0, 42000)}\n\nPergunta: ${q}`;
  const input = conversa.slice(-4).concat([{role: 'user', content: msg}]);
  const tools = [
    {name: 'buscar', description: 'Lista até 12 nós do mapa cujo nome, descrição ou rota batem com o texto (id, tipo, nome, arquivo, descrição).', inputSchema: {type: 'object', properties: {texto: {type: 'string'}}, required: ['texto']},
     execute: ({texto}) => { passo('Buscando “' + String(texto).slice(0, 40) + '”…'); return buscaLocal(texto, 12).map(n => ({id: n.id, tipo: n.tipo, nome: n.nome, arq: n.arq, ini: n.ini, desc: (n.desc || '').slice(0, 160)})); }},
    {name: 'ler_codigo', description: 'Traz o código (com número de linha) de até 8 nós do mapa, pelos ids.', inputSchema: {type: 'object', properties: {ids: {type: 'array', items: {type: 'string'}}}, required: ['ids']},
     execute: async ({ids}) => { ids = (ids || []).map(i => String(i).replace(/^\[|\]$/g, '')).slice(0, 8); passo('Lendo ' + ids.map(i => (N[i] || {}).nome || i).slice(0, 3).join(', ') + '…'); const r = await lerCodigo(ids); r.forEach(x => lidos.add(x.id)); return r.map(x => ({id: x.id, nome: x.nome, arq: x.arq, ini: x.ini, codigo: String(x.codigo || '').slice(0, 9000)})); }}
  ];
  let out;
  try {
    out = await sample(input, {tools, signal: ctrl.signal, modelTier: 'default', cache: false, onText: ({text}) => { if (text && !text.trim().startsWith('{')) passo('Escrevendo…'); }});
  } catch (e) {
    if (e && e.code === 'not_granted') { box.innerHTML = '<div class="cx-ans"><p class="t">O Claude não foi liberado pra esta página. A busca e o mapa continuam funcionando.</p></div>'; return; }
    if (e && e.code === 'rate_limited') { box.innerHTML = '<div class="cx-ans"><p class="t">Muitas perguntas seguidas. Espere um pouco e pergunte de novo.</p></div>'; return; }
    if (e && e.name === 'AbortError') return;
    box.innerHTML = `<div class="cx-ans"><p class="t">Não consegui responder agora (${esc(e && (e.message || e.code) || 'erro')}).</p></div>`; return;
  }
  const r = json(out && out.text) || {resposta: (out && out.text) || 'Sem resposta.', arquivos: [], fluxo: [], trechos: []};
  const limpa = i => String(i || '').replace(/^\[|\]$/g, '').trim();
  const arqs = [...new Set((r.arquivos || []).map(limpa))].filter(i => N[i]);
  const fluxo = (r.fluxo || []).map(p => ({id: limpa(p.id), texto: String(p.texto || '')})).filter(p => N[p.id]).slice(0, 12);
  const trechos = (r.trechos || []).map(t => ({id: limpa(t.id), motivo: String(t.motivo || '')})).filter(t => N[t.id]).slice(0, 4);
  conversa.push({role: 'user', content: 'Pergunta anterior: ' + q}, {role: 'assistant', content: String(r.resposta || '').slice(0, 1500)});
  conversa = conversa.slice(-6);
  ultima = {q, r, arqs, fluxo, trechos};
  box.innerHTML = `<div class="cx-ans"><div class="t">${md(r.resposta || '')}</div>
  ${arqs.length ? `<details open><summary>Arquivos relacionados (${arqs.length})</summary><div class="cx-sug">${arqs.map(i => row(N[i])).join('')}</div></details>` : ''}
  ${fluxo.length ? `<details open><summary>Fluxo completo (${fluxo.length} passos)</summary><ol class="cx-flow">${fluxo.map((p, i) => `<li data-n="${i + 1}"><button class="cx-chip" data-go="${esc(p.id)}">${esc(N[p.id].nome)}</button><div class="cx-msg" style="margin-top:4px;color:#cfd3dc">${md(p.texto)}</div></li>`).join('')}</ol></details>` : ''}
  ${trechos.length ? `<details><summary>Trechos de código (${trechos.length})</summary><div id="cxTr"><p class="cx-msg">Abra pra carregar.</p></div></details>` : ''}
  <p class="cx-msg">Respondido pelo Claude com ${lidos.size} trechos do código${LIVE ? ' ao vivo' : ' da prévia'}. Confira no código antes de decidir algo importante.</p></div>`;
  liga(box);
  const det = box.querySelector('#cxTr')?.parentElement;
  if (det) det.addEventListener('toggle', async () => { if (!det.open || det.dataset.ok) return; det.dataset.ok = 1;
    try { const it = await lerCodigo(trechos.map(t => t.id)); $('cxTr').innerHTML = trechos.map(t => { const c = it.find(x => x.id === t.id) || {}; return `<div class="cx-h"><button class="cx-chip" data-go="${esc(t.id)}">${esc(N[t.id].nome)}</button> ${esc(t.motivo)}</div><pre>${esc(String(c.codigo || '').split('\n').slice(0, 60).join('\n'))}</pre>`; }).join(''); liga($('cxTr')); }
    catch (e) { $('cxTr').innerHTML = '<p class="cx-msg">Não consegui ler o código agora.</p>'; } });
}

/* ---------- "No código" na gaveta do agente ---------- */
function fichaCodigo() {
  const dw = document.getElementById('dw'); if (!dw || !M || dw.querySelector('#fN') || dw.querySelector('.cx-ficha')) return;
  const k = location.hash.slice(1), f = FICHA[k]; if (!f || !dw.classList.contains('on')) return;
  const db = dw.querySelector('.db'); if (!db) return;
  const itens = [];
  for (const g of f.ag) if (N['ag:' + g]) itens.push(N['ag:' + g]);
  for (const m of f.mods) if (N['m:' + m]) itens.push(N['m:' + m]);
  for (const r of f.rotas || []) if (N[r]) itens.push(N[r]);
  if (f.ag[0] && N['ag:' + f.ag[0]]) for (const fl of pais('ag:' + f.ag[0], 'passo')) itens.push(fl);
  const el = document.createElement('div'); el.className = 'cx-ficha cxm';
  if (f.tudo) el.innerHTML = `<h3>No código</h3><p class="cx-msg" style="margin:0 0 8px">Cuida do código inteiro: ${M.contagem.modulo} arquivos e ${M.contagem.funcao} funções.</p><button class="cx-b g s" data-abre="areas">Abrir o mapa do código</button>`;
  else if (itens.length) el.innerHTML = `<h3>No código${LIVE ? ' (ao vivo)' : ''}</h3><div class="cx-chips">${[...new Set(itens)].map(n => `<button class="cx-chip ${n.tipo === 'agente' ? 'ag' : ''}" data-abre="${esc(n.id)}">${esc(n.tipo === 'modulo' ? n.nome + ' · ' + funcsDoMod(n.arq).length + ' funções' : n.tipo === 'fluxo' ? 'Automação: ' + n.nome : n.nome)}</button>`).join('')}</div>`;
  else return;
  db.appendChild(el);
  el.querySelectorAll('[data-abre]').forEach(b => b.onclick = () => { const id = b.dataset.abre; dw.querySelector('.x')?.click(); nav.v = 'mapa'; if (id === 'areas') vai('areas', null); else abreNo(id); setTimeout(() => $('cxB')?.scrollIntoView({behavior: 'smooth', block: 'start'}), 80); });
}

/* ---------- carga ---------- */
function pronto() { indexa(); status(); desenhar(); fichaCodigo(); }
async function ao_vivo() {
  try { mcp = await window.claude?.use?.('mcp'); } catch (e) { mcp = null; }
  if (!mcp) { aviso = 'Pra ficar ao vivo, abra o Escritório no Claude com o conector Ygg Hub.'; status(); return; }
  try {
    const p0 = (await mcp.callTool(SRV, 'mapa_codigo', {parte: 0})).payload;
    if (!p0 || !p0.gzip_base64) throw {code: 'tool_error', message: 'resposta sem mapa'};
    const partes = [p0.gzip_base64];
    for (let i = 1; i < (p0.partes || 1); i++) partes.push((await mcp.callTool(SRV, 'mapa_codigo', {parte: i})).payload.gzip_base64);
    const bin = Uint8Array.from(atob(partes.join('')), c => c.charCodeAt(0));
    const txt = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream('gzip'))).text();
    M = JSON.parse(txt); LIVE = true; FONTES = null; for (const k in cacheLinhas) delete cacheLinhas[k]; pronto();
  } catch (e) {
    const c = e && e.code;
    aviso = c === 'needs_reauth' ? 'O conector Ygg Hub pediu login de novo: reconecte em Configurações › Conectores.' :
      c === 'server_not_connected' ? 'Falta o conector Ygg Hub nesta conta (Configurações › Conectores).' :
      c === 'not_in_manifest' || c === 'approval_required' ? 'O conector não foi liberado pra esta página.' :
      'O conector ainda não tem o mapa: fica ao vivo quando o PR do mapa subir.';
    status();
  }
}
async function inicia() {
  if (!sec) return;
  try { const r = await fetch('mapa.json'); M = await r.json(); pronto(); }
  catch (e) { const s = $('cxSt'); if (s) s.textContent = 'Não consegui carregar a prévia do mapa.'; }
  ao_vivo();
}
if (sec) {
  $('cxF').onsubmit = e => { e.preventDefault(); perguntar($('cxQ').value); };
  $('cxQ').oninput = sugere;
  document.querySelectorAll('.cx-tab').forEach(b => b.onclick = () => { nav = {v: b.dataset.v, n: nav.n, id: nav.id}; tabs(); desenhar(); });
  const dw = document.getElementById('dw');
  if (dw) new MutationObserver(() => fichaCodigo()).observe(dw, {childList: true, attributes: true, attributeFilter: ['class']});
  inicia();
}
}
