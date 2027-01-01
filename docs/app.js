import * as THREE from 'three';
import { GLTFLoader } from './vendor/GLTFLoader.js';
import { OrbitControls } from './vendor/OrbitControls.js';
import { RoomEnvironment } from './vendor/RoomEnvironment.js';
import { toCreasedNormals } from './vendor/BufferGeometryUtils.js';
import { KIT_URL, KIT_LABEL } from './config.js';

const $ = id => document.getElementById(id), rand = a => a[Math.floor(Math.random() * a.length)];
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, clamp = (x, a, b) => Math.min(b, Math.max(a, x));
if (KIT_URL) { $('kit').href = KIT_URL; $('kit').textContent = KIT_LABEL; $('kit').hidden = false; }

// ---- what he says
const SAY = {
  hello: ['Hello, hello! The handsome one is awake.', 'You came! I was about to call the police.'],
  nod: ['Yes, yes. Obviously.'], shake: ['No. And also no.'], tilt: ['What? My ears are plastic.'], wave: ['Hellooo! Over here!'], namaste: ['Namaste! See, I have manners.'],
  think: ['Hmm. One minute. I have one brain cell.'], point: ['You! Yes, you!'], scan: ['Who ate my samosa?'], laugh: ['Ha ha ha! Good one!'], facepalm: ['Oh no. Not this again.'],
  angry: ['Enough! My motors are boiling!'], sulk: ['Fine. I am not talking to you.'], peek: ['Are you still there?'], surprise: ['Oh my gears!'], shy: ['Stop it, you are making me blush.'],
  proud: ['Look at this elbow. Look at it!'], cry: ['Six motors, and all of them hurt!'], faint: ['Tell my charger I loved her...'], cobra: ['Stay back, I bite!'], sneeze: ['Ah... ah... ACHOO!'], yawn: ['So... sleepy...'],
  ganpati: ['Ganpati Bappa... Morya!'], lezim: ['One, two, three, four!'], bhangra: ['Balle balle!'], disco: ['Disco time! Lights, please!'],
  highfive: ['Put it here!'], fistbump: ['Boom!'], rps_count: ['One, two, three!'], rock: ['Rock!'], paper: ['Paper!'], scissors: ['Scissors!'],
  other: ['There you go!', 'Done, boss!', 'Watch and learn!', 'Too easy!', 'I should be paid for this.'],
  twice: ['Again? Fine, once more.'], thrice: ['Third time! I am a robot, not a tape recorder!'], sulking: ['I cannot hear you. Say sorry first.'], sorry: ['Okay, forgiven. You owe me chai.'],
  win: ['You won? You cheated!'], lose: ['I win! Bow to the claw!'], draw: ['Same! Stop copying me.'], piano: ['Silence please! The maestro is here.', 'One finger, full talent. Watch!'],
  sleep: ['Good night. Do not touch my things.'], stop: ['Frozen. Happy now?'], table: ['That is a table, genius.'], huh: ['I know dancing, piano, high fives and drama. Pick one.']
};
const GROUPS = { party: 'Dances', feelings: 'Feelings', drama: 'Drama', everyday: 'Everyday', games: 'Hands', orders: 'Simple orders' };
const WORDS = [[/sorry|apolog|forgive/, 'sorry'], [/\b(stop|freeze|halt)\b/, 'stop'], [/sleep|good ?night/, 'nap'], [/wake|hello|\bhi\b|\bhey\b/, 'wave'], [/piano|song|music|play something/, 'piano'], [/twinkle/, 'song:twinkle'], [/jingle/, 'song:jingle'], [/birthday/, 'song:birthday'], [/joy/, 'song:ode'], [/canon/, 'song:canon'],
  [/high ?five/, 'highfive'], [/fist/, 'fistbump'], [/scissors|game/, 'game'], [/snake|cobra|naagin/, 'cobra'], [/bhangra/, 'bhangra'], [/lezim/, 'lezim'], [/disco/, 'disco'], [/ganpati|drum|dhol/, 'ganpati'], [/danc/, 'dance'], [/laugh|funny|joke/, 'laugh'], [/cry|sad/, 'cry'], [/die|dead|faint|drama/, 'faint'], [/angry|mad/, 'angry'],
  [/sneeze/, 'sneeze'], [/yawn|tired|bored/, 'yawn'], [/love|cute|handsome|shy/, 'shy'], [/proud|show off|good/, 'proud'], [/surpris|wow/, 'surprise'], [/namaste|bow/, 'namaste'], [/think/, 'think'], [/look around|search/, 'scan'], [/\byes\b|nod/, 'nod'], [/\bno\b|shake/, 'shake'], [/left/, 'left'], [/right/, 'right'], [/forward|reach/, 'forward'], [/back/, 'back'], [/\bup\b/, 'up'], [/down/, 'down'], [/open/, 'open'], [/close/, 'close'], [/spin|twist/, 'spin'], [/stupid|idiot|ugly|bad/, 'cry']];

