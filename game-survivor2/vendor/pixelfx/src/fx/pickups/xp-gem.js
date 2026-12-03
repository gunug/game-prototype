// 경험치 보석 (game-survivor 0.163.0 에서 새로 씀 — pixelfx 규약을 따른 순수 이펙트)
// 뾰족 수(points)만큼 끝이 난 보석: 2 = 마름모, 3 · 4 · 5 … 뾰족 별. 면마다 빛을 왼쪽 위에서 받아 밝고 어두운 면이 갈림.
// 화려하지 않게: 옅은 빛 한 겹 + 흰 점 하나, 가끔 위 끝에서 작게 반짝.
// 게임은 PFX.sprite 로 한 번 그려 둔 칸 그림을 되씀 (보석이 수백 개라 매 프레임 그리지 않음)
import { fit, WHITE } from "../../core/index.js";

export const meta = {
  name: "XP gem",
  desc: "A small faceted experience gem with n points (2 = a diamond, then 3-, 4-, 5-pointed stars), lit from the top left, with a quiet glint that winks now and then.",
  tags: ["pickup", "gem", "xp", "loop"],
  size: [32, 32],
  origin: [16, 16],
  duration: 1.6,
  loop: true,
  fps: 10,
  bg: "dark",
  options: { palette: ["#06202a", "#0b3d52", "#13607f", "#1f8fb8", "#44ccff", "#8fe3ff", "#d2f5ff", "#ffffff"], points: 2, r: 5, seed: 1 },
};

const LX = -0.7071, LY = -0.7071;                                  // 빛이 오는 쪽 (왼쪽 위)

export function draw(p, t, o) {
  const C = fit(o.palette, 8), n = Math.max(2, Math.round(o.points)), R = Math.max(3, o.r);
  const ri = n === 2 ? R * 0.62 : R * (n === 3 ? 0.45 : 0.5);      // 안쪽 꼭짓점 (2 뾰족은 납작한 마름모)
  const at = (i, rr) => { const a = -Math.PI / 2 + i * Math.PI / n; return [Math.cos(a) * rr, Math.sin(a) * rr]; };
  const star = (ro, rI) => Array.from({ length: n * 2 }, (_, i) => at(i, i % 2 ? rI : ro));
  p.glow(0, 0, R * 1.6, C[4], 0.16);
  p.poly(star(R + 1, ri + 1), C[1]);                               // 테두리
  // 면: 끝 하나마다 두 쪽 (가운데 · 끝 · 양옆 안쪽 꼭짓점). 면이 향한 쪽이 빛 쪽이면 밝게
  for (let i = 0; i < n * 2; i += 2) {
    const tip = at(i, R);
    for (const j of [i - 1, i + 1]) {
      const inn = at((j + n * 2) % (n * 2), ri), cx = (tip[0] + inn[0]) / 3, cy = (tip[1] + inn[1]) / 3, d = Math.hypot(cx, cy) || 1;
      const k = (cx * LX + cy * LY) / d;
      p.poly([[0, 0], tip, inn], k > 0.45 ? C[6] : k > 0 ? C[5] : k > -0.5 ? C[4] : C[3]);
    }
  }
  p.px(-Math.round(R * 0.3), -Math.round(R * 0.35), WHITE);       // 흰 점
  const ph = t / meta.duration;                                     // 한 바퀴에 한 번, 위 끝에서 작게 반짝
  if (ph < 0.14) {
    const k = Math.sin((ph / 0.14) * Math.PI), y = -R;
    p.dot(0, y, WHITE, k);
    if (k > 0.5) { p.dot(-1, y, C[6], k * 0.8); p.dot(1, y, C[6], k * 0.8); p.dot(0, y - 1, C[6], k * 0.8); p.dot(0, y + 1, C[6], k * 0.8); }
    p.light(0, y, C[6], 0.5 * k);
  }
}
