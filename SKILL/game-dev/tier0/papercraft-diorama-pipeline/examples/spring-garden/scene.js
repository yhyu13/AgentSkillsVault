// spring-garden / scene.js
// A small pop-up garden built with the papercraft kit: printed cardstock pieces rising on hinges from a printed page.
// This is a DEMO world for the skill, not a product: 6 kinds of piece, 215 pieces / 148 cards in frame, a 12 s camera film, no hero.
import * as P2 from 'papercraft/lib/paperkit-2d.js';
import { boxFold } from 'papercraft/lib/paperkit-3d.js';
import { polarCameraPos, glideSchedule } from 'papercraft/lib/paper-motion.js';
import { createHarness } from 'papercraft/harness.js';

const C = {
  ground: '#e4e7c8', wash: '#cfdcb0', washWarm: '#ece5c6', path: '#f8f0da',
  meadow: '#bfd39a', leafA: '#f2a9bd', leafB: '#e07fa2', leafC: '#f8d7e0', blossom: '#fff6f8',
  trunk: '#8a5a3c', bush: '#7fb083', bushB: '#a9c68a', hill: '#b7cf9b', hillB: '#cfe0b4',
  wood: '#b98a5a', woodDark: '#8a5f3a', stone: '#c2b6a0', stoneDark: '#8d8270',
  glass: '#cfe9ea', glassDeep: '#8fc4c8', frame: '#f6f1e4', warm: '#ffd58a',
  wisteria: '#b49ad6', wisteriaDeep: '#8f74b8', wisteriaPale: '#e2d6f2',
  tulipA: '#e8607a', tulipB: '#f2b04a', tulipC: '#f7f0e2', stem: '#6f9a5a',
  sheep: '#f7f2e6', sheepFace: '#5a4a42', ink: '#4a3324',
};

const pathX = (z) => 1.2 + Math.sin(z * 0.17 + 0.5) * 1.35 + Math.sin(z * 0.33 + 1.2) * 0.55;
const H = createHarness({
  ground: C.ground,
  view: { pitch: 46, dist: 58, target: [0.5, 1.4, -2] },
  bounds: { x0: -38, x1: 38, z0: -38, z1: 26 },
  play: false, autoOpen: false, subject: [0.5, -2],
  light: { softness: 1.15, maxPenumbra: 0.3 },
});
const { flags } = H;
const popup = (pts, paint, o = {}) => H.popup(pts, paint, o);
let rnd = P2.rng(77);
const D = P2.draw2;
const between = (a, b) => a + rnd() * (b - a);

// ---- printed ground: fresh washes, a pale path, drifts of grass and fallen petals --------------------------------
H.printGround(({ g, ppu, X, Z, washes, torn, band, ribbon, drifts }) => {
  washes([C.wash, C.wash, C.wash, C.washWarm]);
  for (const [x, z, w, d, a] of [[-13, -2, 12, 9, 0.2], [12, -11, 11, 8, -0.3], [2, 9, 13, 8, 0.1]]) {
    const ca = Math.cos(a), sa = Math.sin(a), corner = ([u, v]) => [x + u * ca - v * sa, z + u * sa + v * ca];
    torn([[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(corner), P2.rgba(C.meadow, 0.55));
  }
  torn(band(pathX, (z) => 1.25 + Math.sin(z * 0.5) * 0.1), C.path);
  ribbon(pathX, 0.65, P2.rgba('#fff9e8', 0.5), undefined, undefined, 0.2);
  for (const sd of [-1, 1]) ribbon((z) => pathX(z) + sd * (1.48 + Math.sin(z * 0.5) * 0.1), 0.3, P2.rgba(P2.shade(C.meadow, -0.2), 0.22));
  drifts((x, y) => {
    if (rnd() < 0.6) {
      g.strokeStyle = P2.rgba(rnd() < 0.5 ? '#6f8f55' : '#8fa86a', 0.7); g.lineWidth = 1.4;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd() - 0.5) * 3, y - 4 - rnd() * 5); g.stroke();
    } else {
      g.fillStyle = rnd() < 0.5 ? C.blossom : C.leafA;
      for (let q = 0; q < 5; q++) { const t = q / 5 * 6.283; g.beginPath(); g.arc(x + Math.cos(t) * 2, y + Math.sin(t) * 2, 1.5, 0, 7); g.fill(); }
    }
  });
});