// ---- sound
let ac = null, sound = true; const tones = {};
const audio = () => { if (!ac) try { ac = new AudioContext(); } catch { } if (ac?.state === 'suspended') ac.resume(); return ac; };
function note(f) {      // the same piano tone the real one plays
  if (!sound || !audio()) return; const R = ac.sampleRate;
  if (!tones[f]) { const n = Math.floor(R * 1.7), b = ac.createBuffer(1, n, R), d = b.getChannelData(0); [1, .55, .3, .16, .09, .05].forEach((a, i) => { const k = i + 1, w = 2 * Math.PI * f * k * (1 + .0004 * k * k) / R; for (let j = 0; j < n; j++) d[j] += .3 * a * Math.sin(w * j) * Math.exp(-j / R * (2.2 + .9 * k)) * Math.min(1, j / 80, (n - j) / 1200); }); tones[f] = b; }
  const s = ac.createBufferSource(); s.buffer = tones[f]; s.connect(ac.destination); s.start();
}
let talkEnd = 0, bubT = 0, touched = false;
function say(cat) {
  const t = rand(SAY[cat] || SAY.other); $('bubble').textContent = t; $('bubble').hidden = false; clearTimeout(bubT); bubT = setTimeout(() => $('bubble').hidden = true, 2200 + t.length * 45); talkEnd = performance.now() + t.length * 62;
  if (sound && touched && 'speechSynthesis' in window) { speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(t); u.lang = 'en-IN'; u.pitch = 1.5; u.rate = 1.08; speechSynthesis.speak(u); }
}

