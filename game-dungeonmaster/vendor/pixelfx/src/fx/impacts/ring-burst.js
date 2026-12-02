// 고리 터짐 (game-survivor 0.164.0 에서 새로 씀 — 캔버스로 그리던 범위 고리들을 pixelfx 로)
// 범위 피해 · 방패 깨짐 · 바리케이드 충격파 · 소화기 거품 · 맞은 자리 터짐을 한 효과로: 픽셀 고리가 r 까지 퍼지며 식어 사라진다.
//   shape: 'circle' | 'square' (바리케이드 칸 둘레) · spikes: 가시 수 (맞은 자리) · bubbles: 거품 방울 수 (소화기) · fill: 안쪽을 옅게 칠함
//   dur: 이 인스턴스 길이 (초, 게임이 정함 — bridge 가 dur 이 지나면 지움) · r: 끝 반지름 (px) · r0: 시작 비율
import { fit, TAU, WHITE, rand } from "../../core/index.js";

export const meta = {
  name: "Ring burst",
  desc: "A pixel ring snaps out to a set radius and cools away: white rim, hot sparks on the edge, an optional faint fill, spikes or foam bubbles. Sized and timed by the game.",
  tags: ["impact", "ring", "aoe", "one-shot"],
  size: [96, 96],
  origin: [48, 48],
  duration: 1,
  loop: false,
  fps: 30,
  bg: "dark",
  options: { palette: ["#06102a", "#0d1f5c", "#14409a", "#2470d8", "#4da6ff", "#8ac8ff", "#d0ecff", "#ffffff"], r: 40, r0: 0.55, dur: 0.3, shape: "circle", spikes: 0, bubbles: 0, fill: 0.12, w: 2, seed: 1 },
};

export function draw(p, t, o) {
  const D = o.dur || 0.3; if (t >= D) return;
  const C = fit(o.palette, 8), k = t / D, e = 1 - (1 - k) * (1 - k), R = o.r * (o.r0 + (1 - o.r0) * e), al = 1 - k * k;
  const w = Math.max(1, Math.round((o.w + 1) * (1 - k) + 0.5));
  const rim = k < 0.12 ? WHITE : k < 0.35 ? C[6] : k < 0.7 ? C[5] : C[4];
  if (o.shape === "square") {
    if (o.fill) p.rect(-R, -R, R * 2, R * 2, C[4], o.fill * al);
    for (let i = 0; i < w; i++) {                                   // 네 변 (두께만큼 안쪽으로 겹침)
      const q = R - i;
      p.line(-q, -q, q, -q, rim, al); p.line(q, -q, q, q, rim, al); p.line(q, q, -q, q, rim, al); p.line(-q, q, -q, -q, rim, al);
    }
    for (let i = 0; i < 4; i++) p.dot((i & 1 ? 1 : -1) * R, (i & 2 ? 1 : -1) * R, WHITE, al);   // 모서리 반짝
    return;
  }
  if (o.fill) p.disc(0, 0, R, C[3], o.fill * al);
  if (k < 0.1) p.disc(0, 0, R * 0.35, WHITE, 0.5 * (1 - k / 0.1));  // 처음 한 칸: 가운데 번쩍
  p.ring(0, 0, R, w, rim, al);
  const n = Math.max(6, Math.round(R / 5));                          // 테두리 불티: 고리 바깥으로 조금 튐
  for (let i = 0; i < n; i++) {
    const a = (i / n) * TAU + rand(i, o.seed, 1) * 0.5, d = R + 1 + 5 * e * rand(i, o.seed, 2);
    if (rand(i, o.seed, 3) < 0.6) p.dot(Math.cos(a) * d, Math.sin(a) * d, k < 0.4 ? WHITE : C[6], al);
  }
  for (let i = 0; i < (o.spikes | 0); i++) {                         // 가시 (맞은 자리)
    const a = (i / o.spikes) * TAU + rand(i, o.seed, 4) * 0.3;
    p.line(Math.cos(a) * R * 0.45, Math.sin(a) * R * 0.45, Math.cos(a) * R, Math.sin(a) * R, C[5], al);
  }
  for (let i = 0; i < (o.bubbles | 0); i++) {                        // 거품 방울 (소화기)
    const a = (i / o.bubbles) * TAU + rand(i, o.seed, 5) * 0.4, d = R * 0.9, br = 1.5 + (i % 3);
    p.circle(Math.cos(a) * d, Math.sin(a) * d, br * (1 - k * 0.5), C[6], al * 0.85);
  }
  p.glow(0, 0, R * 0.6, C[4], 0.12 * al);
}
