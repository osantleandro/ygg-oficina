import * as THREE from 'three';
import { EffectComposer, RenderPass, BokehPass, UnrealBloomPass, OutputPass, ShaderPass } from 'three';
import { TIPOS, setEpoca, setTag } from './cenas.js';

const W = 720, H = 1280;
const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(1);
renderer.setSize(W, H);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.getElementById('stage').prepend(renderer.domElement);

// ---------- shared environment (reflections for the metal) ----------
const SKY_FRAG = `
  uniform vec3 top, mid, horizon, floorC; varying vec3 vDir;
  void main(){
    vec3 d = normalize(vDir);
    float y = d.y;
    vec3 c = y > 0.0 ? mix(mix(horizon, mid, smoothstep(0.0,0.12,y)), top, smoothstep(0.1,0.8,y))
                     : mix(horizon, floorC, smoothstep(0.0,-0.08,y));
    gl_FragColor = vec4(c,1.0);
    #include <colorspace_fragment>
  }`;
export function skyMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: {
      top: { value: new THREE.Color(0x2b78d6) }, mid: { value: new THREE.Color(0x5b9fea) },
      horizon: { value: new THREE.Color(0x92c3f2) }, floorC: { value: new THREE.Color(0xa9cdf1) },
    },
    vertexShader: `varying vec3 vDir; void main(){ vDir = (modelMatrix*vec4(position,1.)).xyz - cameraPosition; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); gl_Position.z = gl_Position.w; }`,
    fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false, toneMapped: false,
  });
}
const pmrem = new THREE.PMREMGenerator(renderer);
const envScene = new THREE.Scene();
{
  const s = new THREE.Mesh(new THREE.SphereGeometry(20, 64, 32), skyMaterial());
  s.material.toneMapped = true; envScene.add(s);
  const u = s.material.uniforms;
  u.top.value.set(0x9aa6b6); u.mid.value.set(0xb7c2cf); u.horizon.value.set(0xe2e6ea); u.floorC.value.set(0x5c6066);
  const panel = (w, h, pos, inten) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(inten, inten, inten), side: THREE.DoubleSide }));
    m.position.set(...pos); m.lookAt(0, 0, 0); envScene.add(m);
  };
  panel(8, 4, [-6, 8, 6], 3.2);   // key softbox
  panel(4, 10, [9, 3, -2], 1.6); // rim strip
  panel(10, 3, [0, 4, -9], 1.0);
  const fl = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshBasicMaterial({ color: 0x7d8fa6 }));
  fl.rotation.x = -Math.PI / 2; fl.position.y = -1.2; fl.material.color.set(0x55595f); envScene.add(fl);
}
const envTex = pmrem.fromScene(envScene, 0.02).texture;

