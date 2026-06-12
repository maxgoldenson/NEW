#!/usr/bin/env python3
"""Kestrel GM-1 — wireless ergonomic gaming mouse, parametric CAD in build123d.

Coordinate system (units: mm):
  +X = front of the mouse (main buttons / USB-C port)
  +Y = mouse's left flank (thumb side for a right-handed user)
  +Z = up, Z = 0 is the desk plane

The outer body is lofted through eleven sculpted cross-sections along X
(rounded crown, widest at 40% of local height, side walls tucking in toward
the desk), which keeps every free-form surface smooth by construction.  The
body is hollowed to a constant wall by lofting an inset set of sections,
split at the parting line into a base plate and a top shell, and the top
shell is sliced by gap cutters into the main shell plus separate left/right
click buttons.

Run:  python3 mouse.py
Outputs: exports/kestrel_gm1.step, exports/stl/*.stl, renders/*.png
"""

import os
import struct
import sys

from build123d import *

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT_DIR = os.path.join(HERE, "exports")
STL_DIR = os.path.join(EXPORT_DIR, "stl")
RENDER_DIR = os.path.join(HERE, "renders")
for d in (EXPORT_DIR, STL_DIR, RENDER_DIR):
    os.makedirs(d, exist_ok=True)


def stage(msg):
    print(f"[kestrel] {msg}", flush=True)


def valid(shape):
    v = shape.is_valid
    return v() if callable(v) else v


# ===================== master parameters (mm) =====================
LENGTH = 126.0          # overall length (plan profile tip to tail)
WIDTH = 66.0            # max width, over the palm
HEIGHT = 41.0           # hump peak height
WALL = 2.0              # top shell wall thickness
FLOOR_T = 2.5           # base plate floor thickness
SPLIT_Z = 7.0           # parting line between base plate and top shell
GAP = 1.2               # visible gap around the click buttons
BTN_SPLIT_X = 20.0      # transverse gap separating buttons from the shell

WHEEL_X = 39.0          # scroll wheel axle position
WHEEL_R = 12.0          # scroll wheel radius
WHEEL_W = 7.4           # scroll wheel width
WHEEL_Z = 17.0          # axle height (≈2.5 mm protrusion above shell)
WHEEL_SLOT = (22.0, 9.0)  # slot length (X) x width (Y)

DPI_XY = (12.0, 0.0)    # DPI button, on the spine behind the button gap
DPI_R = 3.0             # DPI button cap radius (hole is +0.3 clearance)

SIDE_BTN_Z = 18.0       # side button center height
SIDE_BTN = (11.0, 4.5)  # side button cap: length (X) x height (Z)
SIDE_BTN_X = (12.5, -0.5)  # forward / rear side button centers
SIDE_CLEAR = 0.6        # clearance around side button caps
SIDE_BTN_OUT = 27.6     # side button cap outer face (Y); wall is ~26 there

SENSOR_APERTURE = 11.0  # square optical window (PMW3389 class), centered
BOSS_XY = [(10.0, 14.0), (10.0, -14.0), (-42.0, 0.0)]  # screw boss centers
BOSS_R = 3.25           # boss outer radius
PILOT_R = 0.95          # self-tapping screw pilot hole radius

USB_SLOT = (9.2, 3.6)   # USB-C cutout width (Y) x height (Z)
USB_Z = 6.2             # USB-C cutout center height
FOOT = (7.0, 26.0)      # PTFE foot pocket: X x Y
FOOT_X = (50.0, -52.0)  # front / rear foot centers
FOOT_DEPTH = 0.5        # foot pocket depth

L2 = LENGTH / 2.0       # 63.0 — half length

C = Align.CENTER
MIN = Align.MIN

