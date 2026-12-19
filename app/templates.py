"""Local template designer and chooser, shared by the library and map editor."""

from copy import deepcopy

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QLineEdit,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
)

import model
from drawing import Labels, thumbnail
from ui import (
    QUICK_FILLS,
    Combo,
    Number,
    button,
    choose_color,
    color_button,
    combo,
    font_combo,
    layout,
    line,
    palette_slots,
    step_input,
    style_swatch,
    text,
    widget,
)


def preview_label():
    label = text("")
    label.setAlignment(Qt.AlignCenter)
    label.setMinimumHeight(134)
    label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    return label


def render_preview(label, design):
    """Use the same constructors and rendering path as a real document."""
    sample = model.new_map(design=design)
    a = model.add(sample, 0, 0, "Main idea")
    b = model.add(sample, 0, 0, "Branch")
    # Keep sample text clear even for large fonts and small starting widths.
    labels = Labels()
    labels.refresh(sample)
    sample["nodes"][b]["x"] = sum(n["w"] for n in sample["nodes"].values()) / 2 + 90
    model.connect(sample, a, b)
    width = max(300, label.width())
    image = thumbnail(sample, QSize(width * 2, 268), labels)
    image.setDevicePixelRatio(2)
    label.setPixmap(QPixmap.fromImage(image))


class Designer(QDialog):
    def __init__(self, parent, store, design, favorites, original=None):
        super().__init__(parent)
        self.finished.connect(self.deleteLater)
        self.store = store
        self.original = original
        self.design = deepcopy(design)
        colors = self.design["palette"]
        self.design["palette"] = palette_slots(favorites if colors is None else colors)
        self.setWindowTitle("Edit template" if original else "New template")
        self.setMinimumSize(640, 440)
        self.resize(706, min(740, self.screen().availableGeometry().height() - 70))
        body = layout(self, True, 18, 12)
        top = layout()
        top.addWidget(text("Template name", "section"))
        self.name = QLineEdit(original or "")
        self.name.setMaxLength(60)
        self.name.setPlaceholderText("e.g. Lecture notes")
        top.addWidget(self.name, 1)
        self.preferred = QCheckBox("Default for new maps")
        if original == store.default:
            self.preferred.setChecked(True)
            self.preferred.setEnabled(False)
        top.addWidget(self.preferred)
        body.addLayout(top)
        self.preview = preview_label()
        body.addWidget(self.preview)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = widget("panel")
        scroll.setWidget(page)
        body.addWidget(scroll, 1)
        form = layout(page, True, 12, 9)
        columns = layout(space=20)
        form.addLayout(columns)
        left = layout(vertical=True, space=7)
        right = layout(vertical=True, space=7)
        columns.addLayout(left, 1)
        columns.addLayout(right, 1)
        bubble, font, edge = (self.design[k] for k in ("bubble", "text", "link"))

        left.addWidget(text("Bubbles", "head"))
        self.row(
            left,
            ("Shape", self.pick(bubble, "shape", ["Ellipse", "Rectangle", "Rounded", "Cloud"])),
            ("Alignment", self.pick(bubble, "align", ["Left", "Center", "Right"])),
        )
        self.row(
            left,
            ("Width", self.number(bubble, "w", 52, 100000)),
            ("Height", self.number(bubble, "h", 36, 100000)),
        )
        self.row(
            left, ("Fill", self.color(bubble, "fill")), ("Outline", self.color(bubble, "stroke"))
        )
        self.row(
            left,
            (
                "Fill opacity (%)",
                step_input(self.number(bubble, "opacity", 0, 100), "fill opacity by 1%"),
            ),
            ("Outline width", self.number(bubble, "weight", 0, 12, 1)),
        )
        self.row(
            left,
            ("Canvas background", self.color(self.design, "background")),
            (
                "Background opacity (%)",
                step_input(
                    self.number(self.design, "background_opacity", 0, 100),
                    "background opacity by 1%",
                ),
            ),
        )
        left.addStretch()

        right.addWidget(text("Text", "head"))
        family = font_combo(font["font"])
        family.currentTextChanged.connect(lambda value: self.update_field(font, "font", value))
        self.row(
            right,
            ("Font", family),
            ("Size (pt)", step_input(self.number(font, "size", 5, 150), "font size by 1 pt")),
        )
        self.row(right, ("Text color", self.color(font, "color")))
        styles = layout()
        for key in ("bold", "italic", "underline"):
            styles.addWidget(self.check(font, key, key.title()))
        right.addLayout(styles)
        right.addSpacing(8)
        right.addWidget(text("Connections", "head"))
        self.row(
            right,
            ("Line", self.pick(edge, "line", ["Solid", "Dotted", "Dashed"])),
            ("Width", self.number(edge, "weight", 1, 12, 1)),
        )
        self.row(
            right,
            ("Line color", self.color(edge, "color")),
            ("Direction", self.check(edge, "directed", "Arrow")),
        )
        right.addStretch()

        form.addWidget(line())
        palettes = layout(space=20)
        form.addLayout(palettes)
        self.slots = []
        for title, indices in (
            ("Quick fill colors", range(QUICK_FILLS)),
            ("Other saved colors", range(QUICK_FILLS, len(self.design["palette"]))),
        ):
            group = layout(vertical=True, space=5)
            palettes.addLayout(group, 1)
            group.addWidget(text(title + "    ·    Click to edit", "caption"))
            swatches = layout(space=5)
            group.addLayout(swatches)
            for i in indices:
                slot = button("", lambda i=i: self.change_slot(i))
                slot.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                slot.setFixedHeight(26)
                slot.setAccessibleName(f"Saved color {i + 1}")
                self.slots.append(slot)
                swatches.addWidget(slot, 1)
        form.addStretch()
        self.refresh_slots()
        actions = layout()
        actions.addWidget(text("Existing maps keep their own settings.", "quiet"))
        actions.addStretch()
        actions.addWidget(button("Cancel", self.reject))
        save = button("Save template", self.save, name="primary")
        save.setDefault(True)
        actions.addWidget(save)
        body.addLayout(actions)
        self.name.setFocus()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        render_preview(self.preview, self.design)

    def row(self, column, *fields):
        row = layout()
        for caption, field in fields:
            item = layout(vertical=True, space=3)
            item.addWidget(text(caption, "caption"))
            item.addWidget(field)
            row.addLayout(item, 1)
        column.addLayout(row)

    def update_field(self, obj, key, value):
        obj[key] = value
        render_preview(self.preview, self.design)

    def check(self, obj, key, title):
        field = QCheckBox(title)
        field.setChecked(obj[key])
        field.toggled.connect(lambda value: self.update_field(obj, key, value))
        return field

    def number(self, obj, key, lo, hi, decimals=0):
        field = Number(obj[key], lo, hi, decimals)
        field.setKeyboardTracking(True)
        field.valueChanged.connect(lambda value: self.update_field(obj, key, value))
        return field

    def pick(self, obj, key, choices):
        return combo(choices, obj[key], lambda value: self.update_field(obj, key, value))

    def color(self, obj, key):
        return color_button(obj[key], self.choose, lambda value: self.update_field(obj, key, value))

    def choose(self, current):
        result = choose_color(self, current, self.design["palette"])
        if result:
            value, self.design["palette"] = result
            self.refresh_slots()
            return value

    def change_slot(self, i):
        value = self.choose(self.design["palette"][i])
        if value is not None:
            self.design["palette"][i] = value
            self.refresh_slots()

    def refresh_slots(self):
        for slot, value in zip(self.slots, self.design["palette"]):
            slot.setToolTip(value.upper())
            style_swatch(slot, value)

    def save(self):
        try:
            self.store.save(
                self.name.text(),
                self.design,
                original=self.original,
                make_default=self.preferred.isChecked(),
            )
        except (OSError, ValueError) as err:
            QMessageBox.warning(self, "Could not save template", str(err))
            return
        self.accept()


