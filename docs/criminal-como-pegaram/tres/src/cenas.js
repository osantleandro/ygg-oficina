import * as THREE from 'three';
import { makeHuman } from './human.js';
import { glowSprite, rippleOverlay } from './props.js';
import { materials } from './materials.js';
import { kf, lerp, smooth, easeOut, easeInOut, range, V, cam, place, shake } from './anim.js';

// Perfil Criminal · Como pegaram · MOLDE 3D (criminal-como-pegaram-3d-v1).
// Biblioteca de cenas do teste aprovado pelo Leandro em 11/12/2026 (Nº 01, caso Scheffer), com os textos por fora.
// Cada cena do dados.json escolhe um TIPO daqui e só preenche os campos dele. Ninguém desenha cena nova no pedido.

// ---------------- helpers ----------------
const M = () => materials();
const std = (color, rough = 0.8, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: rough, ...extra });
const basic = (color, extra = {}) => new THREE.MeshBasicMaterial({ color, toneMapped: false, ...extra });
function box(w, h, d, mat, pos = [0, 0, 0], rot = [0, 0, 0]) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(...pos); m.rotation.set(...rot); m.castShadow = m.receiveShadow = true; return m;
}
function cyl(r0, r1, h, mat, pos = [0, 0, 0], seg = 20) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r0, r1, h, seg), mat);
  m.position.set(...pos); m.castShadow = m.receiveShadow = true; return m;
}
function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
function canvasTex(w, h, draw, opts = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  if (opts.repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...opts.repeat); }
  return t;
}
const esc = (s) => String(s ?? '').replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
const setLoc = (s) => { const e = document.getElementById('loc'); const h = esc(s).replace(/\n/g, '<br>'); if (e && e.dataset.s !== h) { e.dataset.s = h; e.innerHTML = h; } };
// nome de quem aparece (investigador, preso): faixa 2D no topo, sempre inteira na tela
export function setTag(l1 = '', l2 = '', a = 0) {
  const e = document.getElementById('tag'); if (!e) return;
  const h = l1 ? `${esc(up(l1))}<br><span>${esc(up(l2))}</span>` : '';
  if (e.dataset.h !== h) { e.dataset.h = h; e.innerHTML = h; }
  const o = Math.max(0, Math.min(1, a)).toFixed(3); if (e.style.opacity !== o) e.style.opacity = o;
}
const up = (s) => String(s ?? '').toUpperCase();
// texto que cabe na largura: diminui a fonte até caber
function fit(g, txt, max, px, weight = 'bold', fam = '"Mono", monospace') {
  let s = px; g.font = `${weight} ${s}px ${fam}`;
  while (s > 10 && g.measureText(txt).width > max) { s -= 1; g.font = `${weight} ${s}px ${fam}`; }
  return s;
}

// época: roupa e chapéu dos bonecos (antiga = até ~1950; moderna = depois)
let EPOCA = 'antiga';
export function setEpoca(e) { EPOCA = e === 'moderna' ? 'moderna' : 'antiga'; }
const civil = (color, extra = {}) => makeHuman('suit', { hat: EPOCA === 'antiga' ? 'bowler' : null, color, ...extra });
const detetive = () => makeHuman('suit', { hat: EPOCA === 'antiga' ? 'bowler' : null, color: 0x2b2e36 });
const policial = () => makeHuman('suit', { hat: 'kepi', color: 0x1b2440 });

// digital (redemoinho vermelho em fundo transparente)
const _prints = {};
function printTex(seed = 1, color = '#e0262f') {
  const k = seed + color; if (_prints[k]) return _prints[k];
  return (_prints[k] = canvasTex(256, 320, (g, w, h) => {
    const r = rng(seed * 97 + 3);
    g.strokeStyle = color; g.lineCap = 'round';
    const cx = w / 2 + (r() - 0.5) * 20, cy = h / 2 + 10 + (r() - 0.5) * 20;
    for (let i = 1; i < 19; i++) {
      g.lineWidth = 4.2; g.beginPath();
      const start = r() * 0.6, end = Math.PI * 2 - r() * 0.5;
      for (let a = start; a < end; a += 0.05) {
        const rr = i * 6.2 * (1 + 0.06 * Math.sin(a * 3 + i * 0.7 + seed));
        const x = cx + Math.cos(a) * rr * 0.82, y = cy + Math.sin(a) * rr * (1.05 + 0.15 * (a > Math.PI ? 1 : 0));
        a === start ? g.moveTo(x, y) : g.lineTo(x, y);
      }
      g.stroke();
    }
    g.globalCompositeOperation = 'destination-in';
    const grd = g.createRadialGradient(cx, cy, 60, cx, cy, 125);
    grd.addColorStop(0, 'rgba(0,0,0,1)'); grd.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grd; g.fillRect(0, 0, w, h);
  }));
}
function printPlane(seed, w = 0.06) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, w * 1.25), basic(0xffffff, { map: printTex(seed), transparent: true, depthWrite: false, opacity: 0 }));
  m.renderOrder = 6; return m;
}
function glassPane(w = 0.5, h = 0.36) {
  const g = new THREE.Group();
  const pane = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.006), new THREE.MeshPhysicalMaterial({ color: 0x9fc3e6, roughness: 0.05, metalness: 0, transparent: true, opacity: 0.22, clearcoat: 1, depthWrite: false }));
  g.add(pane);
  const e = new THREE.LineSegments(new THREE.EdgesGeometry(pane.geometry), new THREE.LineBasicMaterial({ color: 0xbcd6f2, transparent: true, opacity: 0.85 }));
  g.add(e);
  const prints = [];
  for (let i = 0; i < 4; i++) {
    const p = printPlane(i + 1, w * 0.16);
    p.position.set((i - 1.5) * w * 0.2, (i === 0 || i === 3 ? -0.02 : 0.015) * h / 0.36, 0.005);
    p.rotation.z = (i - 1.5) * -0.12; g.add(p); prints.push(p);
  }
  g.userData.prints = prints; g.userData.pane = pane;
  return g;
}
// documento (papel com linhas) e celular: mesmos 4 pontos de marca do vidro
function docPane(w = 0.5, h = 0.36) {
  const g = new THREE.Group();
  const tex = canvasTex(512, 368, (c, W, H) => { c.fillStyle = '#e9e0cc'; c.fillRect(0, 0, W, H); c.fillStyle = '#3b3328'; for (let i = 0; i < 9; i++) c.fillRect(40, 50 + i * 32, 260 + (i * 53) % 160, 6); });
  const paper = new THREE.Mesh(new THREE.BoxGeometry(w, h, 0.004), [std(0xd8cfba), std(0xd8cfba), std(0xd8cfba), std(0xd8cfba), std(0xffffff, 0.9, { map: tex }), std(0xd8cfba)]);
  g.add(paper);
  const prints = [];
  for (let i = 0; i < 4; i++) { const p = printPlane(i + 1, w * 0.16); p.position.set((i - 1.5) * w * 0.2, -h * 0.25, 0.004); g.add(p); prints.push(p); }
  g.userData.prints = prints; g.userData.pane = paper; return g;
}
function phonePane(w = 0.5, h = 0.36) {
  const g = new THREE.Group();
  const s = Math.min(w, h) / 0.36;
  const body = box(0.2 * s, 0.38 * s, 0.02 * s, std(0x0b0c10, 0.3, { metalness: 0.5 })); g.add(body);
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.18 * s, 0.34 * s), basic(0x1d3d66)); scr.position.z = 0.011 * s; g.add(scr);
  const prints = [];
  for (let i = 0; i < 4; i++) { const p = printPlane(i + 1, 0.06 * s); p.position.set(((i % 2) - 0.5) * 0.08 * s, (Math.floor(i / 2) - 0.5) * 0.12 * s, 0.013 * s); g.add(p); prints.push(p); }
  g.userData.prints = prints; g.userData.pane = body; return g;
}
const OBJETOS = { vidro: glassPane, documento: docPane, celular: phonePane };
const objeto = (tipo, w, h) => (OBJETOS[tipo] || glassPane)(w, h);