// ---- piece 1: blossom tree (slotted cross) ----------------------------------------------------------------------
function blossomTree() {
  const h = between(7.2, 8.8), rx = h * 0.36, ry = h * 0.32, cy = h * 0.62;
  const pts = P2.roughen(P2.shape.radial(rnd, { cx: 0, cy, rx, ry, lobes: 8, depth: 0.12, stalk: { w: 0.55, base: 0 } }), rnd, { amp: 0.04 });
  const paint = (P) => {
    const { box, r } = P;
    P.gradient(P2.shade(C.leafA, 0.1), P2.shade(C.leafB, -0.05), 0.5);
    P.felt(0.55);
    P.layer((g) => { g.fillStyle = C.trunk; g.beginPath(); g.moveTo(-0.34, box.y0); g.lineTo(0.34, box.y0); g.lineTo(0.2, cy - ry * 0.4); g.lineTo(-0.2, cy - ry * 0.4); g.closePath(); g.fill(); }, C.trunk, { lip: 0.6 });
    for (const [k, col] of [[0.96, C.leafC], [0.72, C.leafA], [0.46, C.leafB]]) {
      const m = P2.shape.radial(r, { cx: 0, cy: cy + ry * (1 - k) * 0.3, rx: rx * k, ry: ry * k, lobes: 7, depth: 0.1 });
      P.layer(m, col, { lip: 0.7, depth: 0.75 });
    }
    P.layer((g) => {
      g.fillStyle = C.blossom;
      for (let i = 0; i < 26; i++) {
        const a = r() * 6.283, rr = Math.sqrt(r()) * 0.82, x = Math.cos(a) * rx * rr, y = cy + Math.sin(a) * ry * rr, s = 0.18 + r() * 0.1;
        for (let q = 0; q < 5; q++) { const t = q / 5 * 6.283; g.beginPath(); g.ellipse(x + Math.cos(t) * s * 0.8, y + Math.sin(t) * s * 0.8, s * 0.55, s * 0.3, t, 0, 7); g.fill(); }
      }
    }, C.blossom, { lip: 0.55, depth: 0.55 });
    P.draw((g) => { g.fillStyle = P2.rgba('#f2b04a', 0.85); for (let i = 0; i < 18; i++) { const a = r() * 6.283, rr = Math.sqrt(r()) * 0.8; g.beginPath(); g.arc(Math.cos(a) * rx * rr, cy + Math.sin(a) * ry * rr, 0.08, 0, 7); g.fill(); } });
    P.innerShade(P2.shade(C.leafB, -0.5), { alpha: 0.3, blurPx: 9 });
  };
  return [pts, paint];
}