# ===================== sculpting sections =====================
# The body is lofted through cross-sections along X — smooth by construction
# (no fillets needed on free-form surfaces).  Each entry: (x, half_width,
# crown_height).  Widest point 66 mm over the palm, 41 mm hump behind center.
SECTIONS = [
    (62.5, 6.5, 9.5),     # front lip (small flat cap carries the USB-C port)
    (58.0, 13.0, 14.0),
    (50.0, 20.5, 19.5),
    (38.0, 25.5, 26.0),   # scroll wheel station
    (20.0, 28.5, 32.5),
    (0.0, 30.0, 39.0),
    (-20.0, WIDTH / 2 - 0.2, HEIGHT),   # hump peak
    (-35.0, WIDTH / 2, 38.5),           # widest point
    (-50.0, 29.0, 31.5),
    (-59.0, 21.0, 19.0),
    (-62.5, 10.0, 12.0),  # tail cap
]

# Inner cavity sections: WALL inset all around, end stations pulled inboard.
INNER_SECTIONS = (
    [(SECTIONS[0][0] - WALL, SECTIONS[0][1] - 1.0, SECTIONS[0][2] - WALL)]
    + [(x, w - WALL, h - WALL) for x, w, h in SECTIONS[1:-1]]
    + [(SECTIONS[-1][0] + WALL, SECTIONS[-1][1] - 1.0,
        SECTIONS[-1][2] - WALL)]
)


def section_face(x, w, h):
    """Closed mouse cross-section on the YZ plane at station x.

    Rounded crown, widest at 40% height, side walls tucking in slightly
    toward the desk.  Identical topology at every station keeps the loft
    untwisted.
    """
    with BuildSketch(Plane.YZ.offset(x)) as sk:
        with BuildLine():
            sp = Spline(
                (0, h), (0.48 * w, 0.93 * h), (0.82 * w, 0.70 * h),
                (w, 0.40 * h), (0.97 * w, 0.13 * h), (0.93 * w, 0),
                tangents=((1, 0), (-0.15, -1)),
            )
            ln = Line((0.93 * w, 0), (0, 0))
            mirror([sp, ln], about=Plane.YZ)
        make_face()
    return sk.sketch.face()


def lofted_body(sections):
    return loft([section_face(x, w, h) for x, w, h in sections],
                ruled=False)


# directional rounded-slot helpers ------------------------------------------
def y_slot(xc, zc, w, h, r, y0, y1):
    """Rounded box (w along X, h along Z) spanning [y0, y1] in Y."""
    s = extrude(Rot(90, 0, 0) * RectangleRounded(w, h, r), amount=y1 - y0)
    bb = s.bounding_box()
    return Pos(xc, y0 - bb.min.Y, zc) * s


def x_slot(yc, zc, w, h, r, x0, x1):
    """Rounded box (w along Y, h along Z) spanning [x0, x1] in X."""
    s = extrude(Rot(0, 90, 0) * RectangleRounded(h, w, r), amount=x1 - x0)
    bb = s.bounding_box()
    return Pos(x0 - bb.min.X, yc, zc) * s


# ===================== build =====================
stage("sculpting outer body (lofted sections)")
body = lofted_body(SECTIONS).clean()
assert valid(body) and body.volume > 1e5, "outer body failed"

stage("softening end caps and desk edge (best effort)")
for which, pred, radii in (
    ("front cap", lambda e: e.center().X > 62.3, (3.0, 2.0, 1.2)),
    ("tail cap", lambda e: e.center().X < -62.3, (3.0, 2.0, 1.2)),
    ("desk edge", lambda e: e.center().Z < 0.3, (1.0, 0.6)),
):
    done = False
    for r in radii:
        try:
            cand = fillet(body.edges().filter_by(pred), r)
            if valid(cand):
                body = cand
                done = True
                stage(f"  {which} fillet r={r}")
                break
        except Exception:
            pass
    if not done:
        stage(f"  {which} fillet skipped")
body_outer = body.clean()

stage("hollowing to a 2 mm shell")
inner = lofted_body(INNER_SECTIONS)
inner = split(inner, bisect_by=Plane.XY.offset(FLOOR_T), keep=Keep.TOP)
hollow = (body_outer - inner).clean()
assert valid(hollow), "hollow shell failed"

stage("splitting at the parting line")
base = split(hollow, bisect_by=Plane.XY.offset(SPLIT_Z), keep=Keep.BOTTOM)
shell = split(hollow, bisect_by=Plane.XY.offset(SPLIT_Z), keep=Keep.TOP)

