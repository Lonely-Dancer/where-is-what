"""Draw numbered/lettered marks on a plan or an AI-made picture so two views can be compared.

Usage:
  python cheatsheet.py mark DATA.json
  python cheatsheet.py check DATA.json [DATA2.json ...]
  python cheatsheet.py sheet OUT.jpg IMG1 IMG2 [IMG3 ...] [--titles T1 T2 ...] [--height 1000]
  python cheatsheet.py measure A.json B.json [--tol 15] [--ref ID] [--pos-tol N] [--turn-tol 20] [--out table.md]
  python cheatsheet.py demo | selftest

Data file: "image", "objects" (digit ids; "kind": "area" + letter id for surfaces), "paths" (letter ids),
optional "label_at": [x, y] on either, "cross": {at, main, labels, size, note}, "dims": [{id, name, a, b,
unit | meters, dashed_from, label_at, color}], "anchors": {"P1": [x, y], ...} (ground points that exist
in both views; 4+ shared anchors rectify B into A's frame, 2-3 fit scale/rotation/shift).
Full format: references/data_format.md.

Exit codes: 0 = ok (for `measure`: no differences found), 1 = `measure` found differences
(a MISMATCH or DIFFERENT row), 2 = bad input (missing or broken file, wrong coordinates, bad options):
one line `error: <file>: <what is wrong>` and no traceback.
"""
import argparse
import contextlib
import io
import json
import math
import os
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

RED, BLUE, DIM = (220, 30, 30), (30, 90, 220), (255, 170, 0)
FONTS = ("arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf")


class Bad(Exception):
    """User mistake (bad input). args[0] = list of messages; main() prints them and returns 2."""


def fail(*msgs):
    raise Bad(list(msgs))


def get_font(size):
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


# ---------- loading and validation ----------
def load(path):
    name = os.path.basename(path)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        fail(f"{name}: file not found")
    except json.JSONDecodeError as e:
        fail(f"{name}: invalid JSON ({e.msg}, line {e.lineno})")
    except (OSError, UnicodeDecodeError) as e:
        fail(f"{name}: cannot read file ({type(e).__name__})")
    if not isinstance(data, dict):
        fail(f"{name}: the top level must be a JSON object {{...}}")
    return data


def open_image(path, who=None, shown=None):
    """who = data file the image belongs to (None: the image itself is the file); shown = path as written there."""
    shown = shown or path
    try:
        return Image.open(path).convert("RGB")
    except FileNotFoundError:
        fail(f"{who}: image not found: {shown}" if who else f"{path}: image not found")
    except OSError:
        fail(f"{who}: cannot read image: {shown}" if who else f"{path}: cannot read image")


def is_pt(p):
    return (isinstance(p, (list, tuple)) and len(p) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in p))


def validate(data, name="data"):
    errs = []
    bad = lambda m: errs.append(f"{name}: {m}")
    lists = {}
    for key in ("objects", "paths", "dims"):
        v = data.get(key, [])
        ok = isinstance(v, list) and all(isinstance(x, dict) for x in v)
        if not ok:
            bad(f"'{key}' must be a list of {{...}} items")
        lists[key] = v if ok else []
    c, clabels = data.get("cross"), []
    if c is not None:
        ok = isinstance(c, dict)
        if ok:
            ls = c.get("labels")
            ok = (isinstance(ls, list) and len(ls) == 4 and all(isinstance(x, str) and x for x in ls)
                  and is_pt(c.get("at")) and is_pt(c.get("main")) and tuple(c["at"]) != tuple(c["main"]))
        if ok:
            clabels = c["labels"]
        else:
            bad("cross needs 'at', a different 'main' (both [x, y]) and 4 text 'labels'")
    an = data.get("anchors", {})
    if not isinstance(an, dict) or not all(is_pt(p) for p in an.values()):
        bad("'anchors' must be an object {\"name\": [x, y], ...}")
    dimsd = {str(d.get("id", "")): d for d in lists["dims"]}
    seen, lower = set(), {}
    for kind, key in (("object", "objects"), ("path", "paths"), ("dim", "dims")):
        for it in lists[key]:
            i = str(it.get("id", ""))
            k = "area" if kind == "object" and it.get("kind") == "area" else kind
            if i in seen:
                bad(f"duplicate id '{i}'")
            elif i.lower() in lower:
                bad(f"ids '{lower[i.lower()]}' and '{i}' differ only by case")
            seen.add(i)
            lower[i.lower()] = i
            if k == "object" and not i.isdigit():
                bad(f"object id '{i}' must be digits")
            if k in ("path", "area", "dim") and not i.isalpha():
                bad(f"{k} id '{i}' must be letters")
            if "label_at" in it and not is_pt(it["label_at"]):
                bad(f"{k} '{i}': 'label_at' must be [x, y]")
            if kind == "object":
                ol = it.get("outline")
                if "outline" in it and not (isinstance(ol, list) and len(ol) >= 3 and all(map(is_pt, ol))):
                    bad(f"{k} '{i}': 'outline' must be a list of 3 or more [x, y] points")
                if "at" in it and not is_pt(it["at"]):
                    bad(f"{k} '{i}': 'at' must be [x, y]")
                if "outline" not in it and "at" not in it:
                    bad(f"{k} '{i}' needs 'outline' or 'at'")
                elif k == "area" and "outline" not in it:
                    bad(f"area '{i}' needs 'outline'")
            if kind == "path":
                pts = it.get("points")
                if not (isinstance(pts, list) and len(pts) >= 2 and all(map(is_pt, pts))):
                    bad(f"path '{i}': 'points' must be a list of 2 or more [x, y] points")
            if kind == "dim":
                a, b = it.get("a"), it.get("b")
                if not (is_pt(a) and is_pt(b)) or tuple(a) == tuple(b):
                    bad(f"dim '{i}' needs two different points 'a' and 'b' ([x, y])")
                if i in clabels:
                    bad(f"dim '{i}' has the same letter as a cross label (rename the dim)")
                m = it.get("meters")
                if m is not None and not (isinstance(m, (int, float)) and not isinstance(m, bool) and m > 0):
                    bad(f"dim '{i}': 'meters' must be a positive number")
                u = it.get("unit")
                if u is not None and (not isinstance(u, str) or u not in dimsd or "unit" in dimsd[u]):
                    bad(f"dim '{i}' unit '{u}' must be another dim without its own unit")
    return errs


