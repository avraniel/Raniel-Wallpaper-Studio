import os
import subprocess
import sys
from textwrap import dedent
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Q_RETURN_ARG, QEventLoop, QMetaObject, QObject, QPoint, QPointF, QSettings, QUrl, Qt, qInstallMessageHandler
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from studio.controller import Studio
from studio.geometry import cyclic_index
from studio.library import PreviewProvider, scan
from studio.preferences import LAYOUTS, THEMES, preset_options
from studio.windows import DesktopWallpaper, Hotkey, Monitor

ROOT = Path(__file__).resolve().parents[1]
APP = QApplication.instance() or QApplication([])


class PickerTests(unittest.TestCase):
    def test_startup_with_and_without_existing_instance(self):
        startup = dedent("""
            import sys
            from pathlib import Path
            from unittest.mock import patch

            from PySide6.QtCore import QLockFile, QTimer
            from PySide6.QtWidgets import QApplication, QSystemTrayIcon

            import run_studio

            directory = Path(sys.argv[1])
            lock = QLockFile(str(directory / "studio.lock"))
            if sys.argv[2] == "locked":
                assert lock.tryLock(0)
            handoff = sys.argv[2] == "handoff"
            sys.argv = ["run_studio.py"] if handoff else ["run_studio.py", "--background"]

            def create_app(arguments):
                app = QApplication(arguments)
                QTimer.singleShot(100, lambda: check_handoff(app) if handoff else app.quit())
                return app

            def check_handoff(app):
                try:
                    picker = next(window for window in app.topLevelWindows()
                                  if window.isVisible() and window.title() == "Raniel Wallpaper Studio")
                    studio = picker.property("studio")
                    studio.openLibrary()
                    library = next(window for window in app.topLevelWindows()
                                   if window.objectName() == "wallpaperLibrary")
                    assert not picker.isVisible()
                    assert library.isVisible()
                    studio.show()
                    assert picker.isVisible()
                    studio.openLibrary()
                    assert not picker.isVisible() and library.isVisible()
                except Exception:
                    import traceback
                    traceback.print_exc()
                    app.exit(1)
                else:
                    app.quit()

            with (
                patch.object(run_studio, "QStandardPaths") as paths,
                patch.object(run_studio, "QApplication", side_effect=create_app),
                patch.object(run_studio, "DesktopWallpaper", return_value=None),
                patch.object(QSystemTrayIcon, "isSystemTrayAvailable", return_value=False),
            ):
                paths.writableLocation.return_value = str(directory)
                sys.exit(run_studio.main())
        """)
        for mode, expected_code in (("locked", 2), ("unlocked", 0), ("handoff", 0)):
            with self.subTest(mode=mode), TemporaryDirectory() as directory:
                result = subprocess.run(
                    [sys.executable, "-c", startup, directory, mode],
                    cwd=ROOT, capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(result.returncode, expected_code, result.stderr)


    def test_cyclic_index(self):
        self.assertEqual([cyclic_index(value, 3) for value in (-1, 0, 3, 7)], [2, 0, 0, 1])
        self.assertEqual(cyclic_index(0, 0), -1)

    def test_scan_filters_and_sorts(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            image = QImage(20, 10, QImage.Format_RGB32)
            image.fill("#abcabc")
            for name in ("Zulu.jpg", "alpha.png", "ignored.webp"):
                self.assertTrue(image.save(str(folder / name), "PNG"))
            (folder / "bad.jpg").write_text("bad")
            self.assertEqual([path.name for path in scan(folder)], ["alpha.png", "Zulu.jpg"])

    def test_realtime_picker_and_native_apply_arguments(self):
        class FakeDesktop:
            applied = []
            fail_apply = False

            def monitors(self):
                return [Monitor("display-b", (1920, 0, 4480, 1440))]

            def apply(self, path, monitor):
                if self.fail_apply:
                    raise OSError("Wallpaper service unavailable")
                self.applied.append((path.name, monitor))

            def close(self):
                pass

        messages = []
        previous_handler = qInstallMessageHandler(lambda level, context, message: messages.append(message))
        try:
            with TemporaryDirectory() as directory:
                folder = Path(directory)
                for index, color in enumerate(("#20aab1", "#244cd3", "#e43d48")):
                    image = QImage(1780, 1000, QImage.Format_RGB32)
                    image.fill(color)
                    self.assertTrue(image.save(str(folder / f" wallpaper # {index}.jpg")))
                desktop = FakeDesktop()
                studio = Studio(QSettings(str(folder / "settings.ini"), QSettings.IniFormat), desktop)
                engine = QQmlApplicationEngine()
                engine.addImageProvider("preview", PreviewProvider(folder / "previews"))
                engine.setInitialProperties({"studio": studio})
                engine.load(QUrl.fromLocalFile(str(ROOT / "studio/qml/Picker.qml")))
                self.assertTrue(engine.rootObjects(), messages)
                window = engine.rootObjects()[0]
                studio.attach(window)
                window.setGeometry(0, 0, 1100, 500)
                window.show()
                studio.refreshMonitors()
                self.assertIn("2560×1440", studio.monitorLabels[1])
                studio.setMonitor(1)
                studio.load(folder)
                for _ in range(100):
                    QTest.qWait(20)
                    if len(list((folder / "previews").glob("*.jpg"))) == 3:
                        break
                self.assertEqual(studio.count, 3)
                for _ in range(60):
                    QTest.qWait(30)
                    frame = window.grabWindow()
                    self.assertFalse(frame.isNull(), messages)
                    pixel = frame.pixelColor(frame.width() // 2, frame.height() // 2)
                    if pixel.green() > 130:
                        break
                self.assertGreater(pixel.green(), 130, (pixel.name(), messages))
                if capture := os.environ.get("RANIEL_TEST_CAPTURE"):
                    self.assertTrue(frame.save(capture))
                self.assertEqual(len(list((folder / "previews").glob("*.jpg"))), 3)
                cache_image = QImage(str(next((folder / "previews").glob("*.jpg"))))
                self.assertEqual(cache_image.width(), 1440)
                deck = window.findChild(QObject, "sliceDeck")
                window.requestActivate()
                QTest.keyClick(window, Qt.Key_Left)
                QTest.keyClick(window, Qt.Key_Left)
                QTest.keyClick(window, Qt.Key_Right)
                self.assertEqual(deck.property("target"), -1)
                QTest.qWait(380)
                self.assertAlmostEqual(deck.property("cursorPosition"), -1)
                toast = window.findChild(QObject, "wallpaperAppliedToast")
                self.assertIsNotNone(toast)
                self.assertFalse(toast.property("visible"))
                desktop.fail_apply = True
                with self.assertLogs("root", level="ERROR"):
                    QTest.keyClick(window, Qt.Key_Return)
                self.assertTrue(window.isVisible())
                self.assertIn("Could not apply", studio.message)
                self.assertFalse(toast.property("visible"))
                self.assertEqual(desktop.applied, [])
                desktop.fail_apply = False
                QTest.keyClick(window, Qt.Key_Return)
                self.assertEqual(desktop.applied, [(" wallpaper # 2.jpg", "display-b")])
                self.assertFalse(window.isVisible())
                self.assertTrue(toast.property("visible"))
                self.assertEqual(toast.property("wallpaper"), " wallpaper # 2")
                toast.hide()
                studio.setOption("appliedNotice", False)
                self.assertTrue(studio.applyPath(str(folder / " wallpaper # 2.jpg")))
                self.assertFalse(toast.property("visible"))
                self.assertEqual(studio.message, "")
                window.show()
                wheel = QWheelEvent(QPointF(550, 250), QPointF(550, 250), QPoint(),
                                    QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                                    Qt.NoScrollPhase, False)
                APP.sendEvent(window, wheel)
                self.assertEqual(deck.property("target") % studio.count, 0)
                studio.setOption("angle", 30)
                self.assertEqual(studio.options["angle"], 30)
                QTest.keyClick(window, Qt.Key_F2)
                APP.processEvents(QEventLoop.AllEvents)
                self.assertTrue(window.findChild(QObject, "geometrySettings").property("visible"))
                studio.reset()
                self.assertEqual(studio.options["angle"], -14)
                window.setProperty("configuring", False)

                studio.setOption("blur", True)
                studio.setOption("reflections", True)
                for layout in LAYOUTS:
                    for theme in THEMES:
                        with self.subTest(layout=layout, theme=theme):
                            studio.setOption("layout", layout)
                            studio.setOption("theme", theme)
                            APP.processEvents(QEventLoop.AllEvents)
                            self.assertEqual(deck.property("mode"), layout)
                            self.assertTrue(window.isVisible())
                            self.assertFalse(window.grabWindow().isNull(), messages)

                studio.setOption("layout", "grid")
                studio.setQuery("# 2")
                self.assertEqual(studio.count, 1)
                studio.toggleFavorite()
                self.assertTrue(studio.favorite)
                studio.setFavoritesOnly(True)
                studio.setQuery("")
                self.assertEqual(studio.count, 1)
                self.assertIn("# 2", studio.title)
                studio.setOption("theme", "adaptive")
                for _ in range(60):
                    QTest.qWait(20)
                    if studio.accent != "#96b8ff":
                        break
                self.assertNotEqual(studio.accent, "#96b8ff")
                for thumbnail in (folder / "previews").glob("*-small.jpg"):
                    image = QImage(str(thumbnail))
                    self.assertLessEqual(image.width(), 480)
                    self.assertLessEqual(image.height(), 300)
                self.assertTrue(list((folder / "previews").glob("*-small.jpg")))
                studio.setOption("accent", "#40a4ef")
                self.assertEqual(studio.accent, "#40a4ef")
                studio.savePreset("Ocean")
                preset = folder / "ocean.json"
                with patch("studio.controller.QFileDialog.getSaveFileName", return_value=(str(preset), "")):
                    studio.exportPreset()
                self.assertTrue(preset.is_file())
                studio.reset()
                with patch("studio.controller.QFileDialog.getOpenFileName", return_value=(str(preset), "")):
                    studio.importPreset()
                self.assertEqual(studio.options["layout"], "grid")
                self.assertEqual(studio.accent, "#40a4ef")
                studio.reset()
                studio.loadPreset("Ocean")
                self.assertEqual(studio.options["accent"], "#40a4ef")
                studio.setFavoritesOnly(False)
                studio.showMessage("")
                studio.setOption("layout", "island")
                QTest.qWait(350)
                grip = window.findChild(QObject, "islandGrip")
                self.assertIsNotNone(grip)
                self.assertTrue(grip.property("visible"))
                handle_point = grip.mapToScene(QPointF(15, 15)).toPoint()
                start = window.position()
                QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, handle_point)
                self.assertIsNotNone(studio._island_drag, (handle_point, window.geometry(), messages))
                QTest.mouseMove(window, handle_point + QPoint(45, 28))
                QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, handle_point)
                saved = window.position()
                self.assertEqual(saved, start + QPoint(45, 28))
                self.assertIsNotNone(studio.settings.value("islandX"))
                window.hide()
                studio.show()
                self.assertEqual(window.position(), saved)
                collapsed_width = window.width()
                toggle = window.findChild(QObject, "islandToggle")
                toggle_point = toggle.mapToScene(QPointF(35, 15)).toPoint()
                QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, toggle_point)
                QTest.qWait(350)
                self.assertGreater(window.width(), collapsed_width)
                toggle_point = toggle.mapToScene(QPointF(35, 15)).toPoint()
                QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, toggle_point)
                QTest.qWait(350)
                self.assertEqual(window.position(), saved)
                studio.setOption("islandDrag", False)
                self.assertFalse(grip.property("visible"))
                self.assertNotEqual(window.position(), saved)
                studio.setOption("islandDrag", True)
                self.assertEqual(window.position(), saved)
                studio.setOption("layout", "radial")
                QTest.qWait(420)
                radial = window.findChild(QObject, "radialFan")
                self.assertIsNotNone(radial)
                self.assertEqual(window.geometry(), window.screen().geometry())
                counter = window.findChild(QObject, "radialCounter")
                self.assertTrue(counter.property("visible"))
                self.assertEqual(counter.property("indexLabel"), f"{studio.ordinal:02d}")
                deck.forceActiveFocus()
                QTest.keyClick(window, Qt.Key_Right)
                self.assertEqual(counter.property("indexLabel"), f"{studio.ordinal:02d}")
                QTest.keyClick(window, Qt.Key_Left)
                QTest.qWait(420)
                before_apply = len(desktop.applied)
                deck.forceActiveFocus()
                QTest.keyClick(window, Qt.Key_Return)
                self.assertTrue(radial.property("applying"))
                QTest.qWait(700)
                self.assertEqual(len(desktop.applied), before_apply + 1)
                self.assertFalse(window.isVisible())
                studio.show()
                QTest.qWait(120)
                confirm = window.property("recyclePrompt")
                selected = studio.selectedPath
                point = QMetaObject.invokeMethod(window, "recycleButtonCenter", Q_RETURN_ARG(QPointF)).toPoint()
                QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point)
                self.assertTrue(confirm.property("visible"))
                self.assertEqual(confirm.property("path"), selected)
                self.assertTrue(QMetaObject.invokeMethod(confirm, "reject"))
                self.assertTrue(Path(selected).exists())
                with patch("studio.shelf.recycle_file", side_effect=lambda path, _: Path(path).unlink()) as remove:
                    QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point)
                    self.assertTrue(QMetaObject.invokeMethod(confirm, "accept"))
                    for _ in range(50):
                        if studio.message.startswith("Moved"):
                            break
                        QTest.qWait(20)
                    remove.assert_called_once_with(selected, studio.library.cancelled)
                    self.assertTrue(studio.message.startswith("Moved"))
                    self.assertEqual(studio.count, 2)
                studio.setOption("layout", "slice")
                window.setProperty("configuring", True)
                APP.processEvents(QEventLoop.AllEvents)
                self.assertTrue(window.findChild(QObject, "geometrySettings").property("visible"))
                window.hide()
                studio.close()
                del window, deck, engine
                APP.processEvents()
                self.assertFalse([message for message in messages if "qml:" in message or "ShaderEffect" in message], messages)
        finally:
            qInstallMessageHandler(previous_handler)

    def test_preset_validation(self):
        options = preset_options({"version": 1, "options": {"angle": 100, "visibleCount": 4}})
        self.assertEqual(options["angle"], 30)
        self.assertIn(options["visibleCount"], (3, 5))
        with self.assertRaises(ValueError):
            preset_options({"version": 1, "options": {"layout": "invalid"}})
        with self.assertRaises(ValueError):
            preset_options({"version": 1, "options": {"angle": float("nan")}})

    def test_wallpaper_reconnects_after_explorer_disconnect(self):
        desktop = DesktopWallpaper.__new__(DesktopWallpaper)
        desktop.pointer = object()
        results = iter((-2147023174, 0))
        with (
            patch.object(desktop, "_method", return_value=lambda *_: next(results)) as method,
            patch.object(desktop, "_release") as release,
            patch.object(desktop, "_connect") as connect,
        ):
            desktop.apply(Path("wallpaper.jpg"), "monitor-id")
            self.assertEqual(method.call_count, 2)
            release.assert_called_once()
            connect.assert_called_once()

    def test_wallpaper_does_not_retry_access_denied(self):
        desktop = DesktopWallpaper.__new__(DesktopWallpaper)
        desktop.pointer = object()
        with (
            patch.object(desktop, "_method", return_value=lambda *_: -2147024891),
            patch.object(desktop, "_connect") as connect,
        ):
            with self.assertRaisesRegex(OSError, "0x80070005"):
                desktop.apply(Path("wallpaper.jpg"), None)
            connect.assert_not_called()

    def test_native_monitor_enumeration_is_read_only(self):
        try:
            desktop = DesktopWallpaper()
        except PermissionError as error:
            self.skipTest(str(error))
        try:
            monitors = desktop.monitors()
            self.assertTrue(monitors)
            for monitor in monitors:
                self.assertIsInstance(desktop.current(monitor.device_id), str)
        finally:
            desktop.close()

    def test_global_hotkey_dispatch(self):
        import ctypes
        triggered = []
        hotkey = Hotkey(lambda: triggered.append(True), "Ctrl+Alt+Shift+F10")
        if not hotkey.registered:
            self.skipTest(f"Test hotkey is already unavailable ({hotkey.error})")
        APP.installNativeEventFilter(hotkey)
        try:
            user = ctypes.windll.user32
            from ctypes import wintypes
            user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            self.assertTrue(user.PostMessageW(hotkey.handle, 0x0312, hotkey.identifier, 0))
            QTest.qWait(100)
            self.assertEqual(triggered, [True])
            previous_id = hotkey.identifier
            with self.assertRaises(ValueError):
                hotkey.configure("W")
            self.assertEqual(hotkey.identifier, previous_id)
            self.assertEqual(hotkey.configure("Shift+Ctrl+Alt+F9"), "Ctrl+Alt+Shift+F9")
            user.PostMessageW(hotkey.handle, 0x0312, previous_id, 0)
            user.PostMessageW(hotkey.handle, 0x0312, hotkey.identifier, 0)
            QTest.qWait(100)
            self.assertEqual(triggered, [True, True])
        finally:
            APP.removeNativeEventFilter(hotkey)
            hotkey.close()

