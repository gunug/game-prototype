// 야구방망이 (game-survivor 0.165.0 에서 새로 씀 — 손에 든 무기 그림을 pixelfx 로)
// 오른쪽(+x)을 향한 나무 방망이 한 자루: 왼쪽 끝 둥근 손잡이 마개 · 검은 그립 테이프 · 굵어지는 몸통 · 둥근 끝.
// 위에서 빛을 받아 윗면이 밝고 아랫면이 어두움. 움직임 없는 한 칸 — 게임은 PFX.sprite 로 한 번 그려 두고 돌려 씀
// 원점 = 손잡이 끝(쥐는 자리), len = 길이 (px)
import { fit } from "../../core/index.js";

export const meta = {
  name: "Baseball bat",
  desc: "A wooden baseball bat lying to the right: a round knob, black grip tape, a body that swells into a rounded barrel, lit from above with a pale top edge.",
  tags: ["prop", "weapon", "bat", "still"],
  size: [40, 16],
  origin: [3, 8],
  duration: 1,
  loop: true,
  fps: 1,
  bg: "dark",
  options: {
    palette: ["#1e0f06", "#3d200c", "#6a3a16", "#9a5e28", "#c4884a", "#e0b070", "#f4d8a4", "#fff4dc"],
    grip: ["#0a0a0e", "#1c1c24", "#34343f", "#5a5a68"],
    len: 30, seed: 1,
  },
};

export function draw(p, t, o) {
  const C = fit(o.palette, 8), G = fit(o.grip, 4), L = o.len;
  const half = x => { const u = x / L; return u < 0.32 ? 1.2 : 1.2 + Math.min(1, (u - 0.32) / 0.5) ** 1.4 * 2.2; };   // 반 굵기: 손잡이 가늘고 몸통으로 갈수록 굵음
  for (let x = 0; x <= L; x++) {
    const h = x > L - 2 ? half(x) * (x === L ? 0.55 : 0.85) : half(x), grip = x / L < 0.3;   // 끝은 둥글게
    for (let y = -Math.ceil(h); y <= Math.ceil(h); y++) {
      if (Math.abs(y) > h + 0.35) continue;
      const v = (y + h) / (2 * h);                                   // 0 = 윗면 … 1 = 아랫면
      const edge = Math.abs(y) > h - 0.6;
      let c;
      if (grip) c = edge ? G[0] : v < 0.35 ? G[3] : v < 0.7 ? G[2] : G[1];
      else c = edge ? (v < 0.5 ? C[3] : C[1]) : v < 0.3 ? C[6] : v < 0.55 ? C[5] : v < 0.8 ? C[4] : C[3];
      if (grip && !edge && x % 3 === 0) c = G[1];                   // 테이프 감은 줄
      p.px(x, y, c);
    }
  }
  p.circle(-1, 0, 2, C[2]); p.px(-1, -1, C[4]);                      // 손잡이 마개
}
