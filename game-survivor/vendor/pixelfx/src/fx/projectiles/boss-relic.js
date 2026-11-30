// 보스 오브제 탄 (game-survivor 0.168.0 에서 새로 씀 — pixelfx 규약을 따른 시뮬레이션 이펙트)
// 보스마다 고유한 물건이 돌며 천천히 날아옴: 붉은 빛무리 · 고동치는 고리 · 둘레를 도는 불티 · 지나온 길에 남는 붉은 잔상 · 떨어지는 불똥.
//   kind: tire (거구 우두머리) · crown (도심의 왕) · shell (포격 하사) · medal (기지의 장군) · flask (실험체 X) · gear (연구소장)
// 게임이 매 프레임 options.x, y 를 탄 자리로 옮긴다 (PFX.loop). 꺼지면(options.dead) 물건은 바로 사라지고 잔상 · 불똥만 사그라든다.
import { Rng, fit, clamp, TAU, WHITE } from "../../core/index.js";

export const meta = {
  name: "Boss relic",
  desc: "A boss's signature object spins slowly toward you in a red halo, a pulsing ring and orbiting sparks, leaving a red afterglow trail and dropping embers.",
  tags: ["projectile", "enemy", "boss", "loop"],
  size: [120, 120],
  origin: [60, 60],
  duration: 1.2,
  loop: true,
  fps: 30,
  bg: "dark",
  options: { palette: ["#2a0610", "#5c0d1c", "#9a1428", "#d8243a", "#ff4d5e", "#ff8a94", "#ffd0d4", "#ffffff"], kind: "tire", r: 8, spin: 5, seed: 3, demo: false },
};

const MAXL = 50;
const OBJ = {                                                        // 물건마다 색 (적 것 — 빛 · 잔상은 늘 빨강)
  tire: ["#0c0c10", "#22222a", "#3c3c48", "#8a8a96"],
  crown: ["#5a3008", "#c08010", "#ffd040", "#fff4b0"],
  shell: ["#4a2c08", "#a07020", "#e0b048", "#fff0b0"],
  medal: ["#5a3008", "#c08010", "#ffd040", "#fff4b0"],
  flask: ["#203040", "#5a7a90", "#b8d8e8", "#ffffff"],
  gear: ["#202428", "#4a5058", "#8a929c", "#d0d6de"],
};

export function create(o) {
  const R = new Rng(o.seed), hist = [], embers = [];
  let t = 0, emit = 0;
  const here = () => o.demo ? { x: Math.cos(t * 1.2) * 30, y: Math.sin(t * 1.2) * 20 } : { x: o.x ?? 0, y: o.y ?? 0 };
  return {
    update(dt) {
      t += dt;
      for (const h of hist) h.age += dt;
      while (hist.length && hist[0].age > 0.45) hist.shift();
      for (const e of embers) { e.age += dt; e.x += e.vx * dt; e.y += e.vy * dt; e.vy += 30 * dt; }
      for (let i = embers.length - 1; i >= 0; i--) if (embers[i].age > embers[i].life) embers.splice(i, 1);
      if (o.dead) return;
      const p = here(), l = hist[hist.length - 1];
      if (!l || Math.hypot(p.x - l.x, p.y - l.y) >= 1) hist.push({ x: p.x, y: p.y, age: 0 });
      if ((emit -= dt) <= 0) {
        emit = R.range(0.03, 0.07);
        const a = R.range(0, TAU), d = R.range(4, o.r + 3);
        embers.push({ x: p.x + Math.cos(a) * d, y: p.y + Math.sin(a) * d, vx: R.range(-12, 12), vy: R.range(-20, 4), age: 0, life: R.range(0.25, 0.5) });
      }
    },
    draw(p) {
      const C = fit(o.palette, 8), c = here(), ox = c.x, oy = c.y, r = o.r;
      const loc = (h) => ({ x: clamp(h.x - ox, -MAXL, MAXL), y: clamp(h.y - oy, -MAXL, MAXL) });
      for (let i = 1; i < hist.length; i++) {                         // 잔상: 굵고 붉은 띠가 식어 감
        const a = loc(hist[i - 1]), b = loc(hist[i]), u = clamp(1 - hist[i].age / 0.45);
        p.beam(a.x, a.y, b.x, b.y, 1 + r * 0.9 * u * u, u > 0.6 ? C[4] : u > 0.3 ? C[3] : C[2], 0.35 + 0.4 * u);
      }
      for (const e of embers) { const k = 1 - e.age / e.life; p.dot(e.x - ox, e.y - oy, k > 0.6 ? C[6] : k > 0.3 ? C[4] : C[2], 0.5 + 0.5 * k); }
      if (o.dead) return;
      const pu = 0.5 + 0.5 * Math.sin(t * 9);
      p.glow(0, 0, r * 2.6, C[4], 0.45 + 0.2 * pu);                  // 빛무리
      p.ring(0, 0, r + 3 + pu * 2, 1, C[5], 0.55 + 0.35 * pu);       // 고동치는 고리
      for (let i = 0; i < 3; i++) {                                   // 둘레를 도는 불티
        const a = t * 4 + (i / 3) * TAU, d = r + 5;
        p.dot(Math.cos(a) * d, Math.sin(a) * d, WHITE); p.light(Math.cos(a) * d, Math.sin(a) * d, C[5], 0.6);
      }
      drawObj(p, o.kind, r, t * o.spin, fit(OBJ[o.kind] || OBJ.tire, 4), C);
    },
  };
}

