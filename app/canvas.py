"""Pointer state machine and inline editing, in scene coordinates."""

from copy import deepcopy
from math import hypot

import model
from drawing import (
    ACCENT,
    Labels,
    background_color,
    box,
    center,
    extent,
    fmt,
    inner,
    label_box,
    line_geometry,
    paint_map,
    paint_preview_background,
    populate,
    runs,
    shape,
)
from PySide6.QtCore import QPointF as P
from PySide6.QtCore import QRectF as R
from PySide6.QtCore import QEasingCurve, Qt, Signal, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPathStroker,
    QPen,
    QTextCursor,
    QTransform,
    qGray,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
)


class Inline(QGraphicsTextItem):
    def __init__(self, canvas):
        super().__init__()
        self.canvas = canvas
        self.setTextInteractionFlags(Qt.TextEditorInteraction)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.canvas.finish(True)
        elif ev.key() in (Qt.Key_Return, Qt.Key_Enter) and not ev.modifiers() & Qt.ShiftModifier:
            self.canvas.finish()
        elif ev.key() == Qt.Key_V and ev.modifiers() & Qt.ControlModifier:
            self.textCursor().insertText(QApplication.clipboard().text())
        else:
            super().keyPressEvent(ev)

    def paint(self, p, opt, widget):
        from PySide6.QtWidgets import QStyle

        opt.state &= ~QStyle.State_HasFocus
        super().paint(p, opt, widget)


