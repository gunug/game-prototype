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


def finish_mesh(ob, kinds, top_dark=None):
    """면마다 주된 축으로 평면 투영 UV. kinds[material_index] = UVS 키.
    top_dark: 이 재질 번호의 위를 보는 면(z+)을 그 번호로 바꿈 (벽 윗면 어둡게)"""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if top_dark:
        src, dst = top_dark
        for f in bm.faces:
            if f.material_index == src and f.normal.z > 0.7:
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


def steps(bm, n, rise, run, up=True):
    for k in range(n):
        y0, y1 = k * run, (k + 1) * run
        if up:
            box(bm, T, y0, 0, G - T, y1, rise * (k + 1), 0)
        else:
            box(bm, T, y0, -H, G - T, y1, -rise * (k + 1), 0)


def part_stairs_up(M, coll):
    bm = bmesh.new()
    steps(bm, 10, H / 10, 0.4, up=True)
    ob = bm_to_obj("StairsUp", bm, [M["dark"]], coll)
    finish_mesh(ob, {0: "dark"})
    return [ob]


def part_stairs_down(M, coll):
    bm = bmesh.new()
    steps(bm, 10, H / 10, 0.4, up=False)
    # 아래층 높이까지 내려간 굴의 양옆 벽 (위층 벽과 같은 격자선)
    for x in (0, G):
        box(bm, x - T, 0, -H, x + T, 2 * G, 0, 1)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    ob = bm_to_obj("StairsDown", bm, [M["dark"], M["wall"]], coll)
    finish_mesh(ob, {0: "dark", 1: "wall"})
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


def part_pillar(M, coll):
    bm = bmesh.new()
    box(bm, -T, -T, 0, T, T, H, 0)
    ob = bm_to_obj("CornerPillar", bm, [M["wall"], M["dark"]], coll)
    finish_mesh(ob, {0: "wall", 1: "dark"}, top_dark=(0, 1))
    return [ob]


PARTS = [   # (이름, 함수, 한글)
    ("wall", part_wall, "벽"),
    ("arch", part_arch, "아치 문"),
    ("stairs_up", part_stairs_up, "올라가는 계단"),
    ("stairs_down", part_stairs_down, "내려가는 계단"),
    ("torch", part_torch, "횃불"),
    ("floor", part_floor, "바닥"),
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


def build_sample(kit, root):
    """방 3×3 칸 + 북쪽 아치 → 올라가는 계단 / 방 서쪽 내려가는 계단 / 횃불 2"""
    s = bpy.data.collections.new("Sample")
    root.children.link(s)
    ox = 20                                   # 키트 줄과 겹치지 않게 x 로 밀어 둠 (칸)
    down = {(ox + 0, 0), (ox + 0, 1)}         # 내려가는 계단이 차지하는 칸 → 바닥 없음
    for i in range(3):
        for j in range(3):
            if (ox + i, j) not in down:
                place("floor", ox + i, j, 0, s, kit)
    place("stairs_down", ox + 0, 0, 0, s, kit)
    # 남 · 북 벽 (x 방향, rot 0) — 북쪽 가운데는 아치
    for i in range(3):
        place("wall", ox + i, 0, 0, s, kit)
        place("arch" if i == 1 else "wall", ox + i, 3, 0, s, kit)
    # 서 · 동 벽 (y 방향, rot 90 — 원점에서 +y 로 뻗음)
    for j in range(3):
        place("wall", ox + 0, j, 90, s, kit)
        place("wall", ox + 3, j, 90, s, kit)
    for i, j in ((0, 0), (3, 0), (0, 3), (3, 3)):
        place("pillar", ox + i, j, 0, s, kit)
    # 횃불 — 남벽(안쪽 +y, rot 0) 가운데 · 동벽(안쪽 -x) 은 rot 90 이면 벽면이 -x 쪽
    place("torch", ox + 2, 0, 0, s, kit)
    place("torch", ox + 3, 1, 90, s, kit)
    # 아치 밖: 올라가는 계단 (x ox+1, y 3→5) + 양옆 벽
    place("stairs_up", ox + 1, 3, 0, s, kit)
    place("floor", ox + 1, 5, 0, s, kit, z=H)      # 위층 첫 칸
    place("floor", ox + 0, 2, 0, s, kit, z=-H)     # 아래층 첫 칸 (내려가는 계단 끝)
    for j in (3, 4):
        place("wall", ox + 1, j, 90, s, kit)
        place("wall", ox + 2, j, 90, s, kit)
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
        x += 2 * G + (2 if key.startswith("stairs") else 0)

    build_sample(kit, root)
    setup_render(sc)
    cam_kit = camera(sc, "Cam_Kit", (x / 2 - 3, 1.5, 0.0), 60, (62, 0, -18), ortho=34)
    cam_smp = camera(sc, "Cam_Sample", (20 * G + 3, 4.5, -0.5), 60, (38, 0, 25), ortho=20)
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