stage("adding screw bosses to the top shell")
for bx, by in BOSS_XY:
    tower = (Pos(bx, by, SPLIT_Z + 0.02) * Cylinder(BOSS_R, HEIGHT,
             align=(C, C, MIN))) & body_outer
    shell = shell + tower
for bx, by in BOSS_XY:
    shell = shell - Pos(bx, by, SPLIT_Z - 1) * Cylinder(PILOT_R, 11.5,
                                                        align=(C, C, MIN))

stage("cutting shell features (wheel slot, buttons, side buttons, DPI, USB)")
wheel_slot = Pos(WHEEL_X, 0, 12) * extrude(
    RectangleRounded(WHEEL_SLOT[0], WHEEL_SLOT[1], 3.5), amount=HEIGHT)
dpi_hole = Pos(DPI_XY[0], DPI_XY[1], 30) * Cylinder(DPI_R + 0.3, 15,
                                                    align=(C, C, MIN))
sb_holes = [
    y_slot(xc, SIDE_BTN_Z, SIDE_BTN[0] + SIDE_CLEAR, SIDE_BTN[1] + SIDE_CLEAR,
           1.8, 19.0, SIDE_BTN_OUT + 4.0)
    for xc in SIDE_BTN_X
]
cross_cut = Pos(BTN_SPLIT_X, 0, SPLIT_Z - 1) * Box(GAP, 90, 45,
                                                   align=(C, C, MIN))
center_cut = Pos((BTN_SPLIT_X + L2 + 2) / 2, 0, SPLIT_Z - 1) * Box(
    L2 + 2 - BTN_SPLIT_X, GAP, 45, align=(C, C, MIN))
usb_cut = x_slot(0, USB_Z, USB_SLOT[0], USB_SLOT[1], 1.5, 53.0, L2 + 4)

shell_cutters = [wheel_slot, dpi_hole, *sb_holes, usb_cut]
try:  # engraved logo on the palm (skipped if no system font is available)
    logo = Pos(-23, 0, 42) * extrude(Rot(0, 0, -90) * Text("KESTREL",
                                     font_size=5), amount=-(42 - 39.4))
    shell_cutters.append(logo)
    stage("  palm logo engraved")
except Exception as ex:
    stage(f"  logo skipped: {type(ex).__name__}")

for c in shell_cutters:
    shell = shell - c

stage("separating click buttons")
# The button gaps disconnect the shell, so cut them in one operation and
# collect the resulting solids (the result may come back as a ShapeList).
pieces = shell - (cross_cut + center_cut)
if isinstance(pieces, ShapeList):
    sols = [s for item in pieces for s in item.solids()]
else:
    sols = list(pieces.solids())
sols = sorted(sols, key=lambda s: s.volume, reverse=True)
assert len(sols) >= 3, f"expected >=3 shell solids, got {len(sols)}"
for s in sols[3:]:
    if s.volume > 50:
        stage(f"  warning: dropping stray solid, vol={s.volume:.0f} mm^3")
shell_main = sols[0]
btn_a, btn_b = sorted(sols[1:3], key=lambda s: s.center().Y)
btn_right, btn_left = btn_a, btn_b  # -Y is the user's right

stage("detailing base plate (sensor, screws, USB, feet)")
sensor_cut = Pos(0, 0, -1) * extrude(
    RectangleRounded(SENSOR_APERTURE, SENSOR_APERTURE, 2.0), amount=6)
base = base - sensor_cut - usb_cut
for bx, by in BOSS_XY:
    base = base - Pos(bx, by, -1) * Cylinder(1.2, 6, align=(C, C, MIN))
    base = base - Pos(bx, by, -0.1) * Cylinder(2.5, 1.3, align=(C, C, MIN))
for fx in FOOT_X:
    base = base - Pos(fx, 0, -0.2) * extrude(
        RectangleRounded(FOOT[0], FOOT[1], 2.8), amount=FOOT_DEPTH + 0.2)
base = base.clean()