def check_many(datas):
    """datas: list of (name, data). Returns (errors, warnings)."""
    errs, warns, names = [], [], {}
    for n, d in datas:
        errs += validate(d, n)
    if errs:
        return errs, warns
    for n, d in datas:
        for it in d.get("objects", []) + d.get("paths", []) + d.get("dims", []):
            names.setdefault(str(it["id"]), {})[n] = it.get("name", "")
    both = " + ".join(n for n, _ in datas)
    for i, per in sorted(names.items()):
        if len(set(per.values())) > 1:
            errs.append(f"{both}: id '{i}' has different names: {per}")
        for n, _ in datas:
            if n not in per:
                warns.append(f"id '{i}' is missing from {n}")
    return errs, warns


def report(errs, warns):
    for w in warns:
        print("warning:", w)
    if errs:
        raise Bad(errs)


# ---------- geometry ----------
def catmull_rom(pts, n=12):
    if len(pts) < 3:
        return [tuple(p) for p in pts]
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t
                                    + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


def point_at_half(poly):
    segs = [math.dist(a, b) for a, b in zip(poly, poly[1:])]
    half, acc = sum(segs) / 2, 0
    for (a, b), s in zip(zip(poly, poly[1:]), segs):
        if acc + s >= half and s > 0:
            t = (half - acc) / s
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        acc += s
    return poly[0]


def centroid(pts):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        c = x0 * y1 - x1 * y0
        a, cx, cy = a + c, cx + (x0 + x1) * c, cy + (y0 + y1) * c
    if abs(a) < 1e-9:
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return (cx / (3 * a), cy / (3 * a))


def dashes(poly, on, off):
    out, pos, draw_on, left = [], 0.0, True, on
    cur = [poly[0]]
    for a, b in zip(poly, poly[1:]):
        d = math.dist(a, b)
        t = 0.0
        while d - t > left:
            t += left
            q = (a[0] + (b[0] - a[0]) * t / d, a[1] + (b[1] - a[1]) * t / d)
            if draw_on:
                out.append(cur + [q])
            cur, draw_on, left = [q], not draw_on, (off if draw_on else on)
        left -= d - t
        cur.append(b)
    if draw_on and len(cur) > 1:
        out.append(cur)
    return out


def hull(pts):
    """Convex hull (monotone chain)."""
    pts = sorted(set(map(tuple, pts)))
    if len(pts) < 3:
        return pts
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    halves = []
    for seq in (pts, pts[::-1]):
        h = []
        for p in seq:
            while len(h) >= 2 and cr(h[-2], h[-1], p) <= 0:
                h.pop()
            h.append(p)
        halves.append(h[:-1])
    return halves[0] + halves[1]


def min_rect(pts):
    """(long:short ratio, angle of the long side in degrees 0..180, ambiguous) of the minimum-area bounding
    rectangle. ambiguous = another rectangle turned by more than 10 degrees is within 3 % of the best area
    (round shapes): the angle is then not reliable."""
    h, cands = hull(pts), []
    if len(h) < 3:
        return None
    for a, b in zip(h, h[1:] + h[:1]):
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        c, sn = math.cos(-ang), math.sin(-ang)
        xs = [p[0] * c - p[1] * sn for p in h]
        ys = [p[0] * sn + p[1] * c for p in h]
        w, t = max(xs) - min(xs), max(ys) - min(ys)
        cands.append((w * t, w, t, ang))
    area, w, t, ang = min(cands)
    if min(w, t) <= 1e-9:
        return None
    turn = lambda x, y: min(abs(x - y) % (math.pi / 2), math.pi / 2 - abs(x - y) % (math.pi / 2))
    amb = any(c[0] < area * 1.03 and turn(c[3], ang) > math.radians(10) for c in cands)
    return max(w, t) / min(w, t), round(math.degrees(ang if w >= t else ang + math.pi / 2) % 180, 6) % 180, amb


def proportion(pts):
    r = min_rect(pts)
    return r[0] if r else None


def side_name(cross, ref, obj):
    """Side of obj relative to ref in cross terms (8 sectors, clockwise from the main arm)."""
    if math.dist(ref, obj) < 1e-9:
        return "-"
    m = (cross["main"][0] - cross["at"][0], cross["main"][1] - cross["at"][1])
    rel = math.degrees(math.atan2(obj[1] - ref[1], obj[0] - ref[0]) - math.atan2(m[1], m[0]))
    n = cross["labels"]
    return [n[0], n[0] + n[1], n[1], n[2] + n[1], n[2], n[2] + n[3], n[3], n[0] + n[3]][round((rel % 360) / 45) % 8]


def dim_info(data):
    """id -> dict(px, units, val, text). units = size in the unit dim (1.0 for a unit dim), None if not comparable.
    val = text of the number ("4.2 U = 14.7 m"); text = full line for the picture."""
    dims = {str(d["id"]): d for d in data.get("dims", [])}
    out = {}
    for i, d in dims.items():
        px, u, m = math.dist(d["a"], d["b"]), d.get("unit"), d.get("meters")
        if u is None:
            val = f"{m:g} m" if m is not None else f"{px:.0f} px"
            units = 1.0 if m is not None else None
            text = f"{i} = {val}" if m is not None else f"{i}: {val}"
        else:
            v = px / math.dist(dims[u]["a"], dims[u]["b"])
            um = dims[u].get("meters")
            val = f"{v:.1f} {u}" + (f" = {v * um:.1f} m" if um is not None else "")
            units, text = v, f"{i}: {val}"
        out[i] = {"px": px, "units": units, "val": val, "text": text, "unit": u or i}
    return out