// ficha (cartão de arquivo) com 4 campos, nome, "SEM FOTO" e 4 caixas de digital
function cardTex(p, name = '', match = false) {
  const titulo = up(p.titulo || 'FICHA'), campos = (p.campos || ['ALTURA', 'BRAÇO', 'PÉ', 'ORELHA']).slice(0, 4).map(up);
  const caixas = (p.caixas || ['POL', 'IND', 'MÉD', 'ANE']).slice(0, 4).map(up);
  return canvasTex(640, 400, (g, w, h) => {
    g.fillStyle = '#e9e0cc'; g.fillRect(0, 0, w, h);
    g.strokeStyle = '#3b3328'; g.lineWidth = 3; g.strokeRect(10, 10, w - 20, h - 20);
    g.fillStyle = '#2a241c'; fit(g, titulo, 420, 26); g.fillText(titulo, 30, 52);
    g.font = '20px "Mono", monospace';
    campos.forEach((l, i) => { fit(g, l, 115, 20, ''); g.fillText(l, 30, 100 + i * 34); g.fillRect(150, 94 + i * 34, 180, 2); });
    if (name) { fit(g, up(name), 420, 22); g.fillText(up(name), 30, 250); }
    g.strokeRect(470, 40, 140, 170); g.font = '18px "Mono", monospace'; g.fillText('SEM FOTO', 492, 132);
    for (let i = 0; i < 4; i++) { g.strokeStyle = match ? '#c41d25' : '#3b3328'; g.lineWidth = match ? 4 : 2; g.strokeRect(330 + i * 72, 280, 64, 90); }
    g.fillStyle = '#2a241c'; g.font = '12px "Mono", monospace';
    caixas.forEach((l, i) => g.fillText(l, 344 + i * 72, 388));
    for (let i = 0; i < 4; i++) { const im = printTex(match ? i + 1 : i + 11, '#2a241c').image; g.globalAlpha = 0.85; g.drawImage(im, 334 + i * 72, 284, 56, 70); g.globalAlpha = 1; }
  });
}
function card(p, name, match) {
  const e = std(0xd8cfba);
  const m = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.2, 0.002), [e, e, e, e, std(0xffffff, 0.9, { map: cardTex(p, name, match) }), e]);
  m.castShadow = m.receiveShadow = true; return m;
}
const cobble = () => canvasTex(512, 512, (g, w, h) => {
  g.fillStyle = '#101219'; g.fillRect(0, 0, w, h);
  const r = rng(5);
  for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) {
    const v = 22 + r() * 16; g.fillStyle = `rgb(${v},${v + 2},${v + 8})`;
    g.beginPath(); g.roundRect(x * 32 + (y % 2) * 16 + 2, y * 32 + 2, 28, 28, 7); g.fill();
  }
}, { repeat: [14, 14] });
const planks = () => canvasTex(512, 512, (g, w, h) => {
  const r = rng(8);
  for (let i = 0; i < 8; i++) { const v = 34 + r() * 14; g.fillStyle = `rgb(${v + 10},${v},${v - 8})`; g.fillRect(0, i * 64, w, 62); g.fillStyle = '#0d0a08'; g.fillRect(0, i * 64 + 62, w, 2); }
}, { repeat: [8, 8] });
function windowsTex(seed, cols = 4, rows = 5) {
  return canvasTex(256, 320, (g, w, h) => {
    const r = rng(seed);
    g.fillStyle = '#0c0f16'; g.fillRect(0, 0, w, h);
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
      const lit = r() < 0.35;
      g.fillStyle = lit ? `rgb(255,${170 + r() * 40},${90 + r() * 30})` : '#1b2130';
      g.fillRect(18 + x * (w - 30) / cols, 20 + y * (h - 30) / rows, (w - 30) / cols - 18, (h - 30) / rows - 22);
    }
  });
}
function building(x, z, w, h, d, seed) {
  const tex = windowsTex(seed);
  const side = std(0x161a24, 0.9);
  const front = new THREE.MeshStandardMaterial({ color: 0x8890a0, map: tex, emissiveMap: tex, emissive: 0xffffff, emissiveIntensity: 0.9, roughness: 0.9 });
  const mats = x < 0 ? [front, side, side, side, side, side] : [side, front, side, side, side, side];
  const m = new THREE.Mesh(new THREE.BoxGeometry(d, h, w + 0.8), mats);
  m.position.set(x, h / 2, z); m.receiveShadow = true; return m;
}
function lamp(scene, x, z, h = 3.2, inten = 4) {
  scene.add(cyl(0.03, 0.045, h, std(0x0b0c10, 0.5, { metalness: 0.6 }), [x, h / 2, z], 10));
  scene.add(box(0.18, 0.22, 0.18, std(0x101216, 0.5), [x, h + 0.08, z]));
  const gl = glowSprite(0xffb46b, 1.1); gl.position.set(x, h + 0.05, z); gl.material.opacity = 0.9; scene.add(gl);
  const L = new THREE.PointLight(0xffb066, inten, 9, 1.6); L.position.set(x, h - 0.1, z); scene.add(L);
  return { gl, L };
}
const STAND = { lSh: [0.05, 0, 0.16], rSh: [0.05, 0, -0.16], lEl: [-0.25, 0, 0], rEl: [-0.25, 0, 0], lHip: [0, 0, 0.07], rHip: [0, 0, -0.07], lAn: [0, 0, -0.07], rAn: [0, 0, 0.07] };
function stand(h, t, extra = {}) {
  const p = { ...STAND, ...extra };
  p.chest = [Math.sin(t * 1.6) * 0.012 + (extra.chest?.[0] || 0), extra.chest?.[1] || 0, extra.chest?.[2] || 0];
  h.setPose(p);
}
function walk(h, ph, extra = {}) {
  const s = Math.sin(ph), c = Math.cos(ph);
  h.setPose({
    lHip: [-s * 0.42, 0, 0.04], rHip: [s * 0.42, 0, -0.04],
    lKn: [Math.max(0, c) * 0.55 + 0.05, 0, 0], rKn: [Math.max(0, -c) * 0.55 + 0.05, 0, 0],
    lSh: [s * 0.35, 0, 0.12], rSh: [-s * 0.35, 0, -0.12], lEl: [-0.35, 0, 0], rEl: [-0.35, 0, 0],
    chest: [0.04, s * 0.05, 0], drop: -Math.abs(c) * 0.02, ...extra,
  });
}
function street(scene, n, x, seedBase, zStart = 2) {
  const r = rng(seedBase);
  for (let i = 0; i < n; i++) {
    scene.add(building(-x, zStart - i * 3.4, 2.4, 6 + r() * 4, 3.2, seedBase + i));
    scene.add(building(x, zStart - i * 3.4, 2.4, 6 + r() * 4, 3.2, seedBase + 40 + i));
  }
}