stage("building scroll wheel")
wheel = Pos(WHEEL_X, 0, WHEEL_Z) * Rot(90, 0, 0) * Cylinder(WHEEL_R, WHEEL_W)
wheel = chamfer(wheel.edges(), 1.0)
for yg in (-2.3, 0.0, 2.3):
    wheel = wheel - Pos(WHEEL_X, yg, WHEEL_Z) * Rot(90, 0, 0) * Torus(WHEEL_R,
                                                                      0.65)
wheel = wheel + Pos(WHEEL_X, 0, WHEEL_Z) * Rot(90, 0, 0) * Cylinder(1.6, 17)

stage("building DPI button and side buttons")
dpi_cap = Pos(DPI_XY[0], DPI_XY[1], 33.0) * Cylinder(DPI_R, 4.4,
                                                     align=(C, C, MIN))
dpi_cap = fillet(dpi_cap.edges().sort_by(Axis.Z)[-1:], 1.2)

side_caps = []
for xc in SIDE_BTN_X:
    cap = y_slot(xc, SIDE_BTN_Z, SIDE_BTN[0], SIDE_BTN[1], 1.6,
                 21.5, SIDE_BTN_OUT)
    cap = fillet(cap.edges().filter_by(
        lambda e: e.center().Y > SIDE_BTN_OUT - 0.8), 1.4)
    side_caps.append(cap)

# ===================== assembly & exports =====================
stage("assembling and exporting")
GRAPHITE = Color(0.21, 0.22, 0.24)
DARK = Color(0.13, 0.13, 0.14)
BTN_GRAY = Color(0.27, 0.28, 0.31)
RUBBER = Color(0.08, 0.08, 0.09)
TEAL = Color(0.0, 0.62, 0.58)

PARTS = [
    ("base_plate", base, DARK, 1.05),
    ("shell", shell_main, GRAPHITE, 1.05),
    ("button_left", btn_left, BTN_GRAY, 1.05),
    ("button_right", btn_right, BTN_GRAY, 1.05),
    ("scroll_wheel", wheel, RUBBER, 1.20),
    ("dpi_button", dpi_cap, TEAL, 1.05),
    ("side_button_fwd", side_caps[0], TEAL, 1.05),
    ("side_button_rear", side_caps[1], TEAL, 1.05),
]

children = []
total_mass = 0.0
print(f"{'part':<18}{'volume cm^3':>12}{'mass g':>9}  valid")
for name, part, color, density in PARTS:
    if not isinstance(part, Compound):
        part = Compound([part]) if isinstance(part, Solid) else part
    part.label = name
    part.color = color
    vol = part.volume / 1000.0
    mass = vol * density
    total_mass += mass
    print(f"{name:<18}{vol:>12.2f}{mass:>9.1f}  {valid(part)}")
    export_stl(part, os.path.join(STL_DIR, f"{name}.stl"),
               tolerance=0.02, angular_tolerance=0.12)
    children.append(part)

asm = Compound(children=children)
asm.label = "kestrel_gm1"
bb = asm.bounding_box()
print(f"plastics mass ≈ {total_mass:.0f} g  (+ PCB/sensor/battery ≈ 25-30 g)")
print(f"overall: {bb.max.X - bb.min.X:.1f} x {bb.max.Y - bb.min.Y:.1f}"
      f" x {bb.max.Z - bb.min.Z:.1f} mm")
export_step(asm, os.path.join(EXPORT_DIR, "kestrel_gm1.step"))
export_stl(asm, os.path.join(EXPORT_DIR, "kestrel_gm1_assembly.stl"),
           tolerance=0.02, angular_tolerance=0.12)
stage("CAD exports written")

# ===================== renders =====================
stage("rendering previews")
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

RGB = {
    "base_plate": (0.36, 0.36, 0.38),
    "shell": (0.52, 0.53, 0.57),
    "button_left": (0.60, 0.61, 0.65),
    "button_right": (0.60, 0.61, 0.65),
    "scroll_wheel": (0.17, 0.17, 0.19),
    "dpi_button": (0.04, 0.78, 0.72),
    "side_button_fwd": (0.04, 0.78, 0.72),
    "side_button_rear": (0.04, 0.78, 0.72),
}


