"""Duru: ahşap oyuncak stilinde model ve deneme animasyonu (bpy 5.3.1, Python 3.13).

  python duru_blender.py still KARE [KARE ...]   seçilen kareleri çizer
  python duru_blender.py anim BAS SON            BAS dahil, SON hariç kareleri çizer
  python duru_blender.py blend                   Blender'da açılacak duru.blend dosyasını yazar

  python duru_blender.py video                   çizilmiş kareleri duru_cikti/duru-deneme.mp4 yapar

Kurulu Blender ile: blender -b --python-exit-code 1 -P duru_blender.py -- anim 0 114
Ekran kartı bulunursa çizimde o kullanılır (CIHAZ=CPU ile kapatılır).

Çıktılar çalışılan klasördeki duru_cikti/ içine yazılır.
Karakter -Y yönüne bakar; +X karakterin soludur. Saniyede 12 kare.
"""
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
FPS, FRAMES = 12, 114
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
S = bpy.context.scene
rad = math.radians


# ---------- malzemeler ----------
def wood(name, col, grain=.22, chips=.0, rough=.5, stripes=None, chip_col=(.50, .30, .15), stretch=(9, 9, 1.3)):
    """Damarlı boyalı ahşap. stripes=(aralık, kalınlık, renk) yerel Z boyunca çizgi ekler."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    N, L = t.nodes, t.links
    bsdf = N["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    co = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    L.new(co.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.6
    nz.inputs["Detail"].default_value = 7
    nz.inputs["Distortion"].default_value = .5
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[1].position = .35, .62
    e[0].color = (*[c * (1 - grain) for c in col], 1)
    e[1].color = (*col, 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    out = ramp.outputs["Color"]

    def mix(fac, a, b):
        x = N.new("ShaderNodeMix")
        x.data_type = "RGBA"
        L.new(fac, x.inputs["Factor"])
        L.new(a, x.inputs[6])
        x.inputs[7].default_value = (*b, 1)
        return x.outputs[2]

    if stripes:
        period, width, scol = stripes
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(co.outputs["Object"], sep.inputs["Vector"])
        prev = sep.outputs["Z"]
        for op, val in (("DIVIDE", period), ("FRACT", None), ("LESS_THAN", width)):
            q = N.new("ShaderNodeMath")
            q.operation = op
            L.new(prev, q.inputs[0])
            if val is not None:
                q.inputs[1].default_value = val
            prev = q.outputs[0]
        out = mix(prev, out, scol)
    if chips:
        cn = N.new("ShaderNodeTexNoise")
        cn.inputs["Scale"].default_value = 3.2
        cn.inputs["Detail"].default_value = 9
        cn.inputs["Roughness"].default_value = .7
        m2 = N.new("ShaderNodeMapping")
        m2.inputs["Scale"].default_value = (3, 3, 1.2)
        L.new(co.outputs["Object"], m2.inputs["Vector"])
        L.new(m2.outputs["Vector"], cn.inputs["Vector"])
        cr = N.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].position = .74 - chips
        cr.color_ramp.elements[1].position = .755 - chips
        L.new(cn.outputs["Fac"], cr.inputs["Fac"])
        out = mix(cr.outputs["Color"], out, chip_col)
    L.new(out, bsdf.inputs["Base Color"])
    bp = N.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = .22
    bp.inputs["Distance"].default_value = .02
    L.new(nz.outputs["Fac"], bp.inputs["Height"])
    L.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def flat(name, col, rough=.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    return m


INK = (.035, .035, .05)
SKIN = wood("ten", (.86, .55, .32), .16)
HAIR = wood("sac", (.075, .032, .017), .45, .035, .42, chip_col=(.26, .13, .06))
MUST = wood("hardal", (.74, .40, .035), .2, .03, .55)
SHIRT = wood("cizgili", (.84, .74, .58), .1, 0, .6, stripes=(.125, .2, INK))
CREAM = wood("krem", (.84, .74, .58), .12)
SHOE = wood("ayakkabi", (.17, .065, .03), .35, .035, .4)
PAPER = wood("kagit", (.86, .82, .74), .06, 0, .8)
BLUSH = flat("yanak", (.88, .30, .19), .6)
NOSE = wood("burun", (.84, .40, .22), .1)
DARK = flat("koyu", (.012, .009, .009), .22)
GLINT = flat("parilti", (1, 1, 1), .3)
MOUTH = flat("agiz", (.13, .012, .012), .5)
TONGUE = flat("dil", (.78, .13, .10), .45)
TEETH = flat("dis", (.92, .88, .80), .35)


# ---------- geometri yardımcıları ----------
def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None)
    S.collection.objects.link(o)
    o.location, o.parent = loc, parent
    return o


def grid(name, P, mat, parent, wrap=True, solid=0, bevel=0, loc=(0, 0, 0), caps=False):
    """P: (satır, sütun, 3) nokta dizisinden pürüzsüz yüzey."""
    P = np.asarray(P, float)
    R, C = P.shape[:2]
    f = []
    for i in range(R - 1):
        for j in range(C if wrap else C - 1):
            k = (j + 1) % C
            f.append((i * C + j, i * C + k, (i + 1) * C + k, (i + 1) * C + j))
    if caps:
        f += [tuple(range(C - 1, -1, -1)), tuple((R - 1) * C + j for j in range(C))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(P.reshape(-1, 3).tolist(), [], f)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    S.collection.objects.link(o)
    o.parent, o.location = parent, loc
    import bmesh
    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(me)
    b.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if solid:
        md = o.modifiers.new("kalinlik", "SOLIDIFY")
        md.thickness, md.offset = solid, 1
    if bevel:
        md = o.modifiers.new("pah", "BEVEL")
        md.width, md.segments, md.limit_method, md.angle_limit = bevel, 3, "ANGLE", rad(50)
    return o


def smooth(pts, n=40):
    """Catmull-Rom ile yumuşatılmış eğri."""
    p = np.asarray(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for u in np.linspace(0, len(pts) - 1 - 1e-9, n):
        i = int(u)
        t = u - i
        a, b, c, d = p[i:i + 4]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out)


def lathe(name, prof, mat, parent, sy=1., loc=(0, 0, 0), yoff=0, n=40, seg=64):
    q = smooth(prof, n)
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    r = np.maximum(q[:, 0], 0)[:, None]
    P = np.stack([r * np.sin(a), -r * np.cos(a) * sy + yoff, np.repeat(q[:, 1:2], seg, 1)], -1)
    return grid(name, P, mat, parent, loc=loc)


def shell(name, prof, edge, mat, parent, sy=1., solid=.05, bevel=.015, groove=None, seg=360, n=44):
    """Profili edge(açı) yüksekliğinde kesilen döner kabuk; açı 0 = ön, derece."""
    q = smooth(prof, 200)
    s = np.arange(200)
    asc = q[-1, 1] > q[0, 1]
    P = np.zeros((n, seg, 3))
    for j, a in enumerate(np.linspace(-180, 180, seg, endpoint=False)):
        z = edge(a)
        end = np.interp(z, q[:, 1], s) if asc else np.interp(-z, -q[:, 1], s)
        u = np.linspace(0, end, n)
        r, zz = np.interp(u, s, q[:, 0]), np.interp(u, s, q[:, 1])
        if groove:
            r = r * groove(a, u / 199)
        P[:, j] = np.stack([r * math.sin(rad(a)), -r * math.cos(rad(a)) * sy, zz], -1)
    return grid(name, P, mat, parent, solid=solid, bevel=bevel)


def tube(name, pts, radii, mat, parent, seg=16, n=48, squash=1.):
    c = smooth(pts, n)
    r = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii)
    T = np.gradient(c, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    u = np.cross(T[0], (0, 1, 0) if abs(T[0][1]) < .9 else (1, 0, 0))
    P = []
    for i in range(n):
        u = u - T[i] * (u @ T[i])
        u /= np.linalg.norm(u)
        v = np.cross(T[i], u)
        P.append([c[i] + r[i] * (math.cos(a) * u + squash * math.sin(a) * v) for a in np.linspace(0, 2 * np.pi, seg, endpoint=False)])
    return grid(name, P, mat, parent, caps=True)


def ball(name, loc, r, mat, parent):
    r = r if hasattr(r, "__len__") else (r,) * 3
    th = np.linspace(0, np.pi, 24)[:, None]
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    P = np.stack([r[0] * np.sin(th) * np.cos(a), r[1] * np.sin(th) * np.sin(a), r[2] * np.repeat(np.cos(th), 40, 1)], -1)
    return grid(name, P, mat, parent, loc=loc)


step = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))

# ---------- iskelet ----------
root = empty("duru", (0, 0, 0))
hips = empty("kalca", (0, 0, 1.35), root)
chest = empty("govde", (0, 0, 0), hips)
B = empty("govde_parca", (0, 0, -1.35), chest)          # içindeki parçalar dünya yüksekliğiyle yazılır
neck = empty("boyun", (0, 0, 2.60), B)
H = empty("kafa", (0, 0, .60), neck)

# ---------- gövde ----------
lathe("govde_tisort", [(0, 2.57), (.17, 2.56), (.32, 2.49), (.395, 2.32), (.42, 2.0), (.45, 1.5)], SHIRT, B, .8)
lathe("yaka", [(.17, 2.53), (.215, 2.55), (.215, 2.60), (.17, 2.62)], CREAM, B, .9)
lathe("boyun_silindir", [(.15, 2.45), (.15, 2.6), (.15, 2.8)], SKIN, B)
bib = lambda a: 1.86 + .40 * (1 - step(abs(a), 36, 43)) + .22 * step(abs(a), 140, 150)
shell("salopet", [(0, 1.20), (.30, 1.20), (.47, 1.26), (.52, 1.40), (.50, 1.65), (.455, 2.0), (.425, 2.3), (.40, 2.42)],
      bib, MUST, B, .82, .035, .012)
def strap_path(s, x=.24):
    """Askı yolu: önde ve arkada salopetin, omuzda tişörtün yüzeyini izler."""
    body = smooth([(0, 2.57), (.17, 2.56), (.32, 2.49), (.395, 2.32), (.42, 2.0), (.45, 1.5)], 200)[::-1]
    side = lambda z, r, sy: sy * math.sqrt(max(0, r * r - x * x))
    pts = []
    for z in (2.16, 2.23):
        pts.append((x * s, -side(z, .474, .82), z))
    up = [(side(z, np.interp(z, body[:, 1], body[:, 0]), .8) + .012, z + .008) for z in (2.34, 2.42, 2.48, 2.515)]
    pts += [(x * s, -y, z) for y, z in up] + [(x * s, 0, 2.55)] + [(x * s, y, z) for y, z in up[::-1]]
    pts += [(x * s, side(z, .485, .82), z) for z in (2.16, 2.02)]
    return smooth(pts, 60)


for s in (-1, 1):
    c = strap_path(s)
    grid("aski", np.stack([c - (.065, 0, 0), c + (.065, 0, 0)], 1), MUST, B, wrap=False, solid=.045, bevel=.012)
    k = empty("dugme", (.238 * s, -.405, 2.20), B)
    k.rotation_euler = (rad(84), 0, rad(16 * s))
    lathe("dugme_disk", [(0, .022), (.045, .02), (.062, .034), (.07, .018), (.066, 0)], CREAM, k, n=24)
    for x in (-.018, .018):
        ball("delik", (x, 0, .024), (.009, .009, .006), DARK, k)

# ---------- bacaklar (yerel sıfır = kalça eklemi, taban = -1.35) ----------
hip, knee, foot = {}, {}, {}
for k, s in (("R", -1), ("L", 1)):
    hip[k] = empty("bacak_" + k, (.262 * s, 0, 0), hips)
    lathe("paca_ust", [(0, .10), (.2, .08), (.262, 0), (.275, -.2), (.284, -.40), (.27, -.45), (.2, -.48), (0, -.49)], MUST, hip[k], 1.22)
    knee[k] = empty("diz_" + k, (0, 0, -.40), hip[k])
    lathe("paca_alt", [(0, .20), (.16, .17), (.25, .08), (.279, -.02), (.29, -.18), (.30, -.32), (.27, -.335), (.2, -.30)], MUST, knee[k], 1.22)
    lathe("paca_kivrim", [(.29, -.20), (.325, -.205), (.332, -.26), (.332, -.33), (.315, -.36), (.27, -.355)], MUST, knee[k], 1.2, n=30)
    lathe("corap", [(.125, -.05), (.13, -.35), (.13, -.75)], SHIRT, knee[k])
    foot[k] = empty("ayak_" + k, (0, 0, -.75), knee[k])      # bilek
    f = empty("ayak_parca", (0, 0, -.20), foot[k])           # taban z=0
    lathe("ayakkabi", [(0, .30), (.09, .295), (.165, .25), (.20, .16), (.205, .05)], SHOE, f, 1.38, yoff=-.085)
    lathe("ayakkabi_bilek", [(.12, .37), (.155, .375), (.168, .33), (.175, .2)], SHOE, f, n=24)
    lathe("taban", [(0, .075), (.2, .075), (.222, .06), (.222, .012), (.21, 0), (0, 0)], CREAM, f, 1.36, yoff=-.085)

# ---------- kollar ----------
arm, elbow, wrist = {}, {}, {}
for k, s in (("R", -1), ("L", 1)):
    arm[k] = empty("kol_" + k, (.385 * s, 0, 2.40), B)
    lathe("ust_kol", [(0, .12), (.075, .10), (.125, .02), (.13, -.12), (.128, -.36), (.10, -.45), (0, -.49)], SHIRT, arm[k])
    elbow[k] = empty("dirsek_" + k, (0, 0, -.38), arm[k])
    lathe("on_kol", [(0, .12), (.09, .09), (.127, 0), (.133, -.2), (.14, -.32), (.12, -.335), (0, -.33)], SHIRT, elbow[k])
    lathe("manset", [(.13, -.27), (.153, -.275), (.157, -.31), (.153, -.35), (.12, -.36), (0, -.35)], CREAM, elbow[k], n=30)
    wrist[k] = empty("bilek_" + k, (0, 0, -.36), elbow[k])
    ball("el", (0, 0, -.10), (.112, .125, .14), SKIN, wrist[k])
    tube("basparmak", [(-.05 * s, -.06, -.03), (-.09 * s, -.10, -.09), (-.09 * s, -.115, -.15)], [.045, .045, .035], SKIN, wrist[k], n=16)

# rulo plan
plan = empty("plan", (.0, -.13, -.12), wrist["R"])
a = np.linspace(0, 2 * np.pi * 2.6, 150)
r = .055 + .06 * a / a[-1]
grid("rulo", np.stack([np.stack([r * np.cos(a), r * np.sin(a), np.full(150, z)], -1) for z in np.linspace(-.5, .5, 8)]),
     PAPER, plan, wrap=False, solid=.01)

# ---------- kafa ----------
RX, RY, RZ = .68, .60, .62
ball("kafa_kure", (0, 0, 0), (RX, RY, RZ), SKIN, H)
for s in (-1, 1):
    e = empty("kulak", (.70 * s, -.17, -.12), H)
    e.rotation_euler = (0, 0, rad(-28 * s))
    ball("kulak_dis", (0, 0, 0), (.13, .07, .155), SKIN, e)
    ball("kulak_ic", (.015 * s, -.052, 0), (.075, .03, .095), NOSE, e)


def on_face(x, z, off=0.):
    y = -RY * math.sqrt(max(.02, 1 - (x / RX) ** 2 - (z / RZ) ** 2))
    n = Vector((x / RX ** 2, y / RY ** 2, z / RZ ** 2)).normalized()
    return np.array(Vector((x, y, z)) + n * off)


def decal(name, center, outline, mat, off=.006, dome=.0, parent=None):
    """Yüz üzerine boyanmış şekil. outline: merkeze göre (x, z) noktaları."""
    c, o = np.array(center), np.asarray(outline, float)
    P = [[on_face(*(c + o[j] * t), off + dome * math.sqrt(1 - t * t)) for j in range(len(o))] for t in np.linspace(0, 1, 10)]
    P.append([on_face(*(c + o[j]), -.02) for j in range(len(o))])
    return grid(name, P, mat, parent or H)


def oval(w, h, tilt=0, n=48):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x, z, t = w * np.cos(a), h * np.sin(a), rad(tilt)
    return np.stack([x * math.cos(t) - z * math.sin(t), x * math.sin(t) + z * math.cos(t)], -1)


def line(name, pts, w, mat=DARK):
    return tube(name, [on_face(x, z, .004) for x, z in pts], w, mat, H, seg=12, n=28)


EYE = {"acik": [], "kapali": [], "gulen": []}
BROW = []
for s in (-1, 1):
    x = .245 * s
    EYE["acik"] += [decal("goz", (x, -.03), oval(.062, .084), DARK, .006, .014),
                    decal("goz_parilti", (x - .018, .008), oval(.017, .02), GLINT, .022, .004)]
    EYE["kapali"] += [line("goz_kapali", [(x - .075, -.03), (x, -.062), (x + .075, -.03)], [.010, .014, .010])]
    EYE["gulen"] += [line("goz_gulen", [(x - .08, -.065), (x - .045, -.012), (x, .008), (x + .045, -.012), (x + .08, -.065)], [.011, .016, .017, .016, .011])]
    decal("yanak", (.375 * s, -.205), oval(.082, .07), BLUSH, .003, .004)
    b = line("kas", [(x - .07, .128 + .012 * s), (x, .155), (x + .07, .128 - .012 * s)], [.009, .015, .009], HAIR)
    BROW.append(b)
ball("burun", on_face(0, -.13, .012), (.044, .036, .036), NOSE, H)


def mouth_open(w, h, top=.12):
    a = np.linspace(0, 2 * np.pi, 56, endpoint=False)
    z = np.where(np.sin(a) < 0, h * np.sin(a), top * h * np.sin(a))
    x = w * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .8
    return np.stack([x, z + .10 * w * (x / w) ** 2], -1)


MOUTHS = {"kapali": [line("agiz_gulus", [(-.095, -.265), (-.05, -.295), (0, -.305), (.05, -.295), (.095, -.265)], [.008, .013, .014, .013, .008])]}
for k, w, h, tongue, teeth in (("az", .075, .055, 0, 0), ("acik", .10, .115, 1, 0), ("genis", .135, .09, 1, 1), ("kahkaha", .165, .165, 1, 1)):
    c = (0, -.262)
    g = [decal("agiz_" + k, c, mouth_open(w, h), MOUTH, .004)]
    if tongue:
        g.append(decal("dil_" + k, (0, c[1] - h * .70), oval(w * .52, h * .24), TONGUE, .008, .006))
    if teeth:
        g.append(decal("dis_" + k, (0, c[1] - .014), oval(w * .66, .019), TEETH, .008, .004))
    MOUTHS[k] = g
MOUTHS["o"] = [decal("agiz_o", (0, -.295), oval(.052, .062), MOUTH, .004)]

# ---------- saç ----------
HP = [(0, .765), (.22, .745), (.44, .655), (.61, .48), (.70, .24), (.745, 0), (.79, -.25), (.835, -.45), (.82, -.56), (.76, -.62)]
PART = 14          # ayrımın açısı


def hair_edge(a):
    d = a - PART
    lock = (abs(d) / 17) % 1                                     # perçem uçları
    front = .43 - .000062 * d * d - .0012 * abs(d) - .05 * lock
    mid, half, deep = (57, 11, .62) if a < 0 else (59, 9, .42)       # kulak önündeki tutam
    front -= deep * max(0, 1 - (abs(abs(a) - mid) / half) ** 2.4)
    back = -.565 + .03 * abs(math.sin(rad(a * 5)))
    return front + (back - front) * step(abs(a), 80, 86)


def hair_groove(a, u):
    d = abs(a - PART) if abs(a) < 83 else a
    g = abs(math.sin(rad(d * 180 / 17 if abs(a) < 83 else d * 7)))
    tuck = .13 * step(abs(a), 25, 45) * (1 - step(abs(a), 82, 90))    # yan tutam yüze yaslanır
    return (1 + .045 * (g ** .45 - 1) * np.clip(u * 3, 0, 1)) * (1 - tuck * np.clip((u - .35) / .4, 0, 1))


shell("sac_ana", HP, hair_edge, HAIR, H, .97, .06, .02, hair_groove, seg=720)
curl = empty("bukle", (0, 0, .78), H)
tube("bukle_tel", [(0, 0, -.06), (-.03, 0, .08), (-.01, 0, .20), (.08, 0, .255), (.165, 0, .20), (.15, 0, .115), (.085, 0, .115)],
     [.05, .042, .04, .038, .036, .034, .028], HAIR, curl)


# ---------- sahne ----------
def box(name, loc, size, mat, rot=(0, 0, 0), bevel=.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    md = o.modifiers.new("pah", "BEVEL")
    md.width, md.segments = bevel, 3
    return o


rng = np.random.default_rng(4)
STONES = [wood(f"tas{i}", c, .25, 0, .9, stretch=(2, 2, 2)) for i, c in enumerate([(.50, .39, .28), (.44, .35, .27), (.56, .45, .33)])]
PLASTER = wood("siva", (.80, .66, .48), .1, 0, .95, stretch=(1, 1, 1))
BLUE = wood("panjur", (.10, .26, .36), .25, .03)
PLANK = wood("tahta", (.42, .22, .09), .35)
POT = wood("saksi", (.55, .20, .09), .2)
LEAF = wood("yaprak", (.12, .27, .06), .3)
box("zemin", (0, 1, -.2), (22, 14, .3), STONES[1])
y = -5.0
while y < 4.3:
    x, d = -8 + rng.uniform(0, .5), rng.uniform(.42, .58)
    while x < 8:
        w = rng.uniform(.5, .95)
        box("kaldirim", (x + w / 2, y + d / 2, -.056), (w - .035, d - .035, .1), STONES[rng.integers(3)],
            (0, 0, rng.uniform(-.01, .01)), .03)
        x += w
    y += d
box("duvar", (0, 4.6, 3), (22, .4, 7), PLASTER)
for x in (-3.4, 3.3):
    box("cam", (x, 4.38, 2.9), (1.3, .1, 1.8), flat("cam", (.05, .09, .11), .15))
    for dx, dz, sx, sz in ((0, .95, 1.5, .14), (0, -.95, 1.6, .16), (-.7, 0, .12, 1.9), (.7, 0, .12, 1.9), (0, 0, .07, 1.8), (0, .1, 1.3, .07)):
        box("cerceve", (x + dx, 4.3, 2.9 + dz), (sx, .16, sz), PLANK)
    for s in (-1, 1):
        for i in range(8):
            box("panjur", (x + 1.13 * s, 4.3, 2.08 + i * .235), (.72, .1, .205), BLUE, (rad(-14), 0, 0))
box("supurgelik", (0, 4.32, .3), (22, .16, .7), STONES[0])
for x, k in ((-4.6, 1.), (4.5, 1.15), (1.75, .8)):
    lathe("saksi", [(0, 0), (.33, .02), (.40, .4), (.45, .72), (.50, .73), (.50, .86), (.42, .86), (.38, .75), (0, .74)], POT, None, loc=(x, 3.55, 0)).scale = (k,) * 3
    for i in range(38):
        t, h = rng.uniform(0, 6.28), rng.uniform(0, 1)
        q = rng.uniform(.1, .5) * (1.25 - h)
        o = ball("yaprak", (x + k * q * math.cos(t), 3.55 + k * q * math.sin(t), k * (.9 + h * .9)), (.17 * k, .05 * k, .23 * k), LEAF, None)
        o.rotation_euler = (rng.uniform(-.7, .7), rng.uniform(-.7, .7), t)

S.world = bpy.data.worlds.new("gok")
S.world.use_nodes = True
bg = S.world.node_tree.nodes["Background"]
bg.inputs[0].default_value, bg.inputs[1].default_value = (.62, .78, 1, 1), .55


def light(kind, loc, target, energy, size, col):
    d = bpy.data.lights.new("isik", kind)
    d.energy, d.color = energy, col
    if kind == "SUN":
        d.angle = size
    else:
        d.size = size
    o = bpy.data.objects.new("isik", d)
    S.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


light("SUN", (-5, -6, 7), (0, 0, 1), 3.3, rad(4), (1, .84, .64))
light("AREA", (5, -5, 3.5), (0, 0, 2), 170, 4, (.8, .9, 1))
light("AREA", (2.5, 3.3, 5), (0, 0, 3), 130, 1.5, (1, .85, .65))
cd = bpy.data.cameras.new("kamera")
cam = bpy.data.objects.new("kamera", cd)
S.collection.objects.link(cam)
S.camera = cam
cd.lens = 50
cam.location = (0, -12.3, 2.2)
cam.rotation_euler = (Vector((0, 0, 2.12)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cd.dof.use_dof, cd.dof.aperture_fstop, cd.dof.focus_object = True, .5, neck

# ---------- hareket ----------
STRIDE, STEPS, SF, YAW = .80, 9, 6, 72      # adım boyu, adım sayısı, adım başına kare, yürürken bakış yönü
WALK = STEPS * SF
TALK = [(WALK + 8 + i, m) for i, m in enumerate(
    "kapali acik acik genis az acik acik kapali az o o acik genis genis az kapali kapali acik genis az acik acik genis az kapali".split())]
T0, T1 = TALK[0][0], TALK[-1][0]
L0, L1 = T1 + 4, FRAMES - 5
BLINKS = {14, WALK + 4, T0 + 15}


def gait(f):
    """Yol boyunca gövde konumu ve ayakların (konum, kaldırma 0-1) değerleri. Basan ayak yerde sabit kalır."""
    d = STRIDE
    k, p = (STEPS, 1.) if f >= WALK else (f // SF + 1, (f % SF) / SF)
    b1 = (k - .5) * d if k < STEPS else (k - 1) * d
    body = (k - 1.5) * d + (b1 - (k - 1.5) * d) * p
    e = step(p, 0, 1)
    land = k * d if k < STEPS else (k - 1) * d
    swing = (k - 2) * d + (land - (k - 2) * d) * e
    a, b = ("L", "R") if k % 2 else ("R", "L")
    return body, {a: (swing, math.sin(math.pi * p)), b: ((k - 1) * d, 0)}, p


def pose(f):
    body, feet, p = gait(f)
    walking = 1 - step(f, WALK - 3, WALK + 2)
    talk = step(f, T0 - 2, T0 + 2) * (1 - step(f, T1, T1 + 4))
    laugh = step(f, L0 - 2, L0 + 2) * (1 - step(f, L1 - 1, L1 + 4))
    w = 2 * math.pi * f / FPS
    ha = 2 * math.pi * (f - L0) / 4                               # kahkaha sarsıntısı
    turn = 1 - step(f, WALK - 5, WALK + 4)
    left = (STEPS - 1) * STRIDE - body
    root.location = (-left * math.sin(rad(YAW)), left * math.cos(rad(YAW)), 0)
    root.rotation_euler = (0, 0, rad(YAW * turn))
    LEG = 1.35
    drop, sway = 0, 0
    for k, (pos, lift) in feet.items():
        q = max(-.9, min(.9, (pos - body) / LEG))
        an = math.asin(q)
        if lift == 0:
            drop = LEG * (1 - math.cos(an))
            sway = (1 if k == "L" else -1) * walking * math.sin(math.pi * p)
        bend = lift * rad(56)
        hip[k].rotation_euler = (-an - lift * rad(20), 0, 0)
        knee[k].rotation_euler = (bend, 0, 0)
        foot[k].rotation_euler = (an + lift * rad(20) - bend * .75, 0, 0)
    hips.location = (.035 * sway, 0, 1.35 - drop)
    hips.rotation_euler = (0, 0, 0)
    chest.rotation_euler = (rad(3 * walking + laugh * (-7 + 3 * math.sin(ha))), rad(3.5 * sway + 2 * talk * math.sin(w * .8)), 0)
    B.location = (0, 0, -1.35 + .022 * laugh * math.sin(ha) + .006 * math.sin(w * .5))
    # sol kol yürürken bacağın tersine sallanır, konuşurken el hareketi yapar
    sw = (feet["R"][0] - body) / STRIDE * 2 * walking
    g = max(0, math.sin((f - T0) / FPS * 2 * math.pi * .95)) * talk
    arm["L"].rotation_euler = (rad(-26 * sw - 22 * talk - 12 * g - 24 * laugh), rad(-13 - 12 * talk - 10 * g - 24 * laugh), 0)
    elbow["L"].rotation_euler = (rad(-14 - 12 * abs(sw) - 52 * talk - 26 * g - 74 * laugh), 0, rad(12 * laugh))
    wrist["L"].rotation_euler = (rad(-15 * g), 0, 0)
    arm["R"].rotation_euler = (rad(-6 + 4 * sw - 4 * laugh * math.sin(ha)), rad(13), 0)
    elbow["R"].rotation_euler = (rad(-88 - 5 * g), 0, rad(-20))
    plan.rotation_euler = (rad(118), rad(-24), 0)
    nod = 4 * math.sin((f - T0) / FPS * 2 * math.pi * 1.4) * talk
    neck.rotation_euler = (rad(nod - 3 * walking + laugh * (-9 + 4 * math.sin(ha + .8))),
                           rad(-2.5 * sway + 6 * talk * math.sin(w * .55) + 7 * laugh),
                           rad(-12 * turn * step(f, 18, 30) + 7 * talk * math.sin(w * .35)))
    curl.rotation_euler = (rad(6 * math.sin(w * 2) * walking), rad(9 * math.sin(2 * math.pi * f / SF) * walking + 8 * laugh * math.sin(ha + 1.5)), 0)
    m = dict(TALK).get(f, "kapali")
    eye = "kapali" if f in BLINKS or f - 1 in BLINKS else "acik"
    if L0 - 1 <= f < L1:
        m = "genis" if (f - L0) % 4 == 3 or f < L0 + 1 or f >= L1 - 2 else "kahkaha"
        eye = "gulen"
    for b in BROW:
        b.location = (0, 0, .02 * g + .035 * laugh)
    return m, eye


def camera(f):
    """Yürüyüşte genel plan, konuşma başlarken yakın plana kesme."""
    y, z = (-12.3, 2.12) if f < T0 - 3 else (-6.9, 2.93)
    cam.location = (0, y, z + .08)
    cam.rotation_euler = (Vector((0, 0, z)) - cam.location).to_track_quat("-Z", "Y").to_euler()


moving = [cam, root, hips, chest, B, neck, curl, plan, *BROW, *hip.values(), *knee.values(), *foot.values(), *arm.values(), *elbow.values(), *wrist.values()]
for f in range(FRAMES):
    m, eye = pose(f)
    camera(f)
    for o in moving:
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
    for sets, cur in ((MOUTHS, m), (EYE, eye)):
        for k, objs in sets.items():
            for o in objs:
                o.hide_render = o.hide_viewport = k != cur
                o.keyframe_insert("hide_render", frame=f)
                o.keyframe_insert("hide_viewport", frame=f)

# ---------- çizim ----------
S.render.fps, S.frame_start, S.frame_end = FPS, 0, FRAMES - 1
S.render.engine = "CYCLES"
S.cycles.device = "CPU"


def use_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.refresh_devices()
        except (TypeError, RuntimeError):
            continue
        found = [d for d in prefs.devices if d.type == kind]
        if found:
            for d in prefs.devices:
                d.use = d.type == kind
            S.cycles.device = "GPU"
            return f"{kind}: {found[0].name}"
    return "CPU"


print("CIHAZ", "CPU" if os.environ.get("CIHAZ") == "CPU" else use_gpu(), flush=True)
S.cycles.samples = int(os.environ.get("ORNEK", 24))
S.cycles.max_bounces, S.cycles.use_denoising = 4, True
S.render.use_persistent_data = True
S.render.resolution_x, S.render.resolution_y = 1280, 720
S.render.resolution_percentage = int(os.environ.get("OLCEK", 100))
S.view_settings.view_transform, S.view_settings.look = "AgX", "AgX - Medium High Contrast"
os.makedirs("duru_cikti", exist_ok=True)
mode = ARGS[0]
if mode == "blend":
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath("duru_cikti/duru.blend"), compress=True)
elif mode == "video":
    out = os.path.abspath("duru_cikti")
    files = sorted(x for x in os.listdir(out) if x.startswith("k") and x.endswith(".png"))
    V = bpy.data.scenes.new("video")
    ed = V.sequence_editor_create()
    strips = ed.strips if hasattr(ed, "strips") else ed.sequences
    st = strips.new_image("kareler", os.path.join(out, files[0]), 1, 1)
    for x in files[1:]:
        st.elements.append(x)
    V.frame_start, V.frame_end = 1, len(files)
    R = V.render
    R.fps, R.resolution_x, R.resolution_y = FPS, 1280, 720
    V.view_settings.view_transform = "Standard"
    if hasattr(R.image_settings, "media_type"):
        R.image_settings.media_type = "VIDEO"
    R.image_settings.file_format = "FFMPEG"
    R.ffmpeg.format, R.ffmpeg.codec, R.ffmpeg.constant_rate_factor = "MPEG4", "H264", "HIGH"
    R.filepath = os.path.join(out, "duru-deneme.mp4")
    bpy.ops.render.render(animation=True, scene=V.name)
else:
    todo = [int(x) for x in ARGS[1:]] if mode == "still" else range(int(ARGS[1]), int(ARGS[2]))
    for f in todo:
        t = time.time()
        S.frame_set(f)
        S.render.filepath = os.path.abspath(f"duru_cikti/{'deneme' if mode == 'still' else 'k'}{f:03d}.png")
        bpy.ops.render.render(write_still=True)
        print("KARE", f, "SN", round(time.time() - t, 1), flush=True)