// ============ cidade_noite: rua à noite, postes, passantes ============
function cidade_noite({ makeStage }, p) {
  const scene = makeStage({ floorMap: cobble(), floor: 0x8a8f9c, fog: 0.07, sun: 0.4, shadowSize: 6 });
  street(scene, 7, 3.2, 10);
  const lamps = [lamp(scene, -1.6, 0.5), lamp(scene, 1.6, -3), lamp(scene, -1.6, -7), lamp(scene, 1.6, -11)];
  const walkers = [];
  for (let i = 0; i < 3; i++) { const h = civil(0x1d2027); scene.add(h.root); walkers.push(h); }
  const c = cam(40), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      walkers.forEach((h, i) => {
        const fwd = i % 2 === 1;
        const z = fwd ? -9 + t * 0.9 : -4 - i * 1.5 - t * 0.6;
        h.root.position.set(fwd ? 0.9 : -0.8 + i * 0.1, 0, z); h.root.rotation.y = fwd ? 0 : Math.PI;
        walk(h, t * 4.2 + i * 1.3);
      });
      lamps.forEach((l, i) => { l.gl.material.opacity = 0.8 * (0.85 + 0.15 * Math.sin(t * 13 + i * 5) * Math.sin(t * 3.1 + i)); });
      const k = easeInOut(range(t, 0, D));
      const sh = shake(t, 0.6, 2);
      place(c, [sh[0], lerp(4.2, 1.7, k), lerp(6.5, 2.2, k)], [0, lerp(1.0, 1.3, k), -8]);
      return { bloom: 0.9, exposure: 1.15 };
    },
  };
}

// cômodo do crime: cadeira, armário (com o objeto da pista), gavetas e papéis no chão
function office(scene, objTipo) {
  const wallM = std(0x1a1f2a, 0.95);
  scene.add(box(6, 3.2, 0.1, wallM, [0, 1.6, -2]));
  scene.add(box(0.1, 3.2, 6, wallM, [-2.4, 1.6, 0.5]));
  const ch = new THREE.Group();
  const leather = std(0x5a1518, 0.45), steel = M().steelDark;
  ch.add(cyl(0.22, 0.28, 0.08, steel, [0, 0.04, 0]));
  ch.add(cyl(0.06, 0.06, 0.4, steel, [0, 0.25, 0]));
  ch.add(box(0.55, 0.12, 0.6, leather, [0, 0.5, 0]));
  ch.add(box(0.55, 0.75, 0.12, leather, [0, 0.9, -0.35], [-0.35, 0, 0]));
  ch.add(box(0.28, 0.16, 0.1, leather, [0, 1.35, -0.5], [-0.35, 0, 0]));
  ch.add(box(0.08, 0.06, 0.55, leather, [-0.3, 0.68, 0.0])); ch.add(box(0.08, 0.06, 0.55, leather, [0.3, 0.68, 0.0]));
  ch.position.set(0.4, 0, -0.6); ch.rotation.y = -0.4; scene.add(ch);
  const cab = new THREE.Group();
  const wood = M().woodDark;
  cab.add(box(0.9, 1.7, 0.4, wood, [0, 0.85, 0]));
  for (let i = 0; i < 3; i++) cab.add(box(0.8, 0.02, 0.36, wood, [0, 0.95 + i * 0.25, 0.02]));
  const gp = objeto(objTipo, 0.42, 0.7); gp.position.set(-0.2, 1.25, 0.215); cab.add(gp);
  cab.position.set(-1.6, 0, -1.6); cab.rotation.y = 0.5; scene.add(cab);
  const drawers = [];
  for (let i = 0; i < 4; i++) { const d = box(0.4, 0.12, 0.35, wood); scene.add(d); drawers.push(d); }
  drawers[0].position.set(-0.9, 0.06, -0.2); drawers[0].rotation.set(0, 0.7, 0.0);
  drawers[1].position.set(-0.5, 0.1, 0.5); drawers[1].rotation.set(0.9, 0.3, 1.2);
  drawers[2].position.set(1.3, 0.06, 0.3); drawers[2].rotation.set(0, -0.4, 0);
  drawers[3].position.set(0.9, 0.12, 1.1); drawers[3].rotation.set(-1.2, 0.5, 0.2);
  const r = rng(4); const pm = std(0xcfc6b0, 0.95, { side: THREE.DoubleSide });
  for (let i = 0; i < 26; i++) { const pp = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.22), pm); pp.rotation.set(-Math.PI / 2, 0, r() * 6); pp.position.set((r() - 0.5) * 3.2, 0.004 + i * 0.0004, (r() - 0.3) * 2.4); pp.receiveShadow = true; scene.add(pp); }
  scene.add(box(0.4, 0.02, 0.25, M().steel, [1.1, 0.02, -0.2], [0.1, 0.6, 0.05]));
  const moon = new THREE.SpotLight(0x8fb0ff, 22, 12, 0.5, 0.6, 1.2); moon.position.set(2.5, 4, 2.5); moon.target.position.set(-0.2, 0, -0.2); moon.castShadow = true; moon.shadow.mapSize.set(1024, 1024);
  scene.add(moon, moon.target);
  const warm = new THREE.PointLight(0xffa860, 3.5, 6, 1.5); warm.position.set(1.8, 2.2, -1.5); scene.add(warm);
  return { cab, gp, chair: ch };
}
// boneco caído, sem rosto, sem sangue (só quando a cena pede vitima: true)
function victim(scene) {
  const v = makeHuman('suit', { color: 0x2a2c33, shirtColor: 0xcfc8b8 });
  v.root.rotation.set(-Math.PI / 2, 0, 0.0); v.root.position.set(-0.2, 0.14, 1.05);
  v.setPose({ lSh: [0.2, 0, 0.9], rSh: [-0.3, 0, -1.2], lEl: [-0.5, 0, 0], rEl: [-0.2, 0, 0], lHip: [0, 0, 0.18], rHip: [0.2, 0, -0.1], rKn: [0.5, 0, 0], neck: [0, 0.5, 0] });
  scene.add(v.root);
  return v;
}

// ============ local_crime: o cômodo revirado visto de cima ============
function local_crime({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x9a8a78, fog: 0.04, sun: 0.25, shadowSize: 3 });
  office(scene, p.objeto); if (p.vitima) victim(scene);
  const c = cam(38), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      const a = lerp(0.3, -0.25, easeInOut(range(t, 0, D)));
      const R = lerp(2.6, 2.1, easeOut(range(t, 0, D)));
      place(c, [-0.2 + Math.sin(a) * R * 0.5, lerp(4.4, 3.6, smooth(t / D)), 1.0 + Math.cos(a) * R * 0.5], [-0.2, 0, 0.6], a * 0.4);
      return { exposure: 1.25, bloom: 0.6 };
    },
  };
}

