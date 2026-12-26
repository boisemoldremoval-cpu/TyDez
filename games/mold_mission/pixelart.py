#!/usr/bin/env python3
"""Retro pixel-art sprite generator for Mold Mission — a Mega Man-style look.

Everything is drawn on a small logical pixel grid (numpy HxWx4 RGBA), then a
1px dark outline is auto-traced around each silhouette and the whole thing is
nearest-neighbour upscaled to a PNG. Characters are built from a parametric
"puppet" so run / jump / shoot / slide / climb cycles all come from one rig and
stay visually consistent.

Theme: TyGuy is a teal-armoured mold-hunter — his "buster" is a disinfectant
spray-nozzle and his face wears a respirator mask (you fight spores, after all).
Run `python3 pixelart.py` to (re)generate games/mold_mission/pixassets/.
"""
import os, math, colorsys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "pixassets")
SCALE = 4                       # logical pixel -> PNG pixel block (output res)
SS = 8                          # render at 8x then downsample to 4x: edges and
#                                 curves anti-alias into smooth, soft shading —
#                                 the modern 2.5D Mega Man 11 look (a rendered
#                                 cel-shaded style, not raw pixel art).

# ---- NES-ish palette (RGBA) ------------------------------------------------ #
T = (0, 0, 0, 0)
OUT_ = (16, 24, 30, 255)         # universal dark outline
WHITE = (240, 250, 252, 255)
# TyGuy armour (teal/cyan hero)
A1 = (140, 236, 232, 255)        # armour highlight
A2 = (46, 176, 184, 255)         # armour mid
A3 = (24, 104, 120, 255)         # armour shadow
A4 = (16, 70, 86, 255)           # armour deepest
VIS = (198, 248, 255, 255)       # goggle/visor glass
MASK = (54, 70, 80, 255)         # respirator mask
MASKL = (92, 112, 120, 255)
SK = (240, 196, 150, 255)        # skin
SKd = (196, 148, 108, 255)
MET = (182, 206, 216, 255)       # buster metal light
METd = (96, 128, 146, 255)       # buster metal dark
NOZ = (120, 150, 164, 255)
BOOT = (22, 92, 108, 255)
BOOTL = (54, 150, 168, 255)       # boot highlight
A0 = (206, 255, 250, 255)         # armour rim (brightest)
CORE = (176, 255, 248, 255)       # chest reactor core
EYE = (120, 240, 255, 255)        # glowing goggle lens
# generic
RED = (232, 72, 66, 255)
REDd = (150, 36, 40, 255)
YEL = (250, 214, 92, 255)
GRN = (120, 220, 96, 255)


def canvas(h=40, w=32):
    # allocate at the internal supersample resolution
    return np.zeros((h * SS, w * SS, 4), dtype=np.uint8)


def px(g, x, y, c):
    """Fill one *logical* pixel — an SS×SS block in the high-res grid."""
    hx, hy = int(x) * SS, int(y) * SS
    y0, y1 = max(0, hy), min(g.shape[0], hy + SS)
    x0, x1 = max(0, hx), min(g.shape[1], hx + SS)
    if y1 > y0 and x1 > x0:
        g[y0:y1, x0:x1] = c


def rect(g, x0, y0, x1, y1, c):
    xa, xb = min(x0, x1), max(x0, x1)
    ya, yb = min(y0, y1), max(y0, y1)
    hx0, hy0 = max(0, int(xa) * SS), max(0, int(ya) * SS)
    hx1 = min(g.shape[1], (int(xb) + 1) * SS)
    hy1 = min(g.shape[0], (int(yb) + 1) * SS)
    if hy1 > hy0 and hx1 > hx0:
        g[hy0:hy1, hx0:hx1] = c


def disc(g, cx, cy, r, c):
    """A smooth filled circle rendered at high resolution (anti-aliases down)."""
    cxx, cyy, rr = cx * SS, cy * SS, r * SS
    y0, y1 = max(0, int(cyy - rr)), min(g.shape[0], int(cyy + rr) + 1)
    x0, x1 = max(0, int(cxx - rr)), min(g.shape[1], int(cxx + rr) + 1)
    if y1 <= y0 or x1 <= x0:
        return
    ys = np.arange(y0, y1)[:, None]
    xs = np.arange(x0, x1)[None, :]
    mask = (xs - cxx) ** 2 + (ys - cyy) ** 2 <= rr * rr + rr * 0.4
    g[y0:y1, x0:x1][mask] = c


def outline(g, col=OUT_, width=1.35):
    """Bold dark silhouette outline (~1.35 logical px) — the thick cartoon edge
    of modern Mega Man. Dilates the alpha by width×SS."""
    op = g[:, :, 3] > 0
    cur = op.copy()
    for _ in range(max(1, int(round(SS * width)))):
        nxt = cur.copy()
        nxt[1:, :] |= cur[:-1, :]; nxt[:-1, :] |= cur[1:, :]
        nxt[:, 1:] |= cur[:, :-1]; nxt[:, :-1] |= cur[:, 1:]
        nxt[1:, 1:] |= cur[:-1, :-1]; nxt[1:, :-1] |= cur[:-1, 1:]
        nxt[:-1, 1:] |= cur[1:, :-1]; nxt[:-1, :-1] |= cur[1:, 1:]
        cur = nxt
    g[cur & (~op)] = col


def relight(g, strength=0.22, gloss=0.34):
    """Modern directional relight (Mega Man 11): a soft key-light gradient from
    the upper-left plus a diagonal gloss sweep, applied over the flat cel fills
    so masses read as smoothly-shaded rounded forms instead of stepped tiers.
    Position-based (not silhouette-based) so lighting stays stable frame to
    frame. Leaves the dark outline and transparent pixels untouched."""
    H, W = g.shape[:2]
    rgb = g[:, :, :3].astype(np.int32)
    op = g[:, :, 3] > 0
    is_outline = (np.abs(rgb[:, :, 0] - OUT_[0]) < 14) & \
                 (np.abs(rgb[:, :, 1] - OUT_[1]) < 14) & \
                 (np.abs(rgb[:, :, 2] - OUT_[2]) < 14)
    apply = op & ~is_outline
    if not apply.any():
        return
    Y = (np.arange(H)[:, None] / max(1, H - 1)).astype(np.float32)
    X = (np.arange(W)[None, :] / max(1, W - 1)).astype(np.float32)
    lit = 1.0 - (0.45 * Y + 0.55 * X)                 # bright upper-left
    factor = 1.0 + strength * (lit - 0.5) * 2.0
    band = np.exp(-((X + Y - 0.70) ** 2) / (2 * 0.15 ** 2))   # gloss sweep
    factor = factor + gloss * band
    out = rgb.astype(np.float32) * factor[:, :, None]
    np.clip(out, 0, 255, out=out)
    g[:, :, :3][apply] = out.astype(np.uint8)[apply]


def _blend(a, b, t):
    return (int(a[0] * (1 - t) + b[0] * t), int(a[1] * (1 - t) + b[1] * t),
            int(a[2] * (1 - t) + b[2] * t), 255)


def top_rim(g, light=(230, 250, 255, 255), amt=0.45):
    """SNES top-lighting: brighten the top edge of each column, cool-tint the
    bottom. Blends ~1 logical px (SS high-res rows) so it survives downsample."""
    h, w = g.shape[:2]
    for x in range(0, w, SS):
        col = np.where(g[:, x, 3] > 0)[0]
        if len(col) == 0:
            continue
        top, bot = col[0], col[-1]
        for k in range(min(SS, len(col))):
            fade = amt * (1 - k / SS)
            row = g[top + k, x:x + SS]
            for xx in range(row.shape[0]):
                if row[xx, 3] > 0:
                    row[xx] = _blend(row[xx], light, fade)
        if bot > top + SS:
            for k in range(min(SS, len(col))):
                fade = 0.35 * (1 - k / SS)
                row = g[bot - k, x:x + SS]
                for xx in range(row.shape[0]):
                    if row[xx, 3] > 0:
                        row[xx] = _blend(row[xx], (20, 28, 46, 255), fade)


def save(g, name, scale=SCALE):
    # g is the render grid (logical×SS). Downsample to the output resolution
    # with a smooth box filter so edges/curves anti-alias (the rendered,
    # cel-shaded Mega Man 11 look rather than hard pixels).
    from PIL import ImageEnhance
    # smooth directional relight: flat cel fills -> gradient-shaded forms
    relight(g)
    out_w = g.shape[1] // SS * scale
    out_h = g.shape[0] // SS * scale
    img = Image.fromarray(g, "RGBA")
    if (out_w, out_h) != (g.shape[1], g.shape[0]):
        img = img.resize((out_w, out_h), Image.BOX)
    # modern Mega Man 11 pop: richer colour + a touch more contrast, without
    # disturbing the alpha edge
    r, gg, b, al = img.split()
    rgb = Image.merge("RGB", (r, gg, b))
    rgb = ImageEnhance.Color(rgb).enhance(1.15)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.04)
    r, gg, b = rgb.split()
    img = Image.merge("RGBA", (r, gg, b, al))
    img.save(os.path.join(OUT, name + ".png"))