// ---- the stage
let D, renderer; const canvas = $('c'), scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(32, 1, .1, 60);
try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }); } catch { $('load').textContent = 'Your browser cannot show 3D. The video below shows the real robot.'; throw new Error('no WebGL'); }
renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.toneMapping = THREE.ACESFilmicToneMapping;
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .42;
const sun = new THREE.DirectionalLight('#fff0d0', 2.6); sun.position.set(4, 8, 4); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -5, right: 5, top: 6, bottom: -4, far: 20 }); sun.shadow.radius = 5; sun.shadow.normalBias = .02; scene.add(sun);
const rimA = new THREE.PointLight('#f0558f', 30, 14); rimA.position.set(-3, 4, -3.5); const rimB = new THREE.PointLight('#37b6d6', 22, 14); rimB.position.set(-2, 2.5, 4.5); scene.add(rimA, rimB);
const ctl = new OrbitControls(cam, canvas); Object.assign(ctl, { enableDamping: true, enablePan: false, enableZoom: false, minPolarAngle: .5, maxPolarAngle: 1.5 }); canvas.style.touchAction = 'pan-y';
const home = () => { const w = canvas.clientWidth / canvas.clientHeight; const k = w < .9 ? 1.5 : 1.24; cam.position.set(.9 + 7.6 * k, 2.3 + 1.7 * k, 5.2 * k); ctl.target.set(.9, w < .9 ? 2.45 : 2.3, 0); ctl.update(); };
function floor() {      // hand-painted truck-art plate
  const c = document.createElement('canvas'); c.width = c.height = 1536; const x = c.getContext('2d'); x.translate(768, 768);
  const disc = (r, f) => { x.fillStyle = f; x.beginPath(); x.arc(0, 0, r, 0, 7); x.fill(); };
  const petals = (n, r, l, w, f, off = 0) => { x.fillStyle = f; for (let i = 0; i < n; i++) { x.save(); x.rotate((i + off) / n * Math.PI * 2); x.beginPath(); x.moveTo(r, 0); x.bezierCurveTo(r + l * .35, -w, r + l * .8, -w * .8, r + l, 0); x.bezierCurveTo(r + l * .8, w * .8, r + l * .35, w, r, 0); x.fill(); x.restore(); } };
  const dots = (n, r, s, f) => { x.fillStyle = f; for (let i = 0; i < n; i++) { const a = i / n * Math.PI * 2; x.beginPath(); x.arc(Math.cos(a) * r, Math.sin(a) * r, s, 0, 7); x.fill(); } };
  disc(766, '#ffb81c'); disc(744, '#d42a24'); dots(72, 712, 13, '#fff3d6'); disc(680, '#07382f'); petals(24, 470, 190, 40, '#f0558f'); petals(24, 470, 130, 22, '#fff3d6'); petals(24, 560, 100, 20, '#37b6d6', .5); disc(462, '#ffb81c'); disc(446, '#0c4d41'); petals(16, 200, 220, 46, '#ffb81c'); petals(16, 210, 150, 24, '#d42a24'); petals(16, 320, 90, 20, '#37b6d6', .5); disc(206, '#d42a24'); disc(188, '#fff3d6');
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; const m = new THREE.Mesh(new THREE.CylinderGeometry(3.7, 3.7, .14, 120), [new THREE.MeshStandardMaterial({ color: '#b87d06', roughness: .6 }), new THREE.MeshStandardMaterial({ map: t, roughness: .62 }), new THREE.MeshStandardMaterial({ color: '#07382f' })]); m.position.set(.9, -.07, 0); m.receiveShadow = true; scene.add(m);
}
floor();

// ---- the robot: real parts, real joints
const robot = new THREE.Group(); robot.rotation.x = -Math.PI / 2; robot.scale.setScalar(10); scene.add(robot); const rot = []; let tipNode;
const LINKS = ['base_link', 'shoulder_link', 'upper_arm_link', 'lower_arm_link', 'wrist_link', 'gripper_link', 'moving_jaw_so101_v1_link'];
function rig(gltf) {
  const mat = { print: new THREE.MeshStandardMaterial({ color: '#f4efe4', roughness: .55 }), servo: new THREE.MeshStandardMaterial({ color: '#17181b', roughness: .42 }), jaw: new THREE.MeshStandardMaterial({ color: '#ff8a1c', roughness: .5 }) }, frames = [robot]; let at = robot;
  for (let i = 0; i < 5; i++) { const f = new THREE.Group(); f.matrixAutoUpdate = false; f.matrix.set(...D.joints[i].flat()); const r = new THREE.Group(); at.add(f); f.add(r); rot.push(r); frames.push(r); at = r; }
  const j = new THREE.Group(); j.position.set(.0202, .0188, -.0234); j.rotation.set(1.5708, 0, 0, 'ZYX'); const jr = new THREE.Group(); j.add(jr); at.add(j); rot.push(jr); frames.push(jr);
  tipNode = new THREE.Group(); tipNode.matrixAutoUpdate = false; tipNode.matrix.set(...D.joints[5].flat()); at.add(tipNode);
  const ms = []; gltf.scene.traverse(o => o.isMesh && ms.push(o));
  for (const o of ms) { const n = (o.name.includes('__') ? o.name : o.parent.name), link = LINKS.findIndex(l => n.startsWith(l + '__')); if (link < 0) continue; const m = new THREE.Mesh(toCreasedNormals(o.geometry, .6), n.includes('servo') ? mat.servo : link === 6 ? mat.jaw : mat.print); m.castShadow = m.receiveShadow = true; frames[link].add(m); }
}
const M4 = new THREE.Matrix4(), T = new THREE.Matrix4(), RZ = new THREE.Matrix4(), rad = Math.PI / 180;
function fk(q) { T.identity(); let low = 1e9, p; for (let i = 0; i < 6; i++) { T.multiply(M4.set(...D.joints[i].flat())); p = [T.elements[12] * 1000, T.elements[13] * 1000, T.elements[14] * 1000]; if (i > 1) low = Math.min(low, p[2]); if (i < 5) T.multiply(RZ.makeRotationZ(q[i] * rad)); } return { low, tip: p }; }
const pose = q => { for (let i = 0; i < 5; i++) rot[i].rotation.z = q[i] * rad; rot[5].rotation.z = (-10 + 1.1 * clamp(q[5], 0, 100)) * rad; };

