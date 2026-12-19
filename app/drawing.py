"""Shared editing, thumbnail and export renderer. Coordinates use logical pixels."""

import re
from functools import lru_cache
from math import cos, hypot, pi, sin

from model import plain
from PySide6.QtCore import QByteArray, QMarginsF, QSize, QSizeF, Qt
from PySide6.QtCore import QPointF as P
from PySide6.QtCore import QRectF as R
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPdfWriter,
    QPen,
    QPolygonF,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextImageFormat,
    QTextOption,
)
from PySide6.QtSvg import QSvgGenerator, QSvgRenderer

ACCENT = "#6655d8"
FONT = "Segoe UI"
ALIGN = {"Left": Qt.AlignLeft, "Right": Qt.AlignRight, "Center": Qt.AlignHCenter}
MATH = re.compile(r"(?<!\\)\$\$(.+?)\$\$|(?<!\\)\$([^$\n]+?)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]", re.S)


def fmt(r):
    f = QTextCharFormat()
    f.setFontFamilies([r.get("font", FONT)])
    f.setFontPointSize(float(r.get("size", 14)))
    f.setFontWeight(QFont.Bold if r.get("bold") else QFont.Normal)
    f.setFontItalic(bool(r.get("italic")))
    f.setFontUnderline(bool(r.get("underline")))
    f.setForeground(QColor(r.get("color", "#11121a")))
    return f


def runs(doc):
    result = []
    b = doc.begin()
    while b.isValid():
        if result:
            result[-1]["text"] += "\n"
        it = b.begin()
        if it.atEnd() and not result:
            result.append(dict(text=""))
        while not it.atEnd():
            frag = it.fragment()
            f = frag.charFormat()
            result.append(
                dict(
                    text=frag.text(),
                    size=max(5, min(150, f.fontPointSize() or 14)),
                    font=(f.fontFamilies() or [FONT])[0],
                    bold=f.fontWeight() >= 600,
                    italic=f.fontItalic(),
                    underline=f.fontUnderline(),
                    color=f.foreground().color().name(),
                )
            )
            it += 1
        b = b.next()
    return result or [dict(text="")]


@lru_cache(maxsize=240)
def equation(source, size, color, inline):
    # No shell, external files, TeX executables or remote resources are used.
    if len(source) > 1800:
        return None
    try:
        import ziamath

        ziamath.config.svg2 = False
        svg = ziamath.Latex(source, size=size * 1.38, color=color, inline=inline, margin=2).svg()
        render = QSvgRenderer(QByteArray(svg.encode()))
        if not render.isValid():
            return None
        rect = render.viewBoxF()
        w, h = rect.width(), rect.height()
        if not 0 < w < 6000 or not 0 < h < 2000:
            return None
        scale = min(4, 7000 / w, 3500 / h)
        img = QImage(
            max(1, round(w * scale)), max(1, round(h * scale)), QImage.Format_ARGB32_Premultiplied
        )
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        render.render(p, R(img.rect()))
        p.end()
        return img, w, h
    except Exception:
        return None


def set_align(doc, alignment):
    c = QTextCursor(doc)
    c.select(QTextCursor.Document)
    f = QTextBlockFormat()
    f.setAlignment(ALIGN[alignment])
    c.mergeBlockFormat(f)


def populate(doc, n, preview=False):
    doc.clear()
    doc.setDefaultFont(QFont(FONT, 14))
    doc.setDocumentMargin(0)
    option = doc.defaultTextOption()
    option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    doc.setDefaultTextOption(option)
    c = QTextCursor(doc)
    c.setCharFormat(fmt(n["runs"][0] if n["runs"] else {}))
    for r in n["runs"]:
        c.insertText(r["text"], fmt(r))
    widest = 0
    if preview:
        text = plain(n)
        for i, m in reversed(list(enumerate(MATH.finditer(text)))):
            # Qt counts UTF-16 code units.
            start = len(text[: m.start()].encode("utf-16-le")) // 2
            end = start + len(m[0].encode("utf-16-le")) // 2
            c.setPosition(start)
            c.setPosition(end, QTextCursor.KeepAnchor)
            style = c.charFormat()
            src = next(x for x in m.groups() if x)
            image = equation(
                src,
                style.fontPointSize() or 14,
                style.foreground().color().name(),
                bool(m[2] or m[3]),
            )
            if image:
                img, w, h = image
                key = f"eq{i}"
                from PySide6.QtCore import QUrl

                doc.addResource(QTextDocument.ImageResource, QUrl(key), img)
                f = QTextImageFormat()
                f.setName(key)
                f.setWidth(w)
                f.setHeight(h)
                f.setVerticalAlignment(QTextCharFormat.AlignMiddle)
                c.insertImage(f)
                widest = max(widest, w)
    set_align(doc, n["align"])
    return widest


def center(n):
    return P(n["x"], n["y"])


def box(n):
    return R(n["x"] - n["w"] / 2, n["y"] - n["h"] / 2, n["w"], n["h"])