function drawObj(p, kind, r, a, M, C) {
  const cs = Math.cos(a), sn = Math.sin(a);
  const rt = (x, y) => [x * cs - y * sn, x * sn + y * cs];
  const poly = (pts, col) => p.poly(pts.map(([x, y]) => rt(x, y)), col);
  if (kind === "tire") {                                              // 타이어: 검은 고무 · 홈 · 은색 휠
    p.circle(0, 0, r, M[1]); p.ring(0, 0, r, 1, M[0]);
    for (let i = 0; i < 8; i++) { const q = rt(Math.cos(i / 8 * TAU) * (r - 1), Math.sin(i / 8 * TAU) * (r - 1)); p.dot(q[0], q[1], M[2]); }
    p.circle(0, 0, r * 0.45, M[3]); p.circle(0, 0, r * 0.2, M[1]);
    const q = rt(r * 0.3, 0); p.dot(q[0], q[1], WHITE);
  } else if (kind === "crown") {                                      // 왕관: 금 · 뾰족 셋 · 붉은 보석
    poly([[-r, r * 0.5], [r, r * 0.5], [r, -r * 0.7], [r * 0.5, -r * 0.1], [0, -r], [-r * 0.5, -r * 0.1], [-r, -r * 0.7]], M[2]);
    poly([[-r, r * 0.5], [r, r * 0.5], [r, r * 0.15], [-r, r * 0.15]], M[1]);
    for (const x of [-r * 0.55, 0, r * 0.55]) { const q = rt(x, r * 0.32); p.dot(q[0], q[1], C[4]); }
    const q = rt(0, -r + 1); p.dot(q[0], q[1], M[3]);
  } else if (kind === "shell") {                                      // 포탄: 놋쇠 몸통 · 붉은 탄두
    poly([[-r, -r * 0.4], [r * 0.3, -r * 0.4], [r * 0.3, r * 0.4], [-r, r * 0.4]], M[2]);
    poly([[r * 0.3, -r * 0.4], [r, 0], [r * 0.3, r * 0.4]], C[3]);
    poly([[-r, -r * 0.4], [-r * 0.6, -r * 0.4], [-r * 0.6, r * 0.4], [-r, r * 0.4]], M[1]);
    const q = rt(-r * 0.2, -r * 0.25); p.dot(q[0], q[1], M[3]);
  } else if (kind === "medal") {                                      // 훈장: 금 별 · 붉은 가운데
    const pts = []; for (let i = 0; i < 10; i++) { const rr = i % 2 ? r * 0.45 : r, an = -Math.PI / 2 + i * Math.PI / 5; pts.push([Math.cos(an) * rr, Math.sin(an) * rr]); }
    poly(pts, M[2]); p.circle(0, 0, r * 0.3, C[3]); const q = rt(-r * 0.2, -r * 0.4); p.dot(q[0], q[1], M[3]);
  } else if (kind === "flask") {                                      // 시험관: 유리 · 붉은 약물 · 거품
    poly([[-r * 0.3, -r], [r * 0.3, -r], [r * 0.3, -r * 0.2], [r * 0.8, r * 0.8], [-r * 0.8, r * 0.8], [-r * 0.3, -r * 0.2]], M[1]);
    poly([[-r * 0.55, r * 0.2], [r * 0.55, r * 0.2], [r * 0.8, r * 0.8], [-r * 0.8, r * 0.8]], C[4]);
    const q = rt(-r * 0.1, -r * 0.6); p.dot(q[0], q[1], M[3]); const b = rt(r * 0.2, r * 0.45); p.dot(b[0], b[1], C[6]);
  } else {                                                            // 톱니: 회색 이 여덟 · 붉은 가운데
    for (let i = 0; i < 8; i++) { const an = i / 8 * TAU; poly([[Math.cos(an - 0.2) * r * 0.7, Math.sin(an - 0.2) * r * 0.7], [Math.cos(an - 0.15) * r, Math.sin(an - 0.15) * r], [Math.cos(an + 0.15) * r, Math.sin(an + 0.15) * r], [Math.cos(an + 0.2) * r * 0.7, Math.sin(an + 0.2) * r * 0.7]], M[2]); }
    p.circle(0, 0, r * 0.72, M[2]); p.circle(0, 0, r * 0.35, C[3]); const q = rt(-r * 0.4, -r * 0.3); p.dot(q[0], q[1], M[3]);
  }
}
