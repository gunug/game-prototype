// 부채꼴 휘두름 (game-survivor 0.164.0 에서 새로 씀 — 야구방망이 · 카메라의 캔버스 부채꼴을 pixelfx 로)
// 오른쪽(+x)을 향한 부채꼴: 띠가 r0 에서 r 까지 밖으로 퍼지며 식음 (swing). flash: 부채꼴 전체가 한 번 하얗게 번쩍하고 옅어짐 (카메라).
//   angle (painter 가 돌림) · half: 반각 (라디안) · dur: 이 인스턴스 길이 (bridge 가 지움)
import { fit, WHITE, rand } from "../../core/index.js";

export const meta = {
  name: "Arc sweep",
  desc: "A fan-shaped sweep to the right: a cooling band races from the body out to the reach with a bright leading edge and specks; or (flash) the whole fan blinks white once.",
  tags: ["melee", "swing", "arc", "one-shot"],
  size: [96, 96],
  origin: [48, 48],
  duration: 1,
  loop: false,
  fps: 30,
  bg: "dark",
  options: { palette: ["#06102a", "#0d1f5c", "#14409a", "#2470d8", "#4da6ff", "#8ac8ff", "#d0ecff", "#ffffff"], r0: 12, r: 40, half: 0.8, dur: 0.2, flash: false, band: 14, seed: 1 },
};

export function draw(p, t, o) {
  const D = o.dur || 0.2; if (t >= D) return;
  const C = fit(o.palette, 8), k = t / D, al = 1 - k * 0.75, h = Math.min(Math.PI - 0.01, o.half);
  if (o.flash) {                                                      // 카메라: 부채꼴 전체 → 옅어짐, 테두리만 조금 남음
    p.arc(0, 0, o.r, o.r - o.r0, -h, h, WHITE, 0.18 * (1 - k));
    p.arc(0, 0, o.r, 2, -h, h, C[6], 0.6 * (1 - k));
    return;
  }
  const e = 1 - (1 - k) * (1 - k), ro = o.r0 + (o.r - o.r0) * e, bw = Math.max(2, Math.min(o.band, ro - o.r0));
  p.arc(0, 0, ro, bw, -h, h, (u, v) => (v > 0.75 ? C[6] : v > 0.4 ? C[5] : C[4]), (u, v) => al * (0.35 + 0.5 * v) * Math.min(1, Math.min(u, 1 - u) * 6));   // 띠: 바깥이 밝고 양끝은 흐림
  p.arc(0, 0, ro, 2, -h, h, k < 0.2 ? WHITE : C[6], al);            // 앞선 테
  for (let i = 0; i < 6; i++) {                                       // 떨어지는 반짝 점
    const a = -h + 2 * h * rand(i, o.seed, 1), d = ro - bw * rand(i, o.seed, 2);
    p.dot(Math.cos(a) * d, Math.sin(a) * d, C[7], al * 0.8);
  }
}
