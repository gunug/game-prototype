// 적 탄 꼬리 (game-survivor 0.151.0 에서 새로 씀 — pixelfx 규약을 따른 시뮬레이션 이펙트)
// 탄이 지나온 자리를 그대로 따라 그리는 꼬리: 물결 · 나선 탄도 휘어진 길이 그대로 보여 다음 자리를 짐작할 수 있다.
// faint: 머리 · 불티 · 빛 없이 가늘고 옅은 꼬리만 (곡사 탄 — 날아가는 동안 판정이 없어 눈에 띄지 않게, 0.152.0)
// soft: 아군 탄 (0.160.0) — 불티 · 빛 없이 작은 머리와 옅은 꼬리. 적 탄이 가장 눈에 띄게 한 단계 낮춤 (팔레트는 게임이 파랑으로 넘김)
// 게임이 매 프레임 options.x, y 를 탄 자리로 옮긴다 (PFX.loop). 꺼지면(options.dead) 머리는 바로 사라지고 꼬리만 사그라든다.
import { Rng, fit, clamp, WHITE } from "../../core/index.js";

export const meta = {
  name: "Enemy trail",
  desc: "A hostile red slug: a white-hot pip in a red rim, trailing a tapering ribbon laid along the exact path it flew, cooling to dark red, shedding embers.",
  tags: ["projectile", "trail", "enemy", "loop"],
  size: [140, 140],
  origin: [70, 70],
  duration: 1,
  loop: true,
  fps: 30,
  bg: "dark",
  options: { palette: ["#2a0610", "#5c0d1c", "#9a1428", "#d8243a", "#ff4d5e", "#ff8a94", "#ffd0d4", "#ffffff"], r: 4, tail: 0.32, faint: false, soft: false, seed: 2, demo: false },
};

const MAXL = 62;                                                  // 꼬리가 캔버스를 넘지 않게 (원점에서 이 거리까지만)

export function create(o) {
  const R = new Rng(o.seed);
  const hist = [];                                                // 지나온 자리 {x, y, age} — 절대 좌표
  const embers = [];                                              // 떨어지는 불티 {x, y, vx, vy, age, life}
  let t = 0, emit = 0;
  const here = () => o.demo ? { x: (t * 110) % 150 - 75, y: Math.sin(t * 9) * 16 } : { x: o.x ?? 0, y: o.y ?? 0 };   // demo: 미리 보기용으로 스스로 물결치며 감
  return {
    update(dt) {
      t += dt;
      for (const h of hist) h.age += dt;
      while (hist.length && hist[0].age > o.tail) hist.shift();
      for (const e of embers) { e.age += dt; e.x += e.vx * dt; e.y += e.vy * dt; e.vx *= 0.96; e.vy *= 0.96; }
      for (let i = embers.length - 1; i >= 0; i--) if (embers[i].age > embers[i].life) embers.splice(i, 1);
      if (o.dead) return;
      const p = here(), l = hist[hist.length - 1];
      if (!l || Math.hypot(p.x - l.x, p.y - l.y) >= 1) hist.push({ x: p.x, y: p.y, age: 0 });
      if (o.demo && l && Math.abs(p.x - l.x) > 40) hist.length = 0, hist.push({ x: p.x, y: p.y, age: 0 });
      if (!o.faint && !o.soft && (emit -= dt) <= 0 && l) {                               // 불티: 꼬리 쪽으로 조금 밀려나며 흩어짐
        emit = R.range(0.04, 0.09);
        const vx = p.x - l.x, vy = p.y - l.y, d = Math.hypot(vx, vy) || 1;
        embers.push({ x: p.x, y: p.y, vx: -vx / d * R.range(10, 30) + R.range(-14, 14), vy: -vy / d * R.range(10, 30) + R.range(-14, 14), age: 0, life: R.range(0.2, 0.4) });
      }
    },
    draw(p) {
      const C = fit(o.palette, 8), c = here(), ox = c.x, oy = c.y;   // 그림 원점 = 지금 자리 (painter 가 o.x, o.y 로 옮겨 둠)
      const loc = (h) => ({ x: clamp(h.x - ox, -MAXL, MAXL), y: clamp(h.y - oy, -MAXL, MAXL) });
      const r = o.r, sa = o.soft ? 0.5 : 1;                       // soft: 꼬리 진하기 반
      // 꼬리: 오래된 쪽부터 — 굵기는 머리 쪽 r → 끝 0.5, 색은 분홍빛 흰 → 빨강 → 검붉음
      const n = hist.length;
      for (let i = 1; i < n; i++) {
        const a = loc(hist[i - 1]), b = loc(hist[i]), u = clamp(1 - hist[i].age / o.tail);   // u: 1 = 머리 쪽
        if (o.faint) { p.blend(b.x, b.y, u > 0.5 ? C[4] : C[3], 0.45 * u); if (u > 0.4) p.blend(a.x, a.y, C[3], 0.3 * u); continue; }   // 옅은 꼬리: 1px 반투명
        const w = 0.5 + (r * 1.5 - 0.5) * u * u;
        const col = u > 0.8 ? C[6] : u > 0.55 ? C[5] : u > 0.3 ? C[4] : u > 0.12 ? C[3] : C[2];
        if (w >= 1.2) p.beam(a.x, a.y, b.x, b.y, w, col, (0.55 + 0.45 * u) * sa);
        else p.line(a.x, a.y, b.x, b.y, col, (0.25 + 0.75 * u) * sa);
        if (!o.soft && u > 0.5 && i % 2 === 0) p.light(b.x, b.y, C[4], 0.35 * u);
      }
      for (const e of embers) {                                   // 불티
        const k = 1 - e.age / e.life;
        p.dot(e.x - ox, e.y - oy, k > 0.6 ? C[6] : k > 0.3 ? C[4] : C[2], 0.4 + 0.6 * k);
      }
      if (o.dead || o.faint) return;
      if (o.soft) { p.circle(0, 0, r, C[3]); p.circle(0, 0, Math.max(1, r * 0.5), C[5]); return; }   // 아군: 테 · 흰 심 · 빛 없이
      // 머리: 검붉은 테 → 빨강 → 흰 심 (어두운 바닥 · 밝은 바닥 모두에서 또렷하게)
      p.circle(0, 0, r + 1, C[1]);
      p.circle(0, 0, r, C[4]);
      p.circle(0, 0, Math.max(1, r * 0.55), C[6]);
      p.px(0, 0, WHITE);
      p.glow(0, 0, r * 3, C[4], 0.5);
    },
  };
}
