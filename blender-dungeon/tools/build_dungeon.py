"""아주 기본적인 게임 던전 — Blender 5.2 스크립트.

  blender -b -P tools/build_dungeon.py -- --render     # dungeon.blend 저장 + preview.png · preview_fps.png
  blender -P tools/build_dungeon.py                    # 창 열고 만들기만

1칸 = 2m. 방 5개 + 복도, 벽 3m, 천장 없음.
텍스처(textures/*.png)는 tools/make_textures.py 로 KREA2 Turbo 에서 뽑은 것. 없으면 단색으로 대신한다.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "textures"
S = 2.0          # 칸 크기 (m)
WALL_H = 3.0
W, H = 29, 19    # 격자 크기 (칸)

# 방 (x0, y0, x1, y1) — 칸 좌표, 양끝 포함. y 는 아래로 늘어남 (맵을 위에서 본 그대로)
ROOMS = {
    "entrance": (1, 1, 6, 6),
    "hall":     (9, 1, 18, 8),
    "guard":    (21, 1, 27, 6),
    "treasure": (9, 12, 16, 17),
    "stairs":   (20, 11, 27, 17),
}
# 복도 칸 — (x, y) 목록
CORRIDORS = (
    [(x, 3) for x in (7, 8)] +            # 입구 ↔ 홀
    [(x, 3) for x in (19, 20)] +          # 홀 ↔ 경비실
    [(13, y) for y in (9, 10, 11)] +      # 홀 ↔ 보물실
    [(x, 14) for x in (17, 18, 19)] +     # 보물실 ↔ 계단실
    [(24, y) for y in (7, 8, 9, 10)]      # 경비실 ↔ 계단실
)
# 문 (칸, 방향) — h: 가로 복도(문짝이 y 로 걸림) · v: 세로 복도
DOORS = [((7, 3), "h"), ((19, 3), "h"), ((13, 9), "v"), ((17, 14), "h"), ((24, 7), "v")]
PILLARS = [(11, 3), (16, 3), (11, 6), (16, 6)]
TORCHES = []     # 방마다 북 · 남 벽 가운데 — 아래에서 채움
CHESTS = [(12, 15), (14, 16)]
BARRELS = [(1, 1), (2, 1), (1, 2), (6, 6)]
ENEMIES = [(24, 3), (22, 15), (15, 13)]
PLAYER = (3, 4)


def wpos(x, y, z=0.0):
    """칸 → 월드 좌표 (칸 가운데)"""
    return Vector((x * S, -y * S, z))


# ---------------------------------------------------------------- 맵
def floor_cells():
    cells = set(CORRIDORS)
    for x0, y0, x1, y1 in ROOMS.values():
        cells |= {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    return cells


def wall_cells(floor):
    """바닥 둘레(대각 포함) 의 빈 칸 = 벽 덩어리"""
    walls = set()
    for x, y in floor:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                c = (x + dx, y + dy)
                if c not in floor:
                    walls.add(c)
    return walls


# ---------------------------------------------------------------- 재질
def tex_material(name, file, scale, color, rough=0.85, bump=0.35):
    """월드(오브젝트) 좌표 박스 투영 — UV 없이 이음매 없이 붙음. scale = 텍스처 한 장이 덮는 m"""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    path = TEX / file
    if not path.exists():
        bsdf.inputs["Base Color"].default_value = (*color, 1)
        return m
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / scale,) * 3
    img = nt.nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(path), check_existing=True)
    img.projection = "BOX"
    img.projection_blend = 0.15
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = bump
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
    nt.links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(img.outputs["Color"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def flat_material(name, color, rough=0.6, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ---------------------------------------------------------------- 메시
def mesh_object(name, bm, mats, coll):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def build_floor(cells, mat, coll):
    bm = bmesh.new()
    h = S / 2
    for x, y in cells:
        c = wpos(x, y)
        vs = [bm.verts.new(c + Vector(o)) for o in ((-h, -h, 0), (h, -h, 0), (h, h, 0), (-h, h, 0))]
        bm.faces.new(vs)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    return mesh_object("Floor", bm, [mat], coll)


def build_walls(cells, mat_side, mat_top, coll):
    """벽 칸마다 상자. 맞닿은 면은 지우고 윗면은 어두운 재질(1)"""
    bm = bmesh.new()
    h = S / 2
    for x, y in cells:
        c = wpos(x, y)
        r = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(S, S, WALL_H), verts=r["verts"])
        bmesh.ops.translate(bm, vec=c + Vector((0, 0, WALL_H / 2)), verts=r["verts"])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    # 두 상자 사이 안쪽 면(양쪽이 다 벽) 지우기 — 같은 위치에 겹친 면
    seen = {}
    dup = []
    for f in bm.faces:
        key = tuple(sorted(v.index for v in f.verts))
        if key in seen:
            dup += [f, seen[key]]
        else:
            seen[key] = f
    bmesh.ops.delete(bm, geom=list(set(dup)), context="FACES_ONLY")
    for f in bm.faces:
        f.material_index = 1 if f.normal.z > 0.5 else 0
    return mesh_object("Walls", bm, [mat_side, mat_top], coll)


def add_prim(kind, name, loc, coll, mat, rot=(0, 0, 0), **kw):
    fn = {"cube": bpy.ops.mesh.primitive_cube_add, "cyl": bpy.ops.mesh.primitive_cylinder_add,
          "sphere": bpy.ops.mesh.primitive_uv_sphere_add, "cone": bpy.ops.mesh.primitive_cone_add}[kind]
    fn(location=loc, rotation=rot, **kw)
    ob = bpy.context.active_object
    ob.name = name
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll.objects.link(ob)
    ob.data.materials.append(mat)
    if kind in ("cyl", "sphere", "cone"):
        for p in ob.data.polygons:
            p.use_smooth = True
    return ob


# ---------------------------------------------------------------- 소품
def build_props(M, colls):
    props, lights = colls["Props"], colls["Lights"]

    for i, (x, y) in enumerate(PILLARS):
        p = wpos(x, y)
        add_prim("cyl", f"Pillar.{i}", p + Vector((0, 0, WALL_H / 2)), props, M["wall"],
                 radius=0.45, depth=WALL_H, vertices=16)
        add_prim("cube", f"PillarBase.{i}", p + Vector((0, 0, 0.15)), props, M["wall_top"], scale=(0.6, 0.6, 0.15))

    for i, ((x, y), d) in enumerate(DOORS):
        p = wpos(x, y)
        ax = Vector((0, 1, 0)) if d == "h" else Vector((1, 0, 0))   # 문틀이 걸치는 방향
        for s in (-1, 1):
            add_prim("cube", f"DoorPost.{i}.{s}", p + ax * (0.85 * s) + Vector((0, 0, 1.25)), props, M["wall_top"],
                     scale=(0.15, 0.15, 1.25))
        add_prim("cube", f"DoorLintel.{i}", p + Vector((0, 0, 2.6)), props, M["wall_top"],
                 scale=(0.2, 1.0, 0.15) if d == "h" else (1.0, 0.2, 0.15))
        # 문짝 — 반쯤 열림
        closed = 0.0 if d == "h" else math.radians(90)          # 닫힘: 문짝 긴 축(로컬 Y)이 ax 방향
        rot = (0, 0, closed + math.radians(65))
        hinge = p - Euler((0, 0, closed)).to_matrix() @ Vector((0, 0.7, 0))
        door = add_prim("cube", f"Door.{i}", hinge, props, M["wood"], rot=rot, scale=(0.06, 0.7, 1.15))
        door.location = hinge + Euler(rot).to_matrix() @ Vector((0, 0.7, 0)) + Vector((0, 0, 1.15))

    # 횃불 — 방마다 북 · 남 벽 가운데 (벽에 붙여)
    n = 0
    for room, (x0, y0, x1, y1) in ROOMS.items():
        cx = (x0 + x1) / 2
        for y, side in ((y0, 1), (y1, -1)):
            base = wpos(cx, y) + Vector((0, side * (S / 2 - 0.15), 0))
            add_prim("cyl", f"TorchStick.{n}", base + Vector((0, 0, 1.9)), props, M["iron"],
                     rot=(math.radians(-25 * side), 0, 0), radius=0.05, depth=0.5, vertices=8)
            fl = base + Vector((0, -side * 0.12, 2.2))
            add_prim("sphere", f"TorchFlame.{n}", fl, props, M["flame"], radius=0.1, segments=12, ring_count=8)
            ld = bpy.data.lights.new(f"TorchLight.{n}", "POINT")
            ld.energy = 300
            ld.color = (1.0, 0.55, 0.22)
            ld.shadow_soft_size = 0.12
            lo = bpy.data.objects.new(f"TorchLight.{n}", ld)
            lo.location = fl + Vector((0, -side * 0.25, 0))
            lights.objects.link(lo)
            n += 1

    for i, (x, y) in enumerate(CHESTS):
        p = wpos(x, y)
        add_prim("cube", f"Chest.{i}", p + Vector((0, 0, 0.3)), props, M["wood"], scale=(0.55, 0.35, 0.3))
        add_prim("cyl", f"ChestLid.{i}", p + Vector((0, 0, 0.6)), props, M["wood"],
                 rot=(0, math.radians(90), 0), radius=0.35, depth=1.1, vertices=16)
        add_prim("cube", f"ChestBand.{i}", p + Vector((0, 0, 0.45)), props, M["gold"], scale=(0.57, 0.37, 0.04))
    # 보물실 금빛
    ld = bpy.data.lights.new("TreasureGlow", "POINT")
    ld.energy, ld.color = 120, (1.0, 0.8, 0.35)
    lo = bpy.data.objects.new("TreasureGlow", ld)
    lo.location = wpos(13, 15.5, 1.2)
    lights.objects.link(lo)

    for i, (x, y) in enumerate(BARRELS):
        add_prim("cyl", f"Barrel.{i}", wpos(x, y, 0.5) + Vector((0.2, -0.2, 0)), props, M["wood"],
                 radius=0.4, depth=1.0, vertices=16)

    # 계단 — 계단실 동쪽, 남 → 북 으로 올라감 (다음 층 출구)
    for k in range(8):
        hgt = 0.3 * (k + 1)
        add_prim("cube", f"Stair.{k}", wpos(26.5, 16.75 - k * 0.25, hgt / 2), props, M["wall_top"],
                 scale=(S, 0.25, hgt / 2))

    for i, (x, y) in enumerate(ENEMIES):
        add_prim("cone", f"Enemy.{i}", wpos(x, y, 0.6), props, M["enemy"], radius1=0.45, radius2=0.1, depth=1.2,
                 vertices=16)
    pl = add_prim("cyl", "Player", wpos(*PLAYER, 0.8), props, M["player"], radius=0.35, depth=1.6, vertices=16)
    add_prim("sphere", "PlayerHead", wpos(*PLAYER, 1.85), props, M["player"], radius=0.28)
    return pl


# ---------------------------------------------------------------- 카메라 · 빛 · 렌더
def setup_scene(player):
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.eevee.taa_render_samples = 32
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("DungeonWorld")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.025, 0.04, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    sun = bpy.data.lights.new("Moon", "SUN")
    sun.energy, sun.color, sun.angle = 0.6, (0.6, 0.7, 1.0), math.radians(8)
    so = bpy.data.objects.new("Moon", sun)
    so.rotation_euler = Euler((math.radians(35), 0, math.radians(30)))
    sc.collection.objects.link(so)

    # 내려다보는 아이소 카메라
    center = wpos((W - 1) / 2, (H - 1) / 2)
    cam = bpy.data.cameras.new("Cam_Iso")
    cam.type, cam.ortho_scale = "ORTHO", 70
    cam.clip_end = 300
    co = bpy.data.objects.new("Cam_Iso", cam)
    co.rotation_euler = Euler((math.radians(55), 0, math.radians(30)))
    co.location = center + co.rotation_euler.to_matrix() @ Vector((0, 0, 80))
    sc.collection.objects.link(co)
    sc.camera = co

    # 플레이어 눈높이 카메라 — 입구에서 홀 쪽
    fc = bpy.data.cameras.new("Cam_FPS")
    fc.lens = 20
    fo = bpy.data.objects.new("Cam_FPS", fc)
    fo.location = wpos(2, 3, 1.7)
    fo.rotation_euler = Euler((math.radians(88), 0, math.radians(-80)))
    sc.collection.objects.link(fo)
    return co, fo


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)

    colls = {}
    for n in ("Level", "Props", "Lights"):
        c = bpy.data.collections.new(n)
        bpy.context.scene.collection.children.link(c)
        colls[n] = c

    M = {
        "floor": tex_material("Floor", "floor.png", 8.0, (0.3, 0.3, 0.3)),
        "wall": tex_material("Wall", "wall.png", 5.0, (0.35, 0.3, 0.27)),
        "wood": tex_material("Wood", "wood.png", 1.5, (0.3, 0.18, 0.1), rough=0.7, bump=0.2),
        "wall_top": flat_material("StoneDark", (0.09, 0.085, 0.08), rough=0.9),
        "iron": flat_material("Iron", (0.08, 0.08, 0.08), rough=0.5, metal=1.0),
        "gold": flat_material("Gold", (1.0, 0.7, 0.25), rough=0.3, metal=1.0),
        "flame": flat_material("Flame", (1.0, 0.5, 0.1), emit=(1.0, 0.45, 0.1), strength=25),
        "enemy": flat_material("Enemy", (0.8, 0.08, 0.06), emit=(1.0, 0.1, 0.05), strength=0.6),
        "player": flat_material("Player", (0.1, 0.35, 1.0), emit=(0.15, 0.4, 1.0), strength=0.6),
    }
    floor = floor_cells()
    build_floor(floor, M["floor"], colls["Level"])
    build_walls(wall_cells(floor), M["wall"], M["wall_top"], colls["Level"])
    player = build_props(M, colls)
    iso, fps = setup_scene(player)

    # 열자마자 텍스처가 보이게 — 3D 뷰를 Material Preview 로 (기본 Solid 는 회색)
    for scr in bpy.data.screens:
        for area in scr.areas:
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.shading.type = "MATERIAL"

    blend = ROOT / "dungeon.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), relative_remap=True)
    print(f"saved {blend}")

    if "--render" in argv:
        sc = bpy.context.scene
        for cam, out in ((iso, "preview.png"), (fps, "preview_fps.png")):
            sc.camera = cam
            sc.render.filepath = str(ROOT / out)
            bpy.ops.render.render(write_still=True)
            print(f"rendered {out}")
        sc.camera = iso
        bpy.ops.wm.save_mainfile()


main()