// ---- piece 2: wisteria arch (a flat card with hanging clusters) ---------------------------------------------------
function wisteriaArch() {
  const pts = P2.fromDrawing((g) => {
    D.rect(g, -3.7, 0, 0.75, 5.1); D.rect(g, 2.95, 0, 0.75, 5.1);
    D.rect(g, -4.0, 4.55, 8.0, 0.8);
    for (const x of [-3.1, -1.9, -0.7, 0.6, 1.8, 3.0]) {
      D.rect(g, x, 3.5, 0.14, 1.1);
      D.rect(g, x + 0.03, 1.55, 0.08, 2.0);
      for (let k = 0; k < 10; k++) {
        const t = k / 9;
        D.ell(g, x + Math.sin(k * 1.9) * 0.2, 3.45 - t * 1.8, 0.3 - t * 0.16, 0.2 - t * 0.08, 0);
      }
    }
  }, { w: 8.2, h: 5.6, name: 'wisteria-arch' });
  const paint = (P) => {
    const { box, r } = P;
    P.gradient(P2.shade(C.wood, 0.08), P2.shade(C.woodDark, -0.1), 0.5);
    P.marks('hatch', { color: P2.shade(C.woodDark, -0.2), alpha: 0.22, size: 0.05, angle: 1.4 });
    P.layer((g) => { g.fillStyle = C.wisteria; for (const x of [-3.1, -1.9, -0.7, 0.6, 1.8, 3.0]) { g.fillRect(x + 0.03, 1.55, 0.08, 2.0); for (let k = 0; k < 10; k++) { const t = k / 9; D.ell(g, x + Math.sin(k * 1.9) * 0.2, 3.45 - t * 1.8, 0.3 - t * 0.16, 0.2 - t * 0.08, 0); } } }, C.wisteria, { lip: 0.7, depth: 0.8 });
    P.layer((g) => { g.fillStyle = C.wisteriaPale; for (let i = 0; i < 40; i++) { const x = -3.2 + r() * 6.6, y = 1.4 + r() * 2.1; g.beginPath(); g.arc(x, y, 0.07 + r() * 0.05, 0, 7); g.fill(); } }, C.wisteriaPale, { lip: 0.5, depth: 0.6 });
    P.draw((g) => { g.fillStyle = P2.rgba(C.wisteriaDeep, 0.55); for (let i = 0; i < 30; i++) { const x = -3.1 + r() * 6.4, y = 1.4 + r() * 2.0; g.beginPath(); g.arc(x, y, 0.05, 0, 7); g.fill(); } });
    P.innerShade(P2.shade(C.woodDark, -0.4), { alpha: 0.3, blurPx: 8 });
  };
  return [pts, paint];
}

// ---- piece 3: tulip bed (low box with five blooms) ---------------------------------------------------------------
function tulipBed() {
  const pts = P2.fromDrawing((g) => {
    D.rect(g, -1.9, 0, 3.8, 1.15, 0.08);
    for (const [x, h, c] of [[-1.35, 1.5, 0], [-0.7, 1.9, 1], [0, 2.1, 2], [0.72, 1.85, 0], [1.4, 1.55, 1]]) {
      D.rect(g, x - 0.05, 1.0, 0.1, h - 0.2);
      D.ell(g, x, 1.0 + h, 0.24, 0.3, 0);
    }
  }, { w: 4.6, h: 3.7, name: 'tulip-bed' });
  const paint = (P) => {
    const { box, r } = P;
    P.gradient(P2.shade(C.wood, 0.1), P2.shade(C.woodDark, -0.12), 0.5);
    P.marks('panel', { color: P2.shade(C.woodDark, -0.3), alpha: 0.4, size: 0.09 });
    P.layer((g) => { g.fillStyle = C.stem; for (const x of [-1.35, -0.7, 0, 0.72, 1.4]) g.fillRect(x - 0.05, 1.0, 0.1, 0.9); }, C.stem, { lip: 0.5, depth: 0.5 });
    const cols = [C.tulipA, C.tulipB, C.tulipC];
    P.layer((g) => { [[-1.35, 2.5, 0], [-0.7, 2.9, 1], [0, 3.1, 2], [0.72, 2.85, 0], [1.4, 2.55, 1]].forEach(([x, y, k]) => { g.fillStyle = cols[k]; D.ell(g, x, y, 0.26, 0.32, 0); }); }, C.tulipA, { lip: 0.65, depth: 0.7 });
    P.draw((g) => { g.fillStyle = P2.rgba('#ffffff', 0.4); for (const [x, y] of [[-1.35, 2.55], [-0.7, 2.95], [0, 3.15], [0.72, 2.9], [1.4, 2.6]]) { g.beginPath(); g.ellipse(x, y + 0.1, 0.08, 0.16, 0, 0, 7); g.fill(); } });
    P.innerShade(P2.shade(C.woodDark, -0.4), { alpha: 0.3, blurPx: 8 });
  };
  return [pts, paint];
}

