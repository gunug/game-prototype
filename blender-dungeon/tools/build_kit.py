"""던전 조립 키트 — Blender 5.2 스크립트.

  blender -b -P tools/build_kit.py -- --render     # kit/dungeon_kit.blend · kit/glb/*.glb · 미리보기 2장

규칙 (모든 파츠 공통)
  - 2m 격자. 원점 = 격자 점(모서리), 바닥 높이 z 0.
  - 벽 · 아치 · 횃불은 x 0→2 로 뻗고, 두께 0.5 는 격자선(y 0) 가운데 (y -0.25 ~ 0.25).
    z 축으로 90° 돌리면 y 0→2 로 뻗는 벽이 된다. 횃불은 +y 쪽 벽면에 붙음.
  - 바닥 · 계단은 x 0→2, y 0→(2|4) 칸을 채움. 계단은 +y 쪽으로 오르내림.
  - 텍스처는 ../textures (make_textures.py) — 면마다 주된 축으로 평면 투영한 UV (월드 m 기준) 라
    격자에 맞춰 놓으면 이웃 파츠와 무늬가 이어진다.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "textures"
KIT = ROOT / "kit"
G = 2.0          # 격자
H = 3.0          # 벽 높이
T = 0.25         # 벽 두께의 반
UVS = {"wall": 5.0, "floor": 8.0, "dark": 5.0}   # 텍스처 한 장이 덮는 m


# ---------------------------------------------------------------- 재질
def tex_mat(name, file, color, rough=0.85, bump=0.35):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    p = TEX / file
    if not p.exists():
        b.inputs["Base Color"].default_value = (*color, 1)
        return m
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(p), check_existing=True)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    nt.links.new(img.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(img.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def tex_mat_dark(name, file, tint):
    """같은 벽 텍스처를 어둡게 — 벽 윗면 · 아치 테"""
    m = tex_mat(name, file, tint)
    nt = m.node_tree
    img = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if img:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        sock = lambda io, ident: next(x for x in io if x.identifier == ident)
        sock(mix.inputs, "B_Color").default_value = (*tint, 1)
        nt.links.new(img.outputs["Color"], sock(mix.inputs, "A_Color"))
        nt.links.new(sock(mix.outputs, "Result_Color"), nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def flat_mat(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ---------------------------------------------------------------- 메시 도우미
def box(bm, x0, y0, z0, x1, y1, z1, mat=0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    bmesh.ops.scale(bm, vec=(x1 - x0, y1 - y0, z1 - z0), verts=vs)
    bmesh.ops.translate(bm, vec=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), verts=vs)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat
    return vs


def arch_prism(bm, x0, x1, spring, y0, y1, z0=0.0, seg=20):
    """XZ 평면 아치 윤곽(직사각 + 반원)을 y0→y1 로 밀어낸 기둥"""
    r = (x1 - x0) / 2
    cx = (x0 + x1) / 2
    pts = [(x0, z0), (x1, z0), (x1, spring)]
    pts += [(cx + r * math.cos(math.pi * i / seg), spring + r * math.sin(math.pi * i / seg)) for i in range(1, seg)]
    pts += [(x0, spring)]
    front = [bm.verts.new((x, y0, z)) for x, z in pts]
    back = [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], back[i], back[j], front[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def bm_to_obj(name, bm, mats, coll):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def boolean_diff(ob, cutter_bm, coll):
    """ob 에서 cutter 를 빼고 결과 메시로 바꿈 (모디파이어 적용 대신 평가된 메시를 씀)"""
    cut = bm_to_obj(ob.name + "_cut", cutter_bm, [], coll)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", cut, "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.remove(mod)
    ob.data = new
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)


def finish_mesh(ob, kinds, top_dark=None, top_th=0.7):
    """면마다 주된 축으로 평면 투영 UV. kinds[material_index] = UVS 키.
    top_dark: 이 재질 번호의 위를 보는 면(z+)을 그 번호로 바꿈 (벽 윗면 어둡게)"""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if top_dark:
        src, dst = top_dark
        for f in bm.faces:
            if f.material_index == src and f.normal.z > top_th:
                f.material_index = dst
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        s = UVS.get(kinds.get(f.material_index, "wall"), 5.0)
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            p = lp.vert.co
            u, v = {0: (p.y, p.z), 1: (p.x, p.z), 2: (p.x, p.y)}[ax]
            lp[uv].uv = (u / s, v / s)
    bm.to_mesh(ob.data)
    bm.free()
    for p in ob.data.polygons:
        p.use_smooth = False


# ---------------------------------------------------------------- 파츠
def part_wall(M, coll):
    bm = bmesh.new()
    box(bm, 0, -T, 0, G, T, H, 0)
    ob = bm_to_obj("Wall", bm, [M["wall"], M["dark"]], coll)
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1))
    return [ob]


def part_arch(M, coll):
    w, spring = 1.2, 1.6            # 구멍 폭 · 반원이 시작하는 높이 (꼭대기 2.2)
    x0, x1 = (G - w) / 2, (G + w) / 2
    bm = bmesh.new()
    box(bm, 0, -T, 0, G, T, H, 0)
    ob = bm_to_obj("Arch", bm, [M["wall"], M["dark"]], coll)
    cut = bmesh.new()
    arch_prism(cut, x0, x1, spring, -1, 1, z0=-0.1)
    boolean_diff(ob, cut, coll)

    # 테 — 구멍 둘레 0.15 폭, 벽면보다 0.05 튀어나옴
    fb = bmesh.new()
    arch_prism(fb, x0 - 0.15, x1 + 0.15, spring, -T - 0.05, T + 0.05)
    fr = bm_to_obj("ArchFrame", fb, [M["wall"], M["dark"]], coll)
    for p in fr.data.polygons:
        p.material_index = 1
    cut = bmesh.new()
    arch_prism(cut, x0, x1, spring, -1, 1, z0=-0.1)
    boolean_diff(fr, cut, coll)
    for p in fr.data.polygons:
        p.material_index = 1

    # 하나로 합침
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.from_mesh(fr.data)
    bm.to_mesh(ob.data)
    bm.free()
    bpy.data.objects.remove(fr)
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1))
    return [ob]


# ---------------------------------------------------------------- 도우미 (2차)
def prism_xz(bm, pts, y0, y1, mat=0):
    """XZ 평면 다각형을 y0→y1 로 밀어낸 기둥"""
    f = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    faces = [bm.faces.new(f), bm.faces.new(list(reversed(b)))]
    n = len(pts)
    faces += [bm.faces.new((f[i], b[i], b[(i + 1) % n], f[(i + 1) % n])) for i in range(n)]
    for fc in faces:
        fc.material_index = mat
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def prism_xy(bm, pts, z0, z1, mat=0):
    """XY 평면 다각형을 z0→z1 로 밀어낸 기둥"""
    f = [bm.verts.new((x, y, z0)) for x, y in pts]
    b = [bm.verts.new((x, y, z1)) for x, y in pts]
    faces = [bm.faces.new(f), bm.faces.new(list(reversed(b)))]
    n = len(pts)
    faces += [bm.faces.new((f[i], b[i], b[(i + 1) % n], f[(i + 1) % n])) for i in range(n)]
    for fc in faces:
        fc.material_index = mat
    bmesh.ops.recalc_face_normals(bm, faces=faces)


def thick_line(pts, w):
    """꺾은선 → 가운데가 두껍고 양끝이 뾰족한 띠 다각형 (금 · 홈 자르개)"""
    left, right = [], []
    n = len(pts)
    for i, (x, z) in enumerate(pts):
        a = Vector(pts[max(i - 1, 0)])
        b = Vector(pts[min(i + 1, n - 1)])
        d = (b - a).normalized()
        nx, nz = -d.y, d.x
        k = w * math.sin(math.pi * (i + 0.5) / n)           # 양끝 가늘게
        left.append((x + nx * k, z + nz * k))
        right.append((x - nx * k, z - nz * k))
    return left + list(reversed(right))


def rbox(bm, size, center, rot=(0, 0, 0), mat=0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    bmesh.ops.scale(bm, vec=size, verts=vs)
    bmesh.ops.rotate(bm, verts=vs, cent=(0, 0, 0), matrix=Euler(tuple(math.radians(a) for a in rot)).to_matrix())
    bmesh.ops.translate(bm, vec=center, verts=vs)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat


def rock(bm, rng, center, r, mat=1, squash=0.7):
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
    vs = res["verts"]
    for v in vs:
        v.co *= rng.uniform(0.85, 1.12)
    bmesh.ops.rotate(bm, verts=vs, cent=(0, 0, 0),
                     matrix=Euler((rng.uniform(0, 6.3), rng.uniform(0, 6.3), rng.uniform(0, 6.3))).to_matrix())
    for v in vs:
        v.co.z *= squash
    bmesh.ops.translate(bm, verts=vs, vec=center)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mat


# ---------------------------------------------------------------- 원형 계단
SP_R0, SP_R1, SP_N, SP_T = 0.3, 1.7, 16, 0.22   # 기둥 반지름 · 단 바깥 반지름 · 단 수 · 단 두께


def spiral(M, coll, up):
    """2×2칸(4×4m). 가운데 (2, 2). 첫 단은 -y 변 쪽(-90°)에서 시작, 반시계로 한 바퀴 → 같은 쪽 ±3m"""
    c = (G, G)
    rise, da = H / SP_N, 2 * math.pi / SP_N
    bm = bmesh.new()
    for k in range(SP_N):
        a0 = -math.pi / 2 + k * da
        a1 = a0 + da * 1.06                                # 이웃 단과 살짝 겹침
        top = rise * (k + 1) * (1 if up else -1)
        outer = [(c[0] + SP_R1 * math.cos(a0 + (a1 - a0) * i / 4), c[1] + SP_R1 * math.sin(a0 + (a1 - a0) * i / 4))
                 for i in range(5)]
        inner = [(c[0] + SP_R0 * 0.9 * math.cos(a), c[1] + SP_R0 * 0.9 * math.sin(a)) for a in (a1, a0)]
        prism_xy(bm, outer + inner, top - SP_T, top, 0)
    # 가운데 기둥 (위 끝에 둥근 머리)
    z0, z1 = (0.0, H + 0.9) if up else (-H, 0.9)
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=SP_R0, radius2=SP_R0, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=r["verts"], vec=(c[0], c[1], (z0 + z1) / 2))
    for f in {f for v in r["verts"] for f in v.link_faces}:
        f.material_index = 1
    r = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=SP_R0 * 1.25)
    bmesh.ops.translate(bm, verts=r["verts"], vec=(c[0], c[1], z1))
    for f in {f for v in r["verts"] for f in v.link_faces}:
        f.material_index = 1
    name = "SpiralUp" if up else "SpiralDown"
    mats = [M["dark"], M["wall"], M["wall"], M["floor"]]
    ob = bm_to_obj(name, bm, mats, coll)
    if not up:
        spiral_shell(ob, mats, coll, c)
    finish_mesh(ob, {0: "dark", 1: "wall", 2: "wall", 3: "floor"})
    return [ob]


SH_R0, SH_R1, CAP_T = 1.75, 2.0, 0.2   # 둥근 외벽 안 · 밖 반지름, 위층 바닥판 두께


def cylinder(bm, c, r, z0, z1, seg=48):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=res["verts"], vec=(c[0], c[1], (z0 + z1) / 2))


def spiral_shell(ob, mats, coll, c):
    """내림 원형 계단의 둥근 외벽(-H ~ -CAP_T, 아래층 쪽 -y 에 아치 출구) + 위층 바닥판(4×4, 둥근 구멍)"""
    # 둥근 외벽
    bm = bmesh.new()
    cylinder(bm, c, SH_R1, -H, -CAP_T)
    ring = bm_to_obj("Shell", bm, mats, coll)
    cut = bmesh.new()
    cylinder(cut, c, SH_R0, -H - 0.5, 0.5)
    boolean_diff(ring, cut, coll)
    cut = bmesh.new()
    arch_prism(cut, c[0] - 0.65, c[0] + 0.65, -H + 1.6, -0.6, c[1] - 1.2, z0=-H - 0.2)   # 출구 (폭 1.3 · 높이 2.25)
    boolean_diff(ring, cut, coll)
    for p in ring.data.polygons:
        p.material_index = 2
    # 위층 바닥판 — 윗면은 바닥 재질, 나머지는 어두운 돌
    bm = bmesh.new()
    box(bm, 0, 0, -CAP_T, 2 * G, 2 * G, 0, 1)
    cap = bm_to_obj("Cap", bm, mats, coll)
    cut = bmesh.new()
    cylinder(cut, c, SH_R0, -1, 1)
    boolean_diff(cap, cut, coll)
    for p in cap.data.polygons:
        p.material_index = 3 if p.normal.z > 0.7 and p.center.z > -0.01 else 0
    # 하나로
    bm = bmesh.new()
    for o in (ob, ring, cap):
        bm.from_mesh(o.data)
    bm.to_mesh(ob.data)
    bm.free()
    bpy.data.objects.remove(ring)
    bpy.data.objects.remove(cap)


def part_spiral_up(M, coll):
    return spiral(M, coll, True)


def part_spiral_down(M, coll):
    return spiral(M, coll, False)


# ---------------------------------------------------------------- 벽 변형
def part_wall_cracked(M, coll):
    bm = bmesh.new()
    box(bm, 0, -T, 0, G, T, H, 0)
    ob = bm_to_obj("WallCracked", bm, [M["wall"], M["dark"]], coll)
    cutters = [   # (XZ 다각형, y0, y1) — 겹치는 자르개를 한 메시에 넣으면 불리언이 비어 버려서 하나씩 뺌
        ([(1.45, 3.2), (2.2, 3.2), (2.2, 2.2), (1.95, 2.35), (1.8, 2.6), (1.6, 2.75)], -1, 1),          # 떨어진 귀퉁이
        (thick_line([(0.85, 3.1), (1.0, 2.6), (0.8, 2.15), (1.05, 1.65), (0.9, 1.15), (1.1, 0.7), (1.0, 0.35)], 0.08),
         T - 0.12, 1),                                                                                 # 앞면 큰 금
        (thick_line([(1.02, 1.6), (1.35, 1.5), (1.5, 1.2)], 0.055), T - 0.09, 1),                       # 갈래
        (thick_line([(0.3, -0.1), (0.45, 0.5), (0.25, 0.95), (0.5, 1.4), (0.4, 1.8)], 0.07), -1, -T + 0.12),  # 뒷면
    ]
    for pts, y0, y1 in cutters:
        cut = bmesh.new()
        prism_xz(cut, pts, y0, y1)
        boolean_diff(ob, cut, coll)
    print("  cracked broken faces", darken_broken(ob))
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1))
    return [ob]


def darken_broken(ob):
    """벽 앞 · 뒤 · 옆 · 윗면이 아닌 면(불리언으로 생긴 금 · 구멍 안쪽)을 어두운 재질(1)로"""
    n = 0
    for p in ob.data.polygons:
        c = p.center
        on_face = abs(abs(c.y) - T) < 0.004 or c.x < 0.004 or c.x > G - 0.004 or c.z < 0.004 or c.z > H - 0.004
        if not on_face:
            p.material_index = 1
            n += 1
    return n


def part_wall_half(M, coll):
    """윗부분이 부서져 1~1.8m 만 남은 벽"""
    pts = [(0, 0), (G, 0), (G, 1.45), (1.8, 1.6), (1.62, 1.3), (1.4, 1.42), (1.18, 1.05), (0.95, 1.25),
           (0.72, 1.55), (0.5, 1.8), (0.3, 1.62), (0.12, 1.75), (0, 1.6)]
    bm = bmesh.new()
    prism_xz(bm, pts, -T, T, 0)
    rng = random.Random(3)
    for x, z in ((0.45, 0.12), (1.3, 0.1), (1.75, 0.1)):                       # 발치 부스러기 (+y 쪽)
        rock(bm, rng, (x, T + 0.25, z), rng.uniform(0.1, 0.17))
    ob = bm_to_obj("WallHalf", bm, [M["wall"], M["dark"]], coll)
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1), top_th=0.35)
    return [ob]


def part_wall_hole(M, coll):
    bm = bmesh.new()
    box(bm, 0, -T, 0, G, T, H, 0)
    ob = bm_to_obj("WallHole", bm, [M["wall"], M["dark"]], coll)
    cut = bmesh.new()
    prism_xz(cut, [(0.5, 0.95), (0.85, 0.7), (1.2, 0.82), (1.5, 0.75), (1.55, 1.2), (1.42, 1.55), (1.5, 1.9),
                   (1.2, 2.1), (0.95, 1.95), (0.7, 2.05), (0.48, 1.7), (0.6, 1.3)], -1, 1)
    boolean_diff(ob, cut, coll)
    print("  hole broken faces", darken_broken(ob))
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    rng = random.Random(5)
    for x in (0.7, 1.05, 1.4):                                                  # 구멍에서 떨어진 돌 (+y 쪽)
        rock(bm, rng, (x, T + rng.uniform(0.2, 0.6), 0.1), rng.uniform(0.1, 0.16))
    bm.to_mesh(ob.data)
    bm.free()
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1))
    return [ob]


def part_wall_collapsed(M, coll):
    """밑동만 남고 벽 조각 · 돌이 +y 쪽 바닥에 깔림"""
    bm = bmesh.new()
    prism_xz(bm, [(0, 0), (G, 0), (G, 0.55), (1.7, 0.35), (1.45, 0.6), (1.1, 0.3), (0.8, 0.5), (0.5, 0.25),
                  (0.25, 0.7), (0, 0.5)], -T, T, 0)
    # 넘어진 벽 덩어리 — 누운 판 (두께 0.5 가 높이가 됨)
    rbox(bm, (1.15, 0.95, 0.45), (0.75, 1.0, 0.16), (4, -3, 9), 0)
    rbox(bm, (0.7, 0.75, 0.42), (1.6, 1.25, 0.14), (-5, 6, -17), 0)
    rbox(bm, (0.55, 0.5, 0.4), (0.95, 1.85, 0.12), (8, 2, 31), 0)
    rng = random.Random(11)
    for _ in range(9):                                                         # 벽돌 낱개
        rbox(bm, (0.32, 0.16, 0.14), (rng.uniform(0.1, 1.9), rng.uniform(0.35, 2.0), 0.06),
             (0, 0, rng.uniform(0, 180)), 0)
    for _ in range(10):                                                        # 돌 부스러기
        rock(bm, rng, (rng.uniform(0.1, 1.9), rng.uniform(0.3, 1.9), 0.05), rng.uniform(0.06, 0.15))
    ob = bm_to_obj("WallCollapsed", bm, [M["wall"], M["dark"]], coll)
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1), top_th=0.35)
    return [ob]


def part_rubble(M, coll):
    """칸 하나(2×2) 가운데 돌 무더기"""
    bm = bmesh.new()
    rng = random.Random(21)
    rock(bm, rng, (1.0, 1.0, 0.0), 0.75, squash=0.45)                         # 바탕 둔덕
    for _ in range(26):
        a, d = rng.uniform(0, 2 * math.pi), abs(rng.gauss(0, 0.45))
        x, y = 1.0 + d * math.cos(a), 1.0 + d * math.sin(a)
        z = max(0.05, 0.42 - d * 0.55)
        rock(bm, rng, (x, y, z), rng.uniform(0.08, 0.22))
    for _ in range(5):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.2, 0.8)
        rbox(bm, (0.32, 0.16, 0.14), (1 + d * math.cos(a), 1 + d * math.sin(a), max(0.07, 0.35 - d * 0.4)),
             (rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(0, 180)), 0)
    ob = bm_to_obj("Rubble", bm, [M["wall"], M["dark"]], coll)
    finish_mesh(ob, {0: "wall", 1: "dark"})
    return [ob]


def part_torch(M, coll):
    mx, mz = G / 2, 2.0              # 벽 가운데, 높이 2m
    bm = bmesh.new()
    box(bm, mx - 0.1, T, mz - 0.18, mx + 0.1, T + 0.04, mz + 0.18, 0)    # 벽판
    box(bm, mx - 0.03, T, mz - 0.03, mx + 0.03, T + 0.22, mz + 0.03, 0)  # 팔
    # 손잡이 (기울어진 원기둥) + 받침 잔
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.035, radius2=0.05, depth=0.5)
    bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=Euler((math.radians(-25), 0, 0)).to_matrix())
    bmesh.ops.translate(bm, verts=r["verts"], vec=(mx, T + 0.25, mz + 0.12))
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.05, radius2=0.11, depth=0.12)
    bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=Euler((math.radians(-25), 0, 0)).to_matrix())
    bmesh.ops.translate(bm, verts=r["verts"], vec=(mx, T + 0.36, mz + 0.38))
    ob = bm_to_obj("Torch", bm, [M["iron"]], coll)
    for p in ob.data.polygons:
        p.use_smooth = True

    fb = bmesh.new()
    r = bmesh.ops.create_uvsphere(fb, u_segments=12, v_segments=8, radius=0.1)
    bmesh.ops.scale(fb, vec=(1, 1, 1.6), verts=r["verts"])
    bmesh.ops.translate(fb, verts=r["verts"], vec=(mx, T + 0.39, mz + 0.53))
    fl = bm_to_obj("TorchFlame", fb, [M["flame"]], coll)
    for p in fl.data.polygons:
        p.use_smooth = True
    fl.parent = ob

    ld = bpy.data.lights.new("TorchLight", "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = 250, (1.0, 0.55, 0.22), 0.1
    lo = bpy.data.objects.new("TorchLight", ld)
    lo.location = (mx, T + 0.6, mz + 0.55)
    coll.objects.link(lo)
    lo.parent = ob
    return [ob, fl, lo]


def part_floor(M, coll):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((0, 0, 0), (G, 0, 0), (G, G, 0), (0, G, 0))]
    bm.faces.new(vs)
    ob = bm_to_obj("Floor", bm, [M["floor"]], coll)
    finish_mesh(ob, {0: "floor"})
    return [ob]


FT = 0.25   # 바닥 변형 판 두께 (윗면 z 0)


def floor_slab(name, M, coll):
    bm = bmesh.new()
    box(bm, 0, 0, -FT, G, G, 0, 0)
    return bm_to_obj(name, bm, [M["floor"], M["dark"]], coll)


def darken_floor(ob):
    """판의 윗 · 아랫면 · 네 옆면이 아닌 면(금 · 구멍 안쪽)을 어두운 재질(1)로"""
    n = 0
    for p in ob.data.polygons:
        c = p.center
        on = (c.z > -0.004 or c.z < -FT + 0.004 or c.x < 0.004 or c.x > G - 0.004
              or c.y < 0.004 or c.y > G - 0.004)
        if not on and not (p.normal.z > 0.7 and p.area > 0.2):   # 넓게 내려앉은 바닥은 바닥 재질 그대로
            p.material_index = 1
            n += 1
    return n


def part_floor_cracked(M, coll):
    ob = floor_slab("FloorCracked", M, coll)
    cutters = [   # (XY 다각형, z0) — 하나씩 뺌
        ([(1.35, 1.35), (2.2, 1.2), (2.2, 2.2), (1.2, 2.2), (1.3, 1.75)], -0.15),                         # 내려앉은 귀퉁이
        (thick_line([(0.15, 0.4), (0.55, 0.55), (0.75, 0.95), (1.15, 1.05), (1.4, 1.45)], 0.06), -0.08),  # 큰 금 (귀퉁이로)
        (thick_line([(0.75, 0.95), (0.65, 1.4), (0.85, 1.85)], 0.045), -0.07),                         # 갈래
        (thick_line([(1.2, 0.1), (1.45, 0.45), (1.75, 0.55), (1.9, 0.95)], 0.045), -0.07),
    ]
    for pts, z0 in cutters:
        cut = bmesh.new()
        prism_xy(cut, pts, z0, 0.5)
        boolean_diff(ob, cut, coll)
    print("  floor cracked broken faces", darken_floor(ob))
    finish_mesh(ob, {0: "floor", 1: "dark"})
    return [ob]


def part_floor_hole(M, coll):
    ob = floor_slab("FloorHole", M, coll)
    cut = bmesh.new()
    prism_xy(cut, [(0.55, 0.7), (0.9, 0.45), (1.3, 0.6), (1.55, 0.5), (1.6, 0.95), (1.45, 1.3), (1.55, 1.6),
                   (1.2, 1.55), (0.95, 1.7), (0.6, 1.5), (0.45, 1.1)], -1, 1)
    boolean_diff(ob, cut, coll)
    print("  floor hole broken faces", darken_floor(ob))
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    rng = random.Random(9)
    for x, y in ((0.35, 0.45), (1.75, 0.4), (1.8, 1.25), (1.45, 1.85), (0.3, 1.6), (0.25, 1.0)):   # 가장자리 부스러기
        rock(bm, rng, (x, y, 0.04), rng.uniform(0.07, 0.13))
    bm.to_mesh(ob.data)
    bm.free()
    finish_mesh(ob, {0: "floor", 1: "dark"})
    return [ob]


def part_pillar(M, coll):
    bm = bmesh.new()
    box(bm, -T, -T, 0, T, T, H, 0)
    ob = bm_to_obj("CornerPillar", bm, [M["wall"], M["dark"]], coll)
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1))
    return [ob]


PARTS = [   # (이름, 함수, 한글)
    ("wall", part_wall, "벽"),
    ("arch", part_arch, "아치 문"),
    ("wall_cracked", part_wall_cracked, "금 간 벽"),
    ("wall_half", part_wall_half, "반쯤 남은 벽"),
    ("wall_hole", part_wall_hole, "구멍 난 벽"),
    ("wall_collapsed", part_wall_collapsed, "무너진 벽"),
    ("rubble", part_rubble, "잔해 더미"),
    ("spiral_up", part_spiral_up, "원형 계단 (오름)"),
    ("spiral_down", part_spiral_down, "원형 계단 (내림)"),
    ("torch", part_torch, "횃불"),
    ("floor", part_floor, "바닥"),
    ("floor_cracked", part_floor_cracked, "금 간 바닥"),
    ("floor_hole", part_floor_hole, "구멍 난 바닥"),
    ("pillar", part_pillar, "모서리 기둥"),
]


# ---------------------------------------------------------------- 조립 예시
def place(coll_name, x, y, rot, parent, kit, z=0.0):
    """키트 컬렉션 인스턴스를 격자 (x, y) 칸 점에 rot 도로 놓음"""
    ob = bpy.data.objects.new(f"{coll_name}@{x},{y}", None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = kit[coll_name]
    ob.location = (x * G, y * G, z)
    ob.rotation_euler = (0, 0, math.radians(rot))
    parent.objects.link(ob)
    return ob


def build_sample(kit, root, ox):
    """방 4×3 칸 · 벽 변형 섞음 / 북쪽 아치 → 원형 계단(오름) / 방 북서쪽 원형 계단(내림) / 횃불 2 · 잔해"""
    s = bpy.data.collections.new("Sample")
    root.children.link(s)
    P = lambda name, i, j, rot=0, z=0.0: place(name, ox + i, j, rot, s, kit, z)
    down = {(0, 1), (1, 1), (0, 2), (1, 2)}       # 원형 계단(내림)이 차지하는 칸 → 바닥 없음
    variant = {(3, 0): "floor_cracked", (2, 2): "floor_cracked", (3, 1): "floor_hole"}
    for i in range(4):
        for j in range(3):
            if (i, j) not in down:
                P(variant.get((i, j), "floor"), i, j)
    P("spiral_down", 0, 1)                         # 들어가는 쪽 -y = 방 안쪽
    P("floor", 0, 0, z=-H)                         # 아래층 첫 칸 (나선 끝)
    P("floor", 1, 0, z=-H)
    # 남벽 (x 방향) — 금 간 벽 · 벽 · 벽(횃불) · 구멍 난 벽
    for i, name in enumerate(("wall_cracked", "wall", "wall", "wall_hole")):
        P(name, i, 0)
    # 북벽 — 벽 · 벽 · 벽 · 아치
    for i, name in enumerate(("wall", "wall", "wall", "arch")):
        P(name, i, 3)
    # 서벽 (rot 90) — 무너진 벽은 +y 가 방 안쪽이 되게 rot -90 (원점이 위쪽 끝)
    P("wall_collapsed", 0, 1, -90)
    P("wall", 0, 1, 90)
    P("wall", 0, 2, 90)
    # 동벽 — 벽 · 벽(횃불) · 반쯤 남은 벽
    P("wall", 4, 0, 90)
    P("wall", 4, 1, 90)
    P("wall_half", 4, 2, 90)                       # rot 90 → 부스러기(+y)가 방 안쪽(-x)
    for i, j in ((0, 0), (4, 0), (0, 3), (4, 3)):
        P("pillar", i, j)
    P("torch", 2, 0)
    P("torch", 4, 1, 90)
    P("rubble", 2, 1)
    # 아치 밖 원형 계단(오름) — 칸 (2..3, 3..4), 들어가는 쪽 -y 가 아치
    P("spiral_up", 2, 3)
    P("wall", 2, 3, 90)
    P("wall", 2, 4, 90)
    P("wall", 4, 3, 90)
    P("wall", 4, 4, 90)
    P("wall", 2, 5)
    P("wall", 3, 5)
    return s


# ---------------------------------------------------------------- 장면
def setup_render(sc):
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.eevee.taa_render_samples = 32
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("KitWorld")
    sc.world = w
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.05, 0.06, 0.08, 1)
    sun = bpy.data.lights.new("Key", "SUN")
    sun.energy, sun.color = 1.2, (0.75, 0.8, 1.0)
    so = bpy.data.objects.new("Key", sun)
    so.rotation_euler = Euler((math.radians(50), 0, math.radians(-35)))
    sc.collection.objects.link(so)


def camera(sc, name, target, dist, rot, ortho=None, lens=35):
    cd = bpy.data.cameras.new(name)
    if ortho:
        cd.type, cd.ortho_scale = "ORTHO", ortho
    else:
        cd.lens = lens
    cd.clip_end = 300
    co = bpy.data.objects.new(name, cd)
    co.rotation_euler = Euler(tuple(math.radians(a) for a in rot))
    co.location = Vector(target) + co.rotation_euler.to_matrix() @ Vector((0, 0, dist))
    sc.collection.objects.link(co)
    return co


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    (KIT / "glb").mkdir(parents=True, exist_ok=True)

    M = {
        "wall": tex_mat("KitWall", "wall.png", (0.35, 0.3, 0.27)),
        "dark": tex_mat_dark("KitStoneDark", "wall.png", (0.45, 0.43, 0.42)),
        "floor": tex_mat("KitFloor", "floor.png", (0.3, 0.3, 0.3)),
        "iron": flat_mat("KitIron", (0.06, 0.06, 0.06), rough=0.45, metal=1.0),
        "flame": flat_mat("KitFlame", (1.0, 0.5, 0.1), emit=(1.0, 0.45, 0.1), strength=25),
    }

    root = bpy.data.collections.new("DungeonKit")
    sc.collection.children.link(root)
    kit = {}
    x = 0.0
    for key, fn, label in PARTS:
        c = bpy.data.collections.new(f"KIT_{key}")
        root.children.link(c)
        obs = fn(M, c)
        kit[key] = c

        # GLB — 원점 그대로 (이 파츠만 골라서)
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.export_scene.gltf(filepath=str(KIT / "glb" / f"{key}.glb"), use_selection=True,
                                  export_lights=True, export_format="GLB", export_yup=True)

        # 진열 — 줄로 늘어놓되, 에셋으로 끌어 쓸 땐 원점이 격자 점이 되게 instance_offset
        for o in obs:
            if o.parent is None:
                o.location.x += x
        c.instance_offset = (x, 0, 0)
        c.asset_mark()
        c.asset_data.description = f"{label} — 2m 격자, 원점 = 격자 점"
        print(f"part {key}: {len(obs)} obj")
        x += (2 * G if key.startswith("spiral") else G) + 2.0

    ox = math.ceil(x / G) + 3
    build_sample(kit, root, ox)
    setup_render(sc)
    cam_kit = camera(sc, "Cam_Kit", (0, 0, 0), 120, (60, 0, -12), ortho=10)
    cam_smp = camera(sc, "Cam_Sample", (0, 0, 0), 120, (40, 0, 28), ortho=10)
    # 카메라를 보이는 범위에 맞춤 (정사영 크기까지)
    bpy.context.view_layer.update()
    kit_pts = [o.matrix_world @ Vector(c) for cl in kit.values() for o in cl.objects if o.type == "MESH"
               for c in o.bound_box]
    smp_pts = [Vector((ox * G + a, b, c)) for a in (-0.5, 4 * G + 0.5) for b in (-0.5, 5 * G + 0.5) for c in (-H, H + 1)]
    aspect = sc.render.resolution_x / sc.render.resolution_y
    for cam, pts, margin in ((cam_kit, kit_pts, 1.05), (cam_smp, smp_pts, 1.04)):
        rot = cam.rotation_euler.to_matrix()
        loc = [rot.transposed() @ p for p in pts]                 # 카메라 축 좌표
        xs, ys, zs = [v.x for v in loc], [v.y for v in loc], [v.z for v in loc]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        cam.location = rot @ Vector((cx, cy, max(zs) + 50))
        cam.data.ortho_scale = max(max(xs) - min(xs), (max(ys) - min(ys)) * aspect) * margin
    sc.camera = cam_kit

    for scr in bpy.data.screens:      # 열자마자 텍스처 보이게
        for area in scr.areas:
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "MATERIAL"

    blend = KIT / "dungeon_kit.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), relative_remap=True)
    print(f"saved {blend}")
    if "--render" in argv:
        for cam, out in ((cam_kit, "preview_kit.png"), (cam_smp, "preview_sample.png")):
            sc.camera = cam
            sc.render.filepath = str(KIT / out)
            bpy.ops.render.render(write_still=True)
            print(f"rendered {out}")
        sc.camera = cam_kit
        bpy.ops.wm.save_mainfile()


main()
