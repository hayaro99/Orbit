"""Orbit, a local mind map editor. Run python main.py or the portable Windows launcher."""

from __future__ import annotations

import json
import os
import sys
import traceback
from copy import deepcopy
from datetime import datetime
from pathlib import Path

import model
from drawing import thumbnail
from editor import Editor
from PySide6.QtCore import QLockFile, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QKeySequence,
    QPainter,
    QPainterPath,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QWidget,
)
from templates import TemplatePicker
from ui import button, icon, layout, setup, text, widget

ROOT = Path(os.environ.get("ORBIT_MAPS", Path.home() / "My mind maps")).absolute()
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "OrbitMaps"


class Preview(QWidget):
    def __init__(self, img):
        super().__init__()
        self.img = img
        self.setFixedHeight(185)
        self.setMinimumWidth(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 10, 10)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor("#f6f7fc"))
        if self.img:
            size = self.img.size().scaled(self.size() - QSize(6, 6), Qt.KeepAspectRatio)
            r = self.rect()
            r.setSize(size)
            r.moveCenter(self.rect().center())
            p.drawImage(r, self.img)
        else:
            p.setPen(QColor("#777991"))
            p.drawText(self.rect(), Qt.AlignCenter, "Preview unavailable")
        p.end()


class Card(QFrame):
    def __init__(self, home, path):
        super().__init__()
        self.setObjectName("card")
        self.home = home
        self.path = path
        self.setCursor(Qt.PointingHandCursor)
        body = layout(self, True, 10, 7)
        self.doc = None
        self.error = ""
        try:
            self.doc = model.load(path)
            img = thumbnail(deepcopy(self.doc), QSize(720, 365))
        except (OSError, ValueError, TypeError) as err:
            self.error = str(err)
            img = None
        body.addWidget(Preview(img))
        info = layout(margin=(7, 5, 0, 6), space=4)
        col = layout(vertical=True, space=4)
        self.name = self.doc["title"] if self.doc else path.stem
        title = text(self.name, "section")
        title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        title.setToolTip(self.name)
        col.addWidget(title)
        stamp = datetime.fromtimestamp(path.stat().st_mtime).strftime("%d %b %Y")
        n = len(self.doc["nodes"]) if self.doc else 0
        sub = (
            f"{n} bubble{'s' if n != 1 else ''}   ·   {stamp}"
            if self.doc
            else "Check file or restore backup"
        )
        col.addWidget(text(sub, "quiet"))
        info.addLayout(col, 1)
        self.more = button("", self.menu, "more", tip="Map options")
        info.addWidget(self.more)
        body.addLayout(info)

    def menu(self):
        menu = QMenu(self)
        if self.doc:
            menu.addAction("Rename", lambda: self.home.rename(self.path, self.doc))
            menu.addAction("Duplicate", lambda: self.home.duplicate(self.doc))
            menu.addAction("Move to folder…", lambda: self.home.move(self.path))
        if self.path.with_suffix(".mindmap.bak").exists():
            menu.addAction("Recover previous save as a copy", lambda: self.home.recover(self.path))
        menu.addSeparator()
        menu.addAction("Move to trash", lambda: self.home.trash(self.path))
        menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.RightButton:
            self.menu()
        elif ev.button() == Qt.LeftButton and self.rect().contains(ev.position().toPoint()):
            if self.doc:
                self.home.owner.open_map(self.path)
            else:
                QMessageBox.warning(self, "Cannot open map", self.error)