def shape(n):
    path = QPainterPath()
    b = box(n)
    if n["shape"] == "Ellipse":
        path.addEllipse(b)
    elif n["shape"] == "Rectangle":
        path.addRect(b)
    elif n["shape"] == "Rounded":
        path.addRoundedRect(b, min(18, b.width() / 4), min(18, b.height() / 4))
    else:
        # Smooth scallops, normalized to the exact requested bounding box.
        def at(i):
            t = 2 * pi * i / 144
            s = 1 - 0.065 * (1 - cos(12 * t))
            return center(n) + P(b.width() * 0.5 * cos(t) * s, b.height() * 0.5 * sin(t) * s)

        path.moveTo(at(0))
        for i in range(1, 145):
            path.lineTo(at(i))
        path.closeSubpath()
    return path


def inner(n):
    return {"Ellipse": (0.774, 0.60), "Cloud": (0.677, 0.516)}.get(n["shape"], (0.96, 0.95))


class Labels:
    def __init__(self):
        self.cache = {}

    def update(self, k, n):
        doc = QTextDocument()
        widest = populate(doc, n, True)
        doc.setTextWidth(-1)
        natural = doc.idealWidth()
        fx, fy = inner(n)
        pad = 12 + n["weight"]
        # Grow for long text, then wrap. Never shrink a user's previous size.
        preferred = 0 if n.get("wrap") else min(320, natural + 1)
        n["w"] = max(n["w"], 52, (max(widest + 1, preferred) + pad) / fx)
        doc.setTextWidth(n["w"] * fx - pad)
        n["h"] = max(n["h"], 36, (doc.size().height() + pad) / fy)
        self.cache[k] = doc
        return doc

    def refresh(self, m):
        self.cache.clear()
        for k, n in m["nodes"].items():
            self.update(k, n)


def line_geometry(a, b, bend, pa=None, pb=None):
    """Clip the quadratic Bézier to both outlines, preserving tangent directions."""
    u, v = center(a), center(b)
    delta = v - u
    length = max(1, hypot(delta.x(), delta.y()))
    normal = P(-delta.y(), delta.x()) / length
    mid = (u + v) / 2 + normal * bend
    control = (u + v) / 2 + normal * 2 * bend

    def at(t):
        return u * ((1 - t) ** 2) + control * (2 * t * (1 - t)) + v * (t * t)

    def clip(path, lo, hi):
        for _ in range(13):
            t = (lo + hi) / 2
            if path.contains(at(t)):
                lo = t
            else:
                hi = t
        return hi

    s = clip(pa or shape(a), 0, 1)
    t = clip(pb or shape(b), 1, 0)
    start, end = at(s), at(t)
    ctl = start + ((control - u) * (1 - s) + (v - control) * s) * (t - s)
    path = QPainterPath(start)
    if s < t:
        path.quadTo(ctl, end)
    return path, mid, ctl, end


def label_box(e, mid):
    font = QFont(FONT, 11)
    metrics = QFontMetricsF(font)
    w = metrics.horizontalAdvance(e["label"]) + 16
    h = metrics.height() + 6
    return R(mid.x() - w / 2, mid.y() - h / 2, w, h)


def extent(m):
    bounds = R()
    ns = m["nodes"]
    for n in ns.values():
        bounds = bounds.united(box(n))
    for e in m["edges"]:
        path, mid, *_ = line_geometry(ns[e["a"]], ns[e["b"]], e["bend"])
        bounds = bounds.united(path.boundingRect())
        if e["label"]:
            bounds = bounds.united(label_box(e, mid))
    return bounds.adjusted(-38, -38, 38, 38)


def background_color(m, preview_opacity=None):
    design = m["design"]
    color = QColor(design["background"])
    percent = design["background_opacity"] if preview_opacity is None else preview_opacity
    color.setAlphaF(percent / 100)
    return color


@lru_cache(maxsize=1)
def _checkerboard():
    tile = QImage(20, 20, QImage.Format_RGB32)
    tile.fill(Qt.white)
    with QPainter(tile) as painter:
        light = QColor("#ebedf3")
        painter.fillRect(0, 0, 10, 10, light)
        painter.fillRect(10, 10, 10, 10, light)
    return QBrush(tile)


def paint_preview_background(p, rect, color):
    # The grid belongs only to the editor, template preview and library.
    if color.alpha() < 255:
        p.fillRect(rect, _checkerboard())
    p.fillRect(rect, color)


