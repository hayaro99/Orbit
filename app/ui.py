"""Visual primitives shared between the library and editor."""

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

STYLE = """
QWidget { color:#232639; font-family:"Segoe UI","Open Sans"; font-size:14px; }
QWidget#home, QScrollArea#gallery, QWidget#cards { background:#f6f7fb; }
QWidget#bar, QWidget#side, QWidget#panel, QScrollArea#settings,
QWidget#foot, QWidget#page { background:white; }
QWidget#bar { border-bottom:1px solid #e6e7ef; }
QWidget#side { border-left:1px solid #e6e7ef; }
QWidget#foot { border-top:1px solid #e6e7ef; }
QFrame#line { background:#e9e9f1; }
QFrame#card { background:white; border:1px solid #e2e4ef; border-radius:15px; }
QFrame#card:hover { border:1px solid #aca4fc; }
QLabel { background:transparent; }
QLabel#brand { font-size:21px; font-weight:700; letter-spacing:-0.7px; }
QLabel#title { font-size:30px; font-weight:700; letter-spacing:-0.9px; }
QLabel#head { font-size:17px; font-weight:650; }
QLabel#section { font-size:14px; font-weight:650; }
QLabel#quiet { color:#72778d; font-size:12px; }
QLabel#hint { color:#675bc3; font-size:12px; }
QLabel#caption { font-size:12px; color:#565a71; font-weight:550; }
QPushButton { background:transparent; border:1px solid transparent; border-radius:8px;
              padding:6px 10px; font-weight:550; }
QPushButton:hover { background:#f0f0f8; }
QPushButton:pressed { background:#e6e3fc; }
QPushButton:disabled { color:#bfc2ce; }
QPushButton#primary { color:white; background:#6353ce; border:1px solid #6353ce; padding:8px 15px; }
QPushButton#primary:hover { background:#5343bf; }
QPushButton#secondary { background:white; border:1px solid #dfe1ea; padding:7px 11px; }
QPushButton#secondary:hover { background:#f2f1ff; border-color:#c3bdf0; }
QPushButton#muted { color:#696d85; font-size:12px; }
QPushButton#danger { color:#be3650; }
QPushButton#danger:hover { background:#fff0f2; }
QPushButton#small { padding:2px; }
QPushButton:checked { background:#eae7ff; border:1px solid #d2ccff; color:#5843c7; }
QPushButton::menu-indicator { width:0px; }
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QTextEdit {
    background:white; border:1px solid #dde0ea; border-radius:7px; padding:6px 8px;
    selection-background-color:#d6d1ff; selection-color:#1d193c; }
QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QTextEdit:focus {
    border:1px solid #9385eb; }
QLineEdit#maptitle { font-size:16px; font-weight:600; padding:4px 7px; border-color:transparent; }
QLineEdit#maptitle:hover,QLineEdit#maptitle:focus { background:#f7f7fb; border-color:#e4e6f2; }
QComboBox QAbstractItemView { background:white; padding:3px; border:1px solid #dedfeb; }
QMenu { background:white; border:1px solid #e4e4ef; padding:5px; }
QMenu::item { padding:7px 24px 7px 12px; border-radius:5px; }
QMenu::item:selected { background:#efedff; }
QMenu::separator { height:1px; background:#e9ebf5; margin:4px 9px; }
QScrollArea { border:none; }
QScrollBar:vertical { width:9px; background:transparent; }
QScrollBar::handle:vertical { background:#d5d8e6; border-radius:4px; min-height:32px; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0px; }
QToolTip { padding:5px; color:white; background:#24253b; border:none; }
QCheckBox { spacing:8px; }
"""
# Original 24-unit line icons.
PATHS = {
    "plus": "M5 12H19M12 5V19",
    "minus": "M5 12H19",
    "home": "M20 12H4 M11 5L4 12L11 19",
    "close": "M6 6L18 18M6 18L18 6",
    "undo": "M9 5L3 11L9 17M4 11H14Q21 11 21 19",
    "redo": "M15 5L21 11L15 17M20 11H10Q3 11 3 19",
    "fit": "M4 9V4H9M15 4H20V9M20 15V20H15M9 20H4V15",
    "upload": "M12 16V3L7 8M12 3L17 8M4 14V20H20V14",
    "export": "M12 3V15L7 10M12 15L17 10M4 15V20H20V15",
    "cross": "M3 12H21M12 3V21M6 9L3 12L6 15M18 9L21 12L18 15M9 6L12 3L15 6M9 18L12 21L15 18",
    "help": "M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12 M9 9A3 3 0 1 1 14 11Q12 12 12 14M12 17V17.1",
    "folder": "M2.5 6Q2.5 4 5 4H9L11.5 7H19Q21.5 7 21.5 9V18Q21.5 20 19 20H5Q2.5 20 2.5 18Z",
    "search": "M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21",
    "delete": "M3 6H21M9 6V3H15V6M5 6L6 21H18L19 6M10 10V17M14 10V17",
    "check": "M4 12L10 18L20 6",
    "more": "M5 12h.2M12 12h.2M19 12h.2",
    "arrange": "M15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12M12 3V6M12 18V21M4.2 7.5L6.8 9M17.2 15L19.8 16.5M4.2 16.5L6.8 15M17.2 9L19.8 7.5",
    "copy": "M9 9H21V21H9ZM5 15H3V3H15V5",
    "link": "M9 15L15 9M6 12L4 14A4 4 0 0 0 10 20L13 17M11 7L14 4A4 4 0 0 1 20 10L18 12",
    "dot": "M19 12A7 7 0 1 1 5 12A7 7 0 1 1 19 12",
    "back": "M14 6L8 12L14 18",
}


