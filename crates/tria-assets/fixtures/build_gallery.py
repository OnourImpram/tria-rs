"""Rebuild the original Tria brass orrery with Python 3's standard library."""
import json
from math import cos, sin, pi, tau, hypot, sqrt
from pathlib import Path
from struct import pack
import zlib


def atlas_map():
    """A fictional archipelago on a gridded sphere. Longitude wraps exactly."""
    def chunk(kind, data):
        return pack(">I", len(data)) + kind + data + pack(">I", zlib.crc32(kind + data))

    width, height = 512, 256
    rows = bytearray()
    for j in range(height):
        rows.append(0)
        latitude = pi * (.5 - (j + .5) / height)
        y, r = sin(latitude), cos(latitude)
        for i in range(width):
            longitude = tau * (i + .5) / width
            x, z = cos(longitude) * r, sin(longitude) * r
            f = (sin(6*x+1.5*sin(4*y)) * cos(6*z-2*y) + .8*sin(5*y-7*z-2*x)
                 + .28*sin(15*x+9*y+1.4*sin(12*z)) + .22*sin(17*z-13*x+18*y)
                 + .10*sin(50*x+46*y-15*z) + .07*sin(61*z+65*x-37*y))
            if abs(y) > .925 + .025 * f:
                color = (224, 239, 222)
            elif f > .48:
                color = (76+42*f, 170+28*f, 139+12*f)
            elif f > .34:
                color = (249, 214, 144)
            else:
                color = (10, 60+20*f, 107+21*f)
            if abs(sin(12*latitude)) < .047 or abs(sin(12*longitude)) < .047:
                color = tuple(.65*c + .35*b for c, b in zip(color, (236, 216, 165)))
            rows.extend(round(c) for c in color)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def rotation(axis, angle, p):
    # Right-handed rotations around the local Cartesian axes.
    s, c = sin(angle), cos(angle)
    i, j = (axis+1) % 3, (axis+2) % 3
    values = list(p)
    values[i], values[j] = c*p[i]-s*p[j], s*p[i]+c*p[j]
    return tuple(values)


def quaternion(axis, angle):
    return [sin(angle/2) if i == axis else 0 for i in range(3)] + [cos(angle/2)]


