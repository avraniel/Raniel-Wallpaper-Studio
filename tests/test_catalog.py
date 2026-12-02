from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
import time
from unittest.mock import Mock, patch

from PySide6.QtCore import QObject, QPointF, QSettings, Qt, QUrl, qInstallMessageHandler
from PySide6.QtGui import QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from studio.catalog import Catalog
from studio.controller import Studio
from studio.library import PreviewProvider
from studio.recycle import WINDOWS_WALLPAPERS, is_windows_wallpaper, recycle_file

APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parents[1]


def create_image(path, color):
    image = QImage(240, 135, QImage.Format_RGB32)
    image.fill(color)
    if not image.save(str(path)):
        raise OSError(path)


def wait_for(predicate, milliseconds=5000):
    for _ in range(milliseconds // 25):
        if predicate():
            return True
        QTest.qWait(25)
    return predicate()


class CatalogTests(unittest.TestCase):
    def test_windows_wallpapers_and_access_denied(self):
        protected = WINDOWS_WALLPAPERS / "Windows" / "img0.jpg"
        self.assertTrue(is_windows_wallpaper(protected))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "disposable.txt"
            path.write_text("test file")
            self.assertFalse(is_windows_wallpaper(path))
            cancelled = Mock()
            cancelled.wait.return_value = False
            with patch("studio.recycle.QFile") as file:
                file.return_value.moveToTrash.return_value = False
                file.return_value.errorString.return_value = "Unknown error 0x80270021"
                with self.assertRaisesRegex(PermissionError, "Windows denied access"):
                    recycle_file(str(path), cancelled)
                file.return_value.moveToTrash.assert_called_once()
            self.assertTrue(path.is_file())

    def test_recycle_retries_while_file_is_temporarily_busy(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "disposable.txt"
            path.write_text("test file")
            cancelled = Mock()
            cancelled.wait.return_value = False
            with patch("studio.recycle.QFile") as file:
                file.return_value.moveToTrash.side_effect = [False, True]
                file.return_value.errorString.return_value = "Sharing violation"
                recycle_file(str(path), cancelled)
                self.assertEqual(file.return_value.moveToTrash.call_count, 2)
                self.assertEqual(cancelled.wait.call_args.args, (.15,))

    def test_metadata_duplicates_and_watched_folder_lifecycle(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            first, second = base / "first", base / "second"
            first.mkdir()
            second.mkdir()
            original, copy = first / "Sun.png", second / "Sun copy.png"
            create_image(original, "#ef1824")
            shutil.copyfile(original, copy)

            db = Catalog(base / "catalog.sqlite3")
            db.add_folder(first)
            db.add_folder(second)
            db.refresh(db.folders(), {str(original).casefold()})
            by_path = {row["path"]: row for row in db.rows()}
            item = by_path[str(original)]
            self.assertEqual((item["width"], item["height"], item["hue"], item["copies"]), (240, 135, 0, 2))
            self.assertEqual(item["size"], original.stat().st_size)
            self.assertTrue(item["favorite"])
            self.assertEqual(item["digest"], by_path[str(copy)]["digest"])

            db.create_collection("Cinema")
            db.edit(str(original), tags=["warm"], collections=["Cinema"])
            db.set_flag(str(original), "applied", 100)
            db.set_flag(str(copy), "hidden", 1)
            copy.unlink()
            db.refresh(db.folders())
            by_path = {row["path"]: row for row in db.rows()}
            self.assertTrue(by_path[str(copy)]["missing"])
            self.assertEqual(by_path[str(original)]["copies"], 1)
            db.remove_folder(first)
            db.refresh(db.folders())
            self.assertEqual([row["path"] for row in db.rows()], [str(copy)])
            db.add_folder(first)
            db.refresh(db.folders())
            item = {row["path"]: row for row in db.rows()}[str(original)]
            self.assertEqual(item["tags"], ["warm"])
            self.assertEqual(item["collections"], ["Cinema"])
            self.assertEqual(item["applied"], 100)
            self.assertTrue(item["favorite"])
            shutil.copyfile(original, copy)
            db.refresh(db.folders())
            restored = {row["path"]: row for row in db.rows()}[str(copy)]
            self.assertFalse(restored["missing"])
            self.assertTrue(restored["hidden"])

    def test_virtualized_model_with_large_catalog(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            studio = Studio(QSettings(str(base / "settings.ini"), QSettings.IniFormat), None)
            library = studio.library
            try:
                with library.db.connect() as db:
                    db.executemany("""
                        INSERT INTO wallpapers (path,size,modified,width,height,digest,hue,added)
                        VALUES (?,1,1,1,1,?,0,1)
                    """, ((str(base / f"wall-{index:04}.png"), str(index)) for index in range(6000)))
                library.reload()
                self.assertEqual(library.wallpaperModel.rowCount(), 6000)
                library.setView("all", "wall-599", "", 0)
                self.assertEqual(library.wallpaperModel.rowCount(), 10)
            finally:
                studio.close()

    def test_library_window_and_automatic_refresh(self):
        messages = []
        previous = qInstallMessageHandler(lambda level, context, message: messages.append(message))
        try:
            with TemporaryDirectory() as directory:
                base = Path(directory)
                nested = base / "wallpapers" / "subfolder"
                nested.mkdir(parents=True)
                first = nested / "Sky.png"
                create_image(first, "#463dff")
                settings = QSettings(str(base / "settings.ini"), QSettings.IniFormat)
                settings.setValue("folder", str(nested.parent))
                settings.setValue("favorites", [str(first)])
                series = Studio(settings, None)
                library = series.library
                engine = QQmlApplicationEngine()
                engine.addImageProvider("preview", PreviewProvider(base / "previews"))
                engine.setInitialProperties({"studio": series})
                engine.load(QUrl.fromLocalFile(str(ROOT / "studio/qml/Library.qml")))
                try:
                    self.assertTrue(engine.rootObjects(), messages)
                    window = engine.rootObjects()[0]
                    window.show()
                    library.refresh()
                    self.assertTrue(wait_for(lambda: series.count == 1), messages)
                    self.assertTrue(library.watcher.directories())
                    self.assertTrue(series.favorite)
                    window.setProperty("selectedPath", str(first))
                    self.assertTrue(wait_for(lambda: window.property("haveSelection")), messages)
                    self.assertFalse(window.grabWindow().isNull(), messages)

                    library.createCollection("Space")
                    library.editWallpaper(str(first), "night, sky", ["Space"])
                    series.setLibraryFilters("Space", library.details(str(first))["hue"], "")
                    self.assertEqual(series.count, 1)
                    series.setQuery("night")
                    self.assertEqual(series.count, 1)
                    series.setLibraryFilters("", -1, "")
                    series.setQuery("")

                    second = nested / "Forest.png"
                    create_image(second, "#189442")
                    self.assertTrue(wait_for(lambda: series.count == 2), messages)
                    first.unlink()
                    self.assertTrue(wait_for(lambda: series.count == 1), messages)
                    self.assertTrue(library.details(str(first))["missing"])
                    library.setView("missing", "", "", -1)
                    self.assertEqual(library.wallpaperModel.rowCount(), 1)
                    cache_entry = library.cache / ("a" * 64 + "-small.jpg")
                    cache_entry.parent.mkdir(exist_ok=True)
                    cache_entry.write_bytes(b"preview")
                    library.inspectCache()
                    self.assertTrue(wait_for(lambda: library.cacheSummary.get("count", 0) > 0))
                    library.clearCache()
                    self.assertTrue(wait_for(lambda: library.status.startswith("Cleared")))
                    self.assertFalse(cache_entry.exists())
                    self.assertTrue(second.is_file())

                    copy = nested / "Forest copy.png"
                    shutil.copyfile(second, copy)
                    self.assertTrue(wait_for(lambda: series.count == 2), messages)
                    window.setProperty("page", "duplicates")
                    library.setView("duplicates", "", "", -1)
                    self.assertEqual(library.wallpaperModel.rowCount(), 2)
                    window.setProperty("selectedPath", str(copy))

                    def click(name):
                        button = window.findChild(QObject, name)
                        self.assertIsNotNone(button)
                        self.assertTrue(button.property("visible"))
                        point = button.mapToScene(QPointF(button.width() / 2, button.height() / 2)).toPoint()
                        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point)
                        QTest.qWait(50)

                    with patch("studio.shelf.recycle_file", side_effect=OSError("test denial")) as recycle:
                        click("recycleWallpaper")
                        click("confirmLibraryOperation")
                        self.assertTrue(wait_for(lambda: not library.recycling))
                        recycle.assert_called_once_with(str(copy), library.cancelled)
                    self.assertTrue(copy.is_file())
                    self.assertEqual(library.wallpaperModel.rowCount(), 2)
                    self.assertIn("test denial", library.status)
                    def remove_fixture(path, _):
                        for _ in range(10):
                            try:
                                Path(path).unlink()
                                return
                            except PermissionError:
                                time.sleep(.05)
                        raise PermissionError(path)

                    with patch("studio.shelf.recycle_file", side_effect=remove_fixture) as recycle:
                        click("recycleWallpaper")
                        click("confirmLibraryOperation")
                        self.assertTrue(wait_for(lambda: not library.recycling))
                        recycle.assert_called_once_with(str(copy), library.cancelled)
                    self.assertTrue(second.is_file())
                    self.assertFalse(copy.exists())
                    self.assertTrue(library.details(str(copy))["missing"])
                    self.assertEqual(library.wallpaperModel.rowCount(), 0)
                    self.assertIn("Moved Forest copy.png", library.status)
                    self.assertFalse([message for message in messages if ".qml:" in message], messages)
                finally:
                    series.close()
                    if engine.rootObjects():
                        engine.rootObjects()[0].hide()
                    del engine
                    APP.processEvents()
        finally:
            qInstallMessageHandler(previous)