# --------------------------------------------------------------------------- #
# TyGuy hero puppet (faces RIGHT; game mirrors for left)
# --------------------------------------------------------------------------- #
def _limb(g, x0, y0, x1, y1, c, cd, w=1):
    """A thick shaded segment between two points (used for legs)."""
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        x = round(x0 + (x1 - x0) * i / steps)
        y = round(y0 + (y1 - y0) * i / steps)
        rect(g, x - w, y, x + w, y, c)
        px(g, x + w, y, cd)            # right-edge shadow for volume
        px(g, x - w, y, A2)            # left-edge light


def leg(g, hipx, hipy, kneedx, footdx, lift=0):
    """One leg: shaded thigh + shin bending to a chunky boot (not a stilt)."""
    foot_y = 39 - lift
    knee_y = (hipy + foot_y) // 2
    kneex, footx = hipx + kneedx, hipx + footdx
    _limb(g, hipx, hipy, kneex, knee_y, A3, A4, w=1)         # thigh
    _limb(g, kneex, knee_y, footx, foot_y - 3, A3, A4, w=1)  # shin
    px(g, kneex - 1, knee_y, A1)                             # knee-guard highlight
    # chunky boot with a toe and a top highlight
    rect(g, footx - 2, foot_y - 3, footx + 3, foot_y, BOOT)
    rect(g, footx - 2, foot_y - 3, footx + 3, foot_y - 3, BOOTL)   # top light
    px(g, footx - 2, foot_y - 3, A0)                               # toe-cap specular
    rect(g, footx + 3, foot_y - 1, footx + 4, foot_y, BOOT)        # toe
    px(g, footx - 2, foot_y, A4)                                    # heel shadow


def buster_arm(g, sx, sy, ang, firing=False, color=None):
    """Spray-nozzle 'buster'. ang in degrees: 0 straight, +down, -up."""
    a = math.radians(ang)
    length = 11
    ex = int(sx + math.cos(a) * length)
    ey = int(sy + math.sin(a) * length)
    # upper arm (armour)
    rect(g, sx - 1, sy - 2, sx + 3, sy + 2, A2)
    # forearm toward nozzle (cylinder: dark belly, mid body, bright top stripe)
    steps = 10
    for i in range(steps + 1):
        x = int(sx + (ex - sx) * i / steps)
        y = int(sy + (ey - sy) * i / steps)
        rect(g, x - 1, y - 1, x + 1, y + 1, METd)
        rect(g, x - 1, y - 1, x + 1, y - 1, MET)        # body
        px(g, x, y - 1, WHITE if i % 3 == 0 else A0)    # hard top specular
    # nozzle barrel tip (bevelled muzzle)
    rect(g, ex - 1, ey - 2, ex + 2, ey + 2, NOZ)
    rect(g, ex - 1, ey - 2, ex + 2, ey - 2, MET)
    rect(g, ex + 1, ey - 2, ex + 2, ey + 2, METd)
    px(g, ex + 2, ey - 2, A4)
    if firing:
        c = color or VIS
        disc(g, ex + 3, ey, 2, c)
        px(g, ex + 5, ey, WHITE)


def head(g, hx, hy, look=0):
    # --- rounded helmet dome (corners clipped so it reads round, not boxy) ---
    rect(g, hx + 2, hy, hx + 8, hy, A2)
    rect(g, hx + 1, hy + 1, hx + 9, hy + 1, A2)
    rect(g, hx, hy + 2, hx + 10, hy + 4, A2)         # widest band = the brim
    rect(g, hx + 2, hy, hx + 5, hy + 1, A1)          # upper-left highlight
    rect(g, hx + 1, hy + 2, hx + 2, hy + 3, A1)
    rect(g, hx + 9, hy + 2, hx + 10, hy + 4, A3)     # right-side shadow
    px(g, hx + 8, hy, A3)
    # low crest ridge down the centre (not a floating cross)
    px(g, hx + 5, hy - 1, A1); px(g, hx + 5, hy, A0)
    # hard white specular on the dome (Mega Man X cel-shade highlight)
    px(g, hx + 2, hy + 1, A0); px(g, hx + 3, hy, A0)
    # forehead gem (Mega Man X hallmark) — faceted crystal
    px(g, hx + 5, hy + 2, EYE)
    px(g, hx + 4, hy + 3, EYE); px(g, hx + 6, hy + 3, EYE)
    px(g, hx + 5, hy + 3, CORE); px(g, hx + 5, hy + 2, WHITE)
    # brim lip shadow over the eyes
    rect(g, hx + 2, hy + 4, hx + 4, hy + 4, A4)
    rect(g, hx + 7, hy + 4, hx + 9, hy + 4, A4)
    # side ear-pod with a status light
    rect(g, hx - 1, hy + 3, hx, hy + 5, A3)
    px(g, hx - 1, hy + 4, EYE); px(g, hx, hy + 4, A0)
    # --- face: skin, a bright goggle visor band, a compact respirator ---
    rect(g, hx + 3, hy + 5, hx + 9, hy + 9, SK)      # face base
    rect(g, hx + 3, hy + 9, hx + 9, hy + 9, SKd)     # jaw shadow
    # goggle band across the eyes: dark frame + glass + two glowing lenses
    rect(g, hx + 3, hy + 5, hx + 9, hy + 5, A4)      # goggle frame
    rect(g, hx + 3, hy + 6, hx + 9, hy + 6, VIS)     # visor glass
    lx = hx + 4 + look
    for ex in (lx, lx + 3):
        px(g, ex, hy + 6, EYE); px(g, ex + 1, hy + 6, EYE)
        px(g, ex, hy + 6, WHITE)                     # lens glint
    px(g, lx + 2, hy + 6, A3)                         # bridge between lenses
    # compact respirator on the lower jaw (light tech-grey, cheeks still show)
    rect(g, hx + 4, hy + 8, hx + 8, hy + 8, MASKL)
    rect(g, hx + 4, hy + 9, hx + 8, hy + 9, MASK)    # underside shadow
    px(g, hx + 7, hy + 8, METd)                      # filter port
    px(g, hx + 3, hy + 8, SK); px(g, hx + 9, hy + 8, SK)


def torso(g, tx, ty, lean=0):
    # chest armour
    rect(g, tx, ty + 1, tx + 9, ty + 9, A2)
    rect(g, tx + 1, ty + 1, tx + 7, ty + 2, A1)      # upper-chest highlight
    rect(g, tx + 8, ty + 2, tx + 9, ty + 9, A3)      # right-side shadow
    rect(g, tx, ty + 7, tx + 9, ty + 7, A3)          # belly shade
    # armour panel seams (Mega Man X plating)
    px(g, tx + 1, ty + 4, A3); px(g, tx + 1, ty + 5, A3)
    px(g, tx + 7, ty + 4, A3); px(g, tx + 7, ty + 5, A3)
    # rounded shoulder pads with hard specular caps
    disc(g, tx + 1, ty + 1, 2, A2); disc(g, tx + 1, ty, 1, A1)
    px(g, tx, ty, A0)                                # left pad specular
    disc(g, tx + 8, ty + 1, 2, A2); px(g, tx + 9, ty + 1, A3)
    px(g, tx + 7, ty, A0)                            # right pad specular
    # collar / neck seal
    rect(g, tx + 3, ty, tx + 6, ty, A3)
    # chest gem — faceted diamond core (Mega Man X hallmark)
    px(g, tx + 4, ty + 2, A4)                         # top facet frame
    px(g, tx + 3, ty + 3, A4); px(g, tx + 5, ty + 3, A4)
    px(g, tx + 4, ty + 3, CORE)
    px(g, tx + 3, ty + 4, CORE); px(g, tx + 5, ty + 4, CORE)
    px(g, tx + 4, ty + 4, WHITE)                      # core glint
    px(g, tx + 4, ty + 5, A4)                         # bottom facet
    px(g, tx + 4, ty + 2, A0)
    # utility belt with buckle
    rect(g, tx, ty + 8, tx + 9, ty + 9, A4)
    px(g, tx + 4, ty + 8, YEL); px(g, tx + 5, ty + 8, YEL)
    # back tank (sprayer canister) with a gauge
    rect(g, tx - 2, ty + 1, tx - 1, ty + 7, MET)
    px(g, tx - 2, ty + 2, WHITE); px(g, tx - 1, ty + 5, METd)