class Canvas(QGraphicsView):
    viewChanged = Signal()

    def __init__(self, host, m):
        super().__init__(host)
        self.setScene(QGraphicsScene(self))
        self.setSceneRect(-(10**7), -(10**7), 2 * 10**7, 2 * 10**7)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setAcceptDrops(False)
        self.setMouseTracking(True)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.host = host
        self.m = m
        self.preview_opacity = None
        self.labels = Labels()
        self.labels.refresh(m)
        self.sel = set()
        self.edge = None
        self.action = None
        self.edit = None
        self.item = Inline(self)
        self.scene().addItem(self.item)
        self.item.hide()
        self.item.document().contentsChanged.connect(self.typed)
        self.space = False
        self.clip = None
        self.centerOn(0, 0)
        self.preview = None
        self.motion = QVariantAnimation(self)
        self.motion.setDuration(560)
        self.motion.setStartValue(0.0)
        self.motion.setEndValue(1.0)
        curve = QEasingCurve(QEasingCurve.OutBack)
        curve.setOvershoot(0.75)
        self.motion.setEasingCurve(curve)
        self.motion.valueChanged.connect(self.layout_frame)
        self.motion.finished.connect(self.stop_motion)

    def animate_layout(self, before, old_view):
        # The real map already holds the final layout. Animate a drawing copy.
        if not self.ns:
            return
        inverse, _ = self.viewportTransform().inverted()
        self.starts = {
            k: inverse.map(old_view.map(center(n))) for k, n in before["nodes"].items()
        }
        self.bends = [e["bend"] * old_view.m11() / self.zoom for e in before["edges"]]
        self.preview = before
        self.layout_frame(0.0)
        self.motion.start()

    def layout_frame(self, t):
        if self.preview is None:
            return
        for k, n in self.preview["nodes"].items():
            end = center(self.ns[k])
            pos = end + (self.starts[k] - end) * (1 - t)
            n.update(x=pos.x(), y=pos.y())
        for edge, bend in zip(self.preview["edges"], self.bends):
            edge["bend"] = bend * max(0, 1 - t)
        self.viewport().update()

    def stop_motion(self):
        if self.preview is not None:
            self.motion.stop()
            self.preview = None
            self.viewport().update()

    @property
    def ns(self):
        return self.m["nodes"]

    @property
    def zoom(self):
        return self.transform().m11()

    def scale_at(self, value, pixel=None):
        self.stop_motion()
        value = max(0.002, min(value, 6))
        if pixel is None:
            pixel = self.viewport().rect().center()
        before = self.mapToScene(pixel)
        self.setTransform(QTransform.fromScale(value, value))
        after = self.mapToScene(pixel)
        self.centerOn(self.mapToScene(self.viewport().rect().center()) + before - after)
        self.viewChanged.emit()

    def fit(self):
        b = extent(self.m)
        v = self.viewport()
        self.scale_at(
            min(1.3, max(1, v.width() - 64) / b.width(), max(1, v.height() - 100) / b.height())
            if self.ns
            else 1
        )
        self.centerOn(b.center() if self.ns else P())
        self.viewChanged.emit()

    def wheelEvent(self, ev):
        self.scale_at(self.zoom * 1.16 ** (ev.angleDelta().y() / 120), ev.position().toPoint())
        ev.accept()

    def handles(self):
        if len(self.sel) != 1 or self.edit:
            return []
        r = box(self.ns[next(iter(self.sel))]).adjusted(
            -4 / self.zoom, -4 / self.zoom, 4 / self.zoom, 4 / self.zoom
        )
        return [
            (P(r.center().x() + dx * r.width() / 2, r.center().y() + dy * r.height() / 2), dx, dy)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if dx or dy
        ]

    def near_handle(self, pt):
        for pos, dx, dy in self.handles():
            if (pos - pt).manhattanLength() * self.zoom < 10:
                return dx, dy

    def node_at(self, pt):
        return next((k for k in reversed(self.ns) if shape(self.ns[k]).contains(pt)), None)

    def geometry_for(self, e):
        return line_geometry(self.ns[e["a"]], self.ns[e["b"]], e["bend"])

    def edge_at(self, pt):
        stroker = QPainterPathStroker()
        stroker.setWidth(13 / self.zoom)
        for e in reversed(self.m["edges"]):
            path, mid, *_ = self.geometry_for(e)
            if (e["label"] and label_box(e, mid).contains(pt)) or stroker.createStroke(
                path
            ).contains(pt):
                return e

    def bend_handle(self):
        e = self.edge
        if e is not None:
            mid = self.geometry_for(e)[1]
            return (
                mid
                if not e["label"]
                else mid - P(0, label_box(e, mid).height() / 2 + 8 / self.zoom)
            )

    def near_bend(self, pt):
        return (
            self.edge is not None and (self.bend_handle() - pt).manhattanLength() * self.zoom < 14
        )

    def drawBackground(self, p, rect):
        if not hasattr(self, "labels"):
            return
        background = background_color(self.m, self.preview_opacity)
        p.save()
        p.resetTransform()
        paint_preview_background(p, self.viewport().rect(), background)
        p.restore()
        paint_map(p, self.preview or self.m, self.labels, self.edit, self.edge)
        if not self.ns:
            p.save()
            brightness = 245 + (qGray(background.rgb()) - 245) * background.alphaF()
            p.setPen(QColor("#24263c" if brightness >= 135 else "#ffffff"))
            p.setFont(QFont("Segoe UI", 12))
            p.drawText(rect, Qt.AlignCenter, "Right-click to add your first bubble")
            p.restore()

    def drawForeground(self, p, rect):
        p.save()
        z = self.zoom

        def pen(color=ACCENT, w=1.4):
            return QPen(QColor(color), w / z)

        p.setPen(pen())
        p.setBrush(Qt.NoBrush)
        for k in self.sel:
            pad = 4 / z
            p.drawRoundedRect(box(self.ns[k]).adjusted(-pad, -pad, pad, pad), 5 / z, 5 / z)
        p.setBrush(Qt.white)
        for pos, dx, dy in self.handles():
            p.drawRoundedRect(R(pos.x() - 4 / z, pos.y() - 4 / z, 8 / z, 8 / z), 2 / z, 2 / z)
        if self.edge is not None:
            p.setPen(pen("#ffffff", 2))
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(self.bend_handle(), 6 / z, 6 / z)
        if self.action == "link":
            target = self.node_at(self.tip)
            p.setPen(pen(ACCENT, 2.4))
            p.setBrush(Qt.NoBrush)
            if target and target != self.origin:
                p.drawPath(shape(self.ns[target]))
            p.setPen(QPen(QColor(ACCENT), 2 / z, Qt.DashLine))
            p.drawLine(center(self.ns[self.origin]), self.tip)
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(self.tip, 4 / z, 4 / z)
        if self.action == "marquee":
            p.setPen(pen())
            p.setBrush(QColor(104, 89, 220, 25))
            p.drawRect(R(self.start, self.tip).normalized())
        p.restore()

    def start_edit(self, k, created=False):
        self.finish()
        self.host.dismiss()
        self.select({k})
        self.old = deepcopy(self.ns[k]) if not created else None
        self.item.setTextWidth(-1)
        self.item.document().setUndoRedoEnabled(False)
        populate(self.item.document(), self.ns[k])
        self.item.document().setUndoRedoEnabled(True)
        self.edit = k
        self.position_text()
        self.item.show()
        self.setFocus()
        self.item.setFocus()
        c = self.item.textCursor()
        c.movePosition(QTextCursor.End)
        if not model.plain(self.ns[k]):
            c.setCharFormat(fmt(self.ns[k]["runs"][0] if self.ns[k]["runs"] else {}))
        self.item.setTextCursor(c)
        self.viewport().update()

    def position_text(self):
        n = self.ns[self.edit]
        w = n["w"] * inner(n)[0] - 12 - n["weight"]
        if abs(self.item.textWidth() - w) > 0.01:
            self.item.setTextWidth(w)
        r = self.item.boundingRect()
        self.item.setPos(center(n) - r.center())

    def typed(self):
        if self.edit and not getattr(self, "typing", False):
            self.typing = True
            try:
                n = self.ns[self.edit]
                n["runs"] = runs(self.item.document())
                self.labels.update(self.edit, n)
                self.position_text()
                self.host.pending()
                self.viewport().update()
            finally:
                self.typing = False

    def finish(self, cancel=False):
        if self.edit is None:
            return
        k = self.edit
        self.edit = None
        self.item.clearFocus()
        self.item.hide()
        if cancel:
            if self.old is None:
                model.remove(self.m, {k})
                self.labels.cache.pop(k, None)
                self.sel.clear()
            else:
                self.ns[k] = self.old
                self.labels.update(k, self.ns[k])
            # An earlier autosave may have captured the provisional text.
            self.host.pending()
        self.host.changed()
        self.viewport().update()

    def select(self, keys=None, edge=None):
        self.stop_motion()
        self.sel = set(keys or [])
        self.edge = edge
        self.viewport().update()
        self.viewChanged.emit()

    def abort_drag(self):
        self.stop_motion()
        if self.action in ("move", "resize", "bend"):
            if self.action == "move":
                for k, pos in self.bases.items():
                    self.ns[k].update(x=pos.x(), y=pos.y())
            elif self.action == "resize":
                n = self.ns[self.key]
                if self.prior_wrap is None:
                    n.pop("wrap", None)
                else:
                    n["wrap"] = self.prior_wrap
                n.update(
                    x=self.base.x() + self.base.width() / 2,
                    y=self.base.y() + self.base.height() / 2,
                    w=self.base.width(),
                    h=self.base.height(),
                )
                self.labels.update(self.key, n)
            elif self.edge:
                self.edge["bend"] = self.orig_bend
            self.host.sync()
        self.action = None
        self.viewport().update()
        self.viewChanged.emit()

    def contextMenuEvent(self, ev):
        # The right-button press already handled this gesture.
        ev.accept()

    def mousePressEvent(self, ev):
        self.stop_motion()
        pixel = ev.position().toPoint()
        pt = self.mapToScene(pixel)
        if ev.button() == Qt.MiddleButton or (self.space and ev.button() == Qt.LeftButton):
            self.action = "pan"
            self.pan_base = self.mapToScene(self.viewport().rect().center()) + P(1, 1) / self.zoom
            self.start_px = pixel
            self.viewport().setCursor(Qt.ClosedHandCursor)
            return
        if (
            self.edit
            and ev.button() == Qt.LeftButton
            and self.item.sceneBoundingRect().contains(pt)
        ):
            super().mousePressEvent(ev)
            return
        self.finish()
        self.setFocus()
        if self.action == "link" and ev.button() == Qt.LeftButton:
            self.tip = pt
            return
        if ev.button() == Qt.RightButton:
            self.abort_drag()
            key = self.node_at(pt)
            edge = None if key else self.edge_at(pt)
            if key is not None or edge is not None:
                self.select({key} if key else None, edge)
                self.host.inspect(key, edge)
            else:
                self.host.dismiss()
                self.host.layout().activate()
                pt = self.mapToScene(pixel)
                k = model.add(self.m, pt.x(), pt.y())
                self.labels.update(k, self.ns[k])
                self.start_edit(k, True)
                self.host.pending()
            return
        if ev.button() != Qt.LeftButton:
            return
        self.start = pt
        self.tip = pt
        self.start_px = pixel
        handle = self.near_handle(pt)
        if handle:
            self.action = "resize"
            self.key = next(iter(self.sel))
            self.base = box(self.ns[self.key])
            self.prior_wrap = self.ns[self.key].get("wrap")
            self.handle = handle
            return
        if self.near_bend(pt):
            self.action = "bend"
            self.orig_bend = self.edge["bend"]
            return
        k = self.node_at(pt)
        multi = bool(ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier))
        if k:
            if multi:
                self.host.dismiss()
                self.select(self.sel ^ {k})
            elif k not in self.sel:
                self.select({k})
                if self.host.panel.isVisible():
                    self.host.inspect(k, None)
            if k in self.sel:
                self.bases = {u: center(self.ns[u]) for u in self.sel}
                self.action = "move"
        else:
            e = self.edge_at(pt)
            if e is not None:
                self.select(edge=e)
                if self.host.panel.isVisible():
                    self.host.inspect(None, e)
            elif multi:
                self.extra = self.sel.copy()
                self.action = "marquee"
            else:
                # A click clears the selection. Only a deliberate drag moves the view.
                self.action = "blank"
                self.pan_base = self.mapToScene(self.viewport().rect().center()) + P(1, 1) / self.zoom

    def mouseDoubleClickEvent(self, ev):
        pt = self.mapToScene(ev.position().toPoint())
        if self.edit and self.item.sceneBoundingRect().contains(pt):
            super().mouseDoubleClickEvent(ev)
            return
        self.finish()
        k = self.node_at(pt)
        if ev.button() == Qt.LeftButton and k:
            self.action = "link"
            self.origin = k
            self.tip = pt
            self.select({k})
            self.viewport().setCursor(Qt.CrossCursor)

    def mouseMoveEvent(self, ev):
        pixel = ev.position().toPoint()
        pt = self.mapToScene(pixel)
        self.tip = pt
        self.host.pointer(pt)
        if self.action == "blank":
            if (pixel - self.start_px).manhattanLength() < QApplication.startDragDistance():
                return
            self.action = "pan"
            self.viewport().setCursor(Qt.ClosedHandCursor)
        if self.action == "pan":
            self.centerOn(self.pan_base - P(pixel - self.start_px) / self.zoom)
        elif self.action == "link":
            self.viewport().setCursor(Qt.CrossCursor)
        elif self.action == "move":
            delta = pt - self.start
            for k, base in self.bases.items():
                self.ns[k].update(x=base.x() + delta.x(), y=base.y() + delta.y())
        elif self.action == "resize":
            dx, dy = self.handle
            delta = pt - self.start
            b = self.base
            n = self.ns[self.key]
            if dx:
                n["wrap"] = True
            n.update(w=max(52, b.width() + dx * delta.x()), h=max(36, b.height() + dy * delta.y()))
            self.labels.update(self.key, n)
            n.update(
                x=b.center().x() + dx * (n["w"] - b.width()) / 2,
                y=b.center().y() + dy * (n["h"] - b.height()) / 2,
            )
        elif self.action == "bend":
            d = center(self.ns[self.edge["b"]]) - center(self.ns[self.edge["a"]])
            v = pt - self.start
            shift = (v.y() * d.x() - v.x() * d.y()) / max(1, hypot(d.x(), d.y()))
            self.edge["bend"] = max(-50000, min(50000, self.orig_bend + shift))
        elif self.action == "marquee":
            r = R(self.start, pt).normalized()
            self.select(self.extra | {k for k, n in self.ns.items() if r.intersects(box(n))})
        else:
            if self.edit:
                super().mouseMoveEvent(ev)
                return
            h = self.near_handle(pt)
            cur = Qt.ArrowCursor
            if self.space:
                cur = Qt.OpenHandCursor
            elif h:
                x, y = h
                cur = (
                    Qt.SizeVerCursor
                    if x == 0
                    else Qt.SizeHorCursor
                    if y == 0
                    else (Qt.SizeFDiagCursor if x == y else Qt.SizeBDiagCursor)
                )
            elif self.near_bend(pt) or self.node_at(pt):
                cur = Qt.SizeAllCursor
            self.viewport().setCursor(cur)
            return
        self.viewport().update()

    def mouseReleaseEvent(self, ev):
        pt = self.mapToScene(ev.position().toPoint())
        action = self.action
        self.action = None
        if action == "pan":
            self.viewport().unsetCursor()
        elif action == "link":
            k = self.node_at(pt)
            if k == self.origin:
                self.action = "link"
                self.viewChanged.emit()
                return
            self.viewport().unsetCursor()
            e = model.connect(self.m, self.origin, k)
            if e:
                self.select(edge=e)
                if self.host.panel.isVisible():
                    self.host.inspect(None, e)
                self.host.changed()
            elif k:
                self.host.notice("These bubbles are already connected.")
            else:
                self.select()
                self.host.dismiss()
        elif action == "blank":
            self.select()
            self.host.dismiss()
        elif action in ("move", "resize", "bend"):
            self.host.sync()
            self.host.changed()
        elif action == "marquee":
            self.host.dismiss()
        elif self.edit and ev.button() == Qt.LeftButton:
            super().mouseReleaseEvent(ev)
        self.viewport().update()
        self.viewChanged.emit()

    def delete(self):
        self.finish()
        self.host.dismiss()
        if self.edge is not None:
            self.m["edges"].remove(self.edge)
        for k in self.sel:
            self.labels.cache.pop(k, None)
        model.remove(self.m, self.sel)
        self.select()
        self.host.changed()

    def copy_nodes(self):
        if not self.sel:
            return
        self.clip = deepcopy(
            (
                {k: self.ns[k] for k in self.ns if k in self.sel},
                [e for e in self.m["edges"] if {e["a"], e["b"]} <= self.sel],
            )
        )
        self.offset = 0

    def paste_nodes(self):
        if not self.clip:
            return
        self.host.dismiss()
        self.offset += 32
        nodes, edges = deepcopy(self.clip)
        replace = {}
        for k, n in nodes.items():
            n.update(x=n["x"] + self.offset, y=n["y"] + self.offset, id=model.next_label(self.m))
            new = replace[k] = model.uid()
            self.ns[new] = n
            self.labels.update(new, n)
        for e in edges:
            e.update(a=replace[e["a"]], b=replace[e["b"]])
            self.m["edges"].append(e)
        self.select(replace.values())
        self.host.changed()

    def keyPressEvent(self, ev):
        self.stop_motion()
        key = ev.key()
        ctrl = ev.modifiers() & Qt.ControlModifier
        if self.edit:
            super().keyPressEvent(ev)
            return
        if key == Qt.Key_Escape:
            if self.action:
                self.abort_drag()
                self.viewport().unsetCursor()
            else:
                self.host.dismiss()
                self.select()
        elif self.action:
            return
        elif key == Qt.Key_Space:
            self.space = True
            self.viewport().setCursor(Qt.OpenHandCursor)
        elif key in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete()
        elif key in (Qt.Key_F2, Qt.Key_Return) and len(self.sel) == 1:
            self.start_edit(next(iter(self.sel)))
        elif ctrl and key == Qt.Key_A:
            self.host.dismiss()
            self.select(self.ns)
        elif ctrl and key in (Qt.Key_D, Qt.Key_C, Qt.Key_X):
            if not self.sel:
                return
            self.copy_nodes()
            if key == Qt.Key_D:
                self.paste_nodes()
            if key == Qt.Key_X:
                self.delete()
        elif ctrl and key == Qt.Key_V:
            self.paste_nodes()
        elif ctrl and key == Qt.Key_Z:
            self.host.history(-1)
        elif ctrl and key == Qt.Key_Y:
            self.host.history(1)
        elif key in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down) and self.sel:
            step = 10 if ev.modifiers() & Qt.ShiftModifier else 1
            for k in self.sel:
                self.ns[k]["x"] += step * ((key == Qt.Key_Right) - (key == Qt.Key_Left))
                self.ns[k]["y"] += step * ((key == Qt.Key_Down) - (key == Qt.Key_Up))
            self.host.sync()
            self.host.changed()
        else:
            super().keyPressEvent(ev)

    def keyReleaseEvent(self, ev):
        if ev.key() == Qt.Key_Space and not ev.isAutoRepeat():
            self.space = False
            self.viewport().unsetCursor()
        super().keyReleaseEvent(ev)

    def focusOutEvent(self, ev):
        self.space = False
        super().focusOutEvent(ev)