# ---------- anchors: rectify B into A's frame ----------
def gauss(M, y):
    """Solve M x = y (Gaussian elimination, partial pivoting). None when singular."""
    n = len(y)
    M = [row[:] + [y[i]] for i, row in enumerate(M)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-9:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (M[r][n] - sum(M[r][k] * x[k] for k in range(r + 1, n))) / M[r][r]
    return x


def norm_pts(pts):
    """Centre and scale so the mean distance from the centre is sqrt(2). Returns (cx, cy, s) or None if flat."""
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    m = sum(math.dist(p, (cx, cy)) for p in pts) / len(pts)
    if m < 1e-9:
        return None
    s = math.sqrt(2) / m
    q = [((p[0] - cx) * s, (p[1] - cy) * s) for p in pts]
    sxx, syy, sxy = sum(a * a for a, _ in q), sum(b * b for _, b in q), sum(a * b for a, b in q)
    tr, det = sxx + syy, sxx * syy - sxy * sxy
    l2 = tr / 2 - math.sqrt(max(tr * tr / 4 - det, 0.0))  # smaller eigenvalue: spread across the main line
    if l2 < 1e-3 * tr:  # points are almost on one line
        return None
    return cx, cy, s


def fit_homography(src, dst):
    """Function mapping src points to dst points (4 or more pairs, least squares). ValueError when degenerate."""
    ns, nd = norm_pts(src), norm_pts(dst)
    if ns is None or nd is None:
        raise ValueError("almost on one line")
    q = [((p[0] - ns[0]) * ns[2], (p[1] - ns[1]) * ns[2]) for p in src]
    r = [((p[0] - nd[0]) * nd[2], (p[1] - nd[1]) * nd[2]) for p in dst]
    N, t = [[0.0] * 8 for _ in range(8)], [0.0] * 8
    for (x, y), (u, v) in zip(q, r):
        for row, b in (([x, y, 1, 0, 0, 0, -u * x, -u * y], u), ([0, 0, 0, x, y, 1, -v * x, -v * y], v)):
            for i in range(8):
                t[i] += row[i] * b
                for j in range(8):
                    N[i][j] += row[i] * row[j]
    h = gauss(N, t)
    if h is None:
        raise ValueError("almost on one line")

    def f(p):
        x, y = (p[0] - ns[0]) * ns[2], (p[1] - ns[1]) * ns[2]
        w = h[6] * x + h[7] * y + 1
        if abs(w) < 1e-9:
            raise ValueError("a point maps to infinity")
        return ((h[0] * x + h[1] * y + h[2]) / w / nd[2] + nd[0], (h[3] * x + h[4] * y + h[5]) / w / nd[2] + nd[1])
    return f


def fit_similarity(src, dst):
    """Function for scale + rotation + shift (2 or more pairs, least squares). ValueError when degenerate."""
    n = len(src)
    pc = (sum(p[0] for p in src) / n, sum(p[1] for p in src) / n)
    qc = (sum(p[0] for p in dst) / n, sum(p[1] for p in dst) / n)
    z = [complex(p[0] - pc[0], p[1] - pc[1]) for p in src]
    w = [complex(p[0] - qc[0], p[1] - qc[1]) for p in dst]
    den = sum(abs(a) ** 2 for a in z)
    if den < 1e-9:
        raise ValueError("anchors coincide")
    k = sum(b * a.conjugate() for a, b in zip(z, w)) / den
    if abs(k) < 1e-9:
        raise ValueError("anchors coincide")

    def f(p):
        c = k * complex(p[0] - pc[0], p[1] - pc[1])
        return (c.real + qc[0], c.imag + qc[1])
    return f


def map_data(d, f):
    """Copy of a data file with every coordinate passed through f."""
    out = json.loads(json.dumps(d))
    m = lambda p: list(f(p))
    for o in out.get("objects", []):
        for k in ("at", "label_at"):
            if k in o:
                o[k] = m(o[k])
        if "outline" in o:
            o["outline"] = [m(p) for p in o["outline"]]
    for p in out.get("paths", []):
        p["points"] = [m(q) for q in p["points"]]
        if "label_at" in p:
            p["label_at"] = m(p["label_at"])
    for d_ in out.get("dims", []):
        for k in ("a", "b", "label_at"):
            if k in d_:
                d_[k] = m(d_[k])
    if out.get("cross"):
        out["cross"]["at"], out["cross"]["main"] = m(out["cross"]["at"]), m(out["cross"]["main"])
    out["anchors"] = {k: m(v) for k, v in out.get("anchors", {}).items()}
    return out


def rectify(A, B, shared, na, nb):
    """Map B into A's frame by the shared anchors. Returns (B in A's frame, header line)."""
    src, dst = [B["anchors"][n] for n in shared], [A["anchors"][n] for n in shared]
    homog = len(shared) >= 4
    try:
        f = (fit_homography if homog else fit_similarity)(src, dst)
        B2 = map_data(B, f)
    except ValueError as e:
        fail(f"{nb} + {na}: cannot rectify, anchors {', '.join(shared)}: {e} (move or add anchors)")
    res = max(math.dist(B2["anchors"][n], A["anchors"][n]) for n in shared)
    how = "" if homog else " by a similarity (scale, rotation, shift)"
    return B2, f"B rectified to A's frame{how} from {len(shared)} anchors (max residual {res:.1f} px)"


# ---------- drawing ----------
def label(dr, xy, text, color, s, r_mul=1.0):
    fs = int(30 * s * r_mul)
    r = fs * 0.8
    dr.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=color, outline=(255, 255, 255), width=max(1, int(2 * s)))
    dr.text(xy, text, font=get_font(fs), fill="white", anchor="mm", stroke_width=max(1, int(2 * s)), stroke_fill="black")


def inside(xy, hw, hh, W, H):
    """Shift a centre point so a box of half-size hw x hh stays inside the W x H image."""
    return (min(max(xy[0], hw + 2), W - hw - 2), min(max(xy[1], hh + 2), H - hh - 2))


def cross_legend(c):
    n, l0 = c.get("note", ""), c["labels"][0]
    if not n:
        return None
    head = n.lstrip()
    own = head.startswith(l0) and head[len(l0):].lstrip()[:1] in ("=", ":", "-")
    return f"Cross: {n}" if own else f"Cross: {l0} = {n}"