class TemplatePicker(QDialog):
    """Three entry points share one template list, preview and management controls."""

    def __init__(self, parent, owner, mode):
        super().__init__(parent)
        self.finished.connect(self.deleteLater)
        self.store = owner.templates
        self.favorites = owner.favorites
        self.setWindowTitle(
            {"new": "New map", "apply": "Apply template", "manage": "Templates"}[mode]
        )
        self.setFixedWidth(500)
        body = layout(self, True, 22, 12)
        if mode == "new":
            body.addWidget(text("Map name", "section"))
            self.title = QLineEdit("Untitled map")
            self.title.selectAll()
            body.addWidget(self.title)
        body.addWidget(text("Template", "section"))
        self.names = Combo()
        self.names.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        body.addWidget(self.names)
        self.preview = preview_label()
        body.addWidget(self.preview)
        tools = layout(space=4)
        tools.addWidget(button("New", self.create, "plus", "secondary"))
        self.edit_button = button("Edit", self.edit)
        self.remove_button = button("Delete", self.remove, name="danger")
        self.default_button = button("Make default", self.set_default)
        for b in (self.edit_button, self.remove_button, self.default_button):
            tools.addWidget(b)
        body.addLayout(tools)
        if mode == "apply":
            note = text(
                "Changes the background, palette and defaults for new bubbles and links. Existing bubbles and links keep their styles.",
                "quiet",
            )
            note.setWordWrap(True)
            body.addWidget(note)
        if self.store.error:
            message = text(self.store.error, "quiet")
            message.setWordWrap(True)
            body.addWidget(message)
        body.addWidget(line())
        actions = layout()
        actions.addStretch()
        if mode != "manage":
            actions.addWidget(button("Cancel", self.reject))
        confirm = button(
            {"new": "Create map", "manage": "Done", "apply": "Apply"}[mode],
            self.accept,
            name="primary",
        )
        confirm.setDefault(True)
        actions.addWidget(confirm)
        body.addLayout(actions)
        self.names.currentTextChanged.connect(self.refresh)
        self.reload(self.store.default)

    @property
    def design(self):
        return self.store.items[self.names.currentText()]

    def showEvent(self, ev):
        super().showEvent(ev)
        self.refresh()

    def refresh(self):
        name = self.names.currentText()
        if not name:
            return
        for b in self.edit_button, self.remove_button:
            b.setEnabled(name != self.store.CLASSIC)
        default = name == self.store.default
        self.default_button.setText("Default" if default else "Make default")
        self.default_button.setEnabled(not default)
        render_preview(self.preview, self.design)

    def reload(self, name):
        self.names.clear()
        self.names.addItems(self.store.items.keys())
        self.names.setCurrentText(name)

    def create(self):
        self.open_designer(None)

    def edit(self):
        self.open_designer(self.names.currentText())

    def open_designer(self, original):
        dialog = Designer(self, self.store, self.design, self.favorites, original)
        if dialog.exec():
            self.reload(dialog.name.text().strip())

    def set_default(self):
        try:
            self.store.set_default(self.names.currentText())
            self.refresh()
        except OSError as err:
            QMessageBox.warning(self, "Could not change default", str(err))

    def remove(self):
        name = self.names.currentText()
        if (
            QMessageBox.question(
                self,
                "Delete template",
                "Delete this template? Saved maps will keep their settings.",
            )
            == QMessageBox.Yes
        ):
            try:
                self.store.delete(name)
                self.reload(self.store.default)
            except OSError as err:
                QMessageBox.warning(self, "Could not delete template", str(err))
