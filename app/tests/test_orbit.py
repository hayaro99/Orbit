"""Run with python -m unittest discover -s tests -v from the app directory."""

import json
import os
import random
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import drawing
import main
import model
import radial
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QImage, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit
from templates import Designer, TemplatePicker
from ui import Combo, Number, setup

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

    def test_templates_are_local_and_maps_keep_a_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "templates.json"
            store = model.TemplateStore(path)
            design = model.classic_design()
            design.update(background="#15254c", palette=["#fecc22"])
            design["text"].update(font="Cambria", size=18, italic=True)
            design["bubble"].update(shape="Cloud", w=231, h=115)
            design["link"].update(directed=True, line="Dotted")
            store.save("Séminaire", design, make_default=True)
            store = model.TemplateStore(path)
            self.assertEqual(store.default, "Séminaire")
            m = model.new_map("Notes", store.items[store.default])
            m["design"]["palette"][0] = "#cccccc"
            self.assertEqual(store.items["Séminaire"], design)
            store.save("Talks", model.classic_design(), original="Séminaire")
            self.assertEqual(model.TemplateStore(path).default, "Talks")
            with self.assertRaises(ValueError):
                store.save("talks", design)
            store.delete("Talks")
            self.assertEqual(model.TemplateStore(path).default, "Classic")
            f = Path(folder) / "notes.mindmap"
            model.save(f, m)
            m = model.load(f)
            self.assertEqual(m["design"]["background"], "#15254c")
            self.assertEqual(m["design"]["palette"], ["#cccccc"])
            a, b = model.add(m, 0, 0, "A"), model.add(m, 300, 0, "B")
            self.assertEqual(m["nodes"][a]["runs"], [dict(text="A", **design["text"])])
            self.assertEqual(m["nodes"][a]["shape"], "Cloud")
            edge = model.connect(m, a, b)
            self.assertTrue(edge["directed"])
            self.assertEqual(edge["line"], "Dotted")

    def test_legacy_map_and_invalid_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.mindmap"
            legacy = model.new_map()
            k = model.add(legacy, 0, 0, fill="#accdee")
            legacy["nodes"][k]["runs"] = [{"text": "Old"}]
            del legacy["design"]
            path.write_text(json.dumps(legacy))
            m = model.load(path)
            self.assertEqual(m["design"], model.classic_design())
            self.assertEqual(m["nodes"], legacy["nodes"])
            for field, value in (("background", "bad"), ("palette", ["#123456"] * 17)):
                with self.assertRaises(ValueError):
                    model.validate_design(dict(m["design"], **{field: value}))
            settings = Path(folder) / "templates.json"
            settings.write_text("invalid")
            store = model.TemplateStore(settings)
            self.assertEqual(store.default, "Classic")
            with self.assertRaises(OSError):
                store.save("Notes", model.classic_design())
            self.assertEqual(settings.read_text(), "invalid")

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
                rects = []
                for n in m["nodes"].values():
                    pad = (radial.BUBBLE_GAP + n["weight"]) / 2 - 0.001  # rounded coordinates
                    rects.append(drawing.box(n).adjusted(-pad, -pad, pad, pad))
                for i, r in enumerate(rects):
                    self.assertFalse(any(r.intersects(b) for b in rects[i + 1 :]))

    def test_arrange_gap_follows_outline_and_height(self):
        m = model.new_map()
        a = m["root"] = model.add(m, 0, 0, w=310, h=80, weight=2)
        b = model.add(m, 0, 0, w=170, h=60, weight=4)
        model.connect(m, a, b)
        for gap in (5, 18, 30):
            with patch.object(radial, "BUBBLE_GAP", gap):
                radial.arrange(m)
            self.assertEqual(m["nodes"][b]["x"], 0)
            self.assertEqual(m["nodes"][b]["y"], -(70 + 3 + gap))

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
        self.prev, self.prev_data = main.ROOT, main.DATA
        main.DATA = self.path / ".settings"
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
        main.ROOT, main.DATA = self.prev, self.prev_data
        self.temp.cleanup()

    def add(self, pos, s):
        QTest.mouseClick(self.v, Qt.RightButton, pos=pos)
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

    def test_designer_and_new_map(self):
        self.ed.home()
        store = self.win.templates
        d = Designer(self.win, store, store.items["Classic"], ["#aabcde"])
        d.show()
        tick()
        d.name.setText("Lecture")
        d.preferred.setChecked(True)
        for combo in d.findChildren(Combo):
            if combo.findText("Rounded") >= 0:
                combo.setCurrentText("Rounded")
        next(x for x in d.findChildren(Number) if x.value() == 14).setValue(17)
        next(x for x in d.findChildren(QCheckBox) if x.text() == "Bold").click()
        with patch("templates.choose_color", return_value=("#cc8800", d.design["palette"])):
            d.slots[2].click()
        d.save()
        self.assertEqual(store.default, "Lecture")
        self.assertIsNone(store.items["Classic"]["palette"])
        with patch.object(TemplatePicker, "exec", return_value=True):
            self.win.home.new()
        tick()
        self.ed = self.win.editor
        self.c = self.ed.cv
        self.v = self.c.viewport()
        self.c.setFocus()
        k = self.add(QPoint(320, 320), "Proof")
        n = self.c.ns[k]
        self.assertEqual(n["shape"], "Rounded")
        self.assertEqual(n["runs"][0]["size"], 17)
        self.assertTrue(n["runs"][0]["bold"])
        self.assertEqual(self.c.m["design"]["palette"][:3], ["#aabcde", "#ffffff", "#cc8800"])

    def test_apply_and_change_background(self):
        k = self.add(QPoint(260, 260), "Original")
        original = deepcopy(self.c.m)
        design = model.classic_design()
        design.update(background="#233344", palette=["#123456"])
        design["bubble"].update(shape="Rectangle", w=250)
        self.win.templates.save("Night", design, make_default=True)
        with patch.object(TemplatePicker, "exec", return_value=True):
            self.ed.apply_template()
        self.assertEqual(self.c.ns[k], original["nodes"][k])
        self.assertEqual(self.c.m["design"], design)
        self.ed.history(-1)
        self.assertEqual(self.c.m, original)
        self.ed.history(1)
        j = self.add(QPoint(700, 260), "New")
        self.assertEqual(self.c.ns[j]["shape"], "Rectangle")
        bg, palette = "#abc123", ["#cafe00"] * 16
        with patch("editor.choose_color", return_value=(bg, palette)):
            self.ed.background()
        self.assertEqual(self.v.grab().toImage().pixelColor(2, 2).name(), bg)
        self.assertEqual(self.win.templates.items["Night"], design)
        self.assertEqual(self.win.favorites, [])
        self.ed.history(-1)
        self.assertEqual(self.c.m["design"], design)
        self.ed.history(1)
        self.ed.save()
        m = model.load(self.ed.path)
        self.assertEqual(m["design"]["background"], bg)
        self.assertEqual(m["design"]["palette"], palette)
        self.assertEqual(drawing.thumbnail(m, QSize(300, 170)).pixelColor(0, 0).name(), bg)
        png = self.path / "map.png"
        svg = self.path / "map.svg"
        drawing.export_map(m, self.c.labels, png, "PNG")
        drawing.export_map(m, self.c.labels, svg, "SVG")
        self.assertEqual(QImage(str(png)).pixelColor(1, 1).name(), bg)
        self.assertIn(bg, svg.read_text(encoding="utf-8").lower())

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
        QTest.mouseClick(self.v, Qt.RightButton, pos=QPoint(150, 180))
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
        QTest.mouseClick(self.v, Qt.RightButton, pos=QPoint(320, 270))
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