export function makeStage({ shadowSize = 3, sunDir = [-3, 6, 4], sun = 1.1, floor = 0x14161c, floorMap = null, fog = 0.05, hemiI = 0.35, rimI = 1.6, rimColor = 0x6f8fd6 } = {}) {
  const scene = new THREE.Scene();
  scene.environment = envTex;
  scene.environmentIntensity = 0.35;
  const sky = new THREE.Mesh(new THREE.SphereGeometry(80, 48, 24), skyMaterial());
  const u = sky.material.uniforms; u.top.value.set(0x020308); u.mid.value.set(0x05070e); u.horizon.value.set(0x0b1220); u.floorC.value.set(0x05070b);
  sky.frustumCulled = false; sky.renderOrder = -10;
  scene.add(sky); scene.userData.sky = sky;
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshStandardMaterial({ color: floor, map: floorMap, roughness: 0.85, metalness: 0.0 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  if (fog) scene.fog = new THREE.FogExp2(0x070a12, fog);
  const hemi = new THREE.HemisphereLight(0x5a6f99, 0x0b0d12, hemiI); scene.add(hemi);
  const key = new THREE.DirectionalLight(0xc9d6ff, sun);
  key.position.set(...sunDir); key.castShadow = true;
  key.shadow.mapSize.set(1536, 1536);
  const c = key.shadow.camera; c.left = c.bottom = -shadowSize; c.right = c.top = shadowSize; c.near = 0.5; c.far = 30;
  key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02; key.shadow.radius = 4;
  scene.add(key, key.target);
  const rim = new THREE.DirectionalLight(rimColor, rimI); rim.position.set(4, 3, -5); scene.add(rim);
  scene.userData.key = key;
  return scene;
}

// ---------- post ----------
const rt = new THREE.WebGLRenderTarget(W, H, { samples: 4, type: THREE.HalfFloatType });
const composer = new EffectComposer(renderer, rt);
const dummyScene = new THREE.Scene(), dummyCam = new THREE.PerspectiveCamera();
const renderPass = new RenderPass(dummyScene, dummyCam);
const bokeh = new BokehPass(dummyScene, dummyCam, { focus: 2, aperture: 0.002, maxblur: 0.01 });
const bloom = new UnrealBloomPass(new THREE.Vector2(W, H), 0.25, 0.4, 1.6);
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, uTime: { value: 0 }, uVig: { value: 0.28 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uTime, uVig; varying vec2 vUv;
    float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898,78.233)) + uTime*7.13) * 43758.5453); }
    void main(){ vec4 c = texture2D(tDiffuse, vUv);
      vec2 q = vUv - 0.5; q.x *= 0.5625;
      c.rgb *= 1.0 - uVig * smoothstep(0.18, 0.62, length(q));
      c.rgb += (h(vUv*1280.0) - 0.5) * 0.018;
      gl_FragColor = c; }`,
});
composer.addPass(renderPass);
// pixel NaN/infinito (sombra/sheen em alguns ângulos) virava um clarão branco no bloom: limpa antes do bloom (teste de 11/12)
composer.addPass(new ShaderPass({
  uniforms: { tDiffuse: { value: null } },
  vertexShader: `varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv);
      if (any(isnan(c)) || any(isinf(c))) c = vec4(0.0, 0.0, 0.0, 1.0);
      gl_FragColor = clamp(c, 0.0, 32.0); }`,
}));
composer.addPass(bokeh);
composer.addPass(bloom);
composer.addPass(new OutputPass());
composer.addPass(grade);

// ---------- timeline (tudo vem do dados.json: window.DADOS) ----------
const D = window.DADOS;
setEpoca(D.epoca);
const SHOTS = D.cenas.map((c) => ({ start: c.t0, end: c.t0 + c.dur, build: TIPOS[c.tipo], p: c }));
const FIM = D.fecho_t0, TOTAL = D.total;
// fade pro preto: cena com fade:true entra mergulhando no preto; o encerramento sempre entra pelo preto
const FADES = D.cenas.filter((c) => c.fade && c.t0 > 0).map((c) => [c.t0 - 0.4, c.t0 - 0.05, c.t0 + 0.05, c.t0 + 0.35]);
FADES.push([FIM - 0.6, FIM - 0.05, TOTAL + 1, TOTAL + 1]);
const capEl = document.getElementById('cap');
const fadeEl = document.getElementById('fade');
const fecho = document.getElementById('fecho');
const built = new Map();
function getShot(i) {
  if (!built.has(i)) built.set(i, SHOTS[i].build({ makeStage, W, H }, SHOTS[i].p));
  return built.get(i);
}
const op = (el, v) => { const s = v.toFixed(3); if (el.style.opacity !== s) el.style.opacity = s; };
const range01 = (t, a, b) => Math.min(1, Math.max(0, (t - a) / (b - a)));

window.DURATION = TOTAL;
window.renderAt = (t) => {
  const noFecho = t >= FIM;
  if (!noFecho) {
    let idx = SHOTS.findIndex(s => t >= s.start && t < s.end);
    if (idx < 0) idx = SHOTS.length - 1;
    const def = SHOTS[idx];
    const shot = getShot(idx);
    setTag();
    const r = shot.update(t - def.start, t) || {};
    const cam = shot.camera;
    cam.aspect = W / H; cam.updateProjectionMatrix();
    shot.scene.userData.sky.position.copy(cam.position);
    renderPass.scene = bokeh.scene = shot.scene;
    renderPass.camera = bokeh.camera = cam;
    const dof = r.dof || { focus: 3, aperture: 0, maxblur: 0 };
    bokeh.enabled = dof.aperture > 0;
    bokeh.uniforms.focus.value = dof.focus;
    bokeh.uniforms.aperture.value = dof.aperture;
    bokeh.uniforms.maxblur.value = dof.maxblur ?? 0.012;
    bokeh.uniforms.nearClip.value = cam.near; bokeh.uniforms.farClip.value = cam.far;
    bloom.strength = (r.bloom ?? 0.35) * 0.6;
    renderer.toneMappingExposure = r.exposure ?? 1.0;
    grade.uniforms.uTime.value = t;
    composer.render();
  }
  // legenda: [ini, "texto com *chave*", fim]
  const c = D.legendas.filter(c => t >= c[0]).pop();
  const txt = c && (c[2] == null || t < c[2]) ? c[1] : '';
  if (capEl.dataset.t !== txt) { capEl.dataset.t = txt; capEl.innerHTML = txt.replace(/[&<>]/g, (x) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[x])).replace(/\*([^*]+)\*/g, '<b>$1</b>'); }
  document.getElementById('tc').textContent = 'T+' + t.toFixed(1).replace('.', ',');
  document.getElementById('pbar').style.width = (100 * t / TOTAL).toFixed(2) + '%';
  let f = 0;
  for (const [a, b, c2, d] of FADES) if (t >= a && t < d) f = Math.max(f, t < b ? (t - a) / (b - a) : t < c2 ? 1 : (d - t) / (d - c2));
  op(fadeEl, f);
  // encerramento oficial: foto do perfil, "Todo crime deixa rastro." / "A gente segue.", créditos e fontes
  const u = t - FIM;
  op(fecho, noFecho ? 1 : 0);
  if (noFecho) setTag();
  if (noFecho) {
    const lg = document.getElementById('f-logo'), k = range01(u, 0, 0.7);
    op(lg, k); lg.style.transform = `translateX(-50%) scale(${(0.86 + 0.14 * (1 - (1 - k) ** 3)).toFixed(3)})`;
    op(document.getElementById('f-l1'), range01(u, D.fecho_l1 ?? 0.9, (D.fecho_l1 ?? 0.9) + 0.5));
    op(document.getElementById('f-l2'), range01(u, D.fecho_l2 ?? 2.0, (D.fecho_l2 ?? 2.0) + 0.5));
    op(document.getElementById('f-cr'), range01(u, 2.6, 3.2));
    const sc = document.getElementById('f-scan'); sc.style.top = (((u * 0.22) % 1) * 1280).toFixed(1) + 'px';
  }
  return 0;
};

window.ready = document.fonts.ready.then(() => Promise.all([...document.images].map((i) => i.decode().catch(() => null)))).then(() => true);
