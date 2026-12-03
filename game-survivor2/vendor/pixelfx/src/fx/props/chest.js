// 보물 상자 (game-survivor 0.167.0 에서 새로 씀 — 캔버스 상자를 pixelfx 로)
// 쿼터뷰 나무 상자: 앞면 · 윗면이 보이는 몸통, 금속 띠(등급 색) · 금 자물쇠, 뚜껑은 뒤쪽 경첩을 축으로 젖혀짐.
//   open: 0 (닫힘) … 1 (젖혀짐 ≈ 110°). 열리면 안에서 빛이 샘. 움직임 없는 한 칸 — 게임이 open 을 바꿔 가며 PFX.sprite 로 그려 두고 씀
//   (달그락 흔들림 · 뛰어오름은 게임이 칸 그림을 돌리고 옮겨서)
// 원점 = 상자 바닥 가운데
import { fit, WHITE } from "../../core/index.js";

export const meta = {
  name: "Chest",
  desc: "A three-quarter view wooden chest with metal bands and a gold lock; the lid swings back on a rear hinge as `open` goes 0 to 1, light spilling out of the opening.",
  tags: ["prop", "chest", "loot", "still"],
  size: [48, 48],
  origin: [24, 38],
  duration: 1,
  loop: true,
  fps: 1,
  bg: "dark",
  options: {
    wood: ["#1a0c04", "#3a1d0a", "#5e3314", "#80481e", "#a0602a", "#c07c3a", "#d89a56", "#f0c080"],
    band: ["#101a2a", "#1c3050", "#2c5088", "#4078c0", "#64a0e8", "#98c8ff", "#d0e8ff", "#ffffff"],
    gold: ["#4a2c08", "#a06810", "#f0b424", "#fff0a0"],
    glow: ["#c08020", "#ffd860", "#fff3b0", "#ffffff"],
    open: 0, seed: 1,
  },
};

const HW = 12, BH = 10, D = 8, K = 0.75, LH = 5;                      // 반폭 · 몸통 앞면 높이 · 깊이 · 깊이를 화면 위로 비추는 비율 · 뚜껑 앞면 높이

export function draw(p, t, o) {
  const Wd = fit(o.wood, 8), B = fit(o.band, 8), Gd = fit(o.gold, 4), L = fit(o.glow, 4), op = Math.max(0, Math.min(1, o.open));
  const yT = -BH;                                                    // 몸통 앞면 윗변 (화면 y)
  const S = (d, h) => yT - h - d * K;                               // (깊이, 높이) → 화면 y
  const quad = (x0, x1, a, b, c, d2, col, al = 1) => p.poly([[x0, a], [x1, b], [x1, c], [x0, d2]], col, al);
  // 몸통 앞면
  p.rect(-HW, yT, HW * 2, BH, Wd[4]);
  for (let y = yT + 3; y < 0; y += 3) p.line(-HW, y, HW - 1, y, Wd[3], 0.8);   // 판자 줄
  p.line(-HW, -1, HW - 1, -1, Wd[1]);                               // 바닥 그늘
  p.rect(-HW, yT, 1, BH, Wd[5]); p.rect(HW - 1, yT, 1, BH, Wd[2]);   // 왼쪽 밝게 · 오른쪽 어둡게
  for (const bx of [-8, 6]) { p.rect(bx, yT, 2, BH, B[4]); p.rect(bx, yT, 1, BH, B[6]); }   // 띠
  // 안쪽 (뚜껑이 들리면 보임): 어두운 속 + 빛
  const inner = S(D, 0);
  quad(-HW + 1, HW - 1, yT, yT, inner, inner, Wd[0]);
  if (op > 0.05) {
    const a = Math.min(1, op * 1.6);
    p.rect(-HW + 2, inner + 1, HW * 2 - 4, yT - inner - 1, L[1], a);   // 안에 든 빛 (금빛)
    p.rect(-HW + 4, inner + 2, HW * 2 - 8, yT - inner - 3, L[2], a);
    p.line(-HW + 5, inner + 3, HW - 6, inner + 3, L[3], a);
    p.glow(0, (yT + inner) / 2, 16 + 10 * op, L[2], 0.45 * op);
  }
  // 뚜껑: 경첩 (깊이 D, 높이 0) 둘레로 th 만큼 젖혀짐
  const th = op * 1.95, c = Math.cos(th), s = Math.sin(th);
  const R = (d, h) => { const vd = d - D, vh = h; return S(D + vd * c + vh * s, -vd * s + vh * c); };
  const fb = R(0, 0), ft = R(0, LH), bt = R(D, LH), bb = R(D, 0);   // 앞아래 · 앞위 · 뒤위 · 뒤아래 (화면 y)
  const lidTop = (col) => quad(-HW, HW, ft, ft, bt, bt, col);
  const lidFront = (col) => quad(-HW, HW, fb, fb, ft, ft, col);
  if (th < 1.2) {                                                     // 닫힘 · 조금 들림: 윗면이 위로, 앞면이 앞으로
    lidTop(Wd[6]); lidFront(Wd[5]);
    p.line(-HW, Math.round(ft), HW - 1, Math.round(ft), Wd[7]);       // 윗모서리 빛
    for (const bx of [-8, 6]) { p.poly([[bx, ft], [bx + 2, ft], [bx + 2, bt], [bx, bt]], B[5]); p.poly([[bx, fb], [bx + 2, fb], [bx + 2, ft], [bx, ft]], B[4]); }
    p.rect(-2, Math.round(fb) - 3, 4, 5, Gd[2]); p.rect(-1, Math.round(fb) - 1, 2, 2, Gd[0]); p.px(-2, Math.round(fb) - 3, Gd[3]);   // 자물쇠
  } else {                                                            // 젖혀짐: 뚜껑 안쪽(아랫면)이 보임
    quad(-HW, HW, bb, bb, fb, fb, Wd[2]);
    lidFront(Wd[3]);
    for (const bx of [-8, 6]) p.poly([[bx, bb], [bx + 2, bb], [bx + 2, fb], [bx, fb]], B[3]);
    p.rect(-2, Math.round(Math.min(fb, ft)) - 1, 4, 3, Gd[1]);
  }
  if (op > 0.6) for (let i = 0; i < 5; i++) {                         // 안에서 솟는 빛 알갱이
    const x = -8 + i * 4, y = inner - 2 - ((t * 20 + i * 7) % 10) * op;
    p.dot(x, y, L[3], 0.7 * op);
  }
}