// ============ detetive_chega: o investigador entra e olha a sala ============
function detetive_chega({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x9a8a78, fog: 0.04, sun: 0.25, shadowSize: 3 });
  office(scene, p.objeto); if (p.vitima) victim(scene);
  const det = detetive(); scene.add(det.root);
  const c = cam(34), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      const wk = range(t, 0, 2.2);
      det.root.position.set(1.4 - wk * 0.6, 0, 2.2 - wk * 1.0);
      det.root.rotation.y = lerp(-2.6, -2.2, wk) + (t > 2.4 ? kf(t, [[2.4, 0], [3.0, 0.7], [3.8, 0.3]]) : 0);
      if (t < 2.2) walk(det, t * 4.6);
      else stand(det, t, { neck: [0.35, kf(t, [[2.2, 0], [2.9, 0.4], [3.6, -0.3]]), 0], head: [0.1, 0, 0], rSh: [-0.6, 0, -0.3], rEl: [-1.6, 0, 0] });
      const k = easeInOut(range(t, 0, D));
      const sh = shake(t, 1, 5);
      place(c, [lerp(-1.4, -1.0, k) + sh[0], lerp(1.5, 1.7, k) + sh[1], lerp(4.8, 4.4, k)], [lerp(0.3, 0.5, k), 0.85, 0.6]);
      return { dof: { focus: 2.6, aperture: 0.0015, maxblur: 0.006 }, exposure: 1.4, bloom: 0.5 };
    },
  };
}

// ============ impasse: corredor escuro, investigador de costas, interrogações ============
function impasse({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x8a7a6a, fog: 0.09, sun: 0.15, shadowSize: 4 });
  const wallM = std(0x171b25, 0.95);
  scene.add(box(0.1, 3, 10, wallM, [-0.9, 1.5, -3])); scene.add(box(0.1, 3, 10, wallM, [0.9, 1.5, -3]));
  scene.add(box(1.9, 0.1, 10, wallM, [0, 3, -3]));
  for (let i = 0; i < 4; i++) for (const s of [-1, 1]) scene.add(box(0.05, 2.0, 0.8, M().woodDark, [s * 0.86, 1.0, -1 - i * 2.2]));
  const bulbs = [];
  for (let i = 0; i < 3; i++) { const L = new THREE.PointLight(0xffb070, 2.2, 4, 1.6); L.position.set(0, 2.6, -1 - i * 3); scene.add(L); const g = glowSprite(0xffb46b, 0.4); g.position.copy(L.position); scene.add(g); bulbs.push([L, g]); }
  const det = detetive(); scene.add(det.root);
  const qTex = canvasTex(128, 128, (g) => { g.fillStyle = '#e0262f'; g.font = 'bold 110px "Cap", sans-serif'; g.textAlign = 'center'; g.fillText('?', 64, 104); });
  const qs = [];
  for (let i = 0; i < 3; i++) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: qTex, transparent: true, depthWrite: false, toneMapped: false })); s.scale.setScalar(0.35); s.position.set((i - 1) * 0.45, 1.5, -2.5 - i * 1.6); scene.add(s); qs.push(s); }
  const c = cam(36), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      det.root.position.set(0, 0, 1.2); det.root.rotation.y = Math.PI;
      stand(det, t, { neck: [0.05, kf(t, [[0, 0.5], [1.4, -0.5], [2.8, 0.45], [4.2, 0]]), 0] });
      qs.forEach((q, i) => { const a = range(t, 1.2 + i * 0.7, 1.6 + i * 0.7); q.material.opacity = a * (1 - range(t, D - 1.4, D - 0.4)); q.position.y = 1.5 + Math.sin(t * 2 + i) * 0.04; });
      bulbs.forEach(([L, g], i) => { const f = i === 1 && t > 2.5 && t < 2.9 ? 0.2 : 1; L.intensity = 2.2 * f; g.material.opacity = f; });
      const k = easeInOut(range(t, 0, D));
      place(c, [0.25, 1.65, lerp(2.9, 2.4, k)], [0, 1.4, -6]);
      return { dof: { focus: 1.4, aperture: 0.0015, maxblur: 0.006 }, exposure: 1.25, bloom: 0.8 };
    },
  };
}

// ============ pista: a lanterna acha o objeto e as marcas aparecem ============
function pista({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x9a8a78, fog: 0.04, sun: 0.25, shadowSize: 3 });
  const { gp } = office(scene, p.objeto);
  if (p.vitima) victim(scene);
  const torch = new THREE.SpotLight(0xfff0d8, 0, 4, 0.25, 0.5, 1); scene.add(torch, torch.target);
  const c = cam(30);
  const marcas = p.marcas !== false;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      scene.updateMatrixWorld(true);
      const P = gp.localToWorld(V(0, 0, 0));
      const N = gp.localToWorld(V(0, 0, 1)).sub(P).normalize();
      const k = easeInOut(range(t, 0, 3.5));
      const d = lerp(2.4, 1.05, k);
      const side = V(N.z, 0, -N.x);
      const sh = shake(t, 0.7, 9);
      place(c, [P.x + N.x * d + side.x * lerp(0.6, 0.08, k) + sh[0], P.y + lerp(0.2, 0.0, k) + sh[1], P.z + N.z * d + side.z * lerp(0.6, 0.08, k)], [P.x, P.y, P.z]);
      torch.position.copy(P).addScaledVector(N, 1.2).add(V(0.2, 0.3, 0)); torch.target.position.copy(P); torch.intensity = 2.5 * range(t, 1.2, 2.2);
      gp.userData.prints.forEach((pr, i) => { pr.material.opacity = marcas ? easeOut(range(t, 2.0 + i * 0.25, 2.5 + i * 0.25)) : 0; pr.scale.setScalar(1 + 0.25 * (1 - easeOut(range(t, 2.0 + i * 0.25, 2.6 + i * 0.25)))); });
      return { dof: { focus: d, aperture: 0.003, maxblur: 0.008 }, exposure: 1.15, bloom: 0.8 };
    },
  };
}