def legend_rows(texts, colw, width, pad):
    per = max(1, (width - pad) // colw)
    return [texts[i:i + per] for i in range(0, len(texts), per)]


def draw_legend(items, title, width, s):
    """items: list of (text, color). Returns the legend strip image."""
    font, tfont = get_font(int(22 * s)), get_font(int(26 * s))
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    pad, rh = int(14 * s), int(36 * s)
    colw = int(max([probe.textlength(t, font=font) for t, _ in items] or [0]) + 50 * s)
    rows = legend_rows(items, colw, width, pad)
    th = rh if title else 0
    img = Image.new("RGB", (width, th + rh * len(rows) + pad), (28, 28, 28))
    dr = ImageDraw.Draw(img)
    if title:
        dr.text((pad, rh // 2 + pad // 2), title, font=tfont, fill="white", anchor="lm")
    for ri, row in enumerate(rows):
        y = th + ri * rh + rh // 2 + pad // 2
        for ci, (t, c) in enumerate(row):
            x = pad + ci * colw
            dr.ellipse([x, y - 8 * s, x + 16 * s, y + 8 * s], fill=c)
            dr.text((x + 26 * s, y), t, font=font, fill="white", anchor="lm")
    return img


def mark(json_path):
    name = os.path.basename(json_path)
    data = load(json_path)
    report(*check_many([(name, data)]))
    if not isinstance(data.get("image"), str) or not data["image"]:
        fail(f"{name}: missing \"image\" (the picture's path, relative to this file)")
    base = os.path.dirname(os.path.abspath(json_path))
    img = open_image(os.path.join(base, data["image"]), name, data["image"])
    W, H = img.size
    s = W / 1280
    lw = max(2, round(5 * s))
    dr = ImageDraw.Draw(img)
    items, labels, texts = [], [], []  # labels are drawn last so no line runs over a digit

    def add_label(natural, it, col, mul):
        xy = tuple(it["label_at"]) if "label_at" in it else natural
        if xy != natural and math.dist(xy, natural) > 1.6 * 30 * s * mul:  # farther than one label diameter
            dr.line([xy, natural], fill=col, width=max(1, lw // 2))
            dr.ellipse([natural[0] - lw, natural[1] - lw, natural[0] + lw, natural[1] + lw], fill=col)
        r = int(30 * s * mul) * 0.8
        labels.append((inside(xy, r, r, W, H), it["id"], col, mul))  # a circle near the edge is shifted inside

    for o in data.get("objects", []):
        area = o.get("kind") == "area"
        col = tuple(o.get("color", BLUE if area else RED))
        if "outline" in o:
            pts = [tuple(p) for p in o["outline"]]
            closed = pts + [pts[0]]
            for seg in (dashes(closed, 12 * s, 8 * s) if area else [closed]):
                dr.line(seg, fill=col, width=max(1, lw // 2) if area else lw, joint="curve")
            add_label(centroid(pts), o, col, 1.0 if area else 1.3)
        else:
            add_label(tuple(o["at"]), o, col, 1.0)
        items.append((f"{o['id']} = {o['name']}" + (" (area)" if area else ""), col))
    for p in data.get("paths", []):
        col = tuple(p.get("color", BLUE))
        poly = catmull_rom([tuple(q) for q in p["points"]])
        for seg in (dashes(poly, 18 * s, 12 * s) if p.get("dashed") else [poly]):
            dr.line(seg, fill=col, width=lw, joint="curve")
        if p.get("arrow"):
            a, b = poly[-1], poly[-2]
            k = 0
            while math.dist(a, poly[-2 - k]) < 12 * s and k < len(poly) - 2:
                k += 1
            b = poly[-2 - k]
            ang, L = math.atan2(a[1] - b[1], a[0] - b[0]), 26 * s
            dr.polygon([a] + [(a[0] - L * math.cos(ang + d), a[1] - L * math.sin(ang + d)) for d in (0.4, -0.4)], fill=col)
        add_label(point_at_half(poly), p, col, 1.0)
        items.append((f"{p['id']} = {p['name']}", col))
    # dimension lines
    dfont, info = get_font(int(20 * s)), dim_info(data)
    for d in data.get("dims", []):
        col = tuple(d.get("color", DIM))
        a, b = tuple(d["a"]), tuple(d["b"])
        f = d.get("dashed_from")
        cut = a if f is None else (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
        parts = [[a, b]] if f is None else ([[a, cut]] if f > 0 else []) + dashes([cut, b], 12 * s, 8 * s)
        ux, uy = (b[0] - a[0]) / info[d["id"]]["px"], (b[1] - a[1]) / info[d["id"]]["px"]
        tick = lambda p: [(p[0] - uy * 12 * s, p[1] + ux * 12 * s), (p[0] + uy * 12 * s, p[1] - ux * 12 * s)]
        for width, c in ((lw + 4, "black"), (lw, col)):
            for seg in parts + [tick(a), tick(b)]:
                dr.line(seg, fill=c, width=width)
        text = info[d["id"]]["text"]
        if "label_at" in d:
            pos = tuple(d["label_at"])
        else:  # beside the middle of the line, on the side away from the nearest label
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            nx, ny = -uy, ux
            others = [l[0] for l in labels] + [t[0] for t in texts]
            if others:
                near = min(others, key=lambda q: math.dist(q, mid))
                if (near[0] - mid[0]) * nx + (near[1] - mid[1]) * ny > 0:
                    nx, ny = -nx, -ny
            elif ny > 1e-9 or (abs(ny) <= 1e-9 and nx < 0):
                nx, ny = -nx, -ny
            l, t, r, bt = dr.textbbox((0, 0), text, font=dfont, anchor="mm", stroke_width=2)
            ext = abs(nx) * (r - l) / 2 + abs(ny) * (bt - t) / 2 + 16 * s
            pos = (mid[0] + nx * ext, mid[1] + ny * ext)
        texts.append((pos, text, col, dfont))
        items.append((f"{d['id']} = {d['name']}: {info[d['id']]['val']}", col))
    # direction cross: arm 0 points to "main", the others follow clockwise
    c = data.get("cross")
    if c:
        at, arm = tuple(c["at"]), c.get("size", 120) * s / 2
        mx, my = c["main"][0] - at[0], c["main"][1] - at[1]
        mx, my = mx / math.hypot(mx, my), my / math.hypot(mx, my)
        cfont = get_font(int(30 * s))
        for k, name_ in enumerate(c["labels"]):
            end = (at[0] + mx * arm, at[1] + my * arm)
            for width, col in ((lw + 4, "black"), (lw, "white")):
                dr.line([at, end], fill=col, width=width)
            if k == 0:
                L = 26 * s
                dr.polygon([(end[0] + mx * L * 0.5, end[1] + my * L * 0.5),
                            (end[0] - mx * L * 0.5 - my * L * 0.45, end[1] - my * L * 0.5 + mx * L * 0.45),
                            (end[0] - mx * L * 0.5 + my * L * 0.45, end[1] - my * L * 0.5 - mx * L * 0.45)],
                           fill=RED, outline="black")
            texts.append(((at[0] + mx * (arm + 22 * s), at[1] + my * (arm + 22 * s)), name_, "white", cfont))
            mx, my = -my, mx  # next arm, 90 degrees clockwise on screen
        if cross_legend(c):
            items.append((cross_legend(c), (255, 255, 255)))
    # anchors: small white crosses with their names
    an, afont = data.get("anchors", {}), get_font(int(20 * s))
    for nm, p in sorted(an.items()):
        for width, col in ((lw + 3, "black"), (max(2, lw - 1), "white")):
            dr.line([(p[0] - 11 * s, p[1]), (p[0] + 11 * s, p[1])], fill=col, width=width)
            dr.line([(p[0], p[1] - 11 * s), (p[0], p[1] + 11 * s)], fill=col, width=width)
        tw = dr.textlength(nm, font=afont)
        texts.append(((p[0] + 16 * s + tw / 2, p[1] - 16 * s), nm, "white", afont))
    if an:
        items.append(("Anchors: " + ", ".join(sorted(an)) + " (white +)", (255, 255, 255)))
    for xy, text, col, font in texts:
        l, t, r, bt = dr.textbbox((0, 0), text, font=font, anchor="mm", stroke_width=2)
        xy = inside(xy, (r - l) / 2, (bt - t) / 2, W, H)
        dr.text(xy, text, font=font, fill=col, anchor="mm", stroke_width=max(2, round(2 * s)), stroke_fill="black")
    for xy, text, col, mul in labels:
        label(dr, xy, text, col, s, mul)
    strip = draw_legend(items, data.get("title"), W, s)
    out = Image.new("RGB", (W, H + strip.height))
    out.paste(img, (0, 0))
    out.paste(strip, (0, H))
    dest = os.path.join(base, data.get("out") or os.path.splitext(data["image"])[0] + "_marked.jpg")
    out.save(dest, quality=92)
    print("saved", dest, out.size)


def sheet(out, images, titles=None, height=1000):
    if titles is not None and len(titles) != len(images):
        fail(f"sheet: --titles has {len(titles)} names for {len(images)} images")
    ims = [open_image(p) for p in images]
    titles = titles or [os.path.splitext(os.path.basename(p))[0] for p in images]
    ims = [i.resize((round(i.width * height / i.height), height), Image.LANCZOS) for i in ims]
    gap, bar = 8, max(30, height // 25)
    font = get_font(bar * 2 // 3)
    canvas = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), height + bar), (20, 20, 20))
    dr, x = ImageDraw.Draw(canvas), 0
    for im, t in zip(ims, titles):
        canvas.paste(im, (x, bar))
        dr.text((x + im.width // 2, bar // 2), t, font=font, fill="white", anchor="mm")
        x += im.width + gap
    canvas.save(out, quality=92)
    print("saved", out, canvas.size)


# ---------- measure ----------
def pos_of(o):
    return centroid([tuple(p) for p in o["outline"]]) if "outline" in o else tuple(o["at"])


def compare(A, B, na, nb, tol=15.0, ref=None, pos_tol=None, turn_tol=20.0, width=None):
    """Compare two views. Returns (markdown text, True when any row is MISMATCH / DIFFERENT / presence)."""
    rows = {k: [] for k in ("dim", "proportion", "position", "turn", "side", "presence")}
    nc, head = [], []  # nc = lines of the "not checked" block
    items = lambda D, k: {str(x["id"]): x for x in D.get(k, [])}
    name = lambda x: f"{x['id']} {x.get('name', '')}".strip()

    missing = {"A": [], "B": []}
    for k in ("objects", "paths", "dims"):
        xa, xb = items(A, k), items(B, k)
        for i, x in xa.items():
            if i not in xb:
                missing["B"].append(name(x))
                rows["presence"].append(("presence", name(x), "present", "missing", "", "MISMATCH"))
        for i, x in xb.items():
            if i not in xa:
                missing["A"].append(name(x))
                rows["presence"].append(("presence", name(x), "missing", "present", "", "MISMATCH"))
    for w in "AB":
        if missing[w]:
            nc.append(f"missing in {w}: " + ", ".join(missing[w]))

    shared = sorted(set(A.get("anchors", {})) & set(B.get("anchors", {})))
    rect = len(shared) >= 2
    if rect:
        B, line = rectify(A, B, shared, na, nb)
        head.append(line)
    else:
        head.append("warning: no shared anchors: views are treated as flat and equal in scale; positions are not compared")
        nc.append("no shared anchors: positions and turns not compared")

    def pct_row(kind, item, va, vb, fa, fb):
        d = (vb - va) / va * 100 if va else float("inf")
        rows[kind].append((kind, item, fa, fb, f"{d:+.1f} %", "OK" if abs(d) <= tol else "MISMATCH"))

    ia, ib = dim_info(A), dim_info(B)
    for i, a in ia.items():
        b = ib.get(i)
        if b and a["units"] is not None and b["units"] is not None:
            if a["unit"] != b["unit"]:
                rows["dim"].append(("dim", i, a["val"], b["val"], "n/a", "MISMATCH"))  # different units: not comparable
            else:
                pct_row("dim", i, a["units"], b["units"], a["val"], b["val"])
    both_dims = [i for i in ia if i in ib]
    if not both_dims:
        nc.append("no dims in both files: sizes not compared")
    px = [i for i in both_dims if ia[i]["units"] is None or ib[i]["units"] is None]
    if px:
        nc.append("dims without meters or unit (pixels only): " + ", ".join(px))

    oa, ob = items(A, "objects"), items(B, "objects")
    common = [i for i in oa if i in ob]
    for i in common:
        if "outline" in oa[i] and "outline" in ob[i]:
            pa, pb = proportion(oa[i]["outline"]), proportion(ob[i]["outline"])
            if pa and pb:
                pct_row("proportion", name(oa[i]), pa, pb, f"{pa:.2f}", f"{pb:.2f}")
    pts = [name(oa[i]) for i in common if "outline" not in oa[i] or "outline" not in ob[i]]
    if pts:
        nc.append("objects with only a point 'at' (no outline), no proportion or turn: " + ", ".join(pts))

    if rect:
        ud = next((d for d in A.get("dims", []) if "meters" in d and "unit" not in d), None)
        upx = math.dist(ud["a"], ud["b"]) if ud else None
        pt = pos_tol if pos_tol is not None else (0.5 if ud else 3.0)
        head.append(f"Position tolerance {pt:g} " + (f"{ud['id']} (unit dim)." if ud else "% of A's image width."))
        ca = A.get("cross")
        for i in common:
            pa, pb = pos_of(oa[i]), pos_of(ob[i])
            dist = math.dist(pa, pb)
            if ud:
                v, unit = dist / upx, ud["id"]
            else:
                v, unit = dist / width() * 100, "% of width"
            dirn = side_name(ca, pa, pb) if ca else "-"
            rows["position"].append(("position", name(oa[i]), "-", f"shift {v:.1f} {unit}" + (f" ({dirn})" if dirn != "-" else ""),
                                     "", "OK" if v <= pt else "MISMATCH"))
        skip = []
        for i in common:
            if "outline" in oa[i] and "outline" in ob[i]:
                ra, rb = min_rect(oa[i]["outline"]), min_rect(ob[i]["outline"])
                if not ra or not rb or min(ra[0], rb[0]) < 1.2 or ra[2] or rb[2]:
                    skip.append(name(oa[i]))
                    continue
                d = abs(ra[1] - rb[1]) % 180
                d = min(d, 180 - d)
                rows["turn"].append(("turn", name(oa[i]), f"{ra[1]:.0f} deg", f"{rb[1]:.0f} deg", f"{d:.0f} deg",
                                     "OK" if d <= turn_tol else "MISMATCH"))
        if skip:
            nc.append("turn skipped, no clear long side (proportion under 1.2 or a round shape): " + ", ".join(skip))
        head.append(f"Turn tolerance {turn_tol:g} deg.")

    if ref is not None:
        ref = str(ref)
        if ref not in common:
            fail(f"--ref: object '{ref}' must exist in both files")
    ca, cb = A.get("cross"), B.get("cross")
    if not (ca and cb):
        nc.append("no cross in " + " and ".join(w for w, c in (("A", ca), ("B", cb)) if not c) + ": no side rows")
    elif len(common) < 2:
        nc.append("fewer than 2 objects in both files: no side rows")
    else:
        pa, pb, seen = {i: pos_of(oa[i]) for i in common}, {i: pos_of(ob[i]) for i in common}, set()
        for i in common:
            if i == ref:
                continue
            near = [ref] if ref else sorted((j for j in common if j != i), key=lambda j: math.dist(pa[i], pa[j]))[:2]
            for j in near:
                if frozenset((i, j)) in seen:
                    continue
                seen.add(frozenset((i, j)))
                sa, sb = side_name(ca, pa[j], pa[i]), side_name(cb, pb[j], pb[i])
                rows["side"].append(("side", f"{name(oa[i])} from {j}", sa, sb, "", "SAME" if sa == sb else "DIFFERENT"))

    pths = [name(x) for i, x in items(A, "paths").items() if i in items(B, "paths")]
    if pths:
        nc.append("route shape of paths is not measured (only presence): " + ", ".join(pths))

    allrows = [r for k in rows for r in rows[k]]
    bad = sum(r[5] in ("MISMATCH", "DIFFERENT") for r in allrows)
    lines = [f"Measure: A = {na}, B = {nb}, tolerance {tol:g} %."] + head + [
        "Sides are read from the 2D direction of the cross; on an angled view they are approximate.", "",
        "| Check | Item | A | B | Diff | Verdict |", "|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(r) + " |" for r in allrows]
    lines += ["", f"{len(allrows)} rows: {len(allrows) - bad} OK, {bad} MISMATCH or DIFFERENT", "",
              "Not checked by this tool: count, order along the route, touching, route shape, levels, standing on the ground."]
    lines += ["- " + n for n in nc]
    return "\n".join(lines) + "\n", bool(bad)


def measure(path_a, path_b, tol=15.0, ref=None, pos_tol=None, turn_tol=20.0):
    A, B = load(path_a), load(path_b)
    na, nb = os.path.basename(path_a), os.path.basename(path_b)
    report(*check_many([(na, A), (nb, B)]))

    def width():
        if not isinstance(A.get("image"), str):
            fail(f"{na}: missing \"image\" (needed for the position tolerance in % of width)")
        return open_image(os.path.join(os.path.dirname(os.path.abspath(path_a)), A["image"]), na, A["image"]).width
    return compare(A, B, na, nb, tol, ref, pos_tol, turn_tol, width)


# ---------- demo ----------
def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ellipse(cx, cy, rx, ry, n=12):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def scene(variant):
    res = variant == "result"
    # deliberate mistakes in the result: garage moved down and 1.5x too long, guest house 2 units off,
    # footpath leads the wrong way
    gx0, gy0, gx1, gy1 = (180, 540, 420, 650) if res else (260, 470, 420, 580)
    objs = [("1", "Main house", rect(520, 200, 820, 400)),
            ("2", "Guest house", rect(970, 520, 1170, 660) if res else rect(900, 460, 1100, 600)),
            ("3", "Garage", rect(gx0, gy0, gx1, gy1)),
            ("5", "Pond", ellipse(1060, 260, 100, 70)),
            ("T", "Terrace", rect(390, 230, 510, 350))]  # letter id + kind "area" in the data file
    d = [(820, 320), (890, 400), (950, 460)] if res else [(820, 320), (890, 310), (960, 260)]
    paths = [("A", "Driveway, lower part", [(160, 820), (160, 700)], False),
             ("B", "Driveway, middle part", [(160, 700), (700, 700)], False),
             ("C", "Driveway, upper part", [(700, 700), (700, 410)], False),
             ("D", "Footpath", d, True)]
    dims = [("U", "Road width (unit)", (678, 500), (722, 500), {"meters": 3.5, "label_at": (790, 500)}),
            ("L", "Garage length", (gx0, gy0 - 25), (gx1, gy0 - 25), {"unit": "U"}),
            ("V", "Garage width", (gx1 + 25, gy0), (gx1 + 25, gy1), {"unit": "U"}),
            ("G", "Gap garage to main house", (gx1, gy0), (520, 400), {"unit": "U", "dashed_from": 0.75, "label_at": (375, 440) if res else (570, 445)})]
    cross = {"at": (230, 200), "main": (230, 140)}  # main arm = up on the plan
    label_at = {"D": (900, 420) if res else (880, 255)}  # moves the label off the short footpath, with a leader line
    return objs, paths, [(80, 80), (1200, 80), (1200, 820), (80, 820)], (160, 820), dims, cross, label_at


def skew(p):  # mild affine "other view" used for the result picture
    return (0.9 * p[0] + 0.08 * p[1] + 20, 0.95 * p[1] + 0.04 * p[0] - 5)


def rn(v):
    v = round(v, 1)
    return int(v) if v == int(v) else v


def dump_json(data):
    """Compact JSON: short lists stay on the line of their dict, long lists get their own line."""
    short = lambda v: not isinstance(v, (list, dict)) or (isinstance(v, list) and len(v) == 2 and not isinstance(v[0], list))
    j = lambda v: json.dumps(v, ensure_ascii=False)

    def item(d):
        sc = ", ".join(f'"{k}": {j(v)}' for k, v in d.items() if short(v))
        return "{" + ",\n    ".join(([sc] if sc else []) + [f'"{k}": {j(v)}' for k, v in d.items() if not short(v)]) + "}"
    out = []
    for k, v in data.items():
        if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
            out.append(f'  "{k}": [\n' + ",\n".join("   " + item(x) for x in v) + "\n  ]")
        else:
            out.append(f'  "{k}": {j(v)}')
    return "{\n" + ",\n".join(out) + "\n}\n"


def build(variant, folder):
    res = variant == "result"
    objs, paths, bound, gate, dims, cross, label_at = scene(variant)
    f = skew if res else (lambda p: p)
    ground, road, line = ((96, 150, 80), (200, 190, 165), (40, 70, 40)) if res else ((225, 225, 225), (245, 245, 245), (90, 90, 90))
    roof = {"1": (110, 60, 50), "2": (90, 70, 70), "3": (70, 70, 85), "5": (90, 150, 200), "T": (170, 140, 100)} if res else \
        {"1": (150, 150, 150), "2": (150, 150, 150), "3": (150, 150, 150), "5": (190, 205, 215), "T": (200, 200, 200)}
    im = Image.new("RGB", (1280, 900), ground)
    dr = ImageDraw.Draw(im)
    dr.line([f(p) for p in bound + bound[:1]], fill=line, width=6, joint="curve")
    for _, _, pts, dash in paths:
        if not dash:
            q = [f(p) for p in pts]
            dr.line(q, fill=road, width=44)
            for c in q:
                dr.ellipse([c[0] - 22, c[1] - 22, c[0] + 22, c[1] + 22], fill=road)
    for i, _, pts in objs:
        dr.polygon([f(p) for p in pts], fill=roof[i], outline=line)
    for seg in dashes(catmull_rom([f(p) for p in paths[3][2]]), 14, 10):
        dr.line(seg, fill=(150, 110, 70) if res else (120, 120, 120), width=5)
    g = f(gate)
    dr.rectangle([g[0] - 14, g[1] - 14, g[0] + 14, g[1] + 14], fill=(235, 190, 40), outline=line, width=3)
    im.save(os.path.join(folder, variant + ".png"))
    r1 = lambda p: [rn(p[0]), rn(p[1])]
    data = {"image": variant + ".png", "out": variant + "_marked.jpg", "title": variant.capitalize(),
            "objects": [{"id": i, "name": n, **({"kind": "area"} if i.isalpha() else {}), "outline": [r1(f(p)) for p in pts]}
                        for i, n, pts in objs]
            + [{"id": "4", "name": "Gate", "at": r1(g)}],
            "paths": [{"id": i, "name": n, "arrow": not d, "dashed": d,
                       **({"label_at": r1(f(label_at[i]))} if i in label_at else {}), "points": [r1(f(p)) for p in pts]}
                      for i, n, pts, d in paths],
            "cross": {"at": r1(f(cross["at"])), "main": r1(f(cross["main"])), "labels": ["N", "E", "S", "W"],
                      "size": 120, "note": "the pond side, up on the plan"},
            "dims": [{"id": i, "name": n, "a": r1(f(a)), "b": r1(f(b)),
                      **{k: (r1(f(v)) if k == "label_at" else v) for k, v in extra.items()}}
                     for i, n, a, b, extra in dims],
            "anchors": {f"P{k + 1}": r1(f(p)) for k, p in enumerate(bound)}}
    with open(os.path.join(folder, variant + ".json"), "w", encoding="utf-8") as fh:
        fh.write(dump_json(data))


def demo():
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples")
    os.makedirs(folder, exist_ok=True)
    for v in ("plan", "result"):
        build(v, folder)
        mark(os.path.join(folder, v + ".json"))
    jp = [os.path.join(folder, v + ".json") for v in ("plan", "result")]
    report(*check_many([(os.path.basename(p), load(p)) for p in jp]))
    print("check ok")
    sheet(os.path.join(folder, "compare.jpg"), [os.path.join(folder, v + "_marked.jpg") for v in ("plan", "result")],
          ["Plan", "Result"])
    text, bad = measure(jp[0], jp[1])
    with open(os.path.join(folder, "measure.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    print(text + ("(MISMATCH rows are expected: the demo result has deliberate mistakes)" if bad else ""))


def selftest():
    mk = lambda o, p: {"objects": [{"id": i, "name": "x", "at": [0, 0]} for i in o],
                       "paths": [{"id": i, "name": "x", "points": [[0, 0], [1, 1]]} for i in p]}
    assert validate(mk(["1"], ["g", "G"])), "case clash missed"
    assert validate(mk(["1", "1"], [])), "duplicate missed"
    assert validate(mk(["A"], [])), "letter object missed"
    assert validate(mk(["1"], ["2"])), "digit path missed"
    assert not validate(mk(["1", "2"], ["A", "B"]))
    pts = [(0, 0), (5, 9), (10, 0), (20, 4)]
    cr = catmull_rom(pts)
    assert cr[0] == pts[0] and cr[-1] == pts[-1]
    texts = [(f"t{i}", None) for i in range(7)]
    rows = legend_rows(texts, 100, 350, 10)
    assert sum(len(r) for r in rows) == 7 and len(rows) == 3
    e, w = check_many([("a", mk(["1"], ["A"])), ("b", mk(["1", "2"], ["A"]))])
    assert not e and len(w) == 1
    # dims: 50 px unit = 3.5 m, 200 px dim = 4.0 units = 14.0 m
    dd = {"dims": [{"id": "W", "name": "u", "a": [0, 0], "b": [0, 50], "meters": 3.5},
                   {"id": "X", "name": "x", "a": [0, 0], "b": [200, 0], "unit": "W"}]}
    di = dim_info(dd)
    assert abs(di["X"]["units"] - 4.0) < 1e-9 and di["X"]["val"] == "4.0 W = 14.0 m", di["X"]
    assert not validate(dd)
    assert validate({**dd, "paths": [{"id": "X", "name": "p", "points": [[0, 0], [1, 1]]}]}), "dim/path clash missed"
    assert validate({"objects": [{"id": "A", "name": "a", "at": [0, 0]}]}), "plain letter object missed"
    assert not validate({"objects": [{"id": "T", "kind": "area", "name": "a", "outline": [[0, 0], [1, 0], [1, 1]]}]})
    # a dim letter equal to a cross label is refused; a different letter is fine
    cx = {"at": [0, 0], "main": [0, -1], "labels": ["N", "E", "S", "W"]}
    assert validate({**dd, "cross": cx}), "dim id / cross label clash missed"
    assert not validate({**dd, "cross": cx, "dims": [{**dd["dims"][0], "id": "U"}, {**dd["dims"][1], "id": "X", "unit": "U"}]})
    # malformed coordinates
    assert validate({"objects": [{"id": "1", "name": "a", "outline": [[0, 0], [1, 1]]}]}), "2-point outline missed"
    assert validate({"objects": [{"id": "1", "name": "a", "outline": [[0, 0], [1, 1], [1, "x"]]}]}), "text coordinate missed"
    assert validate({"objects": [{"id": "1", "name": "a", "at": [1, 2, 3]}]}), "3-number point missed"
    assert validate({"anchors": {"P1": 5}}), "bad anchor missed"
    # min-area rectangle of a rotated 2:1 rectangle: ratio and long-side angle
    a = math.radians(30)
    rot = [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in rect(0, 0, 200, 100)]
    pr, an, amb = min_rect(rot)
    assert abs(pr - 2.0) < 0.02 and abs(an - 30) < 0.5 and not amb, (pr, an, amb)
    assert min_rect(ellipse(0, 0, 100, 70))[2], "round shape not flagged"
    # sectors: straight along the main arm = N, to the right of it = E, behind it = S
    cr = {"at": (0, 0), "main": (0, -1), "labels": ["N", "E", "S", "W"]}
    assert side_name(cr, (0, 0), (0, -10)) == "N" and side_name(cr, (0, 0), (10, -10)) == "NE"
    assert side_name(cr, (0, 0), (10, 0)) == "E" and side_name(cr, (0, 0), (0, 10)) == "S"
    cr = {**cr, "main": (1, 0)}  # rotated cross: main arm points right
    assert side_name(cr, (0, 0), (10, 0)) == "N" and side_name(cr, (0, 0), (0, 10)) == "E"
    # homography from 4 points reproduces a known projective mapping (and 6 points fit as well)
    H = [[1.1, 0.1, 20], [0.05, 0.95, -10], [0.0002, 0.0001, 1]]

    def proj(p):
        w = H[2][0] * p[0] + H[2][1] * p[1] + 1
        return ((H[0][0] * p[0] + H[0][1] * p[1] + H[0][2]) / w, (H[1][0] * p[0] + H[1][1] * p[1] + H[1][2]) / w)
    for src in ([(80, 80), (1200, 80), (1200, 820), (80, 820)],
                [(80, 80), (1200, 80), (1200, 820), (80, 820), (600, 400), (300, 700)]):
        f = fit_homography(src, [proj(p) for p in src])
        for t in ((500, 400), (900, 150), (100, 800)):
            assert math.dist(f(t), proj(t)) < 0.01, (t, f(t), proj(t))
    # similarity from 2 points: scale 2, turn 30 degrees, shift (10, 5)
    sim = lambda p: (2 * (p[0] * math.cos(a) - p[1] * math.sin(a)) + 10, 2 * (p[0] * math.sin(a) + p[1] * math.cos(a)) + 5)
    f = fit_similarity([(0, 0), (100, 0)], [sim((0, 0)), sim((100, 0))])
    assert math.dist(f((40, 70)), sim((40, 70))) < 1e-6
    # collinear anchors are refused
    try:
        fit_homography([(0, 0), (10, 10), (20, 20), (30, 30)], [(0, 0), (5, 5), (10, 10), (15, 15)])
        raise AssertionError("collinear anchors accepted")
    except ValueError:
        pass
    # cross legend does not repeat the main label
    assert cross_legend({"labels": list("NESW"), "note": "N = pond side"}) == "Cross: N = pond side"
    assert cross_legend({"labels": list("NESW"), "note": "pond side"}) == "Cross: N = pond side"
    assert cross_legend({"labels": list("NESW"), "note": "North road"}) == "Cross: N = North road"
    # position row: object 2 moved 100 px = 2.0 units (unit dim 50 px) to the east; 1 stays
    anc = {"P1": [0, 0], "P2": [500, 0], "P3": [500, 500], "P4": [0, 500]}
    base = {"dims": [{"id": "U", "name": "u", "a": [0, 0], "b": [50, 0], "meters": 3.5}], "anchors": anc, "cross": cx,
            "objects": [{"id": "1", "name": "h", "outline": rect(100, 100, 200, 200)}, {"id": "2", "name": "g", "at": [300, 300]}]}
    moved = json.loads(json.dumps(base))
    moved["objects"][1]["at"] = [400, 300]
    text, bad = compare(base, moved, "a", "b")
    line = next(r for r in text.splitlines() if r.startswith("| position | 2 g"))
    assert "shift 2.0 U (E)" in line and "MISMATCH" in line and bad, line
    assert "| position | 1 h | - | shift 0.0 U |  | OK |" in text, text
    assert "Not checked by this tool:" in text
    # an object in one file only is a MISMATCH row and listed as not checked
    gone = json.loads(json.dumps(base))
    gone["objects"].pop()
    text, bad = compare(base, gone, "a", "b")
    assert "missing in B: 2 g" in text and "| presence | 2 g | present | missing" in text and bad
    # clean error path: a missing image gives exit code 2 and one error line, no traceback
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "x.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"image": "nope.png", "objects": [{"id": "1", "name": "a", "at": [1, 1]}]}, fh)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(["mark", p])
            code2 = main(["measure", p, os.path.join(tmp, "absent.json")])
        assert code == 2 and code2 == 2 and err.getvalue().count("error:") == 2, err.getvalue()
    print("ok")


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("mark").add_argument("data")
    sp.add_parser("check").add_argument("data", nargs="+")
    s = sp.add_parser("sheet")
    s.add_argument("out")
    s.add_argument("images", nargs="+")
    s.add_argument("--titles", nargs="*")
    s.add_argument("--height", type=int, default=1000)
    m = sp.add_parser("measure")
    m.add_argument("a")
    m.add_argument("b")
    m.add_argument("--tol", type=float, default=15.0, help="size tolerance in percent (default 15)")
    m.add_argument("--ref", help="compare sides against this object only (default: the 2 nearest neighbours)")
    m.add_argument("--pos-tol", type=float, help="position tolerance in unit-dim units, or in %% of width without a unit dim (default 0.5 / 3)")
    m.add_argument("--turn-tol", type=float, default=20.0, help="turn tolerance in degrees (default 20)")
    m.add_argument("--out", help="also write the table to this file")
    sp.add_parser("demo")
    sp.add_parser("selftest")
    a = ap.parse_args(argv)
    if a.cmd == "measure":
        text, bad = measure(a.a, a.b, a.tol, a.ref, a.pos_tol, a.turn_tol)
        print(text)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as fh:
                fh.write(text)
        return 1 if bad else 0
    if a.cmd == "mark":
        mark(a.data)
    elif a.cmd == "check":
        report(*check_many([(os.path.basename(p), load(p)) for p in a.data]))
        print("check ok")
    elif a.cmd == "sheet":
        sheet(a.out, a.images, a.titles, a.height)
    elif a.cmd == "demo":
        demo()
    else:
        selftest()
    return 0


def main(argv=None):
    try:
        return run(argv)
    except Bad as e:
        for m in e.args[0]:
            print("error:", m, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
