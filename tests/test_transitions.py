from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
from PySide6.QtTest import QTest

from studio.transitions import Effect, Transitions
from studio.windows import Monitor
from test_catalog import APP, create_image, wait_for

SOURCE = Path(__file__).resolve().parents[1] / "studio" / "qml" / "DesktopTransition.qml"


class FakeSurface:
    def __init__(self):
        self.live = True
        self.bounds = []

    def find_host(self):
        return object()

    def creation_context(self, host):
        return nullcontext()

    def attach(self, hwnd, host, bounds):
        self.bounds.append(bounds)

    def attached(self, hwnd, host):
        return self.live

    def place(self, hwnd, host, bounds):
        pass


class FakeDesktop:
    def __init__(self, path):
        self.path = path
        self.layout = 4

    def monitors(self):
        return [Monitor("one", (0, 0, 640, 480)), Monitor("two", (640, 0, 960, 240))]

    def current(self, monitor):
        return str(self.path)

    def position(self):
        return self.layout


class TransitionTests(unittest.TestCase):
    def test_shader_renders_endpoints_and_different_mids(self):
        with TemporaryDirectory() as directory:
            first, second = Path(directory) / "old.png", Path(directory) / "new.png"
            for path, width, height, color in ((first, 1920, 1080, "#fe0000"), (second, 3840, 2160, "#0000fe")):
                image = QImage(width, height, QImage.Format_RGB32)
                image.fill(color)
                self.assertTrue(image.save(str(path)))
            del image
            engine = QQmlApplicationEngine()
            component = QQmlComponent(engine, QUrl.fromLocalFile(str(SOURCE)))
            midpoints = set()
            for effect in list(Effect)[1:]:
                with self.subTest(effect=effect):
                    win = component.createWithInitialProperties({
                        "before": QUrl.fromLocalFile(str(first)), "after": QUrl.fromLocalFile(str(second)),
                        "effectMode": int(effect), "duration": 250,
                        "width": 320, "height": 240, "displayAspect": 4 / 3,
                    })
                    self.assertIsNotNone(win, component.errorString())
                    try:
                        self.assertTrue(wait_for(lambda: win.property("ready")))
                        win.show()
                        QTest.qWait(120)
                        frame = win.grabWindow()
                        self.assertFalse(frame.isNull())
                        self.assertGreater(frame.pixelColor(10, 10).red(), 230)
                        win.setProperty("progress", .44)
                        QTest.qWait(40)
                        frame = win.grabWindow()
                        midpoints.add(tuple(frame.pixelColor(round(frame.width() * x), round(frame.height() * y)).name()
                                            for x, y in ((.1, .1), (.8, .2), (.5, .5), (.7, .8))))
                        win.setProperty("progress", 1.)
                        QTest.qWait(40)
                        self.assertGreater(win.grabWindow().pixelColor(10, 10).blue(), 230)
                    finally:
                        win.hide()
                        win.deleteLater()
                        APP.processEvents()
            self.assertGreaterEqual(len(midpoints), 4)

    def test_single_display_interrupt_all_displays_and_host_loss(self):
        with TemporaryDirectory() as directory:
            first, second, third = (Path(directory) / name for name in ("old.png", "next.png", "last.png"))
            for path, color in zip((first, second, third), ("#e33321", "#2f6dce", "#35e777")):
                create_image(path, color)
            desktop = FakeDesktop(first)
            host = FakeSurface()
            calls = []
            engine = QQmlApplicationEngine()
            def commit(*args):
                calls.append(args)
                if player.windows:
                    self.assertTrue(all(win.property("presented") and not win.property("running")
                                        for win, _, _ in player.windows))
                return True

            player = Transitions(engine, SOURCE, desktop, commit)
            try:
                player.surface = host
                self.assertTrue(player.start(second, "two", Effect.CIRCLE, 250))
                self.assertEqual(host.bounds, [(640, 0, 960, 240)])
                self.assertTrue(player.start(third, None, Effect.SLIDE, 160))
                self.assertEqual(len(player.windows), 2)
                self.assertTrue(wait_for(lambda: not player.windows, 5000))
                self.assertEqual(calls, [(third, None)])

                self.assertTrue(player.start(second, "one", Effect.CROSSFADE, 200))
                host.live = False
                self.assertTrue(wait_for(lambda: calls[-1] == (second, "one")))
                self.assertFalse(player.windows)
                self.assertFalse(player.timer.isActive())

                desktop.layout = 2
                self.assertFalse(player.start(third, "one", Effect.ZOOM, 200))
                desktop.layout = 4
                desktop.path = Path(directory) / "missing.png"
                self.assertFalse(player.start(third, "one", Effect.ZOOM, 200))
                self.assertEqual(len(calls), 2)

                desktop.path = first
                host.live = True
                self.assertTrue(player.start(second, "one", Effect.CIRCLE, 800))
                self.assertTrue(wait_for(lambda: player.phase == "playing"))
                self.assertEqual(calls[-1], (second, "one"))
                host.live = False
                self.assertTrue(wait_for(lambda: not player.windows))
                self.assertEqual(len(calls), 3)
            finally:
                player.cancel()
                APP.processEvents()