// ============ multidao: a cidade inteira vista de cima, um ponto vermelho pula de pessoa em pessoa ============
function multidao({ makeStage }, p) {
  const scene = makeStage({ floorMap: cobble(), floor: 0x8a8f9c, fog: 0.035, sun: 0.5, shadowSize: 8 });
  street(scene, 9, 4.5, 50, 4);
  lamp(scene, -2.6, 1); lamp(scene, 2.6, -3); lamp(scene, -2.6, -8); lamp(scene, 2.6, -13);
  const r = rng(12);
  const crowd = [];
  const cols = [0x1d2027, 0x2b2e36, 0x33302b, 0x26232a, 0x1f2a33];
  for (let i = 0; i < 16; i++) {
    const h = makeHuman('suit', { hat: EPOCA === 'antiga' && r() < 0.6 ? 'bowler' : null, color: cols[i % 5] });
    h.z0 = 2 - r() * 18; h.x0 = (r() - 0.5) * 6; h.dir = r() < 0.5 ? 1 : -1; h.ph = r() * 6; h.sp = 0.6 + r() * 0.5;
    h.root.rotation.y = h.dir > 0 ? 0 : Math.PI;
    scene.add(h.root); crowd.push(h);
  }
  const hl = glowSprite(0xe0262f, 0.9); scene.add(hl);
  const c = cam(42), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      crowd.forEach(h => { h.root.position.set(h.x0, 0, h.z0 + h.dir * t * h.sp); walk(h, t * 4.2 * h.sp + h.ph); });
      const k = easeInOut(range(t, 0, D));
      place(c, [lerp(0.5, 0, k), lerp(2.0, 9.5, k), lerp(4.5, 9.0, k)], [0, 0.6, lerp(-2, -5, k)]);
      // o ponto vermelho numa pessoa colada na lente virava um clarão branco de 1 quadro (teste de 11/12):
      // quem está perto da câmera some e o ponto só pula entre quem está longe dela
      crowd.forEach(h => { h.root.visible = h.root.position.z < c.position.z - 1.5; });
      const longe = crowd.filter(h => h.root.position.distanceTo(c.position) > 3.5);
      const tgt = longe.length ? longe[Math.floor(t / 0.7) % longe.length] : null;
      if (tgt) hl.position.copy(tgt.root.position).add(V(0, 1.95, 0));
      hl.material.opacity = tgt ? 0.6 : 0;
      return { exposure: 1.2, bloom: 0.9 };
    },
  };
}

function desk(scene) {
  const wood = M().woodDark;
  const d = new THREE.Group();
  d.add(box(1.6, 0.06, 0.8, wood, [0, 0.76, 0]));
  d.add(box(0.5, 0.72, 0.75, wood, [-0.52, 0.37, 0])); d.add(box(0.5, 0.72, 0.75, wood, [0.52, 0.37, 0]));
  const lampG = new THREE.Group();
  lampG.add(cyl(0.07, 0.09, 0.02, M().copper, [0, 0.0, 0])); lampG.add(cyl(0.012, 0.012, 0.3, M().copper, [0, 0.15, 0]));
  const shade = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.13, 0.1, 24, 1, true, 0, Math.PI), new THREE.MeshStandardMaterial({ color: 0x1f6b3a, roughness: 0.3, side: THREE.DoubleSide, emissive: 0x0c3a1a, emissiveIntensity: 0.6 }));
  shade.rotation.z = Math.PI / 2; shade.rotation.y = Math.PI / 2; shade.position.set(0, 0.32, 0.06); lampG.add(shade);
  lampG.position.set(0.55, 0.79, -0.15); d.add(lampG);
  const L = new THREE.SpotLight(0xffc07a, 14, 3, 0.9, 0.6, 1.2); L.position.set(0.55, 1.1, -0.05); L.target.position.set(0.1, 0.79, 0.1); L.castShadow = true; L.shadow.mapSize.set(1024, 1024);
  d.add(L, L.target);
  const glow = glowSprite(0xffc07a, 0.35); glow.position.set(0.55, 1.08, -0.06); d.add(glow);
  const cm = std(0xd8cfba, 0.95);
  for (let s = 0; s < 3; s++) for (let i = 0; i < 14; i++) d.add(box(0.32, 0.004, 0.2, cm, [-0.6 + s * 0.02, 0.795 + i * 0.005, -0.25 + s * 0.005], [0, (i % 3) * 0.03, 0]));
  scene.add(d);
  return d;
}
const investigador = (barba) => makeHuman('suit', { color: 0x1e2128, beard: barba !== false, beardColor: 0x241912 });
const SEATED = { lHip: [-1.45, 0, 0.05], rHip: [-1.45, 0, -0.05], lKn: [1.45, 0, 0], rKn: [1.45, 0, 0] };

// ============ investigador: quem vai resolver, na mesa, com a pista na frente e o nome no ar ============
function investigador_mesa({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x6a5a4a, fog: 0.08, sun: 0.1, shadowSize: 3, hemiI: 0.2 });
  scene.add(box(8, 4, 0.1, std(0x161a22, 0.95), [0, 2, -1.4]));
  for (let i = 0; i < 5; i++) for (let j = 0; j < 4; j++) scene.add(box(0.5, 0.4, 0.3, M().woodDark, [-1.6 + i * 0.75, 0.4 + j * 0.5, -1.2]));
  desk(scene);
  const b = investigador(p.barba); b.root.position.set(0.0, -0.36, -0.6); scene.add(b.root);
  const gp = objeto(p.objeto, 0.36, 0.26); gp.rotation.x = -Math.PI / 2 + 0.25; gp.position.set(0.0, 0.84, 0.12); scene.add(gp);
  gp.userData.prints.forEach(pr => pr.material.opacity = p.marcas === false ? 0 : 0.9);
  const c = cam(36), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      b.setPose({ ...SEATED, lSh: [-0.7, 0, 0.15], rSh: [-0.75, 0, -0.15], lEl: [-0.9, 0, 0], rEl: [-0.9, 0, 0], chest: [0.15, 0, 0], neck: [0.35 + Math.sin(t) * 0.02, 0, 0], head: [0.1, 0, 0] });
      setTag(p.nome, p.cargo, range(t, 1.0, 1.6) * (1 - range(t, D - 0.5, D - 0.1)));
      const a = lerp(0.55, -0.35, easeInOut(range(t, 0, D)));
      place(c, [Math.sin(a) * 2.0, lerp(1.6, 1.3, smooth(t / D)), 0.2 + Math.cos(a) * 2.0], [0, 0.95, -0.2]);
      return { dof: { focus: 2.0, aperture: 0.002, maxblur: 0.008 }, exposure: 1.4, bloom: 0.9 };
    },
  };
}

// ============ arquivo: corredor de gavetas; uma gaveta sai ============
function arquivo({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x5a4a3a, fog: 0.12, sun: 0.1, shadowSize: 5, hemiI: 0.25 });
  const wood = M().woodDark;
  const dTex = canvasTex(128, 96, (g) => { g.fillStyle = '#4a3527'; g.fillRect(0, 0, 128, 96); g.strokeStyle = '#1a120c'; g.lineWidth = 4; g.strokeRect(4, 4, 120, 88); g.fillStyle = '#d8cfba'; g.fillRect(40, 30, 48, 20); g.fillStyle = '#8b6a3b'; g.fillRect(56, 62, 16, 8); });
  const dM = std(0xffffff, 0.8, { map: dTex });
  const dG = new THREE.PlaneGeometry(0.3, 0.28);
  for (const s of [-1, 1]) for (let i = 0; i < 8; i++) {
    scene.add(box(0.5, 2.6, 1.0, wood, [s * 1.1, 1.3, -i * 1.05]));
    for (let r = 0; r < 7; r++) for (let q = 0; q < 3; q++) { const d = new THREE.Mesh(dG, dM); d.position.set(s * 0.845, 0.3 + r * 0.33, -i * 1.05 - 0.31 + q * 0.31); d.rotation.y = -s * Math.PI / 2; scene.add(d); }
  }
  const out = box(0.3, 0.28, 0.6, wood, [-0.75, 1.3, -2.1]); scene.add(out);
  for (let i = 0; i < 3; i++) { const L = new THREE.PointLight(0xffb070, 2.5, 4.5, 1.5); L.position.set(0, 2.5, -i * 2.8); scene.add(L); const g = glowSprite(0xffb46b, 0.35); g.position.copy(L.position); scene.add(g); }
  const c = cam(38), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      out.position.x = lerp(-0.84, -0.6, easeOut(range(t, 1.5, 2.3)));
      const k = easeInOut(range(t, 0, D));
      place(c, [0.1, lerp(1.2, 1.5, k), lerp(1.6, -0.6, k)], [-0.2, 1.2, -6]);
      return { exposure: 1.35, bloom: 0.8 };
    },
  };
}