def load_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack("<I", data[80:84])[0]
    rec = np.frombuffer(data, dtype=np.uint8, offset=84)[: n * 50]
    rec = rec.reshape(n, 50)[:, :48].copy().view("<f4").reshape(n, 12)
    return rec[:, 3:12].reshape(n, 3, 3).astype(float)


MESHES = [(name, load_stl(os.path.join(STL_DIR, f"{name}.stl")), RGB[name])
          for name, *_ in PARTS]

L1 = np.array([0.45, -0.5, 0.85])
L1 /= np.linalg.norm(L1)
L2V = np.array([-0.6, 0.7, 0.2])
L2V /= np.linalg.norm(L2V)


def draw(ax, meshes, elev, azim, offsets=None):
    """Single merged, backface-culled, flat-shaded collection per view."""
    cam = np.array([
        np.cos(np.radians(elev)) * np.cos(np.radians(azim)),
        np.cos(np.radians(elev)) * np.sin(np.radians(azim)),
        np.sin(np.radians(elev)),
    ])
    all_t, all_c, pts = [], [], []
    for name, tris, rgb in meshes:
        t = tris + (np.array(offsets.get(name, (0, 0, 0)))
                    if offsets else 0.0)
        pts.append(t.reshape(-1, 3))
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        front = (n @ cam) > -0.05  # cull faces pointing away from camera
        t, n = t[front], n[front]
        inten = (0.25 + 0.45 * np.clip(n @ L1, 0, 1)
                 + 0.18 * np.clip(n @ L2V, 0, 1)
                 + 0.30 * np.clip(n @ cam, 0, 1))
        all_t.append(t)
        all_c.append(np.clip(np.array(rgb)[None, :] * inten[:, None], 0, 1))
    colors = np.concatenate(all_c)
    col = Poly3DCollection(np.concatenate(all_t), facecolors=colors,
                           edgecolors=colors, linewidths=0.15,
                           zsort="average")
    ax.add_collection3d(col)
    pts = np.concatenate(pts)
    ctr = (pts.min(0) + pts.max(0)) / 2
    half = (pts.max(0) - pts.min(0)) / 2 * 1.06 + 1.0
    ax.set_xlim(ctr[0] - half[0], ctr[0] + half[0])
    ax.set_ylim(ctr[1] - half[1], ctr[1] + half[1])
    ax.set_zlim(ctr[2] - half[2], ctr[2] + half[2])
    ax.set_box_aspect(tuple(half))
    ax.set_proj_type("ortho")
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()


def render(path, views, size, offsets=None, ncols=None):
    n = len(views)
    ncols = ncols or n
    nrows = -(-n // ncols)
    fig = plt.figure(figsize=size, dpi=170)
    fig.patch.set_facecolor("white")
    for i, (elev, azim, title) in enumerate(views):
        ax = fig.add_subplot(nrows, ncols, i + 1, projection="3d")
        draw(ax, MESHES, elev, azim, offsets)
        if title:
            ax.set_title(title, fontsize=9, color="0.25", pad=0)
    fig.tight_layout(pad=0.4)
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    stage(f"  wrote {os.path.relpath(path, HERE)}")


render(os.path.join(RENDER_DIR, "hero.png"),
       [(24, 55, None)], (9, 6.5))
render(os.path.join(RENDER_DIR, "views.png"),
       [(24, 55, "iso — front / thumb side"), (22, -130, "iso — rear"),
        (89, -90, "top"), (-89, -90, "bottom"),
        (0, 90, "left (thumb) side"), (0, 0, "front")],
       (13, 9), ncols=3)
render(os.path.join(RENDER_DIR, "exploded.png"),
       [(20, 55, None)], (9, 7),
       offsets={"base_plate": (0, 0, -16), "button_left": (0, 0, 14),
                "button_right": (0, 0, 14), "scroll_wheel": (0, 0, 30),
                "dpi_button": (0, 0, 22), "side_button_fwd": (0, 20, 4),
                "side_button_rear": (0, 20, 4)})

stage("done")