class Surface:
    """Parametric surfaces with a shared material and a single draw call."""
    def __init__(self):
        self.points, self.indices = [], []

    def grid(self, columns, rows, sample, origin=(0, 0, 0), rotate=()):
        start = len(self.points)
        for j in range(rows + 1):
            for i in range(columns + 1):
                u, v = i/columns, j/rows
                p, n = sample(u, v)
                for axis, angle in rotate:
                    p, n = rotation(axis, angle, p), rotation(axis, angle, n)
                self.points.append((*[a+b for a, b in zip(p, origin)], *n, u, 1-v))
        for j in range(rows):
            for i in range(columns):
                a = start + j*(columns+1) + i
                b = a + columns + 1
                for face in ((a, b, a+1), (a+1, b, b+1)):
                    p, q, t = [self.points[k][:3] for k in face]
                    e, f = [x-y for x, y in zip(q, p)], [x-y for x, y in zip(t, p)]
                    if sum((e[k]*f[k-1] - f[k]*e[k-1])**2 for k in range(3)) > 1.e-22:
                        self.indices.extend(face)

    def sphere(self, radius, center=(0, 0, 0), n=24):
        def sample(u, v):
            a, b = tau*u, pi*(v-.5)
            normal = (cos(a)*cos(b), sin(b), sin(a)*cos(b))
            return tuple(radius*x for x in normal), normal
        self.grid(n, n//2, sample, center)

    def ring(self, radius, tube, y=0, rotate=(), n=96, m=8):
        def sample(u, v):
            a, b = tau*u, tau*v
            normal = (cos(a)*cos(b), sin(b), sin(a)*cos(b))
            r = radius + tube*cos(b)
            return (r*cos(a), tube*sin(b), r*sin(a)), normal
        self.grid(n, m, sample, (0, y, 0), rotate)

    def profile(self, contour, origin=(0, 0, 0), n=64, rotate=()):
        for (a, b), (c, d) in zip(contour, contour[1:]):
            length = hypot(c-a, d-b)

            def sample(u, v):
                x, z = cos(tau*u), sin(tau*u)
                r, y = a+v*(c-a), b+v*(d-b)
                return (x*r, y, z*r), (x*(d-b)/length, (a-c)/length, z*(d-b)/length)
            self.grid(n, 1, sample, origin, rotate)


def build():
    binary = bytearray()
    doc = dict(asset={"version": "2.0", "generator": "Tria orrery workshop"},
               buffers=[], bufferViews=[], accessors=[], meshes=[], materials=[],
               images=[], textures=[{"source": 0}], scenes=[{"name": "Meridian", "nodes": [0]}],
               nodes=[], scene=0)

    def push(key, item):
        doc[key].append(item)
        return len(doc[key])-1

    def buffer_view(data, **kw):
        binary.extend(b'\0' * (-len(binary) % 4))
        offset = len(binary)
        binary.extend(data)
        return push("bufferViews", dict(buffer=0, byteOffset=offset, byteLength=len(data), **kw))

    push("images", dict(name="Pelagic chart", mimeType="image/png", bufferView=buffer_view(atlas_map())))

    def material(name, rgb, metallic=.7, roughness=.31, **extra):
        pbr = dict(baseColorFactor=[*rgb, 1], metallicFactor=metallic, roughnessFactor=roughness, **extra)
        return push("materials", dict(name=name, pbrMetallicRoughness=pbr))

    gold = material("Satin brass", (.91, .51, .127))
    bronze = material("Burnished copper", (.63, .20, .085), .63)
    indigo = material("Midnight enamel", (.014, .052, .113), .32, .25)
    ivory = material("Ivory dial", (.94, .79, .51), .25)
    red = material("Vermilion", (.85, .081, .025), .17)
    teal = material("Turquoise", (.028, .65, .62), .27)
    globe = material("Painted atlas", (1, 1, 1), .08, .52, baseColorTexture={"index": 0})

    def primitive(mat, surface):
        count = len(surface.points)
        view = buffer_view(b"".join(pack("<8f", *v) for v in surface.points),
                           target=34962, byteStride=32)
        position = dict(min=[min(axis) for axis in list(zip(*surface.points))[:3]],
                        max=[max(axis) for axis in list(zip(*surface.points))[:3]])
        attrs = {}
        for key, offset, shape in (("POSITION", 0, "VEC3"), ("NORMAL", 12, "VEC3"),
                                   ("TEXCOORD_0", 24, "VEC2")):
            attrs[key] = push("accessors", dict(bufferView=view, byteOffset=offset, count=count,
                                                componentType=5126, type=shape,
                                                **(position if not offset else {})))
        indices = surface.indices
        fmt, component = ("H", 5123) if count < 65535 else ("I", 5125)
        iview = buffer_view(pack(f"<{len(indices)}{fmt}", *indices), target=34963)
        idx = push("accessors", dict(bufferView=iview, componentType=component,
                                    count=len(indices), type="SCALAR"))
        return dict(attributes=attrs, indices=idx, material=mat)

    def node(name, parent=None, parts=None, **kw):
        if parts:
            kw["mesh"] = push("meshes", dict(name=name, primitives=[primitive(k, v) for k, v in parts.items()]))
        index = push("nodes", dict(name=name, **kw))
        if parent is not None:
            doc["nodes"][parent].setdefault("children", []).append(index)
        return index

    root = node("Orrery", rotation=quaternion(1, .42))
    base, brass, rim, dial = (Surface() for _ in range(4))
    base.profile([(0, .01), (1.18, .01), (1.28, .08), (1.28, .18), (1.23, .25),
                  (1.15, .27), (1.12, .34), (1.12, .4), (1.05, .46), (0, .46)])
    brass.profile([(0, .45), (.55, .45), (.48, .52), (.3, .56), (.26, .62),
                   (.17, .66), (.16, .94), (.28, 1), (.28, 1.08), (0, 1.08)])
    for radius, y, width in [(1.27, .08, .035), (1.265, .205, .024), (1.13, .325, .04),
                             (1.045, .461, .028), (.625, .46, .015), (.22, .692, .03),
                             (.21, .89, .04), (.29, 1.055, .034)]:
        (brass if y < .5 else rim).ring(radius, width, y)
    dial.profile([(.98, .462), (.67, .462)])
    for i in range(60):
        angle = tau*i/60
        length = .14 if i % 5 == 0 else .074
        base.profile([(.014, 0), (.014, length)], (.946*cos(angle), .466, .946*sin(angle)), 5,
                     [(2, pi/2), (1, -angle)])
    for i in range(24):
        angle = tau*i/24
        brass.sphere(.035, (1.28*cos(angle), .145, 1.28*sin(angle)), 8)
    node("Graduated pedestal", root, {indigo: base, gold: brass, bronze: rim, ivory: dial})

    center = node("Meridian", root, translation=[0, 2.45, 0])
    pivot = node("Obliquity", center, rotation=quaternion(2, -.35))
    atlas = Surface()
    atlas.sphere(1.015, n=72)
    node("Atlas", pivot, {globe: atlas})
    spindle, cage = Surface(), Surface()
    spindle.profile([(.046, -1.25), (.046, 1.25)], n=16)
    for sign in [-1, 1]:
        spindle.sphere(.095, (0, 1.08*sign, 0), 16)
        spindle.sphere(.097, (0, 1.26*sign, 0), 16)
    cage.ring(1.26, .046, rotate=[(0, pi/2), (1, -.33)])
    cage.ring(1.09, .018)
    node("Polar bearings", pivot, {bronze: spindle, gold: cage})

    frame, scales = Surface(), Surface()
    for r, w in [(1.39, .039), (1.48, .032)]:
        frame.ring(r, w, rotate=[(0, pi/2)])
    for i in range(72):
        a = i*tau/72
        scales.profile([(.018, 0), (.018, .096)], (1.388*cos(a), 1.388*sin(a), 0), 5,
                       [(2, a - pi/2)])
        if i % 6 == 0:
            frame.sphere(.065, (1.48*cos(a), 1.48*sin(a), 0), 10)
    frame.profile([(.048, 1.48), (.048, 1.57), (.102, 1.61), (0, 1.76)], n=16)
    node("Engraved astrolabe", center, {gold: frame, bronze: scales})
    tracks = Surface()
    tracks.ring(2.012, .025, rotate=[(2, .295), (0, .10)])
    tracks.ring(1.76, .019, rotate=[(2, -.49), (0, -.14)])
    node("Orbital rails", center, {bronze: tracks})
    for name, mat, radius, point, angle, lean in (
        ("Coral", red, .277, (2.012, 0, 0), .295, .10),
        ("Lagoon", teal, .228, (-2.012, 0, 0), .295, .10),
        ("Opal", ivory, .125, (-1.76, 0, 0), -.49, -.14),
        ("Brass moon", gold, .139, (1.76, 0, 0), -.49, -.14)
    ):
        ball = Surface()
        ball.sphere(radius)
        parts = {mat: ball}
        if radius > .2:
            belt = Surface()
            belt.ring(radius + .034, .018, rotate=[(0, .26), (2, -.42)], n=40)
            parts[gold] = belt
        node(name, center, parts, translation=rotation(0, lean, rotation(2, angle, point)))

    doc["buffers"].append({"byteLength": len(binary)})
    text = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode("utf-8")
    text += b' ' * (-len(text) % 4)
    binary.extend(b'\0' * (-len(binary) % 4))
    header = pack("<4sIII4s", b"glTF", 2, 28+len(text)+len(binary), len(text), b"JSON")
    return header + text + pack("<I4s", len(binary), b"BIN\0") + binary


if __name__ == "__main__":
    Path(__file__).with_name("gallery.glb").write_bytes(build())