def _paint_link(p, path, pen, arrow, label_rect):
    """Leave a gap for the label without painting over a transparent background."""
    if label_rect is not None:
        gap = QPainterPath()
        gap.addRoundedRect(label_rect, 6, 6)
        if isinstance(p.device(), QSvgGenerator):
            # Qt's SVG writer ignores clip paths. Only expand dashes for SVG export.
            stroke = QPainterPathStroker(pen).createStroke(path)
            p.fillPath(stroke.subtracted(gap), pen.color())
            p.fillPath(arrow.subtracted(gap), pen.color())
            return
        # The outer rectangle and the inner rounded rectangle form an odd-even clip.
        bounds = path.controlPointRect().united(arrow.boundingRect()).united(label_rect)
        pad = pen.widthF() + 1
        gap.addRect(bounds.adjusted(-pad, -pad, pad, pad))
        p.save()
        p.setClipPath(gap, Qt.IntersectClip)
    p.strokePath(path, pen)
    p.fillPath(arrow, pen.color())
    if label_rect is not None:
        p.restore()


def paint_map(p, m, labels, editing=None, selected=None):
    p.save()
    p.setRenderHints(
        QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform
    )
    ns = m["nodes"]
    paths = {k: shape(n) for k, n in ns.items()}
    for e in m["edges"]:
        a, b = e["a"], e["b"]
        path, mid, ctl, end = line_geometry(ns[a], ns[b], e["bend"], paths[a], paths[b])
        if path.isEmpty():
            continue
        color = QColor(ACCENT if selected is e else e["color"])
        pen = QPen(color, e["weight"] + (1 if selected is e else 0))
        pen.setCapStyle(Qt.RoundCap)
        if e["line"] == "Dotted":
            pen.setDashPattern([0.35, 2.4])
        elif e["line"] == "Dashed":
            pen.setDashPattern([4, 3])
        bnd = label_box(e, mid) if e["label"] else None
        arrow = QPainterPath()
        if e["directed"]:
            d = end - ctl
            d /= max(0.001, hypot(d.x(), d.y()))
            v = P(-d.y(), d.x())
            length = 9 + 2 * e["weight"]
            base = end - d * length
            arrow.addPolygon(QPolygonF([end, base + v * length * 0.42, base - v * length * 0.42]))
            arrow.closeSubpath()
        _paint_link(p, path, pen, arrow, bnd)
        if bnd is not None:
            p.setFont(QFont(FONT, 11))
            p.setPen(color)
            p.drawText(bnd, Qt.AlignCenter, e["label"])
    for k, n in ns.items():
        fill = QColor(n["fill"])
        fill.setAlphaF(n["opacity"] / 100)
        p.setBrush(fill)
        pen = QPen(QColor(n["stroke"]), n["weight"])
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen if n["weight"] else Qt.NoPen)
        p.drawPath(paths[k])
        if k != editing:
            doc = labels.cache[k]
            p.save()
            p.translate(center(n) - P(doc.textWidth() / 2, doc.size().height() / 2))
            doc.drawContents(p)
            p.restore()
    p.restore()


def thumbnail(m, size, labels=None):
    if labels is None:
        labels = Labels()
        labels.refresh(m)
    image = QImage(size, QImage.Format_ARGB32_Premultiplied)
    b = extent(m)
    p = QPainter(image)
    try:
        paint_preview_background(p, image.rect(), background_color(m))
        p.translate(size.width() / 2, size.height() / 2)
        p.scale(*(2 * [min(size.width() / b.width(), size.height() / b.height(), 2.4)]))
        p.translate(-b.center())
        paint_map(p, m, labels)
    finally:
        p.end()
    return image


def export_map(m, labels, path, kind):
    b = extent(m)
    size = QSize(round(b.width()), round(b.height()))
    background = background_color(m)
    if kind == "PNG":
        scale = min(2, 12000 / max(b.width(), b.height()), (48e6 / (b.width() * b.height())) ** 0.5)
        device = QImage(
            max(1, round(b.width() * scale)),
            max(1, round(b.height() * scale)),
            QImage.Format_ARGB32,
        )
        device.fill(background)
    elif kind == "SVG":
        device = QSvgGenerator()
        device.setFileName(str(path))
        device.setSize(size)
        device.setViewBox(R(0, 0, b.width(), b.height()))
        device.setResolution(96)
        scale = 1
    else:
        device = QPdfWriter(str(path))
        device.setResolution(144)
        page_scale = min(0.75, 14000 / max(b.width(), b.height()))
        device.setPageSize(
            QPageSize(QSizeF(b.width() * page_scale, b.height() * page_scale), QPageSize.Point)
        )
        device.setPageMargins(QMarginsF(0, 0, 0, 0), QPageLayout.Point)
        scale = min(device.width() / b.width(), device.height() / b.height())
    p = QPainter(device)
    if not p.isActive():
        raise OSError("Cannot write to the selected file.")
    try:
        p.scale(scale, scale)
        p.translate(-b.topLeft())
        if kind != "PNG" and background.alpha():
            p.fillRect(b, background)
        paint_map(p, m, labels)
    finally:
        p.end()
    if kind == "PNG" and not device.save(str(path), "PNG"):
        raise OSError("Could not write the image.")
    del device
    if not path.exists() or path.stat().st_size == 0:
        raise OSError("Export failed. Try another location.")