def icon(key, color="#434860", size=24):
    if key == "logo":
        body = """<rect width="24" height="24" rx="7" fill="#6554d8"/>
            <g stroke="white" fill="none" stroke-width="1.45">
            <ellipse cx="12" cy="12" rx="9" ry="5.1" transform="rotate(-37 12 12)"/></g>
            <circle cx="12" cy="12" r="2.6" fill="white"/>
            <circle cx="18.2" cy="6.8" r="2.25" fill="#c6f4e3"/>"""
    else:
        body = f'<path stroke="{color}" stroke-width="{3.3 if key == "more" else 1.8}" fill="none" stroke-linecap="round" stroke-linejoin="round" d="{PATHS[key]}"/>'
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">' + body + "</svg>"
    img = QPixmap(2 * size, 2 * size)
    img.fill(Qt.transparent)
    p = QPainter(img)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    img.setDevicePixelRatio(2)
    return QIcon(img)


def setup(app):
    app.setApplicationName("Orbit")
    app.setStyle("Fusion")
    pal = app.style().standardPalette()
    for role, hexcode in (
        (QPalette.Window, "#f8f8fc"),
        (QPalette.WindowText, "#27293d"),
        (QPalette.Base, "#ffffff"),
        (QPalette.Text, "#24263c"),
        (QPalette.Highlight, "#6655d8"),
        (QPalette.HighlightedText, "#ffffff"),
        (QPalette.Button, "#fafafd"),
        (QPalette.ButtonText, "#212238"),
    ):
        pal.setColor(role, QColor(hexcode))
    app.setPalette(pal)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    app.setWindowIcon(icon("logo", size=64))


def widget(name=""):
    w = QWidget()
    w.setObjectName(name)
    return w


def layout(parent=None, vertical=False, margin=0, space=8):
    lay = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    lay.setContentsMargins(*(margin if isinstance(margin, tuple) else (margin,) * 4))
    lay.setSpacing(space)
    return lay


def text(s, name=""):
    label = QLabel(s)
    label.setTextFormat(Qt.PlainText)
    label.setObjectName(name)
    return label