class Library(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setObjectName("home")
        self.cards = []
        self.columns = 0
        page = layout(self, True, 0, 0)
        bar = widget("bar")
        bar.setFixedHeight(72)
        nav = layout(bar, margin=(35, 12, 35, 12), space=10)
        logo = text("")
        logo.setPixmap(icon("logo", size=36).pixmap(36, 36))
        nav.addWidget(logo)
        nav.addWidget(text("Orbit", "brand"))
        nav.addStretch()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(250)
        self.search.setFixedHeight(37)
        self.search.addAction(icon("search", "#85869e"), QLineEdit.LeadingPosition)
        self.search.setPlaceholderText("Search maps")
        self.search.textChanged.connect(self.filter)
        nav.addWidget(self.search)
        nav.addWidget(button("Templates", self.manage_templates, name="secondary"))
        nav.addWidget(button("Import", self.import_file, "upload", "secondary"))
        nav.addWidget(button("New map", self.new, "plus", "primary", tip="Create a map   Ctrl+N"))
        page.addWidget(bar)
        content = layout(vertical=True, margin=(46, 32, 46, 16), space=18)
        title = layout(space=10)
        self.back = button("", self.up, "home", tip="Parent folder")
        title.addWidget(self.back)
        self.title = text("My mind maps", "title")
        self.title.setMinimumWidth(0)
        self.title.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        title.addWidget(self.title, 1)
        title.addWidget(button("New folder", self.add_folder, "folder"))
        title.addWidget(button("Open folder", self.reveal, key="export"))
        content.addLayout(title)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("gallery")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        content.addWidget(self.scroll, 1)
        row = layout()
        self.summary = text("", "quiet")
        row.addWidget(self.summary)
        row.addStretch()
        row.addWidget(button("Try an example", self.sample, "arrange", "muted"))
        row.addWidget(button("Trash", self.show_trash, "delete", "muted"))
        content.addLayout(row)
        page.addLayout(content, 1)
        self.refresh()
        shortcut = QShortcut(QKeySequence("Ctrl+N"), self)
        shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.new)

    @property
    def folder(self):
        return self.owner.folder

    def reveal(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder)))

    def show_trash(self):
        trash = ROOT / ".trash"
        trash.mkdir(exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(trash)))

    def refresh(self):
        self.search.clear()
        if not self.folder.is_dir():
            self.owner.folder = ROOT
        self.title.setText(self.folder.name if self.folder != ROOT else "My mind maps")
        self.back.setVisible(self.folder != ROOT)
        contents = [
            f for f in self.folder.iterdir() if not f.name.startswith(".") and not f.is_symlink()
        ]
        folders = sorted((f for f in contents if f.is_dir()), key=lambda f: f.name.lower())
        files = sorted(
            (f for f in contents if f.is_file() and f.suffix.lower() == ".mindmap"),
            key=lambda f: -f.stat().st_mtime,
        )
        self.cards = []
        self.sheet = widget("cards")
        outer = layout(self.sheet, True, (0, 3, 6, 6), 16)
        self.scroll.setWidget(self.sheet)
        if folders:
            folders_grid = QGridLayout()
            folders_grid.setSpacing(10)
            for i, f in enumerate(folders):
                b = button(f.name, lambda p=f: self.go(p), "folder", "secondary")
                b.setMinimumWidth(0)
                b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                b.setToolTip(f.name)
                folders_grid.addWidget(b, i // 3, i % 3)
            outer.addLayout(folders_grid)
        self.grid = QGridLayout()
        self.grid.setSpacing(19)
        outer.addLayout(self.grid)
        self.empty = text("No matching maps", "head")
        self.empty.setAlignment(Qt.AlignCenter)
        outer.addWidget(self.empty)
        if not files:
            hero = QFrame()
            hero.setObjectName("card")
            wrap = layout(hero, margin=(30, 26, 27, 26), space=22)
            intro = layout(vertical=True, space=14)
            intro.addStretch()
            intro.addWidget(text("Start with an idea", "title"))
            tip = text(
                "Right-click empty space to create a bubble. Double-click and drag between bubbles to connect them."
            )
            tip.setWordWrap(True)
            tip.setMaximumWidth(375)
            tip.setStyleSheet("color:#666c81;")
            intro.addWidget(tip)
            actions = layout()
            actions.addWidget(button("New map", self.new, "plus", "primary"))
            actions.addWidget(button("Open example", self.sample, "arrange", "secondary"))
            actions.addStretch()
            intro.addSpacing(2)
            intro.addLayout(actions)
            intro.addStretch()
            wrap.addLayout(intro, 4)
            sample = Preview(thumbnail(model.example(), QSize(1200, 580)))
            sample.setFixedHeight(260)
            sample.setToolTip("Open a copy of the topology example")
            sample.setCursor(Qt.PointingHandCursor)
            sample.mouseReleaseEvent = lambda ev: (
                self.sample() if ev.button() == Qt.LeftButton else None
            )
            wrap.addWidget(sample, 6)
            outer.addWidget(hero)
        for f in files:
            self.cards.append(Card(self, f))
        self.filter()
        outer.addStretch()
        self.summary.setText(
            f"{len(files)} map" + ("s" if len(files) != 1 else "") + "   ·   Saved on this computer"
        )

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.columns != self.column_count():
            self.filter()

    def column_count(self):
        return min(5, max(1, (self.width() - 80) // 320))

    def filter(self):
        term = self.search.text().lower().strip()
        self.columns = self.column_count()
        i = 0
        for j in range(5):
            self.grid.setColumnStretch(j, int(j < self.columns))
        for card in self.cards:
            self.grid.removeWidget(card)
            show = term in card.name.lower() or (
                card.doc and any(term in model.plain(n).lower() for n in card.doc["nodes"].values())
            )
            card.setVisible(bool(show))
            if show:
                self.grid.addWidget(card, i // self.columns, i % self.columns)
                i += 1
        self.empty.setVisible(bool(self.cards and not i))

    def go(self, folder):
        self.owner.folder = folder
        self.refresh()

    def up(self):
        if self.folder != ROOT:
            self.go(self.folder.parent)

    def add_folder(self):
        name, ok = QInputDialog.getText(self, "New folder", "Folder name")
        if ok and name.strip():
            try:
                folder = self.folder / model.safe_name(name)
                folder.mkdir()
                self.go(folder)
            except OSError as err:
                QMessageBox.warning(self, "Cannot create folder", str(err))

    def write(self, doc, edit=True):
        path = model.free_path(self.folder, doc["title"])
        try:
            model.save(path, doc)
        except (ValueError, OSError) as err:
            QMessageBox.warning(self, "Cannot save", str(err))
            return
        if edit:
            self.owner.open_map(path)
        else:
            self.refresh()

    def manage_templates(self):
        TemplatePicker(self, self.owner, "manage").exec()

    def new(self):
        dialog = TemplatePicker(self, self.owner, "new")
        if dialog.exec():
            title = dialog.title.text().strip() or "Untitled map"
            self.write(model.new_map(title, dialog.design))

    def sample(self):
        self.write(model.example())

    def duplicate(self, doc):
        copy = deepcopy(doc)
        copy["title"] += " (copy)"
        self.write(copy, False)

    def move(self, path):
        new = QFileDialog.getExistingDirectory(self, "Move to a folder in My mind maps", str(ROOT))
        if not new:
            return
        folder = Path(new).resolve()
        if not folder.is_relative_to(ROOT.resolve()) or ".trash" in folder.parts:
            QMessageBox.warning(
                self, "Choose another folder", "Choose a folder inside My mind maps."
            )
            return
        if folder != self.folder:
            self.relocate(path, model.free_path(folder, path.stem))

    def relocate(self, src, dest):
        try:
            src.rename(dest)
            bak = src.with_suffix(".mindmap.bak")
            if bak.exists():
                bak.rename(dest.with_suffix(".mindmap.bak"))
        except OSError as err:
            QMessageBox.warning(self, "Could not move file", str(err))
        self.refresh()

    def rename(self, path, doc):
        title, ok = QInputDialog.getText(self, "Rename map", "Map name", text=doc["title"])
        if ok and title.strip() and title.strip() != doc["title"]:
            doc = deepcopy(doc)
            doc["title"] = title.strip()
            try:
                model.save(path, doc)
                self.relocate(path, model.free_path(self.folder, title))
            except OSError as err:
                QMessageBox.warning(self, "Cannot rename", str(err))

    def trash(self, path):
        if (
            QMessageBox.question(
                self,
                "Move to trash",
                "Move this map to the local trash? You can import it again later.",
            )
            == QMessageBox.Yes
        ):
            trash = ROOT / ".trash"
            trash.mkdir(exist_ok=True)
            self.relocate(path, model.free_path(trash, path.stem))

    def recover(self, path):
        self.import_path(path.with_suffix(".mindmap.bak"))

    def import_file(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Import a copy", str(self.folder), "Orbit maps (*.mindmap *.mindmap.bak)"
        )
        if f:
            self.import_path(Path(f))

    def import_path(self, path):
        try:
            self.write(model.load(path))
        except (ValueError, OSError) as err:
            QMessageBox.warning(self, "Import failed", str(err))


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Orbit  ·  Mind maps")
        self.setMinimumSize(820, 570)
        self.resize(1280, 820)
        self.folder = ROOT
        self.editor = None
        self.templates = model.TemplateStore(DATA / "templates.json")
        self.favorites = []
        try:
            colors = json.loads((DATA / "colors.json").read_text())
            self.favorites = [
                c for c in colors if isinstance(c, str) and QColor.isValidColorName(c)
            ][:16]
        except (OSError, ValueError, TypeError):
            pass
        self.library()

    def set_colors(self, colors):
        model.atomic(DATA / "colors.json", json.dumps(colors).encode())
        self.favorites = colors

    def library(self):
        self.editor = None
        self.home = Library(self)
        self.setCentralWidget(self.home)

    def open_map(self, path):
        try:
            doc = model.load(path)
        except (ValueError, OSError) as err:
            QMessageBox.warning(self, "Could not open map", str(err))
            return
        self.editor = Editor(self, path, doc)
        self.setCentralWidget(self.editor)
        self.editor.cv.setFocus()
        QTimer.singleShot(0, self.editor.cv.fit)

    def closeEvent(self, ev):
        if self.editor:
            self.editor.cv.setFocus()
            self.editor.cv.finish()
            if not self.editor.save():
                ev.ignore()
                return
        ev.accept()


def run():
    app = QApplication(sys.argv[:1])
    setup(app)
    DATA.mkdir(parents=True, exist_ok=True)
    ROOT.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(DATA / "app.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(
            None, "Orbit", "Orbit is already open or the local settings folder is unavailable."
        )
        return 0

    def error(kind, value, tb):
        log = DATA / "error.log"
        log.write_text("".join(traceback.format_exception(kind, value, tb)), encoding="utf-8")
        QMessageBox.warning(None, "Orbit", f"An error occurred.\n{value}\n\nDetails saved in {log}")

    sys.excepthook = error
    win = Window()
    win.showMaximized()
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():
        win.home.import_path(Path(sys.argv[1]))
    rc = app.exec()
    lock.unlock()
    return rc


if __name__ == "__main__":
    sys.exit(run())
