// pixelfx 다리 (0.149.0) — patch-gg/pixelfx (MIT, vendor/pixelfx/LICENSE · NOTICE.md) 의 코드로 그리는 픽셀 이펙트를 게임에 붙인다.
// 게임 쪽은 window.PFX 만 쓴다: spawn(이름, 월드 x, y, 옵션) · tick(dt) · draw(ctx, ox, oy, W, H)
//   한 화면 크기 픽셀 버퍼(frame) 하나에 살아 있는 이펙트를 모두 그리고, 투명 RGBA 로 합쳐 게임 캔버스 위에 얹는다 (1 월드 px = 1 이펙트 px)
import { createFrame, clearFrame, createFx, composite } from "./src/core/index.js";
import * as hitSpark from "./src/fx/impacts/hit-spark.js";
import * as critHit from "./src/fx/impacts/crit-hit.js";
import * as bluntHit from "./src/fx/impacts/blunt-hit.js";
import * as poof from "./src/fx/spawn/poof.js";
import * as pow from "./src/fx/explosions/cartoon-pow.js";
import * as heart from "./src/fx/pickups/heart-pickup.js";
import * as loot from "./src/fx/pickups/loot-beam.js";
import * as portal from "./src/fx/spawn/spawn-portal.js";
// 무기마다 (0.149.1)
import * as bulletImp from "./src/fx/impacts/bullet-impact.js";
import * as ricochet from "./src/fx/impacts/ricochet.js";
import * as shieldSpark from "./src/fx/impacts/shield-spark.js";   // 0.155.0: shield-block 의 1/4 타원 돔을 뺀 반짝임만
import * as heavyLanding from "./src/fx/impacts/heavy-landing.js";
import * as impactFrame from "./src/fx/impacts/impact-frame.js";
import * as muzzlePistol from "./src/fx/projectiles/muzzle-pistol.js";
import * as muzzleShotgun from "./src/fx/projectiles/muzzle-shotgun.js";
import * as zapHit from "./src/fx/lightning/zap-hit.js";
import * as spinSlash from "./src/fx/melee/spin-slash.js";
import * as manaBurst from "./src/fx/arcane/mana-burst.js";
import * as implosion from "./src/fx/explosions/implosion.js";
import * as plasmaExp from "./src/fx/explosions/plasma-explosion.js";
import * as flamethrower from "./src/fx/fire/flamethrower.js";
import * as acidSplash from "./src/fx/nature/acid-splash.js";
// 상자 열림 (0.150.0)
import * as collectBurst from "./src/fx/pickups/collect-burst.js";
import * as sunburst from "./src/fx/holy/sunburst.js";
import * as firework from "./src/fx/explosions/firework-burst.js";
// 적 탄 꼬리 (0.151.0 — 이 게임에서 새로 쓴 이펙트)
import * as enemyTrail from "./src/fx/projectiles/enemy-trail.js?v=0.160.0";
// 코인 (0.160.0 — pickups/coin-spin, 보스 · 몹이 떨굼)
import * as coinSpin from "./src/fx/pickups/coin-spin.js";
// 경험치 보석 (0.163.0 — 이 게임에서 새로 쓴 이펙트, PFX.sprite 로 그려 둔 칸을 되씀)
import * as xpGem from "./src/fx/pickups/xp-gem.js?v=0.163.0";
// 게임 효과 (0.164.0 — 캔버스로 그리던 고리 · 부채꼴 · 불똥을 pixelfx 로, 이 게임에서 새로 씀)
import * as ringBurst from "./src/fx/impacts/ring-burst.js?v=0.164.0";
import * as arcSweep from "./src/fx/melee/arc-sweep.js?v=0.165.0";
import * as baseballBat from "./src/fx/props/baseball-bat.js?v=0.165.0";
import * as bossRelic from "./src/fx/projectiles/boss-relic.js?v=0.168.0";   // 보스 오브제 탄 (0.168.0)
import * as chestProp from "./src/fx/props/chest.js?v=0.167.0";   // 상자 그림 (0.167.0, sprite 전용 — open 0~1)   // 야구방망이 그림 (0.165.0, sprite 전용)
import * as emberMote from "./src/fx/fire/ember-mote.js?v=0.164.0";
// 카메라 플래시 (0.152.0 — 이 게임에서 새로 쓴 이펙트)
import * as cameraFlash from "./src/fx/impacts/camera-flash.js";