def button(s, fn=None, key="", name="", tip=""):
    b = QPushButton(s)
    b.setObjectName(name)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)
    if key:
        b.setIcon(
            icon(
                key,
                "#ffffff" if name == "primary" else "#bf3d57" if name == "danger" else "#444860",
            )
        )
        b.setIconSize(QSize(19, 19))
        if not s:
            b.setFixedSize(34, 34)
            b.setObjectName("small")
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if fn:
        b.clicked.connect(lambda _=False: fn())
    return b


def line(vertical=False):
    f = QFrame()
    f.setObjectName("line")
    if vertical:
        f.setFixedSize(1, 24)
    else:
        f.setFixedHeight(1)
    return f


class Combo(QComboBox):
    def wheelEvent(self, event):
        event.ignore()


class Number(QDoubleSpinBox):
    def __init__(self, val, lo, hi, precision=0):
        super().__init__()
        self.setDecimals(precision)
        self.setRange(lo, hi)
        self.setValue(val)
        self.setKeyboardTracking(False)
        self.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.setMinimumWidth(32)
        self.setMaximumWidth(170)

    def wheelEvent(self, event):
        event.ignore()


def step_input(spin, change):
    spin.setSingleStep(1)
    field = widget()
    row = layout(field, space=4)
    row.addWidget(spin, 1)
    arrows = layout(vertical=True, space=2)
    for label, step, tip in (
        ("▲", spin.stepUp, f"Increase {change}"),
        ("▼", spin.stepDown, f"Decrease {change}"),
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


def combo(options, val, fn):
    c = Combo()
    c.addItems(options)
    c.setCurrentText(val)
    c.currentTextChanged.connect(fn)
    return c


def font_combo(current):
    picker = Combo()
    picker.setMinimumWidth(128)
    picker.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    for family in sorted(set(QFontDatabase.families() + [current])):
        picker.addItem(family)
        picker.setItemData(picker.count() - 1, QFont(family, 11), Qt.FontRole)
    picker.setCurrentText(current)
    return picker


# The first eight custom color slots double as one-click bubble fills.
QUICK_FILLS = 8
STARTER_FILLS = (
    "#ffffff",
    "#e7e2ff",
    "#dcecff",
    "#ccf3ef",
    "#ddf4cb",
    "#fff1bd",
    "#ffdcc7",
    "#ffd9e5",
)


def style_swatch(control, value):
    control.setStyleSheet(
        f"QPushButton {{background:{value}; border:1px solid #d5d7e2; border-radius:5px; padding:0}}"
        "QPushButton:hover {border:2px solid #6655d8}"
        "QPushButton:checked {border:2px solid #4d3bb6}"
    )


def palette_slots(colors):
    count = QColorDialog.customCount()
    return (list(colors or STARTER_FILLS) + ["#ffffff"] * count)[:count]


def choose_color(parent, current, colors):
    """Qt shares custom slots across dialogs. Always load all slots for this map."""
    for i, value in enumerate(palette_slots(colors)):
        QColorDialog.setCustomColor(i, QColor(value))
    dialog = QColorDialog(QColor(current), parent)
    dialog.setOption(QColorDialog.DontUseNativeDialog)
    dialog.setWindowTitle("Choose a color")
    dialog.finished.connect(dialog.deleteLater)
    if not dialog.exec():
        return None
    palette = [QColorDialog.customColor(i).name() for i in range(QColorDialog.customCount())]
    return dialog.selectedColor().name(), palette


def show_color(control, value):
    control.setText(value.upper())
    pix = QPixmap(15, 15)
    pix.fill(QColor(value))
    control.setIcon(QIcon(pix))


def color_button(value, choose, changed):
    control = button("")
    control.setFixedHeight(34)
    control.setStyleSheet("QPushButton{border:1px solid #dfe1ea;font-size:12px;padding:3px;}")
    show_color(control, value)

    def clicked():
        result = choose(control.text())
        if result is not None:
            show_color(control, result)
            changed(result)

    control.clicked.connect(clicked)
    return control
