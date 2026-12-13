"""Persistent download queue, Discover state, and optional daily planning."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
from itertools import zip_longest
import logging
from pathlib import Path
from threading import Event
from time import monotonic

from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, Property, Qt,
                            QTimer, Signal, Slot)
from PySide6.QtWidgets import QFileDialog

from studio.credentials import read_key, save_key
from studio.wallhaven import Cancelled, Wallhaven

KEYWORDS = "Naruto\nDragon Ball\nOne Piece\nSamurai\nStar Wars\nCinematic landscapes"
ACTIVE = ("Queued", "Downloading")
ROLE = int(Qt.UserRole) + 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS wallhaven_queue (
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL, url TEXT NOT NULL, extension TEXT NOT NULL,
    folder TEXT NOT NULL, status TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
    path TEXT NOT NULL DEFAULT '', digest TEXT NOT NULL DEFAULT '', day TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS wallhaven_download_id ON wallhaven_queue(id);
CREATE INDEX IF NOT EXISTS wallhaven_download_digest ON wallhaven_queue(digest);
"""


class QueueModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.rows = []
        self.indices = {}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def roleNames(self):
        return {ROLE: b"job"}

    def data(self, index, role):
        if role == ROLE and index.isValid() and 0 <= index.row() < len(self.rows):
            return self.rows[index.row()]
        return None

    def replace(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.indices = {row["number"]: index for index, row in enumerate(rows)}
        self.endResetModel()

    def update(self, number, **fields):
        index = self.indices.get(number)
        if index is not None:
            self.rows[index] = dict(self.rows[index], **fields)
            model_index = self.index(index, 0)
            self.dataChanged.emit(model_index, model_index, [ROLE])


class Downloads(QObject):
    resultsChanged = Signal()
    stateChanged = Signal()
    activityChanged = Signal()
    notificationRequested = Signal(str, bool)
    preferencesChanged = Signal()
    searchResult = Signal(int, object, str)
    jobProgress = Signal(int, object, object)
    jobResult = Signal(int, str, str, str, str)
    dailyResult = Signal(str, object, str)

    def __init__(self, settings, library, client=None):
        super().__init__()
        self.settings = settings
        self.library = library
        self.db = library.db
        self.client = client or Wallhaven()
        self.model = QueueModel(self)
        self._results = []
        self._status = ""
        self._searching = False
        self._page = self._last = 1
        self._seed = ""
        self.filters = {}
        self.generation = 0
        self.closed = False
        self.current = None
        self._activity = dict(id="", received=0, total=0, waiting=0, message="", cancelling=False)
        self.outcomes = Counter()
        self.cancel_event = None
        self.daily_running = False
        self.announced_daily = set()
        self.daily_cancel = Event()
        self.search_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wallhaven-search")
        self.transfer_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wallhaven-download")
        self.searchResult.connect(self.finishSearch)
        self.jobProgress.connect(self.onProgress)
        self.jobResult.connect(self.finishJob)
        self.dailyResult.connect(self.finishDaily)
        with self.db.connect() as db:
            db.executescript(SCHEMA)
            db.execute("UPDATE wallhaven_queue SET status='Queued', detail='' WHERE status='Downloading'")
        self.refreshQueue()
        self.daily_timer = QTimer(self, interval=60000)
        self.daily_timer.timeout.connect(self.checkDaily)
        self.startup = QTimer(self, interval=0, singleShot=True)
        self.startup.timeout.connect(self.resume)
        self.startup.start()

    @Slot()
    def resume(self):
        self.startNext()
        self.updateDailyTimer()

    @Property(QObject, constant=True)
    def queueModel(self):
        return self.model

    @Property("QVariantList", notify=resultsChanged)
    def results(self):
        return self._results

    @Property(str, notify=stateChanged)
    def status(self):
        return self._status

    @Property("QVariantMap", notify=activityChanged)
    def activity(self):
        return self._activity

    def updateActivity(self, **fields):
        self._activity.update(fields)
        self.activityChanged.emit()

    @Slot()
    def dismissActivity(self):
        self.updateActivity(message="")

    @Property(bool, notify=stateChanged)
    def searching(self):
        return self._searching

    @Property(int, notify=resultsChanged)
    def page(self):
        return self._page

    @Property(int, notify=resultsChanged)
    def lastPage(self):
        return self._last

    @Property("QVariantMap", notify=preferencesChanged)
    def preferences(self):
        return {
            "folder": self.settings.value("downloadFolder", str(Path.home() / "Pictures" / "Raniel Wallpapers")),
            "daily": self.settings.value("dailyDownloads", False, type=bool),
            "quota": self.settings.value("downloadQuota", 5, type=int),
            "batch": self.settings.value("downloadBatchLimit", 24, type=int),
            "megabytes": self.settings.value("downloadSizeLimit", 50, type=int),
            "keywords": self.settings.value("downloadKeywords", KEYWORDS),
            "hasKey": bool(self.settings.value("wallhavenKey", "")),
        }

    def setStatus(self, value):
        self._status = value
        self.stateChanged.emit()

    @Slot()
    def chooseFolder(self):
        destination = QFileDialog.getExistingDirectory(None, "Wallhaven download folder", self.preferences["folder"])
        if destination:
            self.settings.setValue("downloadFolder", str(Path(destination).resolve()))
            self.preferencesChanged.emit()

    @Slot(bool, int, int, int, str)
    def savePreferences(self, daily, quota, batch, megabytes, keywords):
        normalized = list(dict.fromkeys(word.strip()[:120] for word in keywords.splitlines() if word.strip()))[:12]
        if daily and not normalized:
            self.setStatus("Add at least one keyword before enabling daily downloads.")
            return
        self.settings.setValue("dailyDownloads", daily)
        self.settings.setValue("downloadQuota", max(1, min(30, quota)))
        self.settings.setValue("downloadBatchLimit", max(1, min(48, batch)))
        self.settings.setValue("downloadSizeLimit", max(1, min(200, megabytes)))
        self.settings.setValue("downloadKeywords", "\n".join(normalized))
        self.settings.sync()
        self.preferencesChanged.emit()
        self.setStatus("Download settings saved.")
        self.updateDailyTimer()

    @Slot(str)
    def setKey(self, key):
        key = key.strip()
        if key and (not key.isascii() or not key.isalnum() or len(key) > 128):
            self.setStatus("Enter a Wallhaven API key using letters and numbers.")
            return
        try:
            save_key(self.settings, key)
        except (OSError, ValueError):
            self.setStatus("Windows could not save the API key securely.")
            return
        self.preferencesChanged.emit()
        self.setStatus("API key saved securely." if key else "API key removed.")

    def key(self):
        try:
            return read_key(self.settings)
        except (OSError, ValueError, TypeError):
            raise OSError("Windows could not read the saved API key. Enter it again in Settings.") from None

    @Slot(str, str, str, str, str, str, str)
    def search(self, keyword, categories, purity, minimum, ratio, sorting, order):
        if self._searching:
            return
        categories = categories if categories in ("100", "010", "001", "111", "110", "101", "011") else "111"
        purity = purity if purity in ("100", "110", "111") else "100"
        if minimum not in ("1920x1080", "2560x1440", "3840x2160"):
            minimum = ""
        if ratio not in ("16x9", "16x10", "21x9", "4x3", "9x16", "1x1"):
            ratio = ""
        if sorting not in ("relevance", "date_added", "views", "favorites", "toplist", "random"):
            sorting = "relevance"
        self.filters = {"q": keyword.strip()[:240], "categories": categories, "purity": purity,
                        "atleast": minimum, "ratios": ratio, "sorting": sorting,
                        "order": "asc" if order == "asc" else "desc"}
        self._seed = ""
        self.searchPage(1)

    @Slot(int)
    def searchPage(self, page):
        if self.closed or self._searching or not self.filters:
            return
        try:
            key = self.key()
            if self.filters["purity"][2] == "1" and not key:
                raise OSError("Wallhaven requires an API key to include NSFW results.")
        except OSError as error:
            self.setStatus(str(error))
            return
        filters = dict(self.filters, page=max(1, min(page, self._last)), seed=self._seed)
        self.generation += 1
        generation = self.generation
        self._searching = True
        self.setStatus("Searching Wallhaven…")

        def run():
            try:
                self.searchResult.emit(generation, (filters["page"], *self.client.search(filters, key)), "")
            except OSError as error:
                self.searchResult.emit(generation, None, str(error))
            except Exception:
                logging.exception("Unexpected Wallhaven search failure")
                self.searchResult.emit(generation, None, "Could not read the Wallhaven results.")

        self.search_worker.submit(run)

    @Slot(int, object, str)
    def finishSearch(self, generation, result, error):
        if generation != self.generation or self.closed:
            return
        self._searching = False
        if error:
            self.setStatus(error)
            return
        self._page, self._results, self._last, self._seed = result
        self.resultsChanged.emit()
        self.setStatus("" if self._results else "No wallpapers match these filters.")

    @Slot("QStringList")
    def enqueue(self, identifiers):
        subset = set(identifiers)
        jobs = [row for row in self._results if row["id"] in subset]
        limit = self.preferences["batch"]
        if len(jobs) > limit:
            self.setStatus(f"Select up to {limit} wallpapers per batch.")
            return
        if not jobs:
            return
        count = self.enqueueItems(jobs, limit)
        self.setStatus(f"Queued {count} of {len(jobs)} wallpapers." if count else
                       "These wallpapers are already queued or downloaded.")

    def enqueueItems(self, items, limit, day=""):
        count = 0
        folder = self.preferences["folder"]
        with self.db.connect() as db:
            if day:
                used = db.execute("SELECT COUNT(*) FROM wallhaven_queue WHERE day=?", (day,)).fetchone()[0]
                limit = max(0, limit - used)
            for item in items:
                if count >= limit:
                    break
                if self.hasDownload(db, item["id"]):
                    continue
                db.execute("""
                    INSERT INTO wallhaven_queue(id,url,extension,folder,status,day)
                    VALUES (?,?,?,?,'Queued',?)
                """, (item["id"], item["url"], item["extension"], folder, day))
                count += 1
        if count:
            self.refreshQueue()
            self.startNext()
        return count

    @staticmethod
    def hasDownload(db, identifier):
        candidates = db.execute("SELECT status,path FROM wallhaven_queue WHERE id=?", (identifier,))
        return any(row["status"] in ACTIVE or (row["path"] and Path(row["path"]).is_file()) for row in candidates)

    def refreshQueue(self):
        with self.db.connect() as db:
            rows = db.execute("""
                SELECT * FROM wallhaven_queue
                WHERE status IN ('Queued','Downloading')
                   OR number IN (SELECT number FROM wallhaven_queue ORDER BY number DESC LIMIT 400)
                ORDER BY CASE status WHEN 'Downloading' THEN 0 WHEN 'Queued' THEN 1 ELSE 2 END,
                    CASE WHEN status IN ('Queued','Downloading') THEN number ELSE -number END
            """)
            entries = [dict(row) for row in rows]
            self.model.replace(entries)
        waiting = sum(row["status"] == "Queued" for row in entries)
        if waiting != self._activity["waiting"]:
            self.updateActivity(waiting=waiting)

    def setJob(self, number, status, detail="", path="", digest=""):
        with self.db.connect() as db:
            db.execute("UPDATE wallhaven_queue SET status=?,detail=?,path=?,digest=? WHERE number=?",
                       (status, detail, path, digest, number))

    @Slot(int)
    def cancel(self, number):
        if number == self.current:
            self.cancel_event.set()
            self.setJob(number, "Cancelled")
            self.model.update(number, detail="Cancelling…")
            self.updateActivity(cancelling=True)
        else:
            with self.db.connect() as db:
                result = db.execute("UPDATE wallhaven_queue SET status='Cancelled' WHERE number=? AND status='Queued'",
                                    (number,))
                if result.rowcount:
                    self.outcomes["Cancelled"] += 1
            self.refreshQueue()
            self.startNext()

    @Slot(int)
    def retry(self, number):
        with self.db.connect() as db:
            row = db.execute("SELECT id,status FROM wallhaven_queue WHERE number=?", (number,)).fetchone()
            if row and row["status"] in ("Cancelled", "Failed") and not self.hasDownload(db, row["id"]):
                db.execute("UPDATE wallhaven_queue SET status='Queued',detail='' WHERE number=?", (number,))
        self.refreshQueue()
        self.startNext()

    def startNext(self):
        if self.closed or self.current is not None:
            return
        with self.db.connect() as db:
            item = db.execute("SELECT * FROM wallhaven_queue WHERE status='Queued' ORDER BY number LIMIT 1").fetchone()
        if not item:
            if self.outcomes:
                self.finishActivity()
            return
        self.current, self.cancel_event = item["number"], Event()
        self.updateActivity(id=item["id"], received=0, total=0, message="", cancelling=False)
        self.setJob(self.current, "Downloading")
        self.refreshQueue()
        if item["day"] and item["day"] not in self.announced_daily:
            self.announced_daily.add(item["day"])
            self.notificationRequested.emit("Downloading new wallpapers from Wallhaven…", False)
        maximum = self.preferences["megabytes"] * 1024 * 1024
        self.transfer_worker.submit(self.transfer, dict(item, limit=maximum), self.cancel_event)

    def transfer(self, item, cancel):
        number = item["number"]
        temporary = None
        status, detail, path, digest = "Failed", "", "", ""
        last_progress = 0

        def progress(received, total):
            nonlocal last_progress
            now = monotonic()
            if now - last_progress >= .10:
                last_progress = now
                self.jobProgress.emit(number, received, total)

        try:
            destination = Path(item["folder"]) / f"wallhaven-{item['id']}.{item['extension']}"
            temporary, digest = self.client.fetch(item, destination.parent, item["limit"], cancel, progress)
            if cancel.is_set():
                raise Cancelled()
            with self.db.connect() as db:
                existing = db.execute("""
                    SELECT path FROM wallpapers WHERE digest=? AND missing=0
                    UNION SELECT path FROM wallhaven_queue WHERE (digest=? OR id=?) AND path!=''
                """, (digest, digest, item["id"])).fetchall()
            duplicate = next((row[0] for row in existing if Path(row[0]).is_file()), "")
            if cancel.is_set():
                raise Cancelled()
            if duplicate:
                status, detail, path = "Duplicate", "Already in the library or download history.", duplicate
            elif destination.exists():
                with destination.open("rb") as file:
                    same_image = hashlib.file_digest(file, "sha256").hexdigest() == digest
                if not same_image:
                    raise OSError("A different file already uses the destination filename.")
                status, detail, path = "Duplicate", "The matching file is already in the download folder.", str(destination)
            else:
                temporary.rename(destination)
                status, path = "Completed", str(destination)
        except Cancelled:
            status = "Cancelled"
        except OSError as error:
            detail = str(error) if getattr(error, "errno", None) is None else "Download failed. Check the connection or destination folder."
        except Exception:
            logging.exception("Unexpected Wallhaven download failure")
            detail = "Could not process the download."
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    logging.warning("Could not remove a partial Wallhaven download")
            self.jobResult.emit(number, status, detail, path, digest)

    @Slot(int, object, object)
    def onProgress(self, number, received, total):
        if number == self.current and not self.cancel_event.is_set():
            self.model.update(number, received=received, total=total)
            self.updateActivity(received=received, total=total)

    @Slot(int, str, str, str, str)
    def finishJob(self, number, status, detail, path, digest):
        if self.closed:
            return
        self.setJob(number, status, detail, path, digest)
        self.outcomes[status] += 1
        if status in ("Completed", "Duplicate") and path:
            destination = Path(path).parent
            if status == "Completed" or destination == Path(self.preferences["folder"]):
                self.library.importFolder(destination)
        self.current, self.cancel_event = None, None
        self.refreshQueue()
        self.startNext()

    def finishActivity(self):
        labels = (("Completed", "downloaded"), ("Duplicate", "already saved"),
                  ("Failed", "failed"), ("Cancelled", "cancelled"))
        summary = " · ".join(f"{self.outcomes[state]} {label}" for state, label in labels if self.outcomes[state])
        failed = bool(self.outcomes["Failed"])
        self.outcomes.clear()
        self.updateActivity(id="", received=0, total=0, waiting=0, message=summary, cancelling=False)
        self.notificationRequested.emit(summary, failed)

    def updateDailyTimer(self):
        if self.preferences["daily"]:
            self.daily_timer.start()
            self.checkDaily()
        else:
            self.daily_timer.stop()
            self.daily_cancel.set()

    @Slot()
    def checkDaily(self):
        day = date.today().isoformat()
        prefs = self.preferences
        if self.closed or self.daily_running or not prefs["daily"] or self.settings.value("lastDailyDownload", "") == day:
            return
        self.daily_running = True
        self.daily_cancel = Event()
        cancel = self.daily_cancel

        def plan():
            try:
                keywords = prefs["keywords"].splitlines()[:12]
                batches = []
                for page in (1, 2):
                    pages, remaining = [], []
                    for keyword in keywords:
                        if cancel.is_set():
                            raise Cancelled()
                        results, last, _ = self.client.search(dict(q=keyword, purity="100", categories="111",
                                                                  sorting="date_added", page=page))
                        pages.append(results)
                        if page < last:
                            remaining.append(keyword)
                    batches.extend(item for group in zip_longest(*pages) for item in group if item)
                    with self.db.connect() as db:
                        available = {item["id"] for item in batches if not self.hasDownload(db, item["id"])}
                    if len(available) >= prefs["quota"] or not remaining:
                        break
                    keywords = remaining
                self.dailyResult.emit(day, batches, "")
            except Cancelled:
                self.dailyResult.emit(day, None, "")
            except OSError as error:
                self.dailyResult.emit(day, None, str(error))
            except Exception:
                logging.exception("Daily Wallhaven search failed")
                self.dailyResult.emit(day, None, "Daily Wallhaven search failed.")

        self.search_worker.submit(plan)

    @Slot(str, object, str)
    def finishDaily(self, day, items, error):
        self.daily_running = False
        prefs = self.preferences
        if self.closed or self.daily_cancel.is_set() or not prefs["daily"]:
            return
        if error:
            self.setStatus(error)
            self.daily_timer.start(15 * 60 * 1000)
        elif items is not None:
            self.enqueueItems(items, prefs["quota"], day)
            self.settings.setValue("lastDailyDownload", day)
            self.settings.sync()
            self.daily_timer.start(60000)

    def close(self):
        self.closed = True
        self.startup.stop()
        self.daily_timer.stop()
        self.daily_cancel.set()
        if self.cancel_event:
            self.cancel_event.set()
        self.search_worker.shutdown(wait=False, cancel_futures=True)
        self.transfer_worker.shutdown(wait=False, cancel_futures=True)