// 게임 이름 → [효과, 같은 이름 최소 간격(초), 동시에 살아 있을 수 있는 수]
const KIND = {
  hit: [hitSpark, 0.06, 12], crit: [critHit, 0.12, 6], hurt: [bluntHit, 0.2, 2], kill: [poof, 0.05, 8],
  pow: [pow, 0.08, 3], boss: [pow, 0, 4], heart: [heart, 0.2, 3], loot: [loot, 0.5, 3, 2.4], portal: [portal, 0.5, 3],   // 보스 죽음도 POW (big-explosion 은 한 프레임 9ms 라 뺌)
  // 무기마다 (0.149.1)
  mpist: [muzzlePistol, 0.12, 3], mshot: [muzzleShotgun, 0.3, 2], bimp: [bulletImp, 0.07, 6], rico: [ricochet, 0.08, 6], zap: [zapHit, 0.12, 4],
  spin: [spinSlash, 0.25, 2], block: [shieldSpark, 0.1, 4], land: [heavyLanding, 0.2, 2], frame: [impactFrame, 0.3, 2], mana: [manaBurst, 0.3, 2],
  implode: [implosion, 0.3, 2], plasma: [plasmaExp, 0.25, 2], acid: [acidSplash, 0.2, 4], flame: [flamethrower, 0, 3],
  // 상자 열림 (0.150.0) — 화면(UI) 층
  cburst: [collectBurst, 0, 2], sun: [sunburst, 0, 1], firework: [firework, 0, 2],
  etrail: [enemyTrail, 0, 400],
  atrail: [enemyTrail, 0, 250],   // 아군 탄 꼬리 (0.160.0) — 같은 효과의 soft · 파랑. 넘치면 loop 가 false → 게임이 캔버스로 그림
  cflash: [cameraFlash, 0.2, 3],
  coin: [coinSpin, 0, 60],
  gem: [xpGem, 0, 0], bat: [baseballBat, 0, 0], chest: [chestProp, 0, 0], relic: [bossRelic, 0, 60],
  ring: [ringBurst, 0, 24], pip: [ringBurst, 0, 12], arc: [arcSweep, 0, 6], ember: [emberMote, 0, 40],   // 0.164.0: dur · size 를 게임이 넘김   // sprite 전용   // 땅에 떨어진 코인 하나에 하나 (PFX.loop) — 넘치면 캔버스로   // 적 곧은 탄 하나에 하나 (PFX.loop)
};
// 층 (0.150.0): world = 월드 좌표 · 1배 / uiBack · ui = 화면 좌표 · Z배 크게 (상자 열림 연출 — 뒤: 햇살 · 불꽃놀이, 앞: 반짝 터짐)
//   spawn · loop 의 옵션 layer 로 고름 (없으면 world). 화면 층은 x, y 를 화면 px 로 받는다
const UIZ = 2;
const mkLayer = z => ({ z, FX: [], LOOPS: {}, frame: null, img: null, off: null, octx: null });
const L = { world: mkLayer(1), uiBack: mkLayer(UIZ), ui: mkLayer(UIZ) };
const last = {}, SPR = new Map();   // SPR: sprite 칸 그림 (0.163.0)
let clock = 0, seed = 1;
const layerOf = o => L[o && o.layer] || L.world;
const mk = (k, ly, x, y, o) => { const K = KIND[k]; const { layer, ...rest } = o; const f = createFx(K[0], { x: Math.round(x / ly.z), y: Math.round(y / ly.z), seed: seed++, ...rest }); f.k = k; return f; };