// ---- the air piano in front of him
const piano = new THREE.Group(), keys3 = []; piano.visible = false; robot.add(piano); let pianoUp = 0, pianoOn = false;
function keyShape() { const s = new THREE.Shape(), R = .196, w = 2.3 * rad; s.absarc(-R, 0, R + .035, -w, w, false); s.absarc(-R, 0, R - .05, w, -w, true); s.closePath(); return new THREE.ExtrudeGeometry(s, { depth: .007, bevelEnabled: true, bevelSize: .0008, bevelThickness: .0008, bevelSegments: 2, curveSegments: 6 }); }
function buildKeys() { D.keys.forEach((q, k) => { const [x, y, z] = fk(q).tip, g = new THREE.Group(), m = new THREE.Mesh(keyShape(), new THREE.MeshStandardMaterial({ color: k % 7 ? '#fff3d6' : '#ffb81c', roughness: .35, emissive: '#f0558f', emissiveIntensity: 0 })); g.rotation.z = Math.atan2(y, x - 38.8); m.position.set(0, 0, -.009); m.castShadow = m.receiveShadow = true; g.add(m); g.position.set(x / 1000, y / 1000, z / 1000); piano.add(g); keys3.push({ m, lit: 0 }); }); }
function hit(k) { keys3[k].lit = 1; note(D.hz_keys[k]); const b = $('keys').children[k]; b.classList.add('hit'); setTimeout(() => b.classList.remove('hit'), 220); }

// ---- motion
let q, v = [0, 0, 0, 0, 0, 0], mode = 'sleep', job = null, sulking = false, look = [0, 0], lookT = 0, drive = null, asks = {}, busyRps = false; const score = [0, 0];
const lerp = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k), sm = k => k * k * (3 - 2 * k);
function run(path, { hits = [], name = '' } = {}) {
  if (job) job.done(false); const d = Math.max(...path[0].slice(0, 5).map((x, i) => Math.abs(x - q[i]) / D.vmax[i])); mode = 'move'; mark(name);
  return new Promise(r => job = { path, hits: hits.slice(), t: 0, lead: d > .03 ? Math.max(.25, 1.55 * d) : 0, from: q.slice(), done: ok => { job = null; mark(''); r(ok); } });
}
const mark = n => { document.querySelectorAll('[data-m]').forEach(b => b.classList.toggle('on', b.dataset.m === n)); };
function step(dt) {
  if (mode === 'move' && job) {
    const j = job; j.t += dt;
    if (j.t < j.lead) { q = lerp(j.from, j.path[0], sm(j.t / j.lead)); return; }
    const t = j.t - j.lead, f = t * D.hz - 1, i = Math.floor(f); while (j.hits.length && j.hits[0][0] <= t) hit(j.hits.shift()[1]);
    if (i >= j.path.length - 1) { q = j.path.at(-1).slice(); v = [0, 0, 0, 0, 0, 0]; mode = 'free'; j.done(true); } else q = i < 0 ? j.path[0].slice() : lerp(j.path[i], j.path[i + 1], f - i); return;
  }
  if (mode === 'sleep' || mode === 'frozen') return;
  let goal; const now = performance.now();
  if (drive) goal = drive; else if (sulking) goal = [-95, -55, 48, 66, 0, 12];
  else { goal = D.face.slice(); if (!calm) { const k = now - lookT < 5000 ? 1 : .0; goal[0] += -look[0] * 42 * k; goal[3] += look[1] * 20 * k; goal[4] += look[0] * 10 * k; goal[1] += Math.sin(now / 1100) * 1.1; goal[3] += Math.sin(now / 1100 + 1) * 1.6; } }
  goal = goal.slice(); if (now < talkEnd && !drive) goal[5] = 20 + 26 * Math.abs(Math.sin(now / 75));
  const W = 11, n = q.map((x, i) => { const a = clamp(W * W * (goal[i] - x) - 2 * W * v[i], -D.amax[i], D.amax[i]); v[i] = clamp(v[i] + a * dt, -D.vmax[i], D.vmax[i]); return x + v[i] * dt; });
  if (fk(n).low >= D.floor || fk(n).low > fk(q).low) q = n; else v = [0, 0, 0, 0, 0, 0];
}

