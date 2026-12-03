// 카메라 플래시 (game-survivor 0.152.0 에서 새로 씀 — pixelfx 규약을 따른 시뮬레이션 이펙트)
// 렌즈에서 하얗게 터지는 번쩍: 1~2 프레임 흰 원판 → 가로로 긴 네 갈래 별빛 · 앞쪽 부채로 뻗는 빛살 → 반짝이가 흩어지며 사라짐.
// 오른쪽을 본다 (angle 로 돌림). 원점 = 렌즈.
import { Rng, fit, clamp, ease, sparkle, WHITE } from "../../core/index.js";

export const meta = {
  name: "Camera flash",
  desc: "A camera flash: a one-frame white disc at the lens, a long four-point star, pale rays fanning forward, then glints drift off and wink out.",
  tags: ["impact", "flash", "light", "camera"],
  size: [168, 132],
  origin: [44, 66],
  duration: 0.6,
  loop: false,
  fps: 30,
  bg: "dark",
  options: { palette: ["#0a1a33", "#16305c", "#2a5490", "#4a86c8", "#7ab8ef", "#b6dcff", "#e6f4ff", "#ffffff"], spread: 0.6, seed: 4 },
};

export function create(o) {
  const C = fit(o.palette, 8), R = new Rng(o.seed);
  const rays = [];                                                // 앞쪽 부채 빛살
  for (let i = 0; i < 7; i++) rays.push({ a: (i / 6 - 0.5) * 2 * o.spread + R.range(-0.06, 0.06), L: R.range(70, 112), w: R.range(0.5, 1) });
  const glints = [];                                              // 흩어지는 반짝이
  for (let i = 0; i < 10; i++) {
    const a = R.range(-o.spread, o.spread), sp = R.range(40, 120);
    glints.push({ x: 0, y: 0, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, d: R.range(0.04, 0.12), life: R.range(0.25, 0.45), s: R.range(1.5, 3.5) });
  }
  let t = 0;
  return {
    update(dt) {
      t += dt;
      for (const g of glints) if (t > g.d) { g.x += g.vx * dt; g.y += g.vy * dt; g.vx *= 0.93; g.vy *= 0.93; }
    },
    draw(p) {
      // 1) 흰 원판 (처음 두 프레임) — 눈부심
      if (t < 0.07) { p.circle(0, 0, 9 - t * 60, WHITE); p.glow(0, 0, 56, C[6], 1); }
      // 2) 네 갈래 별빛: 가로로 길게, 빠르게 줄어듦
      const k = clamp(1 - t / 0.32), e = ease.outQuart ? ease.outQuart(k) : k;
      if (k > 0) {
        const H = 44 * e, V = 16 * e;
        p.line(-H, 0, H, 0, (u) => (Math.abs(u - 0.5) < 0.12 ? WHITE : C[6]), (u) => 1 - Math.abs(u - 0.5) * 1.6);
        p.line(0, -V, 0, V, C[6], (u) => 1 - Math.abs(u - 0.5) * 1.6);
        p.circle(0, 0, 1 + 3 * e, WHITE);
        p.glow(0, 0, 26 * e + 6, C[5], 0.7 * e);
      }
      // 3) 앞쪽 부채 빛살: 뻗어 나갔다가 옅어짐
      const rk = clamp(1 - t / 0.4), grow = clamp(t / 0.08);
      if (rk > 0) for (const r of rays) {
        const L = r.L * ease.outQuart(grow), x1 = Math.cos(r.a) * L, y1 = Math.sin(r.a) * L;
        p.line(Math.cos(r.a) * 6, Math.sin(r.a) * 6, x1, y1, (u) => (u < 0.3 ? C[7] : u < 0.65 ? C[6] : C[5]), (u) => rk * r.w * (1 - u * 0.85));
        p.glowLine(0, 0, x1 * 0.6, y1 * 0.6, 4, C[5], 0.18 * rk);
      }
      // 4) 반짝이
      for (const g of glints) {
        const a = t - g.d; if (a < 0 || a > g.life) continue;
        const q = 1 - a / g.life;
        sparkle(p, g.x, g.y, g.s * q + 0.5, q > 0.5 ? WHITE : C[6], C[5], 0.5 * q);
      }
    },
  };
}
