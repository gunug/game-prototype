// 방패 반짝 (game-survivor 0.155.0 에서 새로 씀 — shield-block 에서 반쪽 돔(1/4 타원)을 빼고 반짝임만 남김)
// 스파크 · 반짝이 · 빛은 shield-block 과 같은 결: Sprite Fusion's open-source shield
// (https://www.spritefusion.com/pixel-art-vfx/shield), MIT License, Copyright (c) 2026 Hugo Duprez.
// 원점 = 부딪힌 자리. 하얀 별 → 노란 불꽃이 튀고, 푸른 반짝이가 둥글게 퍼졌다 떠오르며 사라짐.
import { Particles, Lights, P, Rng, fit, smooth, TAU, WHITE } from "../../core/index.js";
import { star, spikes } from "./lib.js";

export const meta = {
  name: "Shield spark",
  desc: "A blow glances off a shield: a white star at the point of contact, sparks fly off, and a ring of blue glints bursts out and floats away.",
  tags: ["impact", "block", "shield", "spark", "one-shot"],
  size: [96, 96],
  origin: [48, 52],
  duration: 0.7,
  loop: false,
  fps: 30,
  bg: "dark",
  options: {
    palette: ["#151a3d", "#212f6b", "#2c58aa", "#3a8bd8", "#62c8f4", "#a6ecff", "#dcfbff", "#ffffff"],
    sparks: ["#fff3a6", "#ffe26b", "#ff8a2a", "#f2561d"],
    seed: 12,
  },
};

export function create(o) {
  const C = fit(o.palette, 8), S = fit(o.sparks, 4), R = new Rng(o.seed), floor = () => 99;
  const ps = new Particles({ rng: R, ground: floor, sparks: S });
  const lights = new Lights();
  const sp = spikes(R, 8, 0.2, { len: [5, 8], w: [1.4, 1.9], fwd: 1.2, back: 0.3 });

  lights.add(0, 0, 34, S[1], 0.6, 0.18);
  lights.add(0, 0, 12, WHITE, 0.7, 0.06);
  // 튀는 불꽃: 사방으로, 위쪽이 조금 더
  for (let i = 0; i < 12; i++) {
    const a = R.range(0, TAU), v = R.range(110, 260);
    ps.spawn(P.SPARK, 0, 0, Math.cos(a) * v, Math.sin(a) * v - 40, R.range(0.12, 0.35), WHITE, 1, i > 8 ? R.range(0.01, 0.04) : 0);
  }
  // 푸른 반짝이: 둥글게 퍼졌다가 천천히 떠오름
  for (let i = 0; i < 10; i++) {
    const a = (i / 10) * TAU + R.range(-0.2, 0.2), v = R.range(40, 80);
    ps.spawn(P.STAR, Math.cos(a) * 3, Math.sin(a) * 3, Math.cos(a) * v, Math.sin(a) * v - 15, R.range(0.3, 0.5), R.chance(0.5) ? C[6] : C[5], R.range(0.8, 1.5), R.range(0, 0.05));
  }

  let t = 0;
  return {
    update(dt) {
      t += dt;
      if (t > 0.1 && t < 0.4 && R.chance(0.4)) {                  // 남은 빛 알갱이가 위로
        const a = R.range(0, TAU), r = R.range(4, 12);
        ps.spawn(P.STAR, Math.cos(a) * r, Math.sin(a) * r, R.range(-8, 8), -R.range(15, 40), R.range(0.2, 0.34), R.chance(0.5) ? C[6] : C[5], R.range(0.6, 1.2));
      }
      ps.update(dt);
      lights.update(dt);
    },
    draw(p) {
      if (t < 0.03) star(p, 0, 0, sp, 1, 1, [S[3], S[0], S[1], WHITE], 1, 2);
      else if (t < 0.06) star(p, 0, 0, sp, 1.25, 0.55, [S[3], S[1], S[2], S[0]], 1, 2);
      ps.draw(p);
      p.glow(0, 0, 18, C[4], 0.45 * Math.exp(-t / 0.08) + 0.15 * (1 - smooth(0.1, 0.5, t)));
      lights.draw(p);
    },
  };
}