window.PFX = {
  spawn(k, x, y, o = {}) {
    const K = KIND[k]; if (!K) return false;
    const ly = layerOf(o);
    if (clock - (last[k] ?? -9) < K[1]) return false;
    if (ly.FX.filter(f => f.k === k).length >= K[2]) return false;
    last[k] = clock;
    const f = mk(k, ly, x, y, o);
    if (f.meta.loop) f.life = o.life ?? K[3] ?? f.meta.duration;   // 반복 이펙트를 spawn 으로 띄우면 한 바퀴(또는 K[3]초) 뒤 저절로 꺼짐 — 안 그러면 영영 남음 (0.150.1)
    if (o.dur) f.end = o.dur;                                     // 길이를 게임이 정한 이펙트 (0.164.0) — 지나면 지움
    ly.FX.push(f);
    return true;
  },
  // ui: true 면 화면 층만, 아니면 월드 층만 (월드는 게임이 돌 때만 흐름)
  tick(dt, ui) {
    if (!ui) clock += dt;
    for (const ly of ui ? [L.uiBack, L.ui] : [L.world]) {
      for (const f of ly.FX) { f.update(dt); if (f.life && !f.ending && (f.age = (f.age || 0) + dt) >= f.life) { f.ending = true; f.stop(); } }
      for (let i = ly.FX.length - 1; i >= 0; i--) if (ly.FX[i].done() || (ly.FX[i].end && ly.FX[i].t >= ly.FX[i].end)) ly.FX.splice(i, 1);
    }
  },
  // 이어지는 이펙트 (화염방사기 불길 · 상자 햇살): 켜진 동안 자리 · 각도를 따라가고, 꺼지면 천천히 사라짐 (0.149.1)
  loop(key, k, on, x, y, o = {}) {
    const ly = layerOf(o);
    let f = ly.LOOPS[key];
    if (f && (f.done() || !ly.FX.includes(f))) { f = null; delete ly.LOOPS[key]; }
    if (!on) { if (f) { f.options.dead = true; f.stop(); delete ly.LOOPS[key]; } return; }   // dead: 머리는 바로 지우고 꼬리만 사그라듦 (0.151.0)
    if (!f) { const K = KIND[k]; if (!K || ly.FX.filter(g => g.k === k).length >= K[2]) return false; f = mk(k, ly, x, y, o); ly.FX.push(f); ly.LOOPS[key] = f; }
    const { layer, ...rest } = o;
    f.options.x = Math.round(x / ly.z); f.options.y = Math.round(y / ly.z); Object.assign(f.options, rest);
    return true;
  },
  // 칸 그림 (0.163.0): 순수 반복 이펙트의 한 칸을 작은 캔버스로 그려 두고 되씀 — 수백 개 그릴 것(경험치 보석)용. key 가 같으면 같은 그림
  //   돌려줌: {cv, ox, oy} — 게임이 (x - ox, y - oy) 에 drawImage
  sprite(k, key, o, t) {
    const K = KIND[k]; if (!K) return null;
    const mod = K[0], m = mod.meta, sz = m.size, og = m.origin, nF = Math.max(1, Math.round(m.duration * m.fps)), fi = Math.floor(t * m.fps) % nF;
    const id = k + '|' + key + '|' + fi;
    let c = SPR.get(id); if (c) return c;
    const fr = createFrame(sz[0], sz[1]); fr.ox = 0; fr.oy = 0; clearFrame(fr);
    const f = createFx(mod, { x: og[0], y: og[1], ...o }); f.update(fi / m.fps); f.draw(fr);
    const img = new ImageData(sz[0], sz[1]); composite(fr, img.data, null);
    const cv = document.createElement("canvas"); cv.width = sz[0]; cv.height = sz[1]; cv.getContext("2d").putImageData(img, 0, 0);
    c = { cv, ox: og[0], oy: og[1] }; if (SPR.size < 3000) SPR.set(id, c);
    return c;
  },
  clear(ui) { for (const ly of ui ? [L.uiBack, L.ui] : [L.world]) { ly.FX.length = 0; for (const k in ly.LOOPS) delete ly.LOOPS[k]; } },
  count(ui) { return ui ? L.uiBack.FX.length + L.ui.FX.length : L.world.FX.length; },
  // 월드 층: 월드로 translate(ox, oy) 된 상태에서 부름 — 화면 왼쪽 위 = 월드 (-ox, -oy)
  // 화면 층: draw(ctx, 0, 0, W, H, 'uiBack' | 'ui') — 화면 좌표 상태에서
  //   화면 전체가 아니라 살아 있는 이펙트들이 차지하는 네모(meta.size · origin 의 합)만 버퍼로 — 합치기(composite) 비용을 줄임
  draw(ctx, ox, oy, W, H, name = 'world') {
    const ly = L[name], FX = ly.FX, z = ly.z; if (!FX.length) return;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const f of FX) {
      const o = f.options, m = f.meta, sz = o.size || m.size || [128, 128], og = o.size ? [sz[0] / 2, sz[1] / 2] : m.origin || [sz[0] / 2, sz[1] / 2], fl = o.flip;   // size: 인스턴스마다 (0.164.0 — 반지름이 정해지는 고리)
      if (o.angle) {                                              // 돌린 이펙트: 원점에서 가장 먼 모서리까지를 반지름으로 한 네모 (0.152.0 — 안 그러면 돌린 쪽이 잘림)
        const rr = Math.ceil(Math.hypot(Math.max(og[0], sz[0] - og[0]), Math.max(og[1], sz[1] - og[1])));
        x0 = Math.min(x0, o.x - rr); y0 = Math.min(y0, o.y - rr); x1 = Math.max(x1, o.x + rr); y1 = Math.max(y1, o.y + rr); continue;
      }
      const lx = o.x - (fl ? sz[0] - og[0] : og[0]), ty = o.y - og[1];
      x0 = Math.min(x0, lx); y0 = Math.min(y0, ty); x1 = Math.max(x1, lx + sz[0]); y1 = Math.max(y1, ty + sz[1]);
    }
    x0 = Math.floor(Math.max(x0, -ox / z)); y0 = Math.floor(Math.max(y0, -oy / z)); x1 = Math.ceil(Math.min(x1, (-ox + W) / z)); y1 = Math.ceil(Math.min(y1, (-oy + H) / z));
    const w = x1 - x0, h = y1 - y0; if (w <= 0 || h <= 0) return;
    if (!ly.frame || ly.frame.w !== w || ly.frame.h !== h) {
      ly.frame = createFrame(w, h); ly.img = new ImageData(w, h);
      if (!ly.off) { ly.off = document.createElement("canvas"); ly.octx = ly.off.getContext("2d"); }
      ly.off.width = w; ly.off.height = h;
    }
    ly.frame.ox = x0; ly.frame.oy = y0;
    clearFrame(ly.frame);
    for (const f of FX) f.draw(ly.frame);
    composite(ly.frame, ly.img.data, null);
    ly.octx.putImageData(ly.img, 0, 0);
    ctx.save(); ctx.imageSmoothingEnabled = false; ctx.drawImage(ly.off, x0 * z, y0 * z, w * z, h * z); ctx.restore();
  },
};