// ============ medidas: um homem de braços abertos e até 4 medidas em vermelho (técnica no corpo) ============
function label(txt) {
  const tex = canvasTex(256, 64, (g) => { g.fillStyle = '#e0262f'; fit(g, up(txt), 245, 36); g.fillText(up(txt), 6, 44); });
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, toneMapped: false })); s.scale.set(0.36, 0.09, 1); return s;
}
function medidas({ makeStage }, p) {
  const scene = makeStage({ floor: 0x15171d, fog: 0.05, sun: 0.6, shadowSize: 3, hemiI: 0.3 });
  scene.add(box(6, 4, 0.1, std(0x1b1f29, 0.95), [0, 2, -0.8]));
  const rodTex = canvasTex(32, 512, (g) => { g.fillStyle = '#d8cfba'; g.fillRect(0, 0, 32, 512); g.fillStyle = '#2a241c'; for (let i = 0; i < 64; i++) g.fillRect(0, i * 8, i % 5 ? 10 : 22, 2); });
  scene.add(box(0.06, 2.1, 0.02, std(0xffffff, 0.8, { map: rodTex }), [-0.45, 1.05, -0.7]));
  const man = makeHuman('suit', { color: 0x30343d, shirtColor: 0xcfc8b8 }); man.root.position.set(0, 0, -0.35); scene.add(man.root);
  const red = basic(0xe0262f);
  const rot = (p.rotulos || ['ALTURA', 'BRAÇO', 'PÉ', 'ORELHA']).slice(0, 4);
  const ks = ['altura', 'braco', 'pe', 'orelha'].slice(0, rot.length);
  const all = {
    altura: box(0.012, 1.78, 0.012, red, [-0.36, 0.89, -0.2]),
    braco: box(1.32, 0.012, 0.012, red, [0, 1.36, -0.05]),
    pe: box(0.012, 0.012, 0.3, red, [0.3, 0.02, -0.2]),
    orelha: box(0.012, 0.07, 0.012, red, [0.11, 1.63, -0.3]),
  };
  const pos = { altura: [-0.62, 1.7, -0.1], braco: [0.5, 1.46, 0], pe: [0.42, 0.12, 0], orelha: [-0.3, 1.74, -0.2] };
  const lines = {}, labels = {};
  ks.forEach((k, i) => { lines[k] = all[k]; labels[k] = label(rot[i]); labels[k].position.set(...pos[k]); lines[k].castShadow = false; scene.add(lines[k], labels[k]); });
  const times = { altura: 0.6, braco: 2.0, pe: 2.6, orelha: 3.2 };
  const key = new THREE.SpotLight(0xffe6c0, 18, 6, 0.6, 0.5, 1); key.position.set(1, 3, 2); key.target.position.set(0, 1, -0.3); key.castShadow = true; scene.add(key, key.target);
  const c = cam(36);
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      const arms = easeInOut(range(t, 1.5, 2.0));
      stand(man, t, { lSh: [0.05, 0, lerp(0.16, 1.5, arms)], rSh: [0.05, 0, lerp(-0.16, -1.5, arms)], lEl: [lerp(-0.25, 0, arms), 0, 0], rEl: [lerp(-0.25, 0, arms), 0, 0] });
      for (const k in lines) {
        const a = Math.max(1e-3, easeOut(range(t, times[k], times[k] + 0.35)));
        const l = lines[k];
        if (k === 'altura') { l.scale.y = a; l.position.y = 0.89 * a; }
        else if (k === 'braco') l.scale.x = a;
        else if (k === 'pe') l.scale.z = a;
        else l.scale.y = a;
        labels[k].material.opacity = a;
      }
      const k2 = easeInOut(range(t, 3.0, 3.8));
      if (t < 3.0) place(c, [lerp(0.9, 0.7, t / 3), 1.1, lerp(3.4, 3.1, t / 3)], [0, 0.95, -0.3]);
      else place(c, [lerp(0.7, 0.35, k2), lerp(1.1, 1.6, k2), lerp(3.1, 1.35, k2)], [0, lerp(0.95, 1.58, k2), -0.3]);
      return { exposure: 1.3, bloom: 0.8 };
    },
  };
}

// ============ quadro: painel na parede com título e até 4 linhas (banco de dados, árvore, número, lista) ============
function quadro({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x4a3e34, fog: 0.06, sun: 0.1, shadowSize: 3, hemiI: 0.2 });
  scene.add(box(8, 4, 0.1, std(0x141821, 0.95), [0, 2, -1.2]));
  const linhas = (p.linhas || []).slice(0, 4).map(up), titulo = up(p.titulo || '');
  const n = linhas.length;
  const layers = [];
  const mk = (draw) => { const t = canvasTex(1024, 640, draw); const m = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 1.0), basic(0xffffff, { map: t, transparent: true, opacity: 0, depthWrite: false })); m.position.set(0, 1.55, -1.13); m.renderOrder = 5; scene.add(m); layers.push(m); return m; };
  scene.add(box(1.72, 1.12, 0.04, std(0x0b0d12, 0.4, { metalness: 0.3 }), [0, 1.55, -1.16]));
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 1.0), basic(0x0a1522)); scr.position.set(0, 1.55, -1.135); scene.add(scr);
  mk((g, w) => { g.fillStyle = '#9fd4ff'; fit(g, titulo, w - 120, 56); g.fillText(titulo, 60, 110); g.fillStyle = 'rgba(159,212,255,.35)'; g.fillRect(60, 140, w - 120, 3); });
  linhas.forEach((l, i) => mk((g, w) => { const big = n === 1; g.fillStyle = i === n - 1 ? '#e0262f' : '#dfe5ee'; fit(g, l, w - 120, big ? 120 : 52); g.fillText(l, 60, big ? 360 : 230 + i * 100); }));
  const glow = new THREE.PointLight(0x5c9be0, 3, 4, 1.4); glow.position.set(0, 1.5, -0.4); scene.add(glow);
  const det = detetive(); det.root.position.set(-0.55, 0, 0.5); det.root.rotation.y = Math.PI * 0.92; scene.add(det.root);
  const c = cam(36), D = p.dur;
  const passo = Math.max(0.5, (D - 1.2) / Math.max(1, n + 1));
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      layers.forEach((m, i) => { m.material.opacity = easeOut(range(t, 0.3 + i * passo, 0.7 + i * passo)); });
      stand(det, t, { neck: [0.1, 0.1, 0] });
      const k = easeInOut(range(t, 0, D));
      place(c, [lerp(0.6, 0.15, k), lerp(1.45, 1.55, k), lerp(2.6, 1.9, k)], [0, 1.5, -1.1]);
      return { exposure: 1.2, bloom: 0.9 };
    },
  };
}

