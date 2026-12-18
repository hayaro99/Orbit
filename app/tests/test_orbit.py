"""Run with python -m unittest discover -s tests -v from the app directory."""

import os
import random
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import drawing
import main
import model
import radial
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit
from ui import setup

app = QApplication.instance() or QApplication([])
setup(app)


def tick():
    app.processEvents()
    app.processEvents()


class Documents(unittest.TestCase):
    def test_roundtrip_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "a.mindmap"
            m = model.example()
            old = deepcopy(m)
            model.save(f, m)
            m["nodes"][m["root"]]["id"] = "é₁"
            model.save(f, m)
            self.assertEqual(model.load(f), m)
            self.assertEqual(model.load(f.with_suffix(".mindmap.bak")), old)
            m["edges"][0]["a"] = "missing"
            with self.assertRaises(ValueError):
                model.save(f, m)
            self.assertEqual(model.load(f)["nodes"][m["root"]]["id"], "é₁")

    def test_graph(self):
        m = model.new_map()
        a = model.add(m, 0, 0, "A")
        b = model.add(m, 3, 4, "B")
        self.assertIsNone(model.connect(m, a, a))
        self.assertIsNotNone(model.connect(m, a, b))
        self.assertIsNone(model.connect(m, b, a))
        self.assertFalse(model.valid_label(m, a, "B2"))
        m["root"] = a
        model.remove(m, {a})
        self.assertEqual(m["edges"], [])
        self.assertIsNone(m["root"])

    def test_layout(self):
        rng = random.Random(3)
        for size in (1, 2, 3, 9, 20, 50, 100):
            for case in range(10):
                m = model.new_map()
                keys = [
                    model.add(m, 0, 0, w=rng.randint(100, 300), h=rng.randint(60, 140))
                    for i in range(size)
                ]
                for i in range(1, size):
                    parent = 0 if case == 0 else i - 1 if case == 1 else rng.randrange(i)
                    model.connect(m, keys[parent], keys[i])
                m["root"] = keys[0]
                radial.arrange(m)
                ps = {k: (n["x"], n["y"]) for k, n in m["nodes"].items()}
                self.assertEqual(ps[keys[0]], (0, 0))
                self.assertEqual(radial.crossings(ps, [(e["a"], e["b"]) for e in m["edges"]]), 0)
                rects = [drawing.box(n) for n in m["nodes"].values()]
                for i, r in enumerate(rects):
                    self.assertFalse(any(r.intersects(b) for b in rects[i + 1 :]))

    def test_cycle_and_components(self):
        m = model.new_map()
        a, b, c, d, e, f, g, h = [model.add(m, 0, 0) for _ in range(8)]
        for u, v in [(a, b), (a, c), (a, d), (a, e), (b, d), (c, e), (f, g)]:
            model.connect(m, u, v)
        m["root"] = a
        radial.arrange(m)
        ps = {k: (n["x"], n["y"]) for k, n in m["nodes"].items()}
        self.assertEqual(len(set(ps.values())), 8)
        self.assertEqual(radial.crossings(ps, [(e["a"], e["b"]) for e in m["edges"]]), 0)

    def test_formula_and_exports(self):
        m = model.example()
        n = m["nodes"][
            model.add(
                m, 0, 350, r"$\operatorname{Emb}(M,W) \simeq \lim_k T_k \operatorname{Emb}(M,W)$"
            )
        ]
        labels = drawing.Labels()
        labels.refresh(m)
        self.assertGreater(n["w"], 250)
        doc = list(labels.cache.values())[-1]
        self.assertIn("\ufffc", doc.toPlainText())
        with tempfile.TemporaryDirectory() as root:
            for kind in ("PNG", "PDF", "SVG"):
                path = Path(root) / ("out." + kind.lower())
                drawing.export_map(m, labels, path, kind)
                self.assertGreater(path.stat().st_size, 3000)
                if kind == "PNG":
                    self.assertFalse(QImage(str(path)).isNull())
                elif kind == "PDF":
                    self.assertTrue(path.read_bytes().startswith(b"%PDF"))
                else:
                    self.assertTrue(ElementTree.parse(path).getroot().tag.endswith("svg"))


