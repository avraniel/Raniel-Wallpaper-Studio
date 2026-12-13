from email.message import Message
import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QObject, QSettings, QUrl, qInstallMessageHandler
from PySide6.QtGui import QImage
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from studio.controller import Studio
from studio.credentials import read_key, save_key
from studio.library import PreviewProvider
from studio.wallhaven import Cancelled, Wallhaven, row_from_result
from test_catalog import wait_for
from threading import Event

APP = QApplication.instance() or QApplication([])
ROOT = Path(__file__).resolve().parents[1]


def remote(identifier, category="general"):
    return {
        "id": identifier,
        "path": f"https://w.wallhaven.cc/full/{identifier[:2]}/wallhaven-{identifier}.png",
        "file_type": "image/png",
        "thumbs": {"small": f"https://th.wallhaven.cc/small/{identifier[:2]}/{identifier}.jpg"},
        "resolution": "32x32",
        "category": category,
        "purity": "sfw",
    }


class Response(BytesIO):
    def __init__(self, content, mime):
        super().__init__(content)
        self.headers = Message()
        self.headers["Content-Type"] = mime
        self.headers["Content-Length"] = str(len(content))


class DownloadTests(unittest.TestCase):
    def test_api_headers_results_and_image_validation(self):
        client = Wallhaven()
        valid = remote("abc123")
        invalid = dict(remote("bad567"), path="https://example.com/wallhaven-bad567.png")
        payload = json.dumps({"data": [valid, invalid], "meta": {"last_page": 17, "seed": "seed"}}).encode()
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            image = QImage(32, 32, QImage.Format_RGB32)
            image.fill("#bbb041")
            source = folder / "test.png"
            self.assertTrue(image.save(str(source)))
            original = source.read_bytes()

            def fake_open(request, timeout):
                if "/api/v1/" in request.full_url:
                    self.assertIn("q=Star+Wars", request.full_url)
                    self.assertIn("purity=100", request.full_url)
                    self.assertNotIn("PrivateKey", request.full_url)
                    self.assertEqual(request.get_header("X-api-key"), "PrivateKey")
                    return Response(payload, "application/json")
                self.assertIsNone(request.get_header("X-api-key"))
                return Response(original, "image/png")

            client.open = fake_open
            rows, pages, seed = client.search({"q": "Star Wars", "purity": "100"}, "PrivateKey")
            self.assertEqual(([row["id"] for row in rows], pages, seed), (["abc123"], 17, "seed"))
            staging, digest = client.fetch(rows[0], folder, len(original), Event(), lambda *_: None)
            self.assertEqual(digest, hashlib.sha256(original).hexdigest())
            self.assertEqual(staging.read_bytes(), original)
            staging.unlink()
            with self.assertRaisesRegex(OSError, "size limit"):
                client.fetch(rows[0], folder, 1, Event(), lambda *_: None)
            client.open = lambda *args, **kwargs: Response(b"invalid image", "image/png")
            with self.assertRaisesRegex(OSError, "format"):
                client.fetch(rows[0], folder, 100, Event(), lambda *_: None)
            self.assertFalse(list(folder.glob("*.part")))

    def test_secure_key_roundtrip_or_windows_denial(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings.ini"
            settings = QSettings(str(path), QSettings.IniFormat)
            try:
                save_key(settings, "DisposableTestKey123")
            except OSError as error:
                self.skipTest(f"DPAPI unavailable: {error}")
            self.assertNotIn(b"DisposableTestKey123", path.read_bytes())
            self.assertEqual(read_key(settings), "DisposableTestKey123")
            save_key(settings, "")
            self.assertEqual(read_key(settings), "")

    def test_ui_queue_library_cancel_retry_and_daily_quota(self):
        messages = []
        previous = qInstallMessageHandler(lambda level, context, message: messages.append(message))
        try:
            self.exercise_queue(messages)
        finally:
            qInstallMessageHandler(previous)

    def exercise_queue(self, messages):
        requests = []
        hold = Event()

        class ExampleClient:
            def search(self, filters, key=""):
                requests.append(filters)
                return items, 2, "seed"

            def fetch(self, item, folder, maximum, cancel, progress):
                if item["id"] == "cncl01" and not hold.is_set():
                    progress(25, 100)
                    if cancel.wait(5):
                        raise Cancelled()
                    raise OSError("Temporary connection error.")
                if item["id"] == "error1":
                    raise OSError("Temporary connection error.")
                folder.mkdir(parents=True, exist_ok=True)
                color = "#c20a23" if item["id"] in ("abc123", "abc456") else "#339c22"
                file = folder / f".wallhaven-{item['id']}.part"
                image = QImage(32, 32, QImage.Format_RGB32)
                image.fill(color)
                if not image.save(str(file), "PNG"):
                    raise OSError("Fixture write failed.")
                data = file.read_bytes()
                progress(len(data), len(data))
                return file, hashlib.sha256(data).hexdigest()

        items = [dict(row_from_result(remote(name)), thumbnail="")
                 for name in ("abc123", "abc456", "cncl01", "error1")]
        with TemporaryDirectory() as directory:
            base = Path(directory)
            settings = QSettings(str(base / "settings.ini"), QSettings.IniFormat)
            settings.setValue("downloadFolder", str(base / "images"))
            studio = Studio(settings, None)
            downloader = studio.downloads
            notifications = []
            downloader.notificationRequested.connect(lambda message, failed: notifications.append((message, failed)))
            downloader.client = ExampleClient()
            engine = QQmlApplicationEngine()
            engine.addImageProvider("preview", PreviewProvider(base / "previews"))
            engine.setInitialProperties({"studio": studio})
            engine.load(QUrl.fromLocalFile(str(ROOT / "studio/qml/Library.qml")))
            try:
                self.assertTrue(engine.rootObjects(), messages)
                window = engine.rootObjects()[0]
                window.setProperty("page", "discover")
                window.show()
                downloader.search("Samurai", "010", "100", "1920x1080", "16x9", "relevance", "desc")
                self.assertTrue(wait_for(lambda: len(downloader.results) == 4), messages)
                self.assertEqual(requests[0]["purity"], "100")
                self.assertFalse(window.grabWindow().isNull())
                downloader.searchPage(2)
                self.assertTrue(wait_for(lambda: downloader.page == 2))
                self.assertEqual(requests[-1]["seed"], "seed")
                downloader.enqueue(["abc123", "abc456"])
                self.assertTrue(wait_for(lambda: any(row["status"] == "Duplicate" for row in downloader.model.rows)))
                self.assertTrue(wait_for(lambda: studio.count == 1))
                self.assertEqual(notifications, [("1 downloaded · 1 already saved", False)])
                downloader.enqueue(["abc123"])
                self.assertEqual(downloader.model.rowCount(), 2)

                downloader.enqueue(["cncl01", "error1"])
                self.assertTrue(wait_for(lambda: downloader.activity["received"] == 25))
                progress = window.findChild(QObject, "globalDownloadProgress")
                self.assertTrue(progress.property("visible"))
                self.assertAlmostEqual(progress.property("value"), .25)
                self.assertEqual(downloader.activity["waiting"], 1)
                window.setProperty("page", "downloads")
                self.assertTrue(progress.property("visible"))
                current = next(row["number"] for row in downloader.model.rows if row["id"] == "cncl01")
                downloader.cancel(current)
                self.assertTrue(wait_for(lambda: any(row["status"] == "Failed" for row in downloader.model.rows)))
                self.assertTrue(any(row["status"] == "Cancelled" for row in downloader.model.rows))
                self.assertEqual(notifications[-1], ("1 failed · 1 cancelled", True))
                self.assertFalse(progress.property("visible"))
                self.assertIn("failed", downloader.activity["message"])
                hold.set()
                downloader.retry(current)
                self.assertTrue(wait_for(lambda: studio.count == 2))
                self.assertFalse(list((base / "images").glob("*.part")))

                window.setProperty("page", "settings")
                downloader.savePreferences(True, 1, 24, 50, "Alpha\nBeta")
                self.assertTrue(wait_for(lambda: bool(settings.value("lastDailyDownload", ""))))
                self.assertEqual(settings.value("downloadKeywords"), "Alpha\nBeta")
                self.assertEqual(notifications.count(("Downloading new wallpapers from Wallhaven…", False)), 1)
                with downloader.db.connect() as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM wallhaven_queue WHERE day!=''").fetchone()[0], 1)
                before = len(requests)
                downloader.checkDaily()
                self.assertEqual(len(requests), before)
                self.assertTrue(all(request["purity"] == "100" for request in requests))
                self.assertFalse(window.grabWindow().isNull())
                self.assertFalse([message for message in messages if ".qml:" in message], messages)
            finally:
                studio.close()
                if engine.rootObjects():
                    engine.rootObjects()[0].hide()
                del engine
                APP.processEvents()