// ============ ficha: close na ficha do arquivo; moldura vermelha nas 4 caixas ============
function ficha({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x6a5a4a, fog: 0.02, sun: 0.1, shadowSize: 1.5, hemiI: 0.25 });
  scene.add(box(2.4, 0.06, 1.4, M().woodDark, [0, 0.76, 0]));
  const cd = card(p, '', false); cd.rotation.x = -Math.PI / 2; cd.position.set(0, 0.795, 0); scene.add(cd);
  const L = new THREE.SpotLight(0xffd9a0, 4, 3, 0.7, 0.5, 1); L.position.set(0.3, 1.8, 0.2); L.target.position.set(0, 0.8, 0); L.castShadow = true; scene.add(L, L.target);
  const fx = ((330 + 610) / 2 / 640 - 0.5) * 0.32, fz = ((280 + 370) / 2 / 400 - 0.5) * 0.2;
  const frame = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(0.15, 0.052)), new THREE.LineBasicMaterial({ color: 0xe0262f, transparent: true, opacity: 0 }));
  frame.rotation.x = -Math.PI / 2; frame.position.set(fx, 0.798, fz); scene.add(frame);
  const c = cam(30);
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      const k = easeInOut(range(t, 0.4, 3.5));
      place(c, [lerp(0, fx, k), lerp(1.45, 1.02, k), lerp(0.25, fz + 0.1, k)], [lerp(0, fx, k), 0.79, lerp(0, fz, k)]);
      frame.material.opacity = range(t, 2.0, 2.6);
      return { exposure: 0.95, bloom: 0.4 };
    },
  };
}

// ============ confronto: as 4 marcas da ficha ligadas por linhas às 4 marcas do objeto ============
function confronto({ makeStage }, p) {
  const scene = makeStage({ floor: 0x101218, fog: 0.03, sun: 0.2, shadowSize: 2, hemiI: 0.2 });
  const S = 2.2;
  const cd = card(p, '', true); cd.position.set(0, 1.25, 0); cd.scale.setScalar(S); scene.add(cd);
  const key = new THREE.SpotLight(0xfff0d8, 10, 4, 0.6, 0.5, 1); key.position.set(0.2, 2, 1.6); key.target.position.set(0, 1.0, 0); scene.add(key, key.target);
  const gp = objeto(p.objeto, 0.6, 0.36); gp.position.set(0, 0.62, 0); scene.add(gp);
  const cardPrints = [];
  for (let i = 0; i < 4; i++) {
    const px = ((362 + i * 72) / 640 - 0.5) * 0.32 * S, py = (0.5 - 325 / 400) * 0.2 * S;
    const pr = printPlane(i + 1, 0.075); pr.position.set(px, 1.25 + py, 0.004); scene.add(pr); cardPrints.push(pr);
  }
  const ms = [0, 0.8, 1.6, 2.5];
  const links = [];
  for (let i = 0; i < 4; i++) { const l = box(0.005, 1, 0.005, basic(0xe0262f, { transparent: true, opacity: 0 })); l.castShadow = false; scene.add(l); links.push(l); }
  const c = cam(34);
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      scene.updateMatrixWorld(true);
      cardPrints.forEach((pr, i) => { const a = easeOut(range(t, ms[i], ms[i] + 0.4)); pr.material.opacity = a; pr.scale.setScalar(1 + 0.4 * (1 - a)); });
      gp.userData.prints.forEach((pr, i) => { pr.material.opacity = easeOut(range(t, 3.5 + i * 0.2, 3.9 + i * 0.2)); });
      links.forEach((l, i) => {
        const a = cardPrints[i].getWorldPosition(V()), b = gp.userData.prints[i].getWorldPosition(V());
        const k = easeOut(range(t, 4.4 + i * 0.15, 5.0 + i * 0.15));
        const e = a.clone().lerp(b, Math.max(k, 1e-3));
        l.position.copy(a).add(e).multiplyScalar(0.5); l.scale.y = Math.max(1e-3, a.distanceTo(e));
        l.quaternion.setFromUnitVectors(V(0, 1, 0), b.clone().sub(a).normalize());
        l.material.opacity = k > 0 ? 0.9 : 0;
      });
      const k = easeInOut(range(t, 0, 3.2)), k2 = easeInOut(range(t, 3.2, 5));
      place(c, [lerp(0.3, 0.1, k), lerp(1.1, 0.95, k2), lerp(0.85, 1.75, k2)], [lerp(0.25, 0.05, k), lerp(1.12, 0.95, k2), 0]);
      return { exposure: 1.3, bloom: 1.1 };
    },
  };
}

// ============ busca: ficha por ficha, o relógio correndo ============
function busca({ makeStage }, p) {
  const scene = makeStage({ floorMap: planks(), floor: 0x6a5a4a, fog: 0.06, sun: 0.1, shadowSize: 3, hemiI: 0.2 });
  scene.add(box(8, 4, 0.1, std(0x161a22, 0.95), [0, 2, -1.4]));
  desk(scene);
  const b = investigador(p.barba); b.root.position.set(0.0, -0.36, -0.6); scene.add(b.root);
  const cards = []; for (let i = 0; i < 10; i++) { const cd = card(p, '', false); scene.add(cd); cards.push(cd); }
  const clk = new THREE.Group(); clk.position.set(-0.9, 2.3, -1.33); scene.add(clk);
  clk.add(new THREE.Mesh(new THREE.CircleGeometry(0.28, 40), std(0xd8cfba, 0.7)));
  const hp = new THREE.Group(), mp = new THREE.Group();
  hp.add(box(0.02, 0.14, 0.01, basic(0x111111), [0, 0.07, 0.01])); mp.add(box(0.012, 0.22, 0.01, basic(0xe0262f), [0, 0.11, 0.015]));
  clk.add(hp, mp);
  const c = cam(36), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      b.setPose({ ...SEATED, lSh: [-0.7, 0, 0.15], rSh: [-0.9 + Math.sin(t * 9) * 0.15, 0, -0.3], lEl: [-0.9, 0, 0], rEl: [-0.7, 0, 0], chest: [0.2, 0, 0], neck: [0.45, 0, 0] });
      const sp = 1.4 + t * 0.9;
      cards.forEach((cd, i) => {
        const u = ((t * sp + i / cards.length) % 1);
        cd.position.set(lerp(-0.55, 0.15, u), 0.86 + Math.sin(u * Math.PI) * 0.25, lerp(-0.2, 0.05, u));
        cd.rotation.set(-Math.PI / 2, 0, 0); cd.rotateY(u * Math.PI); cd.visible = t > i * 0.08;
      });
      mp.rotation.z = -t * 6; hp.rotation.z = -t * 0.5;
      const k = easeInOut(range(t, 0, D));
      place(c, [lerp(-0.6, 0.3, k), 1.7, lerp(1.6, 1.2, k)], [0, 0.95, -0.2]);
      return { exposure: 1.05, bloom: 0.6 };
    },
  };
}