// ---- orders
async function order(n) {
  if (!D || mode === 'sleep' && n !== 'wake') { if (D && mode === 'sleep' && !job) await wake(); else return; }
  endDrive(); if (n === 'sorry') { asks = {}; if (sulking) { sulking = false; say('sorry'); paintNap(); return run(D.moves.peek.path, { name: 'peek' }); } return say('sorry'); }
  if (sulking) return say('sulking'); if (mode === 'frozen') resume();
  const c = asks[n] = (asks[n] || 0) + 1; showPiano(false);
  if (c === 2) say('twice'); else if (c === 3) say('thrice'); else if (c === 4) { say('angry'); return run(D.moves.angry.path, { name: 'angry' }); } else if (c >= 5) { asks = {}; return sulk(); } else say(n);
  if (n === 'sulk') return sulk(); return run(D.moves[n].path, { name: n });
}
async function sulk() { say('sulk'); sulking = true; paintNap(); await run(D.moves.sulk.path, { name: 'sulk' }); setTimeout(() => { if (sulking) { sulking = false; asks = {}; paintNap(); if (mode === 'free') { say('peek'); run(D.moves.peek.path, { name: 'peek' }); } } }, 14000); }
async function wake() { mode = 'sleep'; paintNap(true); const ok = await run(D.rise); paintNap(); return ok; }
async function nap() { endDrive(); showPiano(false); sulking = false; if (mode === 'sleep') { await wake(); say('hello'); return; } if (mode === 'frozen') resume(); say('sleep'); if (await run([D.face, D.face])) if (await run(D.settle)) { mode = 'sleep'; paintNap(); } }
function paintNap() { $('nap').textContent = sulking ? 'Say sorry' : mode === 'sleep' ? 'Wake him up' : 'Send to sleep'; }
function resume() { mode = 'free'; $('stop').textContent = 'Stop'; }
function stop() { if (mode === 'frozen') return resume(); if (mode === 'sleep') return; job?.done(false); speechSynthesis?.cancel?.(); v = [0, 0, 0, 0, 0, 0]; drive = null; say('stop'); mode = 'frozen'; $('stop').textContent = 'Carry on'; }
const showPiano = on => { pianoOn = on; };
async function song(n) { if (mode === 'sleep') await wake(); if (sulking) return say('sulking'); if (mode === 'frozen') resume(); endDrive(); tab('piano'); showPiano(true); say('piano'); const s = D.songs[n]; await run(s.path, { hits: s.hits, name: 'song:' + n }); }
async function press(k) { if (mode === 'sleep') await wake(); if (sulking) return say('sulking'); if (mode === 'frozen') resume(); endDrive(); showPiano(true); const a = D.keys[k], up = a.slice(); up[3] -= D.lift; const p = [up]; for (let i = 1; i <= 4; i++) { const z = a.slice(); z[3] -= D.lift * Math.cos(Math.PI / 2 * i / 4) ** 2; p.push(z); } p.push(up); for (let i = 0; i < 16; i++) p.push(up); run(p, { hits: [[5 / D.hz, k]] }); }
async function rps(you) {
  if (busyRps) return; if (sulking) return say('sulking'); busyRps = true; document.querySelectorAll('#rps button').forEach(b => b.disabled = true);
  try { if (mode === 'sleep') await wake(); if (mode === 'frozen') resume(); endDrive(); showPiano(false); const H = ['rock', 'paper', 'scissors'], me = rand(H); say('rps_count'); if (!await run(D.moves.rps_count.path)) return; say(me); if (!await run(D.moves[me].path)) return; const d = (H.indexOf(you) - H.indexOf(me) + 3) % 3; if (d === 1) score[0]++; if (d === 2) score[1]++; $('score').textContent = `You ${score[0]}, Bandya ${score[1]}`; say(['draw', 'win', 'lose'][d]); run(D.moves[['tilt', 'cry', 'proud'][d]].path); }
  finally { busyRps = false; document.querySelectorAll('#rps button').forEach(b => b.disabled = false); }
}
function endDrive() { if (drive) { drive = null; $('guard').textContent = ''; } }
const JN = ['Base', 'Shoulder', 'Elbow', 'Wrist', 'Twist', 'Claw'];
function syncDrive(a) { [...$('joints').querySelectorAll('input')].forEach((e, i) => { e.value = a[i]; e.nextElementSibling.textContent = Math.round(a[i]) + (i < 5 ? '°' : '%'); }); }
async function driveTo(i, x) {
  if (mode === 'sleep' || sulking) { say(sulking ? 'sulking' : 'yawn'); return syncDrive(q); } if (mode === 'frozen') resume(); if (job) { job.done(false); mode = 'free'; } showPiano(false);
  const g = (drive || q).slice(); g[i] = x; if (fk(g).low < D.floor) { $('guard').textContent = 'Too close to the table, so he stopped.'; if ($('bubble').hidden) say('table'); return syncDrive(drive || q); } drive = g; $('guard').textContent = ''; syncDrive(g);
}
function tab(n) { for (const b of $('tabs').children) { const on = b.id === 't-' + n; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; $(b.getAttribute('aria-controls')).hidden = !on; } if (n === 'drive' && q) syncDrive(drive || q); if (n === 'piano') showPiano(true); else if (!job) showPiano(false); }

