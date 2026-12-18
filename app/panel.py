"""Right-hand inspector. Only structured text runs are ever persisted."""

import model
from drawing import FONT, fmt, populate, runs, set_align
from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QKeySequence,
    QPixmap,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QInputDialog,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QWidget,
)
from ui import Combo, Number, button, combo, layout, line, text, widget


class RichEditor(QTextEdit):
    def insertFromMimeData(self, data):
        self.insertPlainText(data.text())


class Inspector(QWidget):
    def __init__(self, host):
        super().__init__()
        self.setObjectName("side")
        self.host = host
        self.cv = host.cv
        self.key = self.edge = None
        self.setFixedWidth(348)
        lay = layout(self, True, (1, 0, 0, 0), 0)
        head = layout(margin=(20, 12, 12, 12))
        self.title = text("Bubble", "head")
        head.addWidget(self.title)
        head.addStretch()
        head.addWidget(button("", host.dismiss, "close", tip="Close properties"))
        lay.addLayout(head)
        lay.addWidget(line())
        self.scroll = QScrollArea()
        self.scroll.setObjectName("settings")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lay.addWidget(self.scroll)
        self.hide()

    def fill(self, key, e):
        self.key, self.edge = key, e
        self.fields = {}
        old = self.scroll.takeWidget()
        if old:
            old.hide()
            old.deleteLater()
        self.page = widget("panel")
        self.body = layout(self.page, True, (19, 16, 19, 20), 9)
        if key:
            self.title.setText("Bubble")
            self.node_ui(self.cv.ns[key])
        else:
            self.title.setText("Connection")
            self.edge_ui(e)
        self.body.addSpacing(6)
        self.body.addWidget(
            button(
                "Delete bubble" if key else "Delete connection", self.cv.delete, "delete", "danger"
            )
        )
        self.body.addStretch()
        self.scroll.setWidget(self.page)
        self.scroll.verticalScrollBar().setValue(0)
        self.show()

    def group(self, label):
        self.body.addSpacing(4)
        self.body.addWidget(line())
        self.body.addSpacing(4)
        self.body.addWidget(text(label, "section"))

    def row(self, *items):
        r = layout(space=7)
        for item in items:
            if isinstance(item, tuple):
                col = layout(vertical=True, space=4)
                col.addWidget(text(item[0], "caption"))
                col.addWidget(item[1])
                r.addLayout(col, 1)
            elif item is None:
                r.addStretch()
            elif isinstance(item, str):
                r.addWidget(text(item, "caption"))
            else:
                r.addWidget(item)
        self.body.addLayout(r)

    def put(self, key, value):
        if self.key:
            n = self.cv.ns[self.key]
            n[key] = value
            if key == "w":
                n["wrap"] = True
            if key == "fill":
                self.editor.setStyleSheet("QTextEdit{background:" + value + ";}")
            self.cv.labels.update(self.key, n)
        elif self.edge is not None:
            self.edge[key] = value
        self.sync()
        self.host.changed()

    def opacity_input(self):
        spin = self.num("opacity", 0, 100)
        spin.setSingleStep(1)
        field = widget()
        row = layout(field, space=4)
        row.addWidget(spin, 1)
        arrows = layout(vertical=True, space=2)
        for label, step, tip in (
            ("▲", spin.stepUp, "Increase opacity by 1%"),
            ("▼", spin.stepDown, "Decrease opacity by 1%"),
        ):
            arrow = button(label, step, tip=tip)
            arrow.setFixedSize(28, 18)
            arrow.setStyleSheet(
                "QPushButton { padding:0; font-size:11px; border:1px solid #dfe1ea; "
                "border-radius:4px; }"
            )
            arrows.addWidget(arrow)
        row.addLayout(arrows)
        return field

    def num(self, key, lo, hi, precision=0):
        obj = self.cv.ns[self.key] if self.key else self.edge
        value = obj[key]
        spin = Number(-value if key == "y" else value, lo, hi, precision)
        self.fields[key] = spin
        spin.valueChanged.connect(lambda v: self.put(key, -v if key == "y" else v))
        return spin

    def sync(self):
        if self.key and self.key not in self.cv.ns:
            return
        obj = self.cv.ns[self.key] if self.key else self.edge
        if obj:
            for k, spin in self.fields.items():
                with QSignalBlocker(spin):
                    spin.setValue(-obj[k] if k == "y" else obj[k])

    def swatch(self, color, fn):
        b = button("")
        b.setFixedHeight(34)

        def apply(c):
            b.setText(c.upper())
            pix = QPixmap(15, 15)
            pix.fill(QColor(c))
            b.setIcon(QIcon(pix))
            b.setStyleSheet("QPushButton{border:1px solid #dfe1ea;font-size:12px;padding:3px;}")

        def choose():
            dialog = QColorDialog(QColor(b.text()), self)
            dialog.setOption(QColorDialog.DontUseNativeDialog)
            dialog.setWindowTitle("Choose a color  ·  Custom colors are saved")
            for i, c in enumerate(self.host.window().favorites):
                QColorDialog.setCustomColor(i, QColor(c))
            if dialog.exec():
                c = dialog.selectedColor().name()
                apply(c)
                fn(c)
            favorites = [
                QColorDialog.customColor(i).name() for i in range(QColorDialog.customCount())
            ]
            self.host.window().set_colors(favorites)

        apply(color)
        b.clicked.connect(choose)
        return b

    def node_ui(self, n):
        self.body.addWidget(text("Text", "section"))
        self.editor = RichEditor()
        self.editor.setStyleSheet("QTextEdit{background:" + n["fill"] + ";}")
        self.editor.setAcceptRichText(True)
        self.editor.setFixedHeight(98)
        self.editor.setPlaceholderText("Type a concept…")
        populate(self.editor.document(), n)
        self.editor.setCurrentCharFormat(fmt(n["runs"][0] if n["runs"] else {}))
        self.editor.textChanged.connect(self.text_change)
        self.editor.cursorPositionChanged.connect(self.reflect)
        self.editor.selectionChanged.connect(self.reflect)
        self.body.addWidget(self.editor)
        self.font = Combo()
        self.font.setMinimumWidth(128)
        self.font.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        for family in sorted(set(QFontDatabase.families() + [FONT])):
            self.font.addItem(family)
            self.font.setItemData(self.font.count() - 1, QFont(family, 11), Qt.FontRole)
        self.font.textActivated.connect(lambda f: self.style("font", f))
        self.size = Number(14, 5, 150)
        self.size.setFixedWidth(62)
        self.size.setSuffix(" pt")
        self.size.valueChanged.connect(lambda v: self.style("size", v))
        self.row(self.font, self.size)
        self.styles = {}
        controls = []
        for key, label in (("bold", "B"), ("italic", "I"), ("underline", "U")):
            b = button(label, lambda k=key: self.style(k, self.styles[k].isChecked()))
            b.setCheckable(True)
            b.setFixedSize(33, 31)
            b.setToolTip(key.capitalize() + "   Ctrl+" + label)
            b.setStyleSheet(
                "padding:1px;"
                + dict(
                    bold="font-weight:750;",
                    italic="font-style:italic;",
                    underline="text-decoration:underline;",
                )[key]
            )
            self.styles[key] = b
            controls.append(b)
            shortcut = QShortcut(QKeySequence("Ctrl+" + label), self.editor)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(b.click)
        self.ink = self.swatch("#11121a", lambda c: self.style("color", c))
        self.ink.setFixedWidth(104)
        self.row(*controls, None, self.ink)
        self.row(
            "Align",
            combo(["Left", "Center", "Right"], n["align"], self.alignment),
            None,
            button("∑   LaTeX", self.insert_math, name="secondary"),
        )
        self.body.addWidget(text("Select words to style them, or style all text.", "quiet"))
        self.reflect()
        self.group("Appearance")
        shape = combo(
            ["Ellipse", "Rectangle", "Rounded", "Cloud"], n["shape"], lambda v: self.put("shape", v)
        )
        self.row(("Shape", shape), ("Fill opacity (%)", self.opacity_input()))
        self.row(
            ("Fill", self.swatch(n["fill"], lambda c: self.put("fill", c))),
            ("Outline", self.swatch(n["stroke"], lambda c: self.put("stroke", c))),
        )
        self.row("Outline width", None, self.num("weight", 0, 12, 1))
        self.group("Size and position")
        self.row(("Width", self.num("w", 52, 100000, 1)), ("Height", self.num("h", 36, 100000, 1)))
        self.row(
            ("Center X", self.num("x", -9000000, 9000000, 1)),
            ("Center Y", self.num("y", -9000000, 9000000, 1)),
        )
        self.group("Identity and links")
        label = QLineEdit(n["id"])
        label.setMaxLength(48)

        def rename():
            if self.key not in self.cv.ns or self.cv.ns[self.key] is not n:
                return
            s = label.text().strip()
            if model.valid_label(self.cv.m, self.key, s):
                self.put("id", s)
            else:
                self.host.notice("Use a unique, nonempty ID without commas.")
            label.setText(n["id"])

        label.editingFinished.connect(rename)
        self.row("Bubble ID", label)
        root = QCheckBox("Central concept for radial layout")
        root.setChecked(self.cv.m["root"] == self.key)
        root.toggled.connect(self.toggle_root)
        self.body.addWidget(root)
        self.links = layout(vertical=True, space=4)
        self.body.addLayout(self.links)
        self.list_links()
        entry = QLineEdit()
        entry.setPlaceholderText("IDs, e.g. B2, B5")

        def link():
            ids = [s.strip() for s in entry.text().split(",")]
            names = {n["id"]: k for k, n in self.cv.ns.items()}
            if any(s not in names or names[s] == self.key for s in ids):
                self.host.notice("Enter valid IDs of other bubbles.")
                return
            for s in ids:
                model.connect(self.cv.m, self.key, names[s])
            self.list_links()
            self.host.changed()
            entry.clear()

        entry.returnPressed.connect(link)
        self.row(entry, button("Link", link, "link", "secondary"))

    def list_links(self):
        while self.links.count():
            self.links.takeAt(0).widget().deleteLater()
        for e in self.cv.m["edges"]:
            if self.key in (e["a"], e["b"]):
                k = e["a"] if self.key == e["b"] else e["b"]
                n = self.cv.ns[k]
                row = widget()
                lay = layout(row)
                label = text((n["id"] + "   " + model.plain(n).replace("\n", " "))[:31], "quiet")
                label.setMinimumWidth(0)
                label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
                lay.addWidget(label, 1)
                lay.addWidget(
                    button("", lambda edge=e: self.unlink(edge), "close", tip="Remove link")
                )
                self.links.addWidget(row)

    def unlink(self, e):
        self.cv.m["edges"].remove(e)
        self.list_links()
        self.host.changed()

    def toggle_root(self, checked):
        self.cv.m["root"] = self.key if checked else None
        self.host.changed()

    def reflect(self):
        f = self.editor.currentCharFormat()
        for key, active in [
            ("bold", f.fontWeight() >= 600),
            ("italic", f.fontItalic()),
            ("underline", f.fontUnderline()),
        ]:
            self.styles[key].setChecked(active)
        self.font.setCurrentText((f.fontFamilies() or [FONT])[0])
        with QSignalBlocker(self.size):
            self.size.setValue(f.fontPointSize() or 14)
        color = f.foreground().color()
        self.ink.setText(color.name().upper())
        pix = QPixmap(15, 15)
        pix.fill(color)
        self.ink.setIcon(QIcon(pix))

    def text_change(self):
        if self.key not in self.cv.ns:
            return
        n = self.cv.ns[self.key]
        n["runs"] = runs(self.editor.document())
        self.cv.labels.update(self.key, n)
        self.sync()
        self.host.pending()

    def alignment(self, a):
        self.cv.ns[self.key]["align"] = a
        set_align(self.editor.document(), a)
        self.put("align", a)

    def style(self, key, val):
        f = QTextCharFormat()
        if key == "bold":
            f.setFontWeight(QFont.Bold if val else QFont.Normal)
        elif key == "italic":
            f.setFontItalic(val)
        elif key == "underline":
            f.setFontUnderline(val)
        elif key == "color":
            f.setForeground(QColor(val))
        elif key == "size":
            f.setFontPointSize(val)
        elif key == "font":
            f.setFontFamilies([val])
        c = self.editor.textCursor()
        if not c.hasSelection() and self.editor.toPlainText():
            original = QTextCursor(c)
            c.select(QTextCursor.Document)
            c.mergeCharFormat(f)
            self.editor.setTextCursor(original)
        else:
            self.editor.mergeCurrentCharFormat(f)
        self.reflect()
        self.editor.setFocus()
        self.host.changed()

    def insert_math(self):
        c = self.editor.textCursor()
        s, ok = QInputDialog.getMultiLineText(
            self, "Insert LaTeX", "Formula without $ delimiters", c.selectedText() or r"\frac{a}{b}"
        )
        if ok and s.strip():
            c.insertText("$$" + s.strip() + "$$")
            self.editor.setTextCursor(c)
            self.editor.setFocus()

    def edge_ui(self, e):
        def ends():
            return (
                self.cv.ns[e["a"]]["id"]
                + ("    →    " if e["directed"] else "    —    ")
                + self.cv.ns[e["b"]]["id"]
            )

        title = text(ends(), "head")
        title.setWordWrap(True)
        self.body.addWidget(title)
        arrow = QCheckBox("Directed link")
        arrow.setChecked(e["directed"])

        def direct(checked):
            self.put("directed", checked)
            title.setText(ends())

        arrow.toggled.connect(direct)

        def reverse():
            e["a"], e["b"] = e["b"], e["a"]
            self.put("bend", -e["bend"])
            arrow.setChecked(True)
            title.setText(ends())

        self.row(arrow, None, button("Reverse", reverse, name="secondary"))
        self.group("Appearance")
        self.row(
            (
                "Line",
                combo(["Solid", "Dotted", "Dashed"], e["line"], lambda v: self.put("line", v)),
            ),
            ("Width", self.num("weight", 1, 12, 1)),
        )
        self.row("Color", None, self.swatch(e["color"], lambda v: self.put("color", v)))
        self.group("Curve")
        self.row("Bend", self.num("bend", -50000, 50000, 1))
        self.row(
            button("Straight", lambda: self.put("bend", 0), name="secondary"),
            button("Curved", lambda: self.put("bend", 48), name="secondary"),
        )
        note = text("Drag the purple handle on the link to adjust the curve.", "quiet")
        note.setWordWrap(True)
        self.body.addWidget(note)
        self.group("Label")
        name = QLineEdit(e["label"])
        name.setPlaceholderText("Optional relationship")
        name.setMaxLength(200)

        def set_text(t):
            e["label"] = t
            self.host.pending()

        name.textEdited.connect(set_text)
        self.body.addWidget(name)