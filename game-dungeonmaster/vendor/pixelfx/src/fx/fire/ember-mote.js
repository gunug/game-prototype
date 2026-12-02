// 불똥 하나 (game-survivor 0.164.0 에서 새로 씀 — 불붙은 몹 위 캔버스 불똥을 pixelfx 로)
// 두세 칸 불똥이 흔들리며 떠올라 노랑 → 주황 → 검붉게 식고 꺼진다. dur 은 게임이 정함
import { fit, rand } from "../../core/index.js";

export const meta = {
  name: "Ember mote",
  desc: "One small ember wobbles up off a burning body, cooling from yellow through orange to a dull red speck before it winks out.",
  tags: ["fire", "ember", "particle", "one-shot"],
  size: [24, 32],
  origin: [12, 26],
  duration: 1,
  loop: false,
  fps: 30,
  bg: "dark",
  options: { palette: ["#1a0602", "#4a1006", "#8a2208", "#c8400c", "#f07018", "#ffa830", "#ffe070", "#fff6d0"], dur: 0.5, rise: 12, seed: 1 },
};

export function draw(p, t, o) {
  const D = o.dur || 0.5; if (t >= D) return;
  const C = fit(o.palette, 8), k = t / D, y = -o.rise * (1 - (1 - k) * (1 - k)), x = Math.sin(t * 14 + rand(0, o.seed, 1) * 6) * 1.5;
  const c = k < 0.25 ? C[7] : k < 0.5 ? C[6] : k < 0.75 ? C[5] : C[3];
  p.dot(x, y, c, 1);
  if (k < 0.6) { p.dot(x, y + 1, C[4], 0.9); p.dot(x + 1, y, C[5], 0.6); }
  p.light(x, y, C[5], 0.5 * (1 - k));
}
