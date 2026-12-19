"""Document schema, local file operations and a small editable example."""

from __future__ import annotations

import json
import math
import os
import re
import tempfile
import uuid
from copy import deepcopy
from pathlib import Path


def uid():
    return uuid.uuid4().hex


def classic_design():
    """Only defaults belong here. IDs, content and geometry positions belong to the map."""
    return dict(
        background="#ffffff",
        background_opacity=100,
        palette=None,  # Classic maps share the user's existing favorites.
        text=dict(
            font="Segoe UI", size=14, color="#11121a", bold=False, italic=False, underline=False
        ),
        bubble=dict(
            w=180,
            h=80,
            shape="Ellipse",
            fill="#ffffff",
            opacity=100,
            stroke="#000000",
            weight=2,
            align="Center",
        ),
        link=dict(directed=False, line="Solid", color="#4c5265", weight=2),
    )


def new_map(title="Untitled map", design=None):
    # Copy, so changing or deleting a local template cannot alter a saved map.
    return dict(
        version=1,
        title=title,
        root=None,
        nodes={},
        edges=[],
        design=classic_design() if design is None else deepcopy(design),
    )


def next_label(m):
    used = {n["id"] for n in m["nodes"].values()}
    return next(f"B{i}" for i in range(1, len(used) + 2) if f"B{i}" not in used)


def add(m, x, y, text="", **style):
    k = uid()
    design = m["design"]
    node = dict(
        id=next_label(m), x=x, y=y, **design["bubble"], runs=[dict(text=text, **design["text"])]
    )
    node.update(style)
    m["nodes"][k] = node
    return k


def connect(m, a, b, **style):
    if a == b or a not in m["nodes"] or b not in m["nodes"]:
        return
    if any({e["a"], e["b"]} == {a, b} for e in m["edges"]):
        return
    edge = dict(a=a, b=b, bend=0, label="", **m["design"]["link"])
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


def require(condition):
    if not condition:
        raise ValueError("This map contains invalid or unsupported data.")


def number(x, lo, hi):
    require(type(x) in (int, float) and math.isfinite(x) and lo <= x <= hi)


def color(s):
    require(isinstance(s, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", s))


def validate_bubble(n):
    require(n["shape"] in ("Ellipse", "Rectangle", "Rounded", "Cloud"))
    require(n["align"] in ("Left", "Center", "Right"))
    color(n["fill"])
    color(n["stroke"])
    number(n["weight"], 0, 12)
    number(n["opacity"], 0, 100)
    for t in ("w", "h"):
        number(n[t], 1, 100000)


def validate_link(e):
    require(e["line"] in ("Solid", "Dotted", "Dashed"))
    require(isinstance(e["directed"], bool))
    number(e["weight"], 1, 12)
    color(e["color"])


def validate_design(design):
    # Restrict the fields expanded with ** in add() and connect().
    schema = classic_design()
    require(isinstance(design, dict))
    # Earlier maps and saved templates both had fully opaque backgrounds.
    design.setdefault("background_opacity", 100)
    require(design.keys() == schema.keys())
    for key in ("text", "bubble", "link"):
        require(isinstance(design[key], dict) and design[key].keys() == schema[key].keys())
    validate_bubble(design["bubble"])
    validate_link(design["link"])
    font = design["text"]
    require(isinstance(font["font"], str) and font["font"].strip())
    number(font["size"], 5, 150)
    color(font["color"])
    for key in ("bold", "italic", "underline"):
        require(isinstance(font[key], bool))
    color(design["background"])
    number(design["background_opacity"], 0, 100)
    palette = design["palette"]
    if palette is not None:
        require(isinstance(palette, list) and len(palette) <= 16)
        for value in palette:
            color(value)


def validate(m):
    # Version 1 maps predating templates open with their original defaults.
    validate_design(m.setdefault("design", classic_design()))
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
        validate_bubble(n)
        for t in ("x", "y"):
            number(n[t], -9000000, 9000000)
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
        validate_link(e)
        require(isinstance(e["label"], str))
        number(e["bend"], -50000, 50000)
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


class TemplateStore:
    """Named local designs. Maps keep independent snapshots, never references."""

    CLASSIC = "Classic"

    def __init__(self, path):
        self.path = path
        self.items = {self.CLASSIC: classic_design()}
        self.default = self.CLASSIC
        self.error = None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items = data["templates"]
            for name, design in items.items():
                require(
                    name.strip() and len(name) <= 60 and name.casefold() != self.CLASSIC.casefold()
                )
                validate_design(design)
            require(data["default"] in items or data["default"] == self.CLASSIC)
            self.items.update(items)
            self.default = data["default"]
        except FileNotFoundError:
            pass
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OverflowError,
            RecursionError,
        ):
            self.error = f"Cannot read {path}. Restore or rename that file before saving templates."

    def _write(self, items, default):
        if self.error:
            raise OSError(self.error)
        data = {
            "templates": {k: v for k, v in items.items() if k != self.CLASSIC},
            "default": default,
        }
        atomic(self.path, json.dumps(data, indent=2, allow_nan=False).encode())
        self.items, self.default = items, default

    def save(self, name, design, *, original=None, make_default=False):
        name = name.strip()
        if not name or len(name) > 60:
            raise ValueError("Enter a template name of 1–60 characters.")
        if original == self.CLASSIC or any(
            k != original and k.casefold() == name.casefold() for k in self.items
        ):
            raise ValueError("That name is already in use. Choose a different name.")
        validate_design(design)
        items = self.items.copy()
        if original is not None:
            del items[original]
        items[name] = deepcopy(design)
        default = name if make_default or original == self.default else self.default
        self._write(items, default)

    def set_default(self, name):
        require(name in self.items)
        self._write(self.items, name)

    def delete(self, name):
        require(name != self.CLASSIC and name in self.items)
        items = self.items.copy()
        del items[name]
        self._write(items, self.CLASSIC if name == self.default else self.default)