// ---- piece 4: stone lantern --------------------------------------------------------------------------------------
function stoneLantern() {
  const pts = P2.fromDrawing((g) => {
    D.rect(g, -0.55, 0, 1.1, 0.22); D.rect(g, -0.22, 0.2, 0.44, 1.3); D.rect(g, -0.48, 1.45, 0.96, 0.62, 0.06);
    D.poly(g, [[-0.62, 2.05], [0, 2.5], [0.62, 2.05]]);
  }, { w: 1.5, h: 2.6, name: 'lantern' });
  const paint = (P) => {
    P.gradient(P2.shade(C.stone, 0.1), P2.shade(C.stoneDark, -0.12), 0.5);
    P.marks('brick', { color: P2.shade(C.stoneDark, -0.3), alpha: 0.35, size: 0.06 });
    P.layer((g) => { g.fillStyle = C.warm; g.fillRect(-0.3, 1.55, 0.6, 0.4); }, C.warm, { lip: 0.4, depth: 0.5 });
    P.glow((g) => { g.fillRect(-0.3, 1.55, 0.6, 0.4); });
    P.innerShade(P2.shade(C.stoneDark, -0.4), { alpha: 0.3, blurPx: 7 });
  };
  return [pts, paint];
}

// ---- piece 5: sheep ----------------------------------------------------------------------------------------------
function sheep() {
  const pts = P2.fromDrawing((g) => {
    D.ell(g, 0, 1.05, 0.95, 0.6, 0);
    D.ell(g, 0.95, 1.28, 0.28, 0.24, 0);
    for (const x of [-0.55, -0.25, 0.3, 0.6]) D.rect(g, x, 0, 0.13, 0.6);
  }, { w: 2.5, h: 1.7, name: 'sheep' });
  const paint = (P) => {
    P.gradient(P2.shade(C.sheep, 0.12), P2.shade(C.sheep, -0.08), 0.4);
    P.marks('dab', { color: P2.shade(C.sheep, -0.18), alpha: 0.45, size: 0.06, density: 1.6 });
    P.layer((g) => { g.fillStyle = C.sheepFace; D.ell(g, 0.95, 1.28, 0.26, 0.22, 0); for (const x of [-0.55, -0.25, 0.3, 0.6]) g.fillRect(x, 0, 0.13, 0.6); }, C.sheepFace, { lip: 0.4, depth: 0.5 });
    P.draw((g) => { g.fillStyle = '#fff'; g.beginPath(); g.arc(1.02, 1.33, 0.05, 0, 7); g.fill(); g.fillStyle = C.ink; g.beginPath(); g.arc(1.02, 1.33, 0.025, 0, 7); g.fill(); });
    P.innerShade(P2.shade(C.sheep, -0.5), { alpha: 0.25, blurPx: 7 });
  };
  return [pts, paint];
}

// ---- piece 6: low bush (fill) ------------------------------------------------------------------------------------
function bush() {
  const w = between(2.6, 3.6);
  const pts = P2.roughen(P2.shape.mound(rnd, { w, h: w * 0.55, lobes: 8, depth: 0.14 }), rnd, { amp: 0.05 });
  const paint = (P) => {
    const { box } = P;
    P.gradient(P2.shade(C.bush, 0.12), P2.shade(C.bush, -0.16), 0.4); P.felt(0.6);
    P.layer(P2.shape.mound(P.r, { w: box.w * 0.7, h: box.h * 0.7, lobes: 6, depth: 0.12 }).map(([x, y]) => [x, y + box.y0]), C.bushB, { lip: 0.7, depth: 0.75 });
    P.marks('dot', { color: C.blossom, alpha: 0.7, size: 0.05, density: 1.4 });
    P.marks('hatch', { color: P2.shade(C.bush, -0.45), alpha: 0.35, size: 0.05, angle: 0.6 });
    P.innerShade(P2.shade(C.bush, -0.5), { alpha: 0.3, blurPx: 8 });
  };
  return [pts, paint];
}

// ---- greenhouse (box fold with glass panels) ---------------------------------------------------------------------
function glassPaint(P) {
  const { box } = P;
  P.gradient(C.glass, C.glassDeep, 0.4);
  P.layer((g) => { g.fillStyle = P2.rgba('#f6f1e4', 0.5); for (let i = 1; i < 4; i++) g.fillRect(box.x0 + box.w * i / 4 - 0.02, box.y0, 0.04, box.h); for (let j = 1; j < 3; j++) g.fillRect(box.x0, box.y0 + box.h * j / 3 - 0.02, box.w, 0.04); }, C.frame, { lip: 0.5, depth: 0.4 });
  P.marks('window', { color: P2.rgba('#ffffff', 0.55), dark: P2.rgba(C.glassDeep, 0.5), size: 0.1, lit: 0.35 });
  P.innerShade(P2.shade(C.glassDeep, -0.4), { alpha: 0.3, blurPx: 8 });
}