def hero_frame(state, f, nframes):
    g = canvas()
    ph = f / max(1, nframes)
    sw = math.sin(ph * 2 * math.pi)        # swing -1..1
    hipy = 27
    tx, ty = 11, 16
    hx, hy = 10, 4
    firing = state in ("aim", "walkfire", "jumpfire", "fallfire", "peakfire",
                        "dashfire", "crouchshoot", "walkdownfire")
    bcolor = VIS

    if state in ("player", "idle"):
        bob = 1 if f % 2 else 0
        ty += bob; hy += bob
        head(g, hx, hy)
        torso(g, tx, ty)
        leg(g, 13, hipy + bob, 0, 0)
        leg(g, 17, hipy + bob, 0, 1)
        buster_arm(g, tx + 9, ty + 4, 2)
    elif state in ("walk", "crouch_walk"):
        head(g, hx, hy); torso(g, tx, ty)
        f1 = int(round(sw * 3)); f2 = -f1
        leg(g, 13, hipy, 0, f1, max(0, f1))
        leg(g, 17, hipy, 0, f2, max(0, f2))
        buster_arm(g, tx + 9, ty + 4, 4 - sw * 6)
    elif state == "run":
        head(g, hx, hy + (1 if f % 2 else 0)); torso(g, tx, ty, lean=1)
        f1 = int(round(sw * 5)); f2 = -f1
        leg(g, 13, hipy, int(sw * 2), f1, max(0, f1 + 1))
        leg(g, 17, hipy, int(-sw * 2), f2, max(0, f2 + 1))
        buster_arm(g, tx + 9, ty + 4, 6 - sw * 4)
    elif state in ("jump", "peak", "jumpfire", "peakfire"):
        hy -= 1; ty -= 0
        head(g, hx, hy); torso(g, tx, ty)
        # tucked legs
        leg(g, 13, hipy - 1, 2, 4, 5)
        leg(g, 17, hipy - 1, 3, 6, 7)
        ang = -24 if "fire" in state else -8
        buster_arm(g, tx + 9, ty + 3, ang, firing, bcolor)
    elif state in ("fall", "fallfire"):
        head(g, hx, hy); torso(g, tx, ty)
        leg(g, 13, hipy, 1, -2, 0)
        leg(g, 17, hipy, 2, 3, 2)
        buster_arm(g, tx + 9, ty + 4, 20 if "fire" in state else 10, firing, bcolor)
    elif state in ("aim", "walkfire"):
        moving = state == "walkfire"
        head(g, hx, hy); torso(g, tx, ty)
        if moving:
            f1 = int(round(sw * 3))
            leg(g, 13, hipy, 0, f1, max(0, f1)); leg(g, 17, hipy, 0, -f1, max(0, -f1))
        else:
            leg(g, 13, hipy, 0, 0); leg(g, 17, hipy, 0, 1)
        buster_arm(g, tx + 9, ty + 4, 0, firing, bcolor)
    elif state == "walkdownfire":
        head(g, hx, hy); torso(g, tx, ty)
        f1 = int(round(sw * 3))
        leg(g, 13, hipy, 0, f1, max(0, f1)); leg(g, 17, hipy, 0, -f1, max(0, -f1))
        buster_arm(g, tx + 9, ty + 5, 34, firing, bcolor)
    elif state in ("crouch", "crouchshoot"):
        cy = 6
        head(g, hx, hy + cy); torso(g, tx, ty + cy)
        rect(g, 12, 33, 15, 39, A3); rect(g, 17, 33, 20, 39, A3)
        rect(g, 11, 37, 16, 39, BOOT); rect(g, 17, 37, 22, 39, BOOT)
        buster_arm(g, tx + 9, ty + cy + 4, 2, firing, bcolor)
    elif state in ("dash", "dashfire", "roll"):
        # low forward lunge
        hy += 3; ty += 3
        head(g, hx + 1, hy); torso(g, tx + 1, ty, lean=2)
        leg(g, 13, hipy + 1, 3, 7, 4)
        leg(g, 16, hipy + 1, 4, 9, 3)
        buster_arm(g, tx + 10, ty + 4, 2 if "fire" in state else 8,
                   "fire" in state, bcolor)
    elif state == "wallslide":
        head(g, hx, hy); torso(g, tx, ty)
        leg(g, 14, hipy, 0, -1, 0); leg(g, 17, hipy, 0, 2, 2)
        buster_arm(g, tx + 8, ty + 5, 40)
        # scrape dust
        rect(g, tx - 3, ty + 8, tx - 2, ty + 10, A1)
    elif state == "land":
        cy = 3
        head(g, hx, hy + cy); torso(g, tx, ty + cy)
        leg(g, 12, hipy + cy, 1, 3, 2); leg(g, 18, hipy + cy, 1, -3, 2)
        buster_arm(g, tx + 9, ty + cy + 4, 6)
    elif state == "hurt":
        head(g, hx - 1, hy); torso(g, tx - 1, ty, lean=-2)
        leg(g, 13, hipy, -2, -2, 0); leg(g, 18, hipy, 2, 3, 1)
        buster_arm(g, tx + 7, ty + 3, -20)
    elif state in ("carry", "pickup", "throw", "place", "use", "reload"):
        head(g, hx, hy); torso(g, tx, ty)
        leg(g, 13, hipy, 0, 0); leg(g, 17, hipy, 0, 1)
        if state == "carry":
            rect(g, tx + 2, ty - 4, tx + 9, ty - 1, (180, 150, 110, 255))  # crate
            buster_arm(g, tx + 9, ty + 1, -40)
        elif state == "reload":
            buster_arm(g, tx + 9, ty + 4, 30 + f * 4)
        else:
            buster_arm(g, tx + 9, ty + 2, -30 + f * 10)
    else:
        return hero_frame("player", f, nframes)
    top_rim(g, (210, 252, 255, 255), 0.5)         # SNES top-light on the armour
    outline(g, col=(16, 38, 46, 255))             # dark-teal tinted edge
    return g


# per-state frame counts + a few aliases the draw code asks for
HERO_STATES = {
    "player": 2, "walk": 4, "run": 4, "jump": 2, "peak": 2, "fall": 2,
    "aim": 2, "walkfire": 4, "walkdownfire": 4, "jumpfire": 2, "fallfire": 2,
    "peakfire": 2, "crouch": 2, "crouch_walk": 4, "crouchshoot": 2,
    "dash": 2, "dashfire": 2, "roll": 4, "wallslide": 2, "land": 2,
    "reload": 3, "carry": 2, "pickup": 2, "throw": 2, "place": 2, "use": 2,
}


def gen_hero():
    for state, n in HERO_STATES.items():
        for f in range(n):
            g = hero_frame(state, f, n)
            key = "player" if state == "player" else "player_" + state
            save(g, f"{key}_{f}")


# --------------------------------------------------------------------------- #
# Mold creatures — one parametric rig, per-kind config
# --------------------------------------------------------------------------- #
def shade(c, f):
    return (max(0, min(255, int(c[0] * f))), max(0, min(255, int(c[1] * f))),
            max(0, min(255, int(c[2] * f))), 255)


def rgba(c):
    return c if len(c) == 4 else (c[0], c[1], c[2], 255)


def ramp(base, steps=6):
    """A 16-bit colour ramp from a base: hue-shifts cool in shadow and warm in
    the highlights, pushes saturation up in shadow — the classic SNES look.
    Returns steps colours, index 0 = darkest … steps-1 = brightest."""
    h, s, v = colorsys.rgb_to_hsv(base[0] / 255, base[1] / 255, base[2] / 255)
    out = []
    for i in range(steps):
        t = i / (steps - 1)
        vv = min(1.0, v * (0.42 + 0.92 * t))
        ss = max(0.0, min(1.0, s * (1.28 - 0.55 * t)))
        hh = (h + (0.5 - t) * 0.07) % 1.0          # cool shadows → warm lights
        r, gg, b = colorsys.hsv_to_rgb(hh, ss, vv)
        out.append((int(r * 255), int(gg * 255), int(b * 255), 255))
    return out


