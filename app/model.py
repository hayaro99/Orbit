"""Document schema, local file operations and a small editable example."""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
import uuid
from pathlib import Path


def uid():
    return uuid.uuid4().hex


def new_map(title="Untitled map"):
    return dict(version=1, title=title, root=None, nodes={}, edges=[])


def next_label(m):
    used = {n["id"] for n in m["nodes"].values()}
    return next(f"B{i}" for i in range(1, len(used) + 2) if f"B{i}" not in used)


def add(m, x, y, text="", **style):
    k = uid()
    node = dict(
        id=next_label(m),
        x=x,
        y=y,
        w=180,
        h=80,
        shape="Ellipse",
        fill="#ffffff",
        opacity=100,
        stroke="#000000",
        weight=2,
        align="Center",
        runs=[{"text": text}],
    )
    node.update(style)
    m["nodes"][k] = node
    return k


def connect(m, a, b, **style):
    if a == b or a not in m["nodes"] or b not in m["nodes"]:
        return
    if any({e["a"], e["b"]} == {a, b} for e in m["edges"]):
        return
    edge = dict(a=a, b=b, directed=False, line="Solid", color="#4c5265", weight=2, bend=0, label="")
    edge.update(style)
    m["edges"].append(edge)
    return edge


def plain(node):
    return "".join(r["text"] for r in node["runs"])


def remove(m, keys):
    for k in keys:
        m["nodes"].pop(k, None)
    if m["root"] in keys:
        m["root"] = None
    m["edges"] = [e for e in m["edges"] if e["a"] not in keys and e["b"] not in keys]


def valid_label(m, k, label):
    return bool(
        label
        and len(label) <= 48
        and "," not in label
        and all(v["id"] != label for j, v in m["nodes"].items() if j != k)
    )


def validate(m):
    def require(condition):
        if not condition:
            raise ValueError("This map contains invalid or unsupported data.")

    def number(x, lo, hi):
        require(type(x) in (int, float) and math.isfinite(x) and lo <= x <= hi)

    def color(s):
        require(re.fullmatch(r"#[a-fA-F0-9]{6}", s))

    require(m["version"] == 1 and isinstance(m["title"], str))
    ns = m["nodes"]
    require(isinstance(ns, dict) and len(ns) <= 3000)
    require(m["root"] is None or m["root"] in ns)
    labels = set()
    for k, n in ns.items():
        require(
            isinstance(k, str)
            and k
            and isinstance(n["id"], str)
            and n["id"]
            and n["id"] not in labels
            and len(n["id"]) <= 48
            and "," not in n["id"]
        )
        labels.add(n["id"])
        require(n["shape"] in ("Ellipse", "Rectangle", "Rounded", "Cloud"))
        require(n["align"] in ("Left", "Center", "Right"))
        color(n["fill"])
        color(n["stroke"])
        number(n["weight"], 0, 12)
        number(n["opacity"], 0, 100)
        for t in ("x", "y"):
            number(n[t], -9000000, 9000000)
        for t in ("w", "h"):
            number(n[t], 1, 100000)
        require(isinstance(n["runs"], list) and len(n["runs"]) <= 50000)
        for r in n["runs"]:
            require(isinstance(r["text"], str) and isinstance(r.get("font", ""), str))
            number(r.get("size", 14), 5, 150)
            color(r.get("color", "#000000"))
    seen = set()
    require(isinstance(m["edges"], list))
    for e in m["edges"]:
        pair = frozenset([e["a"], e["b"]])
        require(len(pair) == 2 and pair.issubset(ns) and pair not in seen)
        seen.add(pair)
        require(e["line"] in ("Solid", "Dotted", "Dashed") and isinstance(e["label"], str))
        require(isinstance(e["directed"], bool))
        number(e["weight"], 1, 12)
        number(e["bend"], -50000, 50000)
        color(e["color"])
    return m


def load(path):
    if path.stat().st_size > 16_000_000:
        raise ValueError("Map exceeds the 16 MB safety limit.")
    try:
        return validate(json.loads(path.read_text(encoding="utf-8")))
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as err:
        raise ValueError("Cannot open this file as an Orbit mind map.") from err


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path, m, backup=True):
    data = json.dumps(validate(m), ensure_ascii=False, indent=2, allow_nan=False).encode()
    if len(data) > 16_000_000:
        raise ValueError("Map exceeds 16 MB. Shorten text or split the map.")
    if backup and path.exists():
        atomic(path.with_suffix(".mindmap.bak"), path.read_bytes())
    atomic(path, data)


def safe_name(title):
    stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", title).strip(" .")[:80].strip(" .") or "Map"
    if stem.split(".")[0].upper() in ["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"] + [
        s + str(i) for i in range(10) for s in ("COM", "LPT")
    ]:
        stem = "_" + stem
    return stem


def free_path(folder, title):
    stem = safe_name(title)
    p = folder / (stem + ".mindmap")
    i = 2
    while p.exists() or p.with_suffix(".mindmap.bak").exists():
        p = folder / f"{stem} ({i}).mindmap"
        i += 1
    return p


def example():
    m = new_map("A map of topology")

    def topic(x, y, name, fill, ink, w=180, h=70, size=14, shape="Rounded"):
        return add(
            m,
            x,
            y,
            shape=shape,
            fill=fill,
            stroke=ink,
            weight=1.6,
            w=w,
            h=h,
            runs=[dict(text=name, size=size, bold=True, color=ink)],
        )

    c = topic(0, 0, "Topology", "#6351ca", "#ffffff", 221, 108, 21, "Ellipse")
    m["root"] = c
    m["nodes"][c].update(stroke="#5041b2", weight=2.5)
    branches = [
        (
            -280,
            -147,
            "Algebraic",
            "#eeeaff",
            "#6652c4",
            [
                (-500, -243, "Homology\n$H_n(X;\\mathbb{Q})$"),
                (-510, -73, "Homotopy\n$\\pi_n(X,x_0)$"),
            ],
        ),
        (
            280,
            -147,
            "Geometric",
            "#def6ef",
            "#147b69",
            [(510, -236, "Knots"), (510, -72, "Manifolds")],
        ),
        (
            -280,
            147,
            "Point-set",
            "#fff1d7",
            "#aa641b",
            [(-510, 75, "Compactness"), (-510, 235, "Continuity")],
        ),
        (
            280,
            147,
            "Differential",
            "#fce6ed",
            "#b24f73",
            [(510, 75, "Transversality"), (510, 235, "Morse theory")],
        ),
    ]
    for x, y, t, bg, fg, items in branches:
        a = topic(x, y, t, bg, fg, 187, 78, 15)
        connect(m, c, a, color=fg, weight=2.8, bend=24 * (1 if x * y > 0 else -1))
        for xx, yy, text in items:
            b = add(
                m,
                xx,
                yy,
                text,
                w=183,
                h=94 if "\n" in text else 65,
                shape="Rounded",
                stroke=fg,
                weight=1.4,
                runs=[dict(text=text, color="#333449", size=13)],
            )
            connect(m, a, b, color=fg, bend=(12 if yy < y else -12) * (1 if x > 0 else -1))
    return m