function buildWorld() {
  // blossom trees: two rows, one landmark pair framing the arch
  for (const [x, z, s] of [[-8.5, -3, 1.15], [-12.5, -12, 1.0], [7.2, -14, 1.1], [12.5, -7, 0.95], [-4.5, -20, 1.05], [16, -18, 0.9], [-15, -6, 1.0], [14, -13, 1.0], [-10, -20, 0.95], [5, -22, 1.0]]) {
    popup(...blossomTree(), { x, z, cross: true, scale: s, sway: 0.7 });
  }
  // the wisteria arch over the path
  popup(...wisteriaArch(), { x: pathX(-6) + 0.2, z: -6, yaw: 0, scale: 1.0 });
  // greenhouse on the right
  const gh = boxFold({ w: 7.2, d: 5.0, wallH: 3.8, roofH: 1.6, paper: H.paper, seed: 33, paints: { front: glassPaint, gable: glassPaint, roof: glassPaint }, print: H.cardOpts(9, -7) });
  popup(null, null, { node: gh, height: 5.4, x: -13, z: -10, yaw: 0.42, solid: 2.6 });
  // tulip beds along the path
  for (const [x, z, yaw, s] of [[pathX(4) + 2.5, 4, -0.2, 1.0], [pathX(10) - 2.4, 10, 0.25, 0.9], [pathX(-1) - 2.6, -1, 0.1, 1.05], [pathX(-8) + 2.3, -8, -0.1, 0.9], [pathX(13) + 2.2, 13, 0.15, 0.85]]) popup(...tulipBed(), { x, z, yaw, scale: s });
  // lanterns and sheep
  for (const [x, z, s] of [[pathX(7) + 1.9, 7, 1.1], [pathX(-11) - 1.9, -11, 1.0], [pathX(-4) + 1.8, -4, 0.95], [pathX(1) - 1.8, 1, 0.95]]) popup(...stoneLantern(), { x, z, yaw: 0.1, scale: s });
  for (const [x, z, s, yaw] of [[-5.2, 3.2, 1.0, 0.4], [-3.8, 5.0, 0.9, -0.5], [-6.4, 5.8, 1.05, 0.2]]) popup(...sheep(), { x, z, yaw, scale: s });
  // low fill: bushes and small blossom shrubs, only inside the frame
  rnd = P2.rng(303);
  for (let i = 0; i < 140; i++) {
    const x = -16 + rnd() * 32, z = -22 + rnd() * 28;
    if (!H.inFrame(x, z, 0.05, 2)) continue;
    if (Math.abs(x - pathX(z)) < 1.7) continue;
    popup(...bush(), { x, z, yaw: (rnd() - 0.5) * 0.6, scale: 0.7 + rnd() * 0.45, sway: 0.4 });
  }
  // grouped fill: 4-8 different pieces per group, the sharp band should not read as empty lawn
  const groups = [[-9, 8], [-4, 12], [6, 9], [11, 3], [-13, 1], [9, -3], [-7, -7], [3, -12], [-11, -15], [13, -9]];
  for (const [gx, gz] of groups) {
    const offs = [[0, 0], [1.2, 0.6], [-1.1, 0.8], [0.5, -1.1], [-0.7, -0.9]];
    for (let k = 0; k < 4; k++) {
      const x = gx + offs[k][0], z = gz + offs[k][1];
      if (Math.abs(x - pathX(z)) < 1.6) continue;
      const kind = k % 3;
      if (kind === 0) popup(...bush(), { x, z, yaw: (rnd() - 0.5) * 0.6, scale: 0.7 + rnd() * 0.35, sway: 0.3 });
      else if (kind === 1) popup(...tulipBed(), { x, z, yaw: (rnd() - 0.5) * 0.5, scale: 0.55 + rnd() * 0.2 });
      else popup(...stoneLantern(), { x, z, yaw: (rnd() - 0.5) * 0.5, scale: 0.8 + rnd() * 0.2 });
    }
  }
  // a near cluster in the open left foreground (the sharp band was reading as empty lawn there)
  popup(...blossomTree(), { x: -11.5, z: 4.5, cross: true, scale: 1.35, sway: 0.5 });
  for (const [x, z, sc] of [[-8.5, 6.5, 1.35], [-6.2, 8.2, 1.2], [-13.2, 7.4, 1.25], [-9.5, 10.2, 1.3]]) popup(...bush(), { x, z, yaw: (rnd() - 0.5) * 0.5, scale: sc, sway: 0.25 });
  // foreground row: near the bottom edge, blurred by the lens, it stops the frame reading as empty lawn
  for (const [x, z, s2] of [[-12, 13, 1.0], [-8, 16, 0.9], [-4, 18, 1.1], [1, 19, 0.95], [6, 17, 1.0], [10, 14, 0.9], [14, 11, 1.0]]) {
    popup(...bush(), { x, z, yaw: (rnd() - 0.5) * 0.6, scale: s2, sway: 0.25 });
    popup(...tulipBed(), { x: x + 1.0, z: z - 0.9, yaw: (rnd() - 0.5) * 0.4, scale: 0.55 });
  }
  // layered hills at the far edge
  for (const [x, z, s] of [[-16, -26, 1.2], [0, -28, 1.5], [16, -26, 1.15]]) {
    const pts = P2.shape.hill(rnd, { w: 13 * s, h: 3.5 * s, bumps: 3 });
    popup(pts, (P) => { P.gradient(P2.shade(C.hill, 0.1), P2.shade(C.hillB, -0.1), 0.5); P.marks('hatch', { color: P2.shade(C.hill, -0.3), alpha: 0.25, size: 0.06, angle: 0.4 }); P.innerShade(P2.shade(C.hill, -0.5), { alpha: 0.3, blurPx: 8 }); }, { x, z, scale: 1 });
  }
  // big blurred pieces across the bottom edge sell the miniature scale
  for (const [sx, dz, s] of [[-1.05, 5.0, 1.9], [1.05, 6.4, 2.0]]) {
    const p = H.groundAt(sx, -1); if (p) popup(...blossomTree(), { x: p.x, z: p.z + dz, cross: true, scale: s, sway: 0.5 });
  }
}