// ============ positivo: a ficha com o nome e o carimbo ============
function positivo({ makeStage }, p) {
  const scene = makeStage({ floor: 0x0d0f14, fog: 0.02, sun: 0.2, shadowSize: 2, hemiI: 0.2 });
  const S = 2.4;
  const cd = card(p, p.nome || '', true); cd.position.set(0, 1.2, 0); cd.scale.setScalar(S); scene.add(cd);
  const flat = new THREE.Mesh(new THREE.PlaneGeometry(0.32 * S, 0.2 * S), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false })); flat.position.set(0, 1.2, 0.004); scene.add(flat);
  const rip = rippleOverlay(flat); rip.material.uniforms.uRings.value = 60;
  const L = new THREE.SpotLight(0xfff0d8, 3, 4, 0.6, 0.5, 1); L.position.set(0, 2, 1.5); L.target.position.set(0, 1.2, 0); scene.add(L, L.target);
  const carimbo = up(p.carimbo || 'POSITIVO');
  const stamp = canvasTex(512, 160, (g) => { g.strokeStyle = '#e0262f'; g.lineWidth = 10; g.strokeRect(10, 10, 492, 140); g.fillStyle = '#e0262f'; g.textAlign = 'center'; fit(g, carimbo, 460, 74); g.fillText(carimbo, 256, 106); });
  const st = new THREE.Mesh(new THREE.PlaneGeometry(0.36, 0.11), basic(0xffffff, { map: stamp, transparent: true, opacity: 0, depthWrite: false })); st.position.set(-0.12, 1.1, 0.01); st.rotation.z = 0.12; scene.add(st);
  const c = cam(32);
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      const hit = 1.5;
      const u = rip.material.uniforms; u.uCenter.value.set(0.18, -0.12, 0); u.uRadius.value = Math.max(0, t - hit) * 0.6; u.uAmp.value = t > hit ? Math.max(0, 1 - (t - hit) / 2.2) : 0; u.uTime.value = t;
      const s = t > hit ? easeOut(range(t, hit, hit + 0.18)) : 0; st.material.opacity = s; st.scale.setScalar(lerp(1.6, 1, s));
      const sh = t > hit && t < hit + 0.35 ? shake(t * 6, 5, 1) : [0, 0, 0];
      const k = easeInOut(range(t, 0, 1.5)), k2 = easeInOut(range(t, 2.2, 4.5));
      place(c, [lerp(0.5, 0.05, k) + sh[0], 1.2 + sh[1], lerp(1.9, 1.55, k) + lerp(0, 0.2, k2)], [0, 1.2, 0]);
      return { exposure: 1.0, bloom: t > hit ? 1.0 : 0.5 };
    },
  };
}

// ============ prisao: o preso (sem rosto) entre dois policiais na rua, nome no ar ============
function prisao({ makeStage }, p) {
  const scene = makeStage({ floorMap: cobble(), floor: 0x8a8f9c, fog: 0.08, sun: 0.4, shadowSize: 5 });
  street(scene, 6, 2.6, 90, 1);
  lamp(scene, -1.4, 0.8); lamp(scene, 1.4, -3.5);
  const sch = makeHuman('suit', { color: 0x4a1a1c, legColor: 0x1e0c0d, hat: EPOCA === 'antiga' ? 'bowler' : null, hatColor: 0x1a0a0b, shirtColor: 0x8a2a2a }); scene.add(sch.root);
  const cops = [policial(), policial()];
  cops.forEach(h => scene.add(h.root));
  const c = cam(38), D = p.dur, W = Math.min(4.4, D * 0.63);
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      const walking = t < W;
      const z = -4 + Math.min(t, W) * 0.75;
      const ph = Math.min(t, W) * 4.0;
      sch.root.position.set(0, 0, z);
      const cuffPose = { lSh: [0.35, 0, 0.25], rSh: [0.35, 0, -0.25], lEl: [-0.9, 0.6, 0], rEl: [-0.9, -0.6, 0] };
      if (walking) walk(sch, ph, { ...cuffPose, neck: [0.1, 0, 0] });
      else stand(sch, t, { ...cuffPose, neck: [lerp(0.1, 0.55, easeInOut(range(t, W + 0.2, W + 1.2))), 0, 0], head: [0.15, 0, 0], chest: [0.1, 0, 0] });
      cops.forEach((h, i) => {
        h.root.position.set(i ? 0.55 : -0.55, 0, z - 0.1);
        const arm = i ? { lSh: [-0.4, 0, 0.5], lEl: [-0.6, 0, 0] } : { rSh: [-0.4, 0, -0.5], rEl: [-0.6, 0, 0] };
        if (walking) walk(h, ph + (i ? 0.3 : -0.3), arm); else stand(h, t + i, arm);
      });
      setTag(p.nome, p.subtitulo || 'SEM ROSTO · RECONSTITUIÇÃO', range(t, 0.3, 0.9) * (1 - range(t, D - 1.2, D - 0.6)));
      const k = easeInOut(range(t, 0, D));
      place(c, [lerp(0.8, 0.35, k), lerp(1.3, 1.55, k), z + lerp(5.2, 3.3, k)], [0, 1.15, z]);
      return { exposure: 1.2, bloom: 0.9, dof: { focus: lerp(5.2, 3.3, k), aperture: 0.0012, maxblur: 0.005 } };
    },
  };
}

// ============ pista_final: o objeto girando no pedestal, brilho vermelho (antes do encerramento) ============
function pista_final({ makeStage }, p) {
  const scene = makeStage({ floor: 0x0b0c10, fog: 0.05, sun: 0.1, shadowSize: 2, hemiI: 0.15 });
  scene.add(box(0.5, 1.0, 0.5, std(0x15171d, 0.5), [0, 0.5, 0]));
  const gp = objeto(p.objeto, 0.5, 0.36); gp.position.set(0, 1.25, 0); scene.add(gp);
  gp.userData.prints.forEach(pr => pr.material.opacity = p.marcas === false ? 0 : 1);
  const L = new THREE.SpotLight(0xdfe8ff, 12, 6, 0.35, 0.4, 1); L.position.set(0, 3.5, 0.4); L.target.position.set(0, 1, 0); L.castShadow = true; scene.add(L, L.target);
  const glow = glowSprite(0xe0262f, 0.45); glow.position.set(0, 1.25, -0.05); scene.add(glow);
  const c = cam(34), D = p.dur;
  return {
    scene, camera: c,
    update(t) {
      setLoc(p.loc);
      gp.rotation.y = lerp(-0.5, 0.25, easeInOut(range(t, 0, D)));
      glow.material.opacity = 0.18 + 0.07 * Math.sin(t * 3);
      place(c, [0, lerp(1.6, 1.3, smooth(t / D)), lerp(2.4, 1.3, easeInOut(range(t, 0, D)))], [0, 1.2, 0]);
      return { exposure: 1.3, bloom: 1.2 };
    },
  };
}

export const TIPOS = {
  cidade_noite, local_crime, detetive_chega, impasse, pista, multidao, investigador: investigador_mesa,
  arquivo, medidas, quadro, ficha, confronto, busca, positivo, prisao, pista_final,
};
