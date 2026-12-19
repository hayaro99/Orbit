"""The document window owns undo history, autosave and export."""

from copy import deepcopy
from pathlib import Path

import model
from canvas import Canvas
from drawing import center, export_map, extent
from panel import Inspector
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QSlider,
    QWidget,
)
from radial import arrange
from templates import TemplatePicker
from ui import (
    Number,
    button,
    choose_color,
    icon,
    layout,
    line,
    palette_slots,
    step_input,
    text,
    widget,
)


class Editor(QWidget):
    def __init__(self, window, path, doc):
        super().__init__()
        self.owner = window
        self.path = path
        self.cv = Canvas(self, doc)
        self.panel = Inspector(self)
        self.states = [deepcopy(doc)]
        self.index = 0
        self.dirty = False
        self.timer = QTimer(self, singleShot=True, interval=650)
        self.timer.timeout.connect(self.save)
        self.info_timer = QTimer(self, singleShot=True, interval=4200)
        self.info_timer.timeout.connect(self.status)
        base = layout(self, True, 0, 0)
        top = widget("bar")
        top.setFixedHeight(68)
        nav = layout(top, margin=(15, 10, 19, 10), space=7)
        nav.addWidget(button("", self.home, "home", tip="My mind maps"))
        logo = text("")
        logo.setPixmap(icon("logo", size=32).pixmap(32, 32))
        nav.addWidget(logo)
        self.title = QLineEdit(doc["title"])
        self.title.setObjectName("maptitle")
        self.title.setMaxLength(100)
        self.title.setMinimumWidth(118)
        self.title.setMaximumWidth(360)
        self.title.editingFinished.connect(self.rename)
        self.title.returnPressed.connect(self.cv.setFocus)
        nav.addWidget(self.title, 2)
        self.saved = text("Saved", "quiet")
        nav.addWidget(self.saved)
        nav.addStretch(1)
        self.undo = button("", lambda: self.history(-1), "undo", tip="Undo   Ctrl+Z")
        self.redo = button("", lambda: self.history(1), "redo", tip="Redo   Ctrl+Y")
        nav.addWidget(self.undo)
        nav.addWidget(self.redo)
        nav.addWidget(line(True))
        design = button("Design", tip="Change the background or apply a template")
        styles = QMenu(design)
        styles.addAction("Background color…", self.background)
        styles.addAction("Background opacity…", self.background_opacity)
        styles.addAction("Apply template…", self.apply_template)
        design.setMenu(styles)
        nav.addWidget(design)
        nav.addWidget(
            button(
                "Arrange",
                self.radial,
                "arrange",
                tip="Radial layout • resets manual bends • undo with Ctrl+Z",
            )
        )
        exp = button("Export", key="export", name="primary")
        menu = QMenu(exp)
        for label, kind in [
            ("PNG image", "PNG"),
            ("SVG drawing", "SVG"),
            ("PDF document", "PDF"),
            ("Editable mind map", "MINDMAP"),
        ]:
            menu.addAction(label, lambda _=False, k=kind: self.export(k))
        exp.setMenu(menu)
        nav.addWidget(exp)
        nav.addWidget(button("", self.help, "help", tip="Controls and shortcuts   F1"))
        base.addWidget(top)
        body = layout(space=0)
        body.addWidget(self.cv, 1)
        body.addWidget(self.panel)
        base.addLayout(body, 1)
        bottom = widget("foot")
        bottom.setFixedHeight(49)
        foot = layout(bottom, margin=(20, 4, 14, 4), space=10)
        self.count = text("", "caption")
        foot.addWidget(self.count)
        foot.addWidget(line(True))
        self.info = text("", "quiet")
        self.info.setMinimumWidth(0)
        self.info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        foot.addWidget(self.info, 1)
        self.coords = text("", "quiet")
        self.coords.setMinimumWidth(99)
        foot.addWidget(self.coords)
        foot.addWidget(line(True))
        foot.addWidget(
            button("", lambda: self.cv.scale_at(self.cv.zoom / 1.2), "minus", tip="Zoom out")
        )
        self.z = button("100%", lambda: self.cv.scale_at(1), name="small", tip="Reset zoom")
        self.z.setFixedWidth(58)
        foot.addWidget(self.z)
        foot.addWidget(
            button("", lambda: self.cv.scale_at(self.cv.zoom * 1.2), "plus", tip="Zoom in")
        )
        foot.addWidget(button("", self.cv.fit, "fit", tip="Fit map   Ctrl+0"))
        base.addWidget(bottom)
        self.cv.viewChanged.connect(self.status)
        self.status()
        for seq, callback in [
            ("Ctrl+S", self.save),
            ("Ctrl+0", self.cv.fit),
            ("F1", self.help),
            ("Ctrl+W", self.home),
            ("Ctrl+F", self.find),
        ]:
            shortcut = QShortcut(QKeySequence(seq), self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(callback)

    def home(self):
        self.cv.setFocus()
        self.cv.finish()
        if self.save():
            self.owner.library()

    def rename(self):
        s = self.title.text().strip() or self.cv.m["title"]
        self.title.setText(s)
        if self.cv.m["title"] != s:
            self.cv.m["title"] = s
            self.changed()

    def status(self):
        self.undo.setEnabled(self.index > 0 or self.dirty)
        self.redo.setEnabled(self.index < len(self.states) - 1)
        self.z.setText(
            f"{self.cv.zoom * 100:.0f}%" if self.cv.zoom >= 0.1 else f"{self.cv.zoom * 100:.1f}%"
        )
        n, e = len(self.cv.ns), len(self.cv.m["edges"])
        self.count.setText(
            f"{n} bubble" + ("s" if n != 1 else "") + f"  ·  {e} link" + ("s" if e != 1 else "")
        )
        if self.info_timer.isActive():
            return
        if self.cv.action == "link":
            hint = "Choose another bubble to connect. Esc cancels."
        elif self.cv.edit:
            hint = "Enter to finish   ·   Shift+Enter for a line break   ·   Esc to cancel"
        elif self.cv.edge is not None:
            hint = "Drag the purple handle to bend   ·   Right-click for link options"
        elif len(self.cv.sel) > 1:
            hint = f"{len(self.cv.sel)} selected   ·   Drag to move   ·   Ctrl+D to duplicate"
        elif self.cv.sel:
            key = next(iter(self.cv.sel))
            hint = (
                self.cv.ns[key]["id"]
                + "   ·   F2 to type   ·   Double-click to link   ·   Right-click to format"
            )
        else:
            hint = "Right-click to add or edit   ·   Left-drag empty space to pan"
        self.info.setText(hint)

    def notice(self, s):
        self.info.setText(s)
        self.info_timer.start()

    def pointer(self, pt):
        self.coords.setText(f"{pt.x():.0f},  {-pt.y():.0f}")

    def inspect(self, k, e):
        if not k and e is None:
            self.dismiss()
            return
        keep_all = not self.panel.isVisible() and self.cv.mapToScene(
            self.cv.viewport().rect()
        ).boundingRect().contains(extent(self.cv.m))
        self.panel.fill(k, e)
        if keep_all:
            self.layout().activate()
            self.cv.fit()
        if k:
            self.layout().activate()
            self.cv.ensureVisible(
                self.cv.ns[k]["x"] - self.cv.ns[k]["w"] / 2,
                self.cv.ns[k]["y"] - self.cv.ns[k]["h"] / 2,
                self.cv.ns[k]["w"],
                self.cv.ns[k]["h"],
                26,
                26,
            )

    def dismiss(self):
        self.panel.hide()
        self.cv.setFocus()
        self.status()

    def sync(self):
        if self.panel.isVisible():
            self.panel.sync()

    def pending(self):
        self.saved.setText("Saving…")
        self.timer.start()
        self.dirty = True
        self.cv.viewport().update()
        self.status()

    def checkpoint(self):
        if self.cv.m == self.states[self.index]:
            return False
        self.states = self.states[: self.index + 1]
        self.states.append(deepcopy(self.cv.m))
        self.states = self.states[-101:]
        self.index = len(self.states) - 1
        return True

    def changed(self):
        if self.checkpoint():
            self.pending()
        self.cv.viewport().update()
        self.status()

    def save(self):
        if self.title.hasFocus():
            self.rename()
        self.timer.stop()
        if self.cv.action in ("move", "bend", "resize"):
            self.timer.start()
            return False
        if not self.cv.edit and self.checkpoint():
            self.dirty = True
        if self.dirty:
            try:
                model.save(self.path, self.cv.m)
            except (OSError, ValueError) as error:
                self.saved.setText("Save failed")
                QMessageBox.warning(
                    self,
                    "Save failed",
                    f"{error}\n\nYour edits are still open. You can export a copy.",
                )
                return False
        self.dirty = False
        self.saved.setText("Saved")
        self.status()
        return True

    def history(self, delta):
        self.cv.abort_drag()
        self.cv.finish()
        self.dismiss()
        self.checkpoint()
        if 0 <= self.index + delta < len(self.states):
            self.index += delta
            self.cv.select()
            self.cv.m = deepcopy(self.states[self.index])
            self.title.setText(self.cv.m["title"])
            self.cv.labels.refresh(self.cv.m)
            self.pending()
            self.cv.viewport().update()

    def palette_colors(self):
        palette = self.cv.m["design"]["palette"]
        return palette_slots(self.owner.favorites if palette is None else palette)

    def choose_color(self, current):
        design = self.cv.m["design"]
        colors = self.palette_colors()
        result = choose_color(self, current, colors)
        if result is None:
            return None
        color, palette = result
        if palette != colors:
            if design["palette"] is None:
                try:
                    self.owner.set_colors(palette)
                except OSError as err:
                    QMessageBox.warning(self, "Could not save favorite colors", str(err))
            else:
                design["palette"] = palette
                self.pending()
            self.panel.refresh_fills()
        return color

    def background(self):
        self.cv.abort_drag()
        self.cv.finish()
        self.checkpoint()
        design = self.cv.m["design"]
        value = self.choose_color(design["background"])
        if value is not None:
            design["background"] = value
            self.changed()

    def background_opacity(self):
        self.cv.abort_drag()
        self.cv.finish()
        self.checkpoint()
        design = self.cv.m["design"]
        value = design["background_opacity"]
        dialog = QDialog(self)
        dialog.setWindowTitle("Background opacity")
        dialog.setFixedWidth(420)
        box = layout(dialog, True, 20, 12)
        box.addWidget(text("Background opacity", "head"))
        row = layout()
        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(int(value))
        slider.setAccessibleName("Background opacity")
        row.addWidget(slider, 1)
        spin = Number(value, 0, 100)
        spin.setFixedWidth(74)
        spin.setSuffix("%")
        spin.setKeyboardTracking(True)
        row.addWidget(step_input(spin, "background opacity by 1%"))
        box.addLayout(row)
        box.addWidget(
            text("The checkerboard shows transparency and stays out of exports.", "quiet")
        )
        actions = layout()
        actions.addStretch()
        actions.addWidget(button("Cancel", dialog.reject))
        apply = button("Apply", dialog.accept, name="primary")
        apply.setDefault(True)
        actions.addWidget(apply)
        box.addLayout(actions)

        # Preview separately so an autosave during the dialog cannot record a trial value.
        def preview(percent):
            spin.setValue(percent)
            self.cv.preview_opacity = percent
            self.cv.viewport().update()

        slider.valueChanged.connect(preview)
        spin.valueChanged.connect(lambda percent: slider.setValue(int(percent)))
        if dialog.exec():
            design["background_opacity"] = slider.value()
            self.changed()
        self.cv.preview_opacity = None
        self.cv.viewport().update()
        dialog.deleteLater()

    def apply_template(self):
        self.cv.abort_drag()
        self.cv.finish()
        self.checkpoint()
        dialog = TemplatePicker(self, self.owner, "apply")
        if dialog.exec():
            self.cv.m["design"] = deepcopy(dialog.design)
            self.panel.refresh_fills()
            self.changed()
            self.notice("Updated background and defaults for new bubbles and links.")

    def radial(self):
        self.cv.abort_drag()
        self.cv.finish()
        self.dismiss()
        self.checkpoint()
        before = deepcopy(self.cv.m)
        old_view = self.cv.viewportTransform()
        self.layout().activate()
        arrange(self.cv.m)
        self.cv.select()
        self.changed()
        self.cv.fit()
        self.cv.animate_layout(before, old_view)
        self.notice("Radial layout applied. Ctrl+Z restores positions and bends.")

    def find(self):
        from PySide6.QtWidgets import QInputDialog

        self.cv.finish()
        s, ok = QInputDialog.getText(self, "Find a bubble", "Text or ID")
        if ok and s.strip():
            needle = s.strip().lower()
            matches = [
                k
                for k, n in self.cv.ns.items()
                if needle in model.plain(n).lower() or needle == n["id"].lower()
            ]
            if matches:
                self.dismiss()
                self.cv.select(matches)
                self.cv.scale_at(max(0.75, self.cv.zoom))
                self.cv.centerOn(center(self.cv.ns[matches[0]]))
            else:
                self.notice("No matching bubble found.")

    def export(self, kind):
        self.cv.finish()
        m = self.cv.m
        ext = "." + kind.lower()
        suggestion = Path.home() / (model.safe_name(m["title"]) + ext)
        f, _ = QFileDialog.getSaveFileName(self, "Export map", str(suggestion), f"{kind} (*{ext})")
        if not f:
            return
        path = Path(f if f.lower().endswith(ext) else f + ext)
        try:
            if kind == "MINDMAP":
                model.save(path, m)
            else:
                export_map(m, self.cv.labels, path, kind)
        except (OSError, ValueError) as err:
            QMessageBox.warning(self, "Cannot export", str(err))
            return
        self.notice("Exported " + path.name)

    def help(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Orbit  ·  Quick guide")
        box = layout(dlg, True, 24, 10)
        box.addWidget(text("Working on the canvas", "head"))
        for label, value in [
            ("Right-click blank space", "Create a bubble and start typing"),
            ("Left-click blank space", "Clear the selection"),
            ("F2 or Enter", "Edit selected bubble text"),
            ("Shift + Enter", "Insert a line break while typing"),
            ("Right-click", "Edit a bubble or connection"),
            ("Double-click and drag", "Link to another bubble, or click the target"),
            ("Click a line", "Drag its purple handle to bend it"),
            ("Ctrl + click / Ctrl + drag", "Select more than one bubble"),
            ("Left-drag blank space", "Pan the view"),
            ("Scroll / Ctrl + 0", "Zoom / fit the whole map"),
            ("Ctrl + D / Delete", "Duplicate / remove selection"),
            ("Ctrl + C, X, V", "Copy, cut and paste within the map"),
            ("Ctrl + Z / Ctrl + Y", "Undo / redo on the canvas"),
            ("Ctrl + F / Ctrl + S", "Find a bubble / save now"),
            ("Esc", "Cancel the current gesture or clear selection"),
            ("$x^2$ or $$\\frac{a}{b}$$", "Render LaTeX after editing"),
            ("Design", "Change the background or apply a template"),
            ("Arrange", "Space branches radially and reset bends"),
        ]:
            row = layout()
            a = text(label, "section")
            a.setFixedWidth(225)
            row.addWidget(a)
            row.addWidget(text(value))
            box.addLayout(row)
        box.addWidget(button("Got it", dlg.accept, name="primary"))
        dlg.exec()