def fill_ellipse(g, cx, cy, rw, rh, c, dither=0):
    """A smooth filled ellipse rendered at high resolution (anti-aliases down).
    dither: 0 solid, else a *logical*-pixel checker for stippled SNES gradient
    transitions (1 keeps even logical cells, 2 keeps odd)."""
    if rw <= 0 or rh <= 0:
        return
    cxx, cyy, rwh, rhh = cx * SS, cy * SS, rw * SS, rh * SS
    y0, y1 = max(0, int(cyy - rhh)), min(g.shape[0], int(cyy + rhh) + 1)
    x0, x1 = max(0, int(cxx - rwh)), min(g.shape[1], int(cxx + rwh) + 1)
    if y1 <= y0 or x1 <= x0:
        return
    ys = np.arange(y0, y1)[:, None]
    xs = np.arange(x0, x1)[None, :]
    mask = ((xs - cxx) / rwh) ** 2 + ((ys - cyy) / rhh) ** 2 <= 1.0
    if dither:
        mask &= (((xs // SS) + (ys // SS)) & 1) == (dither - 1)
    g[y0:y1, x0:x1][mask] = c


def shaded_blob(g, cx, cy, rw, rh, cm, flat_bottom=False):
    """A rounded, volume-shaded mold body built from a 6-tone ramp: two shadow
    tiers (lower-right) with a dithered edge, two highlight tiers (upper-left),
    a bright specular and a cool bottom contact shadow."""
    R = ramp(cm, 6)                       # 0 dark … 5 light
    fill_ellipse(g, cx, cy, rw, rh, R[3])
    if flat_bottom:
        rect(g, int(cx - rw), int(cy), int(cx + rw), int(cy + rh), R[3])
    # shadow tiers, lower-right, with a dithered transition into the mid tone
    fill_ellipse(g, cx + rw * 0.20, cy + rh * 0.30, rw * 0.78, rh * 0.74, R[2])
    fill_ellipse(g, cx + rw * 0.22, cy + rh * 0.30, rw * 0.90, rh * 0.86, R[2], dither=1)
    fill_ellipse(g, cx + rw * 0.30, cy + rh * 0.42, rw * 0.58, rh * 0.56, R[1])
    # cool bottom contact shadow
    for y in range(int(cy + rh * 0.45), int(cy + rh) + 2):
        dy = (y - cy) / rh
        if abs(dy) > 1.05:
            continue
        half = rw * math.sqrt(max(0.0, 1 - min(1, dy * dy)))
        rect(g, int(cx - half), y, int(cx + half), y, R[0])
    # highlight tiers, upper-left, dithered outer edge
    fill_ellipse(g, cx - rw * 0.30, cy - rh * 0.32, rw * 0.46, rh * 0.42, R[4], dither=1)
    fill_ellipse(g, cx - rw * 0.32, cy - rh * 0.34, rw * 0.34, rh * 0.30, R[4])
    fill_ellipse(g, cx - rw * 0.36, cy - rh * 0.40, rw * 0.18, rh * 0.16, R[5])
    # specular
    px(g, int(cx - rw * 0.34), int(cy - rh * 0.42), WHITE)
    # top rim light: brighten the very top edge of the silhouette
    for xx in range(int(cx - rw), int(cx + rw) + 1):
        dx = (xx - cx) / rw
        if abs(dx) > 0.95:
            continue
        ty = int(cy - rh * math.sqrt(max(0.0, 1 - dx * dx)))
        sy = max(0, min(g.shape[0] - 1, ty * SS))
        sx = max(0, min(g.shape[1] - 1, xx * SS))
        if g[sy, sx, 3] > 0:
            px(g, xx, ty, R[4] if abs(dx) > 0.4 else R[5])
    return R


def spots(g, cx, cy, rw, rh, c, seed, n=5):
    import random as _r
    rr = _r.Random(seed)
    for _ in range(n):
        a = rr.uniform(0, 6.28); d = rr.uniform(0.2, 0.75)
        sx = int(cx + math.cos(a) * rw * d); sy = int(cy + math.sin(a) * rh * d)
        gy = max(0, min(g.shape[0] - 1, sy * SS))
        gx = max(0, min(g.shape[1] - 1, sx * SS))
        if g[gy, gx, 3] > 0:
            disc(g, sx, sy, 1, c)


def eyeset(g, pts, col=YEL, angry=False):
    for (ex, ey, r) in pts:
        disc(g, ex, ey, r + 1, OUT_)            # socket
        disc(g, ex, ey, r, WHITE)
        disc(g, ex, ey - 0, max(1, r - 1), col)
        disc(g, ex, ey, max(1, r - 1), col)
        px(g, ex + max(1, r - 2), ey, OUT_)      # pupil
        px(g, ex + max(1, r - 2) - 1, ey, OUT_)
        px(g, ex - 1, ey - 1, WHITE)             # glint
        if angry:
            for bx in range(ex - r, ex + r + 1):
                px(g, bx, ey - r - 1, OUT_)      # brow
            px(g, ex - r, ey - r - 2, OUT_)


def membrane_wing(g, bx, by, wd, span, drop, c):
    cdk = shade(c, 0.78)
    for i in range(span):
        t = i / span
        yy = int(by - drop * (1 - t) + t * span * 0.5)
        rect(g, bx, by, bx + wd * i, yy, c if i % 2 else cdk)
    # scalloped trailing edge struts
    for k in range(1, 4):
        xx = bx + wd * int(span * k / 3)
        rect(g, xx, by, xx, by + int(span * 0.5 * k / 3), cdk)


def legs_row(g, y, x0, x1, n, phase, c):
    for i in range(n):
        lx = x0 + (x1 - x0) * i // max(1, n - 1)
        dn = 2 if (i + phase) % 2 == 0 else 1
        rect(g, lx, y, lx, y + dn, c)
        px(g, lx + (1 if i % 2 else -1), y + dn, c)   # little foot


def creature(cfg, variant="", f=0):
    w = cfg.get("w", 24); h = cfg.get("h", 22)
    g = canvas(h + 2, w)
    cm = rgba(cfg["col"]); cl = shade(cm, 1.4); cd = shade(cm, 0.6)
    arch = cfg["arch"]
    cx = w // 2
    bob = (1 if f % 2 else 0) if variant in ("", "run") else 0
    ground = h
    ang = variant in ("attack", "enraged", "charge") or cfg.get("angry")
    ecol = RED if variant in ("attack", "enraged", "charge") or cfg.get("angry") \
        else cfg.get("eyecol", YEL)
    seed = hash(cfg.get("name", arch)) & 0xffff

    if arch == "blob":
        rw = w / 2 - 2; rh = (h - 3) / 2
        cy = 2 + bob + rh
        shaded_blob(g, cx, cy, rw, rh, cm)
        spots(g, cx, cy, rw, rh, cd, seed, 5)
        ey = cy - rh * 0.18
        if cfg.get("eyes", 2) == 1:
            eyeset(g, [(cx, int(ey), 3)], ecol, ang)
        else:
            eyeset(g, [(int(cx - rw * 0.4), int(ey), 2),
                       (int(cx + rw * 0.4), int(ey), 2)], ecol, ang)
        if cfg.get("mouth"):
            my = int(cy + rh * 0.5)
            if variant in ("attack", "enraged"):
                fill_ellipse(g, cx, my, 3, 3, OUT_)
                for tx in (cx - 2, cx, cx + 2):
                    px(g, tx, my - 2, WHITE); px(g, tx, my + 2, WHITE)
            else:
                rect(g, cx - 2, my, cx + 2, my, OUT_)
        if cfg.get("spikes"):
            for a in range(-60, 61, 30):
                tx = int(cx + math.sin(math.radians(a)) * rw * 0.9)
                ty = int(cy - rh * 0.92)
                rect(g, tx, ty - 2, tx, ty, cd)
        if cfg.get("drips"):
            for dx in (int(cx - rw * 0.5), int(cx + rw * 0.55)):
                rect(g, dx, int(cy + rh * 0.7), dx, ground + 1, cl)
                disc(g, dx, ground + 1, 1, cl)
    elif arch == "crawler":
        rw = w / 2 - 2; rh = (h - 5) / 2
        cy = 3 + bob + rh
        # segmented back
        for seg in range(3):
            sxp = cx - rw * 0.5 + seg * rw * 0.5
            fill_ellipse(g, int(sxp), int(cy - rh * 0.3), rw * 0.42, rh * 0.75, cm)
        shaded_blob(g, cx, cy, rw, rh * 0.95, cm)
        # head bump at the front (right)
        hx = int(cx + rw * 0.72)
        shaded_blob(g, hx, int(cy - rh * 0.1), rw * 0.42, rh * 0.8, shade(cm, 1.08))
        spots(g, cx, cy, rw, rh, cd, seed, 4)
        eyeset(g, [(hx + 1, int(cy - rh * 0.2), 2)], ecol, ang)
        legs_row(g, ground - 1, 4, w - 4, cfg.get("legs", 3),
                 f if variant == "run" else 0, cd)
        if cfg.get("spikes"):
            for sx in range(5, w - 4, 4):
                rect(g, sx, int(cy - rh), sx, int(cy - rh) - 2, cd)
    elif arch == "segment":
        n = cfg.get("segs", 5); r = (h - 4) / 2
        for i in range(n):
            sx = 4 + i * (w - 8) // (n - 1)
            yy = (h // 2) + (1 if (i + f) % 2 else -1)
            cc = cm if i % 2 else shade(cm, 0.82)
            shaded_blob(g, sx, yy, r, r, cc)
        # head segment emphasised at the front
        hx = 4 + (n - 1) * (w - 8) // (n - 1)
        eyeset(g, [(hx + 1, h // 2 - 1, 2)], ecol, ang)
        px(g, hx + int(r), h // 2 + 1, OUT_)
    elif arch == "flyer":
        rw = (w - 10) / 2.2; rh = (h - 6) / 2
        cy = 4 + bob + rh
        flap = 2 if f % 2 else 0
        wing = shade(cm, 0.82)
        for wd in (-1, 1):
            membrane_wing(g, int(cx + wd * rw * 0.6), int(cy - rh * 0.2),
                          wd, int((w / 2 - rw)) + 2, 3 + flap, wing)
        shaded_blob(g, cx, cy, rw, rh, cm)
        spots(g, cx, cy, rw, rh, cd, seed, 3)
        eyeset(g, [(int(cx - rw * 0.4), int(cy), 2),
                   (int(cx + rw * 0.4), int(cy), 2)], ecol, ang or cfg.get("fangs"))
        if cfg.get("fangs"):
            px(g, int(cx - rw * 0.3), int(cy + rh * 0.7), WHITE)
            px(g, int(cx + rw * 0.3), int(cy + rh * 0.7), WHITE)
    elif arch == "turret":
        base = shade(cm, 0.5)
        # mechanical base
        rect(g, int(cx - w * 0.4), ground - 5, int(cx + w * 0.4), ground, base)
        rect(g, int(cx - w * 0.4), ground - 5, int(cx + w * 0.4), ground - 4, shade(cm, 0.8))
        for rx in range(int(cx - w * 0.35), int(cx + w * 0.35), 3):
            px(g, rx, ground - 2, OUT_)         # bolts/rivets
        # pod
        podcy = ground - 8
        shaded_blob(g, cx, podcy, h / 3.2, h / 3.4, cm)
        eyeset(g, [(cx, podcy, 2)], ecol, ang)
        # barrel toward the right
        rect(g, cx, podcy - 1, w - 2, podcy + 1, METd)
        rect(g, w - 4, podcy - 2, w - 1, podcy + 2, NOZ)
        px(g, w - 1, podcy, OUT_)
        if variant in ("attack",):
            disc(g, w, podcy, 2, GRN)
    elif arch == "brute":
        rw = w / 2 - 2; rh = (h - 4) / 2
        cy = 4 + bob + rh
        # hulking body
        shaded_blob(g, cx, cy, rw, rh, cm, flat_bottom=False)
        # shoulders
        shaded_blob(g, int(cx - rw * 0.8), int(cy - rh * 0.3), rw * 0.42, rh * 0.5, cl)
        shaded_blob(g, int(cx + rw * 0.8), int(cy - rh * 0.3), rw * 0.42, rh * 0.5, cl)
        spots(g, cx, cy, rw, rh, cd, seed, 7)
        # fungal caps on top
        for capx in (int(cx - rw * 0.4), int(cx + rw * 0.1), int(cx + rw * 0.55)):
            disc(g, capx, int(cy - rh * 0.85), 2, cl)
            px(g, capx, int(cy - rh * 0.85) - 2, shade(cm, 0.7))
        # heavy brow + eyes
        eyeset(g, [(int(cx - rw * 0.4), int(cy - rh * 0.15), 3),
                   (int(cx + rw * 0.4), int(cy - rh * 0.15), 3)], ecol, True)
        my = int(cy + rh * 0.5)
        if variant == "attack":
            fill_ellipse(g, cx, my, 4, 3, OUT_)
            for tx in range(cx - 3, cx + 4, 2):
                px(g, tx, my - 2, WHITE)
        else:
            rect(g, cx - 4, my, cx + 4, my, OUT_)
        # arms
        rect(g, 1, int(cy), 3, ground - 1, cd); rect(g, w - 4, int(cy), w - 2, ground - 1, cd)
        rect(g, int(cx - rw * 0.5), ground - 1, int(cx - rw * 0.2), ground, shade(cm, 0.4))
        rect(g, int(cx + rw * 0.2), ground - 1, int(cx + rw * 0.5), ground, shade(cm, 0.4))
    elif arch == "stalk":
        rect(g, cx - 1, 4, cx + 1, ground, shade(cm, 0.6))     # stalk
        rect(g, cx - 2, ground - 1, cx + 2, ground, shade(cm, 0.4))  # root
        for i in range(3):
            py = 5 + i * (h // 3)
            side = 1 if i % 2 else -1
            shaded_blob(g, cx + side * 2, py, 4, 4, cm)
            if i == 2:
                eyeset(g, [(cx + side * 2, py, 2)], ecol, ang)
    elif arch == "cluster":
        import random as _r
        rr = _r.Random(seed)
        blobs = []
        for i in range(8):
            a = i * 0.8 + f * 0.25
            d = rr.uniform(0.25, 0.85)
            bx = int(cx + math.cos(a) * (w // 2 - 4) * d)
            by = int(h // 2 + math.sin(a) * (h // 2 - 3) * d)
            blobs.append((by, bx, i))
        for by, bx, i in sorted(blobs):
            cc = cm if i % 2 else rgba(cfg.get("col2", cl))
            shaded_blob(g, bx, by, 3.2, 3.2, cc)
        eyeset(g, [(cx, h // 2, 1)], ecol, ang)

    if variant == "hurt":
        op = g[:, :, 3] > 0
        g[op] = WHITE
    outline(g, col=shade(ramp(cm, 6)[0], 0.5))   # soft body-tinted dark edge
    return g


# per-kind creature config
MOLD = {
    "sporebot": dict(arch="blob", col=(118, 200, 96), w=22, h=22, spikes=1, mouth=1),
    "moldcrawler": dict(arch="crawler", col=(150, 170, 72), w=26, h=18, legs=3, spikes=1),
    "toxicsprayer": dict(arch="turret", col=(196, 220, 84), w=24, h=22, eyecol=GRN),
    "moldbat": dict(arch="flyer", col=(158, 126, 188), w=26, h=20, angry=1, fangs=1),
    "steammite": dict(arch="crawler", col=(124, 156, 148), w=20, h=16, legs=3),
    "ventswarm": dict(arch="flyer", col=(96, 204, 172), w=22, h=16),
    "sporehawk": dict(arch="flyer", col=(176, 146, 176), w=28, h=20, fangs=1),
    "roofleech": dict(arch="blob", col=(168, 92, 92), w=20, h=20, drips=1, angry=1, eyes=1, mouth=1),
    "moldmite": dict(arch="crawler", col=(196, 174, 112), w=18, h=14, legs=3),
    "creeper": dict(arch="crawler", col=(84, 158, 96), w=24, h=18, legs=4, spikes=1),
    "mudstalker": dict(arch="blob", col=(134, 112, 74), w=24, h=18, eyes=2),
    "centipede": dict(arch="segment", col=(144, 162, 84), w=30, h=14, segs=6),
    "pipeparasite": dict(arch="blob", col=(124, 152, 172), w=20, h=20, eyes=1),
    "gaspod": dict(arch="blob", col=(152, 230, 124), w=24, h=22, eyes=2, drips=1),
    "sporeworm": dict(arch="segment", col=(164, 182, 104), w=28, h=14, segs=5),
    "sentinel": dict(arch="turret", col=(118, 136, 158), w=26, h=24, eyecol=GRN),
    "ventstalker": dict(arch="flyer", col=(96, 116, 136), w=30, h=22, eyecol=GRN, fangs=1),
    "cultureswarm": dict(arch="cluster", col=(120, 204, 140), w=26, h=24, col2=(170, 120, 210, 255)),
    "reactorspore": dict(arch="blob", col=(164, 124, 204), w=24, h=22, eyes=1, spikes=1),
    "mycelium": dict(arch="stalk", col=(124, 164, 142), w=18, h=26),
    "sporedrifter": dict(arch="brute", col=(132, 182, 104), w=30, h=28, eyes=2),
    "toxicslime": dict(arch="blob", col=(120, 210, 112), w=26, h=22, drips=1, mouth=1, eyes=2),
    "fungusbrute": dict(arch="brute", col=(124, 142, 84), w=34, h=30, eyes=2),
    "sporeturret": dict(arch="turret", col=(110, 150, 120), w=24, h=22, eyecol=GRN),
    "corruptcyst": dict(arch="blob", col=(154, 104, 184), w=22, h=22, spikes=1, eyes=1, angry=1),
}


def gen_enemies():
    for name, cfg in MOLD.items():
        cfg = dict(cfg, name=name)
        save(creature(cfg, "", 0), name)
        save(creature(cfg, "run", 1), name + "_run")
        save(creature(cfg, "hurt", 0), name + "_hurt")
        if cfg["arch"] in ("blob", "brute", "turret", "flyer"):
            save(creature(cfg, "attack", 0), name + "_attack")
    # the four kinds that swap to an ENRAGED look (and sporedrifter's charge)
    for name in ("sporedrifter", "toxicslime", "moldcrawler", "fungusbrute"):
        cfg = dict(MOLD[name], name=name, angry=1)
        er = creature(cfg, "enraged", 0)
        save(er, name + "_enraged")
    sd = dict(MOLD["sporedrifter"], name="sporedrifter")
    save(creature(sd, "charge", 0), "sporedrifter_charge")
    # Micro Mold is the one multi-frame animated kind: idle + walk + attack + hurt
    mm = dict(arch="blob", col=(150, 220, 110), w=20, h=18, spikes=1, eyes=2,
              mouth=1, name="micromold")
    for i in range(2):
        save(creature(mm, "", i), f"micromold_{i}")
    for i in range(2):
        save(creature(mm, "run", i), f"micromold_walk_{i}")
    for i in range(2):
        save(creature(mm, "attack", i), f"micromold_attack_{i}")
    save(creature(mm, "hurt", 0), "micromold_hurt_0")


# --------------------------------------------------------------------------- #
# Bosses — larger composite mold creatures (boss..boss5)
# --------------------------------------------------------------------------- #
def gen_bosses():
    specs = [
        ("boss", (90, 150, 80), 48, 44, "king"),      # Sludge King
        ("boss2", (120, 190, 210), 46, 46, "beast"),  # Shower Beast
        ("boss3", (150, 120, 200), 46, 46, "queen"),  # Spore Queen
        ("boss4", (150, 170, 80), 50, 42, "crawl"),   # Crawlor
        ("boss5", (170, 90, 110), 52, 48, "prime"),   # Moldius Prime
    ]
    for name, col, w, h, kind in specs:
        g = canvas(h, w)
        cm = rgba(col); cl = shade(cm, 1.35); cd = shade(cm, 0.58)
        cx = w // 2; ground = h - 1

        def maw(my, half=7, teeth=True):
            fill_ellipse(g, cx, my, half, 3, OUT_)
            rect(g, cx - half, my - 1, cx + half, my + 2, OUT_)
            if teeth:
                for tx in range(cx - half + 1, cx + half, 3):
                    px(g, tx, my - 2, WHITE); px(g, tx, my - 1, WHITE)
                    px(g, tx, my + 2, WHITE)

        if kind == "king":                 # Sludge King — crowned green sludge
            bcy = h * 0.5
            shaded_blob(g, cx, bcy, w * 0.44, h * 0.44, cm)
            spots(g, cx, bcy, w * 0.44, h * 0.44, cd, 1, 9)
            topy = int(bcy - h * 0.44)
            for j, bx in enumerate(range(8, w - 7, 8)):   # jagged gold crown
                th = 7 if j % 2 == 0 else 5
                for i in range(th):
                    half = int(3 * (1 - i / th))
                    rect(g, bx - half, topy - i, bx + half, topy - i, YEL)
                px(g, bx, topy - th, WHITE)
            eyeset(g, [(int(cx - w * 0.17), int(bcy - 2), 4),
                       (int(cx + w * 0.17), int(bcy - 2), 4)], RED, True)
            maw(int(bcy + h * 0.24), 8)
            for dx in (int(cx - w * 0.3), cx, int(cx + w * 0.32)):  # sludge drips
                rect(g, dx, int(bcy + h * 0.4), dx, ground, cl)
                disc(g, dx, ground, 1, cl)
        elif kind == "beast":              # Shower Beast — nozzle-head, fanged
            bcy = h * 0.52
            shaded_blob(g, cx, bcy, w * 0.45, h * 0.42, cm)
            topy = int(bcy - h * 0.42)
            rect(g, int(cx - w * 0.34), topy - 3, int(cx + w * 0.34), topy, shade(cm, 0.7))
            for hx in range(int(cx - w * 0.3), int(cx + w * 0.3), 4):   # nozzle holes
                px(g, hx, topy - 1, OUT_)
                rect(g, hx, topy, hx, topy + 2, VIS)       # water jets
            for wd in (-1, 1):                              # horns
                rect(g, int(cx + wd * w * 0.44), int(bcy - h * 0.2),
                     int(cx + wd * w * 0.5), int(bcy), shade(cm, 0.6))
            eyeset(g, [(int(cx - w * 0.17), int(bcy - 2), 4),
                       (int(cx + w * 0.17), int(bcy - 2), 4)], RED, True)
            my = int(bcy + h * 0.24); maw(my, 8, teeth=False)
            for tx in (cx - 5, cx, cx + 5):                # fangs
                rect(g, tx, my - 2, tx, my + 2, WHITE)
        elif kind == "queen":              # Spore Queen — winged, tiara, regal
            bcy = h * 0.55
            for wd in (-1, 1):
                membrane_wing(g, int(cx + wd * w * 0.14), int(bcy - h * 0.25),
                              wd, int(w * 0.09), 14, shade(cm, 0.72))
            shaded_blob(g, cx, bcy, w * 0.3, h * 0.44, cm)
            spots(g, cx, bcy, w * 0.3, h * 0.44, cl, 3, 5)
            topy = int(bcy - h * 0.44)
            for bx in (cx - 5, cx, cx + 5):                # tiara
                rect(g, bx, topy - 3, bx, topy, YEL); px(g, bx, topy - 4, WHITE)
            eyeset(g, [(int(cx - w * 0.12), int(bcy - 3), 3),
                       (int(cx + w * 0.12), int(bcy - 3), 3)], (255, 150, 220, 255), True)
            maw(int(bcy + h * 0.2), 4)
        elif kind == "crawl":              # Crawlor — spider body + splayed legs
            bcy = h * 0.46
            for wd in (-1, 1):                              # 3 legs per side
                for li in range(3):
                    sx = int(cx + wd * w * 0.18); sy = int(bcy)
                    ex = int(cx + wd * w * (0.4 + li * 0.08))
                    ey = ground - (li * 2)
                    midx = int((sx + ex) / 2 + wd * 4); midy = sy - 4
                    # two-segment leg: body -> knee -> foot
                    for (ax, ay, bx2, by2) in ((sx, sy, midx, midy), (midx, midy, ex, ey)):
                        for s_ in range(7):
                            lx = int(ax + (bx2 - ax) * s_ / 6)
                            ly = int(ay + (by2 - ay) * s_ / 6)
                            px(g, lx, ly, cd); px(g, lx, ly + 1, shade(cm, 0.4))
            shaded_blob(g, cx, bcy, w * 0.4, h * 0.4, cm)
            spots(g, cx, bcy, w * 0.4, h * 0.4, cd, 4, 7)
            # cluster of eyes
            eyeset(g, [(int(cx - w * 0.16), int(bcy - 2), 3),
                       (int(cx + w * 0.16), int(bcy - 2), 3)], RED, True)
            eyeset(g, [(int(cx - w * 0.07), int(bcy + 3), 2),
                       (int(cx + w * 0.07), int(bcy + 3), 2)], YEL, False)
            maw(int(bcy + h * 0.26), 6)
        else:                              # Moldius Prime — armoured, cored, horned
            bcy = h * 0.5
            shaded_blob(g, cx, bcy, w * 0.46, h * 0.44, cm)
            spots(g, cx, bcy, w * 0.46, h * 0.44, cd, 5, 9)
            for wd in (-1, 1):                              # big curved horns
                hx0 = int(cx + wd * w * 0.3); hy0 = int(bcy - h * 0.4)
                for i in range(8):
                    rect(g, hx0 + wd * i, hy0 - i, hx0 + wd * i, hy0 - i, shade(cm, 0.5))
                    if i > 3:
                        rect(g, hx0 + wd * (i + 1), hy0 - i, hx0 + wd * (i + 1), hy0 - i, WHITE)
            # shoulder plates
            shaded_blob(g, int(cx - w * 0.4), int(bcy + h * 0.05), w * 0.12, h * 0.16, cl)
            shaded_blob(g, int(cx + w * 0.4), int(bcy + h * 0.05), w * 0.12, h * 0.16, cl)
            eyeset(g, [(int(cx - w * 0.16), int(bcy - 3), 4),
                       (int(cx + w * 0.16), int(bcy - 3), 4)], (255, 90, 90, 255), True)
            # glowing core
            disc(g, cx, int(bcy + h * 0.22), 5, (255, 120, 120, 255))
            disc(g, cx, int(bcy + h * 0.22), 3, YEL)
            disc(g, cx, int(bcy + h * 0.22), 1, WHITE)
            maw(int(bcy + h * 0.38), 6)

        outline(g, col=shade(ramp(cm, 6)[0], 0.5))
        save(g, name)
        gh = g.copy(); op = gh[:, :, 3] > 0
        gh[op] = WHITE
        save(gh, name + "_hurt")


# --------------------------------------------------------------------------- #
# Ally — Dr. Mira, the Field Medic (white/green medic puppet)
# --------------------------------------------------------------------------- #
def medic_frame(state):
    """Dr. Mira — a clear field-medic character (faces right; game mirrors)."""
    g = canvas(38, 26)
    COAT = (238, 246, 250, 255); COATd = (184, 202, 212, 255)
    HAIR = (118, 82, 54, 255); HAIRl = (154, 112, 74, 255)
    TEAL = (72, 182, 182, 255)             # scrubs collar/undershirt
    GC = (74, 198, 112, 255)               # medic green cross
    PANT = (66, 92, 118, 255); SHOE = (38, 44, 54, 255)
    TEALd = shade(TEAL, 0.72)
    STH = (212, 216, 224, 255); STHd = (148, 154, 166, 255)   # stethoscope
    COATl = (250, 253, 255, 255); BLUSH = (232, 158, 146, 255)
    hx, hy = 8, 3
    hipy = 26
    # legs
    if state == "mira_run":
        rect(g, 10, hipy, 13, 36, PANT); rect(g, 15, hipy, 18, 34, PANT)
        rect(g, 9, 36, 13, 37, SHOE); rect(g, 16, 34, 20, 36, SHOE)
    else:
        rect(g, 10, hipy, 12, 36, PANT); rect(g, 14, hipy, 16, 36, PANT)
        px(g, 10, hipy, TEAL); px(g, 14, hipy, TEAL)           # pant highlight
        rect(g, 9, 36, 13, 37, SHOE); rect(g, 14, 36, 18, 37, SHOE)
    # ---- lab coat over teal scrubs ----
    rect(g, 7, 15, 18, 27, COAT)                        # coat base
    rect(g, 7, 15, 8, 27, COATl)                        # left highlight edge
    rect(g, 16, 16, 18, 27, COATd)                      # right-side shadow
    rect(g, 7, 26, 18, 27, COATd)                       # hem shadow
    # teal scrub collar + open-front V
    rect(g, 8, 15, 17, 15, TEAL)
    px(g, 11, 16, TEAL); px(g, 12, 16, TEAL); px(g, 12, 17, TEAL)
    px(g, 10, 16, COATd); px(g, 13, 16, COATd)          # lapel folds
    # stethoscope looped around the neck
    px(g, 9, 16, STHd); px(g, 10, 17, STHd); px(g, 11, 18, STHd)
    px(g, 14, 16, STHd); px(g, 13, 17, STHd)
    disc(g, 12, 20, 1, STH); px(g, 12, 20, STHd)        # chest piece
    # green medic cross badge (left chest)
    px(g, 9, 20, GC); rect(g, 8, 21, 10, 21, GC); px(g, 9, 22, GC)
    px(g, 8, 21, WHITE)
    # buttons + pockets
    px(g, 12, 23, COATd); px(g, 12, 25, COATd)
    rect(g, 8, 24, 10, 26, COAT); px(g, 8, 24, COATd)
    px(g, 9, 24, COATd); px(g, 10, 24, COATd)
    rect(g, 14, 24, 16, 26, COATd)
    # ---- arms (sleeves with teal cuffs) ----
    if state == "mira_heal":
        rect(g, 17, 13, 22, 15, COAT)                  # raised arm
        rect(g, 21, 13, 22, 15, TEAL)                  # cuff
        disc(g, 24, 14, 2, GC); disc(g, 24, 14, 1, (210, 255, 200, 255))
        px(g, 26, 14, WHITE)                           # healing emitter
        rect(g, 5, 18, 7, 25, COAT); rect(g, 5, 24, 7, 24, TEAL)
        px(g, 6, 25, SK)
    else:
        rect(g, 5, 17, 7, 24, COAT); rect(g, 5, 23, 7, 23, TEAL)
        px(g, 6, 24, SK)                               # left hand
        rect(g, 17, 17, 19, 24, COATd); rect(g, 17, 23, 19, 23, TEALd)
        px(g, 18, 24, SK)                              # right hand
    # ---- head ----
    rect(g, hx + 1, hy + 2, hx + 9, hy + 9, SK)        # face
    rect(g, hx + 1, hy + 8, hx + 9, hy + 9, SKd)       # jaw shadow
    # hair: rounded crown, side locks, ponytail, highlight
    rect(g, hx, hy, hx + 10, hy + 2, HAIR)
    rect(g, hx, hy + 2, hx + 1, hy + 7, HAIR)          # left lock
    rect(g, hx + 9, hy + 2, hx + 10, hy + 6, HAIR)     # right lock
    rect(g, hx + 10, hy + 2, hx + 11, hy + 6, HAIR)    # ponytail
    px(g, hx + 11, hy + 3, HAIR); px(g, hx + 11, hy + 4, HAIR)
    rect(g, hx + 2, hy, hx + 7, hy, HAIRl)             # crown highlight
    px(g, hx + 1, hy + 1, HAIRl)
    px(g, hx, hy, T); px(g, hx + 9, hy, T)             # clip corners (round)
    rect(g, hx + 1, hy + 2, hx + 2, hy + 2, HAIR)      # bangs
    rect(g, hx + 7, hy + 2, hx + 8, hy + 2, HAIR)
    # medic headband + cross
    rect(g, hx + 1, hy + 3, hx + 8, hy + 3, WHITE)
    px(g, hx + 4, hy + 3, GC); rect(g, hx + 3, hy + 2, hx + 5, hy + 2, T)
    px(g, hx + 4, hy + 2, GC)                          # tiny cross tip
    # face: eyes, brows, smile, blush
    px(g, hx + 3, hy + 5, HAIR); px(g, hx + 7, hy + 5, HAIR)   # brows
    px(g, hx + 3, hy + 6, WHITE); px(g, hx + 4, hy + 6, OUT_)  # left eye
    px(g, hx + 6, hy + 6, WHITE); px(g, hx + 7, hy + 6, OUT_)  # right eye
    px(g, hx + 2, hy + 7, BLUSH); px(g, hx + 8, hy + 7, BLUSH)
    px(g, hx + 4, hy + 8, SKd); px(g, hx + 5, hy + 8, (196, 120, 110, 255))
    px(g, hx + 6, hy + 8, SKd)                         # smile
    top_rim(g, (255, 250, 245, 255), 0.4)
    outline(g, col=(26, 28, 40, 255))
    return g


def gen_ally():
    for state in ("mira", "mira_run", "mira_heal"):
        save(medic_frame(state), state)


# --------------------------------------------------------------------------- #
# HQ cast — one generic human puppet, configured per NPC
# --------------------------------------------------------------------------- #
def person(skin, skind, hair, hairl, top, topd, pant, accent,
           hat="none", hatcol=None, pose="idle", prop=None):
    """A standing HQ character: configurable skin / hair / jacket / headgear."""
    g = canvas(38, 26)
    SHOE = (40, 44, 54, 255)
    hx, hy = 8, 3
    hipy = 26
    # legs + shoes
    rect(g, 10, hipy, 12, 36, pant); rect(g, 14, hipy, 16, 36, pant)
    px(g, 10, hipy, shade(pant, 1.3)); px(g, 14, hipy, shade(pant, 1.3))
    rect(g, 9, 36, 13, 37, SHOE); rect(g, 14, 36, 18, 37, SHOE)
    # jacket / torso
    rect(g, 7, 15, 18, 27, top)
    rect(g, 7, 15, 8, 27, shade(top, 1.22))        # left highlight
    rect(g, 16, 16, 18, 27, topd)                  # right shadow
    rect(g, 7, 26, 18, 27, topd)                   # hem
    rect(g, 8, 15, 17, 15, shade(top, 1.12))       # collar
    for yy in (18, 21, 24):                         # button seam
        px(g, 12, yy, topd)
    rect(g, 7, 15, 9, 16, accent); rect(g, 16, 15, 18, 16, accent)   # epaulettes
    px(g, 9, 19, accent); rect(g, 8, 20, 10, 20, accent); px(g, 9, 21, accent)  # badge
    # arms
    if pose == "salute":
        rect(g, 16, 11, 18, 15, top); px(g, 17, 10, skin)      # hand to brow
        rect(g, 5, 17, 7, 24, top); px(g, 6, 24, skin)
    elif pose == "cross":
        rect(g, 6, 19, 11, 21, top); rect(g, 12, 19, 18, 21, topd)
        px(g, 6, 20, skin); px(g, 17, 20, skin)
    else:
        rect(g, 5, 17, 7, 24, top); rect(g, 17, 17, 19, 24, topd)
        px(g, 6, 24, skin); px(g, 18, 24, skin)
    if prop == "wrench":
        wr = (176, 182, 192, 255)
        rect(g, 18, 22, 21, 23, wr); rect(g, 20, 20, 21, 24, wr); px(g, 21, 20, (120, 128, 140, 255))
    # head + face
    rect(g, hx + 1, hy + 2, hx + 9, hy + 9, skin)
    rect(g, hx + 1, hy + 8, hx + 9, hy + 9, skind)
    rect(g, hx, hy, hx + 10, hy + 2, hair)
    rect(g, hx, hy + 2, hx + 1, hy + 6, hair); rect(g, hx + 9, hy + 2, hx + 10, hy + 6, hair)
    rect(g, hx + 2, hy, hx + 7, hy, hairl)
    px(g, hx, hy, T); px(g, hx + 9, hy, T)
    px(g, hx + 3, hy + 5, hair); px(g, hx + 7, hy + 5, hair)        # brows
    px(g, hx + 3, hy + 6, WHITE); px(g, hx + 4, hy + 6, OUT_)
    px(g, hx + 6, hy + 6, WHITE); px(g, hx + 7, hy + 6, OUT_)
    px(g, hx + 5, hy + 8, skind)                                    # mouth
    # headgear
    if hat == "cap":                                               # peaked cap
        rect(g, hx + 1, hy - 1, hx + 8, hy + 1, hatcol)
        rect(g, hx - 1, hy + 1, hx + 9, hy + 1, shade(hatcol, 0.7))  # brim
        rect(g, hx + 2, hy - 1, hx + 6, hy - 1, shade(hatcol, 1.25))
        px(g, hx + 4, hy, accent); px(g, hx + 5, hy, accent)        # badge
    elif hat == "hardhat":
        rect(g, hx + 1, hy - 1, hx + 8, hy + 1, hatcol)
        rect(g, hx, hy + 1, hx + 9, hy + 1, shade(hatcol, 0.78))
        rect(g, hx + 2, hy - 1, hx + 6, hy - 1, shade(hatcol, 1.22))
        px(g, hx + 4, hy - 2, shade(hatcol, 0.7))                   # crest ridge
    elif hat == "goggles":
        rect(g, hx + 2, hy + 4, hx + 8, hy + 4, (110, 150, 162, 255))
        px(g, hx + 3, hy + 4, VIS); px(g, hx + 7, hy + 4, VIS)
    top_rim(g, (255, 250, 245, 255), 0.34)
    outline(g, col=(24, 26, 36, 255))
    return g


def gen_purcore():
    """The Purification Core — a glowing device, not a person."""
    g = canvas(40, 40)
    cx, cy = 20, 20
    disc(g, cx, cy, 15, (58, 78, 94, 255))        # outer frame
    disc(g, cx, cy, 13, (34, 50, 60, 255))
    R = ramp((70, 210, 180), 6)                   # teal core ramp
    disc(g, cx, cy, 9, R[1]); disc(g, cx, cy, 8, R[2])
    disc(g, cx, cy, 6, R[3]); disc(g, cx, cy, 4, R[4])
    disc(g, cx, cy, 2, R[5]); px(g, cx - 1, cy - 1, WHITE)
    for a in range(0, 360, 45):                    # frame bolts
        bx = int(cx + math.cos(math.radians(a)) * 14)
        by = int(cy + math.sin(math.radians(a)) * 14)
        px(g, bx, by, (150, 170, 184, 255))
    outline(g, col=(18, 26, 32, 255))
    return g


def gen_npcs():
    SK = (240, 196, 150, 255); SKd = (196, 148, 108, 255)
    # Commander Ellis — olive-uniform officer, peaked cap, saluting
    save(person(SK, SKd, (74, 62, 48, 255), (116, 98, 72, 255),
                (86, 98, 64, 255), (54, 64, 40, 255), (46, 54, 34, 255),
                (214, 184, 92, 255), hat="cap", hatcol=(76, 86, 56, 255),
                pose="salute"), "ellis")
    # Captain Rex — navy squad captain (two idle poses)
    rex_args = ((236, 188, 150, 255), (196, 150, 110, 255), (46, 42, 40, 255),
                (92, 82, 72, 255), (44, 72, 106, 255), (28, 46, 74, 255),
                (30, 36, 48, 255), (120, 200, 212, 255))
    save(person(*rex_args, pose="idle"), "rex")
    save(person(*rex_args, pose="cross"), "rex_2")
    # Engineer — orange jumpsuit, hard hat, wrench
    save(person((234, 180, 140, 255), (190, 140, 104, 255), (60, 44, 34, 255),
                (98, 74, 54, 255), (216, 138, 60, 255), (158, 96, 40, 255),
                (60, 54, 48, 255), (250, 214, 92, 255), hat="hardhat",
                hatcol=(240, 200, 70, 255), prop="wrench"), "engineer")
    # Field Medic (secondary) — dark-haired medic in a white coat
    save(person((228, 176, 138, 255), (188, 138, 102, 255), (40, 32, 28, 255),
                (80, 66, 54, 255), (238, 246, 250, 255), (184, 202, 212, 255),
                (66, 92, 118, 255), (74, 198, 112, 255), hat="goggles"), "medic")
    save(gen_purcore(), "purcore")


# --------------------------------------------------------------------------- #
# Items & pickups
# --------------------------------------------------------------------------- #
def gen_items():
    # Bolt (replaces Sample Cassette currency) — a hex nut / screw
    g = canvas(16, 16)
    disc(g, 8, 8, 6, YEL)
    disc(g, 8, 8, 5, (250, 230, 120, 255))
    disc(g, 8, 8, 2, (120, 92, 20, 255))
    for a in range(0, 360, 60):                 # hex corners
        hx = int(8 + math.cos(math.radians(a)) * 6)
        hy = int(8 + math.sin(math.radians(a)) * 6)
        px(g, hx, hy, (180, 140, 40, 255))
    outline(g); save(g, "coin")                 # game key is still 'coin'

    # Weapon capsules wpn_<id>
    wcolors = {"disinfect": (150, 224, 255), "uvcannon": (196, 120, 255),
               "fogger": (255, 176, 84), "sealant": (120, 236, 180),
               "grenade": (150, 240, 90)}
    for wid, col in wcolors.items():
        g = canvas(22, 20)
        c = (col[0], col[1], col[2], 255)
        rect(g, 5, 4, 14, 17, shade(c, 0.5))     # capsule body
        rect(g, 6, 5, 13, 16, c)
        rect(g, 7, 6, 11, 9, WHITE)              # glare
        rect(g, 4, 9, 15, 11, shade(c, 1.2))     # band
        outline(g); save(g, "wpn_" + wid)

    # E-Tank — classic Mega Man energy tank
    g = canvas(20, 20)
    rect(g, 5, 4, 14, 16, (60, 120, 200, 255))
    rect(g, 5, 4, 14, 6, (120, 190, 240, 255))
    rect(g, 7, 8, 12, 14, (230, 240, 255, 255))
    # 'E'
    rect(g, 8, 9, 11, 9, (40, 80, 160, 255))
    rect(g, 8, 9, 8, 13, (40, 80, 160, 255))
    rect(g, 8, 11, 10, 11, (40, 80, 160, 255))
    rect(g, 8, 13, 11, 13, (40, 80, 160, 255))
    outline(g); save(g, "etank")

    # 1-Up — a little TyGuy helmet icon
    g = canvas(18, 18)
    rect(g, 4, 5, 13, 7, A2); rect(g, 3, 7, 14, 11, A2)
    rect(g, 4, 5, 13, 6, A1)
    rect(g, 6, 8, 12, 10, VIS)
    rect(g, 2, 9, 3, 11, YEL)
    outline(g); save(g, "oneup")

    # health / energy pellets (classic capsule pickups)
    g = canvas(14, 12)
    rect(g, 3, 3, 10, 9, RED); rect(g, 3, 3, 10, 4, (255, 150, 150, 255))
    rect(g, 4, 5, 6, 7, WHITE)
    outline(g); save(g, "pellet_health")
    g = canvas(14, 12)
    rect(g, 3, 3, 10, 9, (90, 170, 240, 255)); rect(g, 3, 3, 10, 4, (180, 220, 255, 255))
    rect(g, 4, 5, 6, 7, WHITE)
    outline(g); save(g, "pellet_energy")


# --------------------------------------------------------------------------- #
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    gen_hero()
    gen_enemies()
    gen_bosses()
    gen_ally()
    gen_npcs()
    gen_items()
    import glob as _g
    print("wrote", len(_g.glob(os.path.join(OUT, "*.png"))), "PNGs to", OUT)