class Gestures(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.prev = main.ROOT
        main.ROOT = self.path
        self.win = main.Window()
        self.win.resize(1240, 880)
        self.win.show()
        self.win.activateWindow()
        tick()
        self.win.home.write(model.new_map("Project"))
        tick()
        self.ed = self.win.editor
        self.c = self.ed.cv
        self.v = self.c.viewport()
        self.c.setFocus()

    def tearDown(self):
        self.win.close()
        self.win.deleteLater()
        tick()
        main.ROOT = self.prev
        self.temp.cleanup()

    def add(self, pos, s):
        QTest.mouseClick(self.v, Qt.LeftButton, pos=pos)
        QTest.keyClicks(self.c, s)
        QTest.keyClick(self.c, Qt.Key_Return)
        tick()
        key = next(iter(self.c.sel))
        self.assertEqual(model.plain(self.c.ns[key]), s)
        return key

    def drag(self, a, b):
        QTest.mousePress(self.v, Qt.LeftButton, pos=a)
        QTest.mouseMove(self.v, b)
        QTest.mouseRelease(self.v, Qt.LeftButton, pos=b)
        tick()

    def test_movement_resizing_and_undo(self):
        pt = QPoint(240, 230)
        k = self.add(pt, "One")
        n = self.c.ns[k]
        x, y = n["x"], n["y"]
        self.drag(pt, pt + QPoint(80, 90))
        self.assertEqual((n["x"], n["y"]), (x + 80, y + 90))
        pos = self.c.mapFromScene(self.c.handles()[-1][0])
        self.drag(pos, pos + QPoint(64, 20))
        self.assertEqual((n["w"], n["h"]), (244, 100))
        QTest.keyClick(self.c, Qt.Key_Z, Qt.ControlModifier)
        self.assertEqual(self.c.ns[k]["w"], 180)
        QTest.keyClick(self.c, Qt.Key_Y, Qt.ControlModifier)
        self.assertEqual(self.c.ns[k]["w"], 244)
        QTest.keyClick(self.c, Qt.Key_D, Qt.ControlModifier)
        self.assertEqual(len(self.c.ns), 1)
        self.c.select([k])
        QTest.keyClick(self.c, Qt.Key_D, Qt.ControlModifier)
        self.assertEqual(len(self.c.ns), 2)
        QTest.keyClick(self.c, Qt.Key_Delete)
        self.assertEqual(len(self.c.ns), 1)

    def test_link_bend_format_and_layout(self):
        a, b = QPoint(360, 270), QPoint(760, 270)
        k = self.add(a, "Start")
        j = self.add(b, "End")
        QTest.mouseDClick(self.v, Qt.LeftButton, pos=a)
        QTest.mouseMove(self.v, b)
        QTest.mouseRelease(self.v, Qt.LeftButton, pos=b)
        tick()
        edge = self.c.m["edges"][0]
        self.assertEqual((edge["a"], edge["b"]), (k, j))
        self.assertFalse(edge["directed"])
        h = self.c.mapFromScene(self.c.bend_handle())
        self.drag(h, h + QPoint(0, 85))
        self.assertAlmostEqual(edge["bend"], 85)
        h = self.c.mapFromScene(self.c.bend_handle())
        QTest.mouseClick(self.v, Qt.RightButton, pos=h)
        tick()
        self.assertIs(self.ed.panel.edge, edge)
        self.ed.panel.page.findChild(QCheckBox).click()
        self.ed.panel.put("line", "Dotted")
        self.assertTrue(edge["directed"])
        self.assertEqual(edge["line"], "Dotted")
        old = deepcopy(self.c.m)
        self.ed.radial()
        self.assertEqual(edge["bend"], 0)
        self.ed.history(-1)
        self.assertEqual(old, self.c.m)
        self.ed.save()
        self.assertEqual(model.load(self.ed.path), old)

    def test_sidebar_words_and_manual_link(self):
        k = self.add(QPoint(320, 300), "First second")
        b = self.add(QPoint(780, 450), "Target")
        QTest.mouseClick(self.v, Qt.RightButton, pos=QPoint(320, 300))
        tick()
        panel = self.ed.panel
        self.assertTrue(panel.isVisible())
        self.assertEqual(panel.key, k)
        c = panel.editor.textCursor()
        c.setPosition(0)
        c.setPosition(5, QTextCursor.KeepAnchor)
        panel.editor.setTextCursor(c)
        panel.styles["bold"].click()
        panel.style("color", "#ff0000")
        panel.style("size", 25)
        n = self.c.ns[k]
        self.assertEqual(n["runs"][0]["text"], "First")
        self.assertTrue(n["runs"][0]["bold"])
        self.assertFalse(n["runs"][1]["bold"])
        self.assertEqual(n["runs"][0]["color"], "#ff0000")
        self.assertEqual(n["runs"][0]["size"], 25)
        field = next(x for x in panel.page.findChildren(QLineEdit) if "B2" in x.placeholderText())
        field.setText("B2")
        field.returnPressed.emit()
        self.assertEqual(self.c.m["edges"][0]["b"], b)
        panel.fields["y"].setValue(120)
        self.assertEqual(n["y"], -120)
        panel.put("shape", "Cloud")
        for s in ("Cloud", "Ellipse", "Rectangle", "Rounded"):
            panel.put("shape", s)
            self.assertTrue(drawing.shape(n).contains(drawing.center(n)))
        panel.editor.setPlainText("long phrase " * 28)
        tick()
        self.assertGreater(n["h"], 80)
        QTest.qWait(820)
        self.assertEqual(self.c.m, model.load(self.ed.path))

    def test_cancel_and_reopen(self):
        QTest.mouseClick(self.v, Qt.LeftButton, pos=QPoint(150, 180))
        QTest.keyClicks(self.c, "Discard")
        QTest.keyClick(self.c, Qt.Key_Escape)
        self.assertFalse(self.c.ns)
        k = self.add(QPoint(460, 340), "Keep")
        QTest.keyClick(self.c, Qt.Key_F2)
        QTest.keyClicks(self.c, " this")
        QTest.keyClick(self.c, Qt.Key_Return)
        self.assertEqual(model.plain(self.c.ns[k]), "Keep this")
        path = self.ed.path
        self.ed.home()
        tick()
        self.win.open_map(path)
        tick()
        self.assertEqual(model.plain(self.win.editor.cv.ns[k]), "Keep this")

    def test_cancel_after_autosave(self):
        QTest.mouseClick(self.v, Qt.LeftButton, pos=QPoint(320, 270))
        tick()
        self.assertTrue(self.c.item.hasFocus())
        QTest.keyClicks(app.focusWidget(), "A provisional idea")
        self.ed.save()
        self.assertEqual(len(model.load(self.ed.path)["nodes"]), 1)
        QTest.keyClick(app.focusWidget(), Qt.Key_Escape)
        self.ed.save()
        self.assertFalse(model.load(self.ed.path)["nodes"])

    def test_user_width_wraps(self):
        k = self.add(QPoint(430, 300), "A long description of an idea that needs wrapping")
        self.ed.inspect(k, None)
        self.ed.panel.fields["w"].setValue(140)
        n = self.c.ns[k]
        self.assertEqual(n["w"], 140)
        self.assertGreater(n["h"], 80)
        self.ed.save()
        m = model.load(self.ed.path)
        drawing.Labels().refresh(m)
        self.assertEqual(m["nodes"][k]["w"], 140)

    def test_link_two_clicks_and_zoom(self):
        a, b = QPoint(320, 310), QPoint(740, 350)
        k = self.add(a, "Start")
        target = self.add(b, "End")
        QTest.mouseDClick(self.v, Qt.LeftButton, pos=a)
        QTest.mouseRelease(self.v, Qt.LeftButton, pos=a)
        QTest.mouseMove(self.v, b)
        QTest.mouseClick(self.v, Qt.LeftButton, pos=b)
        self.assertEqual(self.c.m["edges"][0]["a"], k)
        self.assertEqual(self.c.m["edges"][0]["b"], target)
        self.c.scale_at(2, a)
        self.assertLess((self.c.mapToScene(a) - drawing.center(self.c.ns[k])).manhattanLength(), 2)

    def test_folder_search_and_recovery(self):
        self.add(QPoint(420, 260), "An important idea")
        self.ed.save()
        self.add(QPoint(710, 450), "Another")
        self.ed.save()
        self.ed.home()
        tick()
        home = self.win.home
        home.search.setText("important")
        self.assertTrue(home.cards[0].isVisible())
        home.search.setText("missing")
        self.assertFalse(home.cards[0].isVisible())
        folder = self.path / "Lectures"
        folder.mkdir()
        home.go(folder)
        home.recover(self.ed.path)
        tick()
        self.assertEqual(self.win.editor.path.parent, folder)
        self.assertEqual(len(self.win.editor.cv.ns), 1)

    def test_100_bubbles(self):
        m = self.c.m
        keys = []
        for i in range(100):
            k = model.add(m, 0, 0, "Concept " + str(i))
            keys.append(k)
            if i:
                model.connect(m, keys[(i - 1) // 4], k)
        self.c.labels.refresh(m)
        self.ed.radial()
        tick()
        start = time.perf_counter()
        for i in range(24):
            self.c.ns[keys[1]]["x"] += 1
            self.v.repaint()
            tick()
        print("100 bubbles, mean redraw (ms)", round(1000 * (time.perf_counter() - start) / 24, 2))
        self.assertEqual(len(m["edges"]), 99)


if __name__ == "__main__":
    unittest.main()
