"""Qt-facing library, folder watching and virtualized view model."""
from concurrent.futures import ThreadPoolExecutor
import logging
from pathlib import Path
from threading import Event
import time

from PySide6.QtCore import (QAbstractListModel, QFileSystemWatcher, QModelIndex,
                            QObject, Property, Qt, QTimer, Signal, Slot)
from PySide6.QtWidgets import QFileDialog

from studio.catalog import Catalog, COLORS
from studio.recycle import is_windows_wallpaper, recycle_file
from studio.video_frames import VIDEO_FORMATS

ROLES = ("path", "name", "size", "width", "height", "hue", "added", "applied",
         "favorite", "hidden", "missing", "tags", "collections", "copies", "digest", "video")
ROLE_IDS = {int(Qt.UserRole) + i + 1: key for i, key in enumerate(ROLES)}
RECENT = 30 * 24 * 60 * 60 * 10**9


def matches(row, search, collection="", hue=-1):
    return ((not search or search in row["name"].casefold() or
             any(search in tag.casefold() for tag in row["tags"])) and
            (not collection or collection in row["collections"]) and
            (hue < 0 or row["hue"] == hue))


class WallpaperModel(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.rows = []

    def replace(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def roleNames(self):
        return {key: name.encode() for key, name in ROLE_IDS.items()}

    def data(self, index, role):
        if index.isValid() and 0 <= index.row() < len(self.rows) and role in ROLE_IDS:
            # Timestamps exceed JavaScript's exact integer range. They are used for sorting in Python.
            key = ROLE_IDS[role]
            value = self.rows[index.row()][key]
            return value / 10**9 if key in ("added", "applied") else value
        return None


class Library(QObject):
    changed = Signal()
    foldersChanged = Signal()
    statusChanged = Signal()
    scanResult = Signal(object)
    recycleResult = Signal(str, object)
    recyclingChanged = Signal()
    cacheResult = Signal(str, int, float)
    cacheChanged = Signal()

    def __init__(self, settings):
        super().__init__()
        directory = Path(settings.fileName()).parent
        directory.mkdir(parents=True, exist_ok=True)
        self.db = Catalog(directory / "wallpapers.sqlite3")
        self.cache = directory / "previews"
        self.model = WallpaperModel(self)
        self.records = []
        self.by_path = {}
        self.view = "all"
        self.query = ""
        self.collection = ""
        self.hue = -1
        self._status = ""
        self._collections = []
        self._statistics = {}
        self._revision = 0
        self._cache_summary = {}
        self._cache_busy = False
        self._legacy = {str(value).casefold() for value in settings.value("favorites", [], type=list)}
        previous = settings.value("folder", "")
        if previous and not self.db.folders() and not settings.value("catalogMigrated", False, type=bool):
            self.db.add_folder(Path(previous))
        settings.setValue("catalogMigrated", True)

        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wallpaper-library")
        self.cancelled = Event()
        self.running = False
        self.pending = False
        self._recycling = ""
        self.scanResult.connect(self.scanFinished)
        self.recycleResult.connect(self.finishRecycle)
        self.cacheResult.connect(self.finishCacheOperation)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.directoryChanged.connect(self.queueScan)
        self.debounce = QTimer(self, interval=700, singleShot=True)
        self.debounce.timeout.connect(self.refresh)
        self.poll = QTimer(self, interval=30000)
        self.poll.timeout.connect(self.refresh)
        self.poll.start()
        self.reload()

    @Property(QObject, constant=True)
    def wallpaperModel(self):
        return self.model

    @Property("QStringList", notify=foldersChanged)
    def folders(self):
        return [str(folder) for folder in self.db.folders()]

    @Property("QStringList", notify=changed)
    def collections(self):
        return self._collections

    @Property("QStringList", constant=True)
    def colors(self):
        return list(COLORS)

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property("QVariantMap", notify=cacheChanged)
    def cacheSummary(self):
        return self._cache_summary

    @Property(int, notify=changed)
    def revision(self):
        return self._revision

    @Slot(str, result="QVariantMap")
    def details(self, path):
        row = self.by_path.get(path)
        if not row:
            return {}
        return dict(row, added=row["added"] / 10**9, applied=row["applied"] / 10**9,
                    modified=0, windowsWallpaper=is_windows_wallpaper(path))

    @Property("QVariantMap", notify=changed)
    def statistics(self):
        return self._statistics

    @Slot(str)
    def setStatus(self, value):
        self._status = value
        self.statusChanged.emit()

    def reload(self):
        records = self.db.rows()
        for row in records:
            path = Path(row["path"])
            row["name"] = path.stem
            row["video"] = path.suffix.casefold() in VIDEO_FORMATS
        names = self.db.collections()
        if records == self.records and names == self._collections and self._statistics:
            return
        self.records = records
        self.by_path = {row["path"]: row for row in records}
        self._collections = names
        self._statistics = dict(
            files=sum(not row["missing"] for row in records),
            missing=sum(row["missing"] for row in records),
            bytes=sum(row["size"] for row in records if not row["missing"]),
            duplicates=sum(row["copies"] > 1 for row in records),
            hidden=sum(row["hidden"] for row in records),
        )
        self._revision += 1
        self.updateModel()
        self.changed.emit()

    @Slot(str, str, str, int)
    def setView(self, mode, query, collection, hue):
        self.view, self.query, self.collection, self.hue = mode, query.strip().casefold(), collection, hue
        self.updateModel()

    def updateModel(self):
        rows = [row for row in self.records if matches(row, self.query, self.collection, self.hue)
                and self.inView(row)]
        if self.view in ("added", "applied"):
            rows.sort(key=lambda row: row[self.view], reverse=True)
        elif self.view == "duplicates":
            rows.sort(key=lambda row: row["digest"])
        self.model.replace(rows)

    def inView(self, row):
        if self.view == "missing":
            return row["missing"]
        if row["missing"]:
            return False
        stamp = time.time_ns() - RECENT
        return {
            "favorites": bool(row["favorite"]), "duplicates": row["copies"] > 1,
            "videos": row["video"], "static": not row["video"],
            "excluded": bool(row["hidden"]), "added": row["added"] >= stamp,
            "applied": row["applied"] >= stamp,
        }.get(self.view, True)

    @Slot()
    def chooseFolder(self):
        path = QFileDialog.getExistingDirectory(None, "Import wallpaper folder",
                                               self.folders[0] if self.folders else "")
        if path:
            self.importFolder(Path(path))

    def importFolder(self, folder):
        folder = folder.resolve()
        if not folder.is_dir():
            self.setStatus("Wallpaper folder is unavailable.")
            return False
        self.db.add_folder(folder)
        self.foldersChanged.emit()
        self.refresh()
        return True

    @Slot(str)
    def removeFolder(self, folder):
        self.db.remove_folder(folder)
        self.foldersChanged.emit()
        self.refresh()

    @Slot()
    def queueScan(self):
        if not self.cancelled.is_set():
            self.debounce.start()

    @Slot()
    def refresh(self):
        if self.cancelled.is_set():
            return
        if self.running:
            self.pending = True
            return
        self.running = True
        folders = self.db.folders()
        if not self.records and folders:
            self.setStatus("Scanning wallpaper folders…")
        task = self.worker.submit(self.db.refresh, folders, self._legacy, self.cancelled, self.cache)

        def completed(future):
            if self.cancelled.is_set() or future.cancelled():
                return
            try:
                self.scanResult.emit((True, future.result()))
            except Exception:
                logging.exception("Wallpaper library scan failed")
                self.scanResult.emit((False, None))

        task.add_done_callback(completed)

    @Slot(object)
    def scanFinished(self, result):
        self.running = False
        success, directories = result
        if success and directories is not None:
            present = set(self.watcher.directories())
            target = set(directories)
            if present - target:
                self.watcher.removePaths(sorted(present - target))
            if target - present:
                self.watcher.addPaths(sorted(target - present))
            self.reload()
            self.setStatus("")
        elif not success:
            self.setStatus("Could not refresh the wallpaper library.")
        if self.pending:
            self.pending = False
            self.refresh()

    @Slot(str)
    def createCollection(self, name):
        name = name.strip()[:64]
        if name:
            self.db.create_collection(name)
            self.reload()

    @Slot(str)
    def deleteCollection(self, name):
        self.db.delete_collection(name)
        self.reload()

    @Slot(str, str, "QStringList")
    def editWallpaper(self, path, tags, collections):
        if path in self.by_path:
            clean = {tag.strip()[:64] for tag in tags.split(",") if tag.strip()}
            self.db.edit(path, tags=sorted(clean), collections=[name for name in collections if name in self._collections])
            self.reload()

    @Slot(str, str, bool)
    def setMembership(self, path, collection, checked):
        row = self.by_path.get(path)
        if not row or collection not in self._collections:
            return
        memberships = set(row["collections"])
        if checked:
            memberships.add(collection)
        else:
            memberships.discard(collection)
        self.db.edit(path, tags=row["tags"], collections=memberships)
        self.reload()

    @Slot(str)
    def toggleFavorite(self, path):
        if row := self.by_path.get(path):
            self.db.set_flag(path, "favorite", int(not row["favorite"]))
            self.reload()

    @Slot(str)
    def toggleExcluded(self, path):
        if row := self.by_path.get(path):
            self.db.set_flag(path, "hidden", int(not row["hidden"]))
            self.reload()

    def markApplied(self, path):
        self.db.set_flag(path, "applied", time.time_ns())
        self.reload()

    @Property(bool, notify=recyclingChanged)
    def recycling(self):
        return bool(self._recycling)

    @Slot(str)
    def recycle(self, path):
        row = self.by_path.get(path)
        if not row or row["missing"] or self.recycling or self.cancelled.is_set():
            return
        if is_windows_wallpaper(path):
            self.setStatus("This file is a Windows wallpaper. You can exclude it from the picker.")
            return
        self._recycling = path
        self.recyclingChanged.emit()
        self.setStatus(f"Moving {Path(path).name} to the Recycle Bin…")
        task = self.worker.submit(recycle_file, path, self.cancelled)

        def completed(future):
            if not self.cancelled.is_set() and not future.cancelled():
                self.recycleResult.emit(path, future.exception())

        task.add_done_callback(completed)

    @Slot(str, object)
    def finishRecycle(self, path, error):
        self._recycling = ""
        self.recyclingChanged.emit()
        if isinstance(error, FileNotFoundError):
            self.queueScan()
            self.setStatus("This wallpaper is already missing. Refreshing the library.")
            return
        if error is not None:
            logging.warning("Could not recycle wallpaper %s: %s", path, error)
            self.setStatus(f"Could not move to Recycle Bin. {error}")
            return
        self.db.set_flag(path, "missing", 1)
        self.reload()
        self.setStatus(f"Moved {Path(path).name} to the Recycle Bin.")

    @Slot()
    def inspectCache(self):
        self.startCacheOperation(False)

    @Slot()
    def clearCache(self):
        self.startCacheOperation(True)

    def startCacheOperation(self, clear):
        if self.cancelled.is_set() or self._cache_busy:
            return
        self._cache_busy = True

        def inspect():
            removed, count, size = 0, 0, 0
            errors = False
            for file in self.cache.glob("*.jpg"):
                if self.cancelled.is_set():
                    return
                prefix = file.stem.removesuffix("-small")
                if len(prefix) != 64 or any(char not in "0123456789abcdef" for char in prefix):
                    continue
                try:
                    if clear:
                        file.unlink()
                        removed += 1
                    else:
                        size += file.stat().st_size
                        count += 1
                except FileNotFoundError:
                    pass
                except OSError:
                    errors = True
                    logging.warning("Could not process thumbnail %s", file)
            message = f"Cleared {removed} cached thumbnails." if clear else ""
            if errors:
                message = (message + " Some cached files were unavailable.").strip()
            self.cacheResult.emit(message, count, float(size))

        self.worker.submit(inspect)

    @Slot(str, int, float)
    def finishCacheOperation(self, message, count, size):
        self._cache_busy = False
        self._cache_summary = {} if "unavailable" in message else dict(count=count, bytes=size)
        self.cacheChanged.emit()
        if message:
            self.setStatus(message)

    def close(self):
        self.cancelled.set()
        self.poll.stop()
        self.debounce.stop()
        self.worker.shutdown(wait=False, cancel_futures=True)