if (flags.TEST) {
  popup(...blossomTree(), { x: -3.4, z: -5, cross: true, scale: 1.05 });
  popup(...wisteriaArch(), { x: 1.2, z: -7, yaw: 0 });
  popup(...tulipBed(), { x: 4.8, z: -3.5, yaw: -0.2 });
  popup(...stoneLantern(), { x: -0.5, z: -1.5, scale: 1.2 });
  popup(...sheep(), { x: 3.4, z: 1.2, yaw: 0.2 });
} else buildWorld();

// ---- film: 12 s, hold close, glide out through the garden, hold the panorama ------------------------------------
const glide = glideSchedule({ duration: 12, fps: 30, holdStart: 1.5, easeIn: 2.2, easeOut: 2.6, holdEnd: 2.2, dips: [{ at: 0.52, amount: 0.22, width: 0.12 }] });
let moodK = -1;
H.setCameraController((t, dt, ctx) => {
  const k = glide(t), e = k * k * (3 - 2 * k);
  const azim = -0.34 + 0.26 * e, dist = 46 + 20 * e, pitch = 41 + 10 * e;
  const target = [0.5, 1.4 + 0.1 * e, -6 + 1.0 * e];
  const p = polarCameraPos({ target, azim, pitchDeg: pitch, dist, time: t, drift: 0.055 });
  ctx.camera.position.set(p[0], p[1], p[2]);
  ctx.target.set(target[0], target[1], target[2]);
  const mk = Math.max(0, Math.min(1, (t - 6.5) / 3.5));
  if (Math.abs(mk - moodK) > 0.01) { H.mixMood('day', 'golden', mk); moodK = mk; }
});
H.cue(0.45, () => H.setOpen(true));

H.start();