// ---- buttons
function build() {
  for (const [g, title] of Object.entries(GROUPS)) { const h = document.createElement('h3'), d = document.createElement('div'); h.textContent = title; d.className = 'chips'; for (const n of D.groups[g]) { if (n === 'rps_count') continue; const b = document.createElement('button'); b.textContent = D.moves[n].label; b.dataset.m = n; b.onclick = () => order(n); d.append(b); } $('p-moves').append(h, d); }
  for (const [n, s] of Object.entries(D.songs)) { const b = document.createElement('button'); b.textContent = s.label; b.dataset.m = 'song:' + n; b.onclick = () => song(n); $('songs').append(b); }
  D.notes.forEach((n, k) => { const b = document.createElement('button'); b.textContent = n[0]; b.setAttribute('aria-label', 'Play ' + n); b.onclick = () => press(k); $('keys').append(b); });
  JN.forEach((n, i) => { const l = document.createElement('label'), r = document.createElement('input'), o = document.createElement('output'); l.append(n, r, o); r.type = 'range'; r.min = i < 5 ? -D.lim[i] : 0; r.max = i < 5 ? D.lim[i] : 100; r.oninput = () => driveTo(i, +r.value); $('joints').append(l); });
  for (const b of $('rps').children) b.onclick = () => rps(b.dataset.h);
  for (const b of $('tabs').children) { b.onclick = () => tab(b.id.slice(2)); b.onkeydown = e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const a = [...$('tabs').children], n = a[(a.indexOf(b) + d + 4) % 4]; tab(n.id.slice(2)); n.focus(); } }; }
  $('stop').onclick = stop; $('nap').onclick = () => sulking ? order('sorry') : nap(); $('view').onclick = home; $('snd').onclick = e => { sound = !sound; e.target.textContent = sound ? 'Sound on' : 'Sound off'; e.target.setAttribute('aria-pressed', sound); if (!sound) window.speechSynthesis?.cancel(); };
  $('ask').onsubmit = e => { e.preventDefault(); const t = $('q').value.toLowerCase().trim(); if (!t) return; $('q').value = ''; const a = WORDS.find(w => w[0].test(t))?.[1]; if (!a) { say('huh'); if (mode === 'free' && !sulking) run(D.moves.tilt.path); } else if (a === 'stop') { if (mode !== 'frozen') stop(); } else if (a === 'nap') { if (mode !== 'sleep') nap(); } else if (a === 'game') tab('game'); else if (a === 'piano') song(rand(Object.keys(D.songs))); else if (a.startsWith('song:')) song(a.slice(5)); else if (a === 'dance') order(rand(D.groups.party)); else order(a); };
  addEventListener('pointerdown', () => { touched = true; audio(); }, { passive: true }); addEventListener('keydown', () => { touched = true; });
  $('stage').addEventListener('pointermove', e => { const r = canvas.getBoundingClientRect(); look = [clamp((e.clientX - r.left) / r.width * 2 - 1, -1, 1), clamp((e.clientY - r.top) / r.height * 2 - 1, -1, 1)]; lookT = performance.now(); });
}
let slow = 0;      // slow device: fewer pixels, no soft shadows
const P = new THREE.Vector3(); let W0 = 0, H0 = 0, last = 0, seen = true;
new IntersectionObserver(e => seen = e[0].isIntersecting).observe(canvas);
function frame(t) {
  requestAnimationFrame(frame); const dt = Math.min(.25, (t - last) / 1000); last = t; if (!seen && !job) return;
  slow = dt > .045 ? slow + 1 : Math.max(0, slow - 1); if (slow > 25 && renderer.getPixelRatio() > .75) { slow = 0; renderer.setPixelRatio(Math.max(.75, renderer.getPixelRatio() * .7)); W0 = -1; if (renderer.getPixelRatio() < 1) sun.castShadow = false; }
  const w = canvas.clientWidth, h = canvas.clientHeight; if (w !== W0 || h !== H0) { const first = W0 === 0; W0 = w; H0 = h; renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); if (first) home(); }
  for (let s = dt; s > 0; s -= 1 / 60) step(Math.min(s, 1 / 60)); pose(q); ctl.update();
  pianoUp += ((pianoOn && !$('p-piano').hidden ? 1 : 0) - pianoUp) * Math.min(1, dt * 7); piano.visible = pianoUp > .02; piano.position.z = -.09 * (1 - pianoUp); piano.scale.setScalar(Math.max(.01, .6 + .4 * pianoUp));
  for (const k of keys3) { k.lit *= Math.exp(-dt * 5); k.m.material.emissiveIntensity = k.lit * 1.6; k.m.position.z = -.009 - .004 * k.lit; }
  if (!$('bubble').hidden) { rot[4].getWorldPosition(P); P.y += .9; P.project(cam); const b = $('bubble'), x = (P.x + 1) / 2 * w, y = (1 - P.y) / 2 * h, top = w < 620 ? 84 : 10; let bw = b.offsetWidth, bh = b.offsetHeight; const side = y - bh - 14 < top; b.classList.toggle('side', side);
    if (side) { bw = b.offsetWidth; const r = x + 75 + bw < w - 10; b.style.transform = `translate(${r ? x + 75 : Math.max(10, x - 75 - bw)}px,${Math.max(top, y + 30)}px)`; } else { const l = clamp(x - bw / 2, 10, w - bw - 10); b.style.transform = `translate(${l}px,${Math.min(y - bh - 14, h - bh - 70)}px)`; b.style.setProperty('--tail', clamp(x - l, 24, bw - 24) + 'px'); } }
  renderer.render(scene, cam);
}
try {
  const [g, d] = await Promise.all([new GLTFLoader().loadAsync('assets/so101.glb'), fetch('assets/motion.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })]);
  D = d; rig(g); buildKeys(); build(); q = (calm ? D.face : D.rest).slice(); mode = calm ? 'free' : 'sleep'; $('load').hidden = true; requestAnimationFrame(frame); window.bandya = { order, song, press, rps, tab, stop, nap, state: () => ({ mode, q, sulking, job: !!job, low: fk(q).low, score }) };
  if (calm) say('hello'); else if (await wake()) { say('hello'); run(D.moves.wave.path, { name: 'wave' }); }
} catch (e) { console.error(e); $('load').hidden = false; $('load').textContent = 'The 3D model did not load. Please refresh the page.'; }
