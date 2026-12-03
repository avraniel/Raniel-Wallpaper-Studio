"""Persistent wallpaper metadata, organized independently of the picker."""
from contextlib import contextmanager
import hashlib
import logging
import os
from pathlib import Path
import sqlite3
import time

from PySide6.QtCore import QSize
from PySide6.QtGui import QImageReader

from studio.library import MEDIA_FORMATS, preview_file, write_preview
from studio.video_frames import VIDEO_FORMATS, read_poster

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (path TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS wallpapers (
    path TEXT PRIMARY KEY,
    size INTEGER NOT NULL,
    modified INTEGER NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    digest TEXT NOT NULL,
    hue INTEGER NOT NULL,
    added INTEGER NOT NULL,
    applied INTEGER NOT NULL DEFAULT 0,
    favorite INTEGER NOT NULL DEFAULT 0,
    hidden INTEGER NOT NULL DEFAULT 0,
    missing INTEGER NOT NULL DEFAULT 0,
    tracked INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS wallpaper_digest ON wallpapers(digest);
CREATE TABLE IF NOT EXISTS collections (name TEXT PRIMARY KEY COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS members (
    collection TEXT COLLATE NOCASE REFERENCES collections(name) ON DELETE CASCADE,
    path TEXT REFERENCES wallpapers(path) ON DELETE CASCADE,
    PRIMARY KEY (collection, path)
);
CREATE TABLE IF NOT EXISTS tags (
    path TEXT REFERENCES wallpapers(path) ON DELETE CASCADE,
    tag TEXT COLLATE NOCASE,
    PRIMARY KEY (path, tag)
);
CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
COLORS = ("Red", "Orange", "Yellow", "Lime", "Green", "Mint", "Cyan", "Azure",
          "Blue", "Purple", "Violet", "Pink", "Neutral")


class Catalog:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def folders(self):
        with self.connect() as db:
            return [Path(row[0]) for row in db.execute("SELECT path FROM folders ORDER BY path COLLATE NOCASE")]

    def add_folder(self, path):
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO folders VALUES (?)", (str(path),))

    def remove_folder(self, path):
        with self.connect() as db:
            db.execute("DELETE FROM folders WHERE path=?", (str(path),))

    def rows(self):
        with self.connect() as db:
            with db:
                db.execute("BEGIN")
                records = {row["path"]: dict(row, tags=[], collections=[], copies=0) for row in db.execute(
                    "SELECT * FROM wallpapers WHERE tracked=1 ORDER BY path COLLATE NOCASE")}
                for path, tag in db.execute("SELECT path, tag FROM tags ORDER BY tag COLLATE NOCASE"):
                    if path in records:
                        records[path]["tags"].append(tag)
                for path, collection in db.execute("SELECT path, collection FROM members ORDER BY collection COLLATE NOCASE"):
                    if path in records:
                        records[path]["collections"].append(collection)
                counts = dict(db.execute("SELECT digest, COUNT(*) FROM wallpapers WHERE tracked=1 AND missing=0 GROUP BY digest"))
                for row in records.values():
                    row["copies"] = counts.get(row["digest"], 0) if not row["missing"] else 0
            return list(records.values())

    def collections(self):
        with self.connect() as db:
            return [row[0] for row in db.execute("SELECT name FROM collections ORDER BY name")]

    def create_collection(self, name):
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO collections VALUES (?)", (name,))

    def delete_collection(self, name):
        with self.connect() as db:
            db.execute("DELETE FROM collections WHERE name=?", (name,))

    def edit(self, path, *, tags, collections):
        with self.connect() as db:
            db.execute("DELETE FROM tags WHERE path=?", (path,))
            db.execute("DELETE FROM members WHERE path=?", (path,))
            db.executemany("INSERT OR IGNORE INTO tags VALUES (?, ?)", ((path, tag) for tag in tags))
            db.executemany("INSERT OR IGNORE INTO members VALUES (?, ?)", ((name, path) for name in collections))

    def set_flag(self, path, flag, value):
        queries = {
            "favorite": "UPDATE wallpapers SET favorite=? WHERE path=?",
            "hidden": "UPDATE wallpapers SET hidden=? WHERE path=?",
            "missing": "UPDATE wallpapers SET missing=? WHERE path=?",
            "applied": "UPDATE wallpapers SET applied=? WHERE path=?",
        }
        with self.connect() as db:
            db.execute(queries[flag], (value, path))

    def refresh(self, folders, legacy_favorites=(), cancelled=None, cache=None):
        """Inspect files outside the write transaction, then publish one consistent snapshot."""
        with self.connect() as db:
            known = {row["path"]: row for row in db.execute(
                "SELECT path, size, modified, missing, tracked FROM wallpapers")}
        found, updates, directories, uncertain = set(), [], set(), set()
        for folder in folders:
            def failed(error):
                if not isinstance(error, FileNotFoundError):
                    uncertain.add(Path(error.filename or folder))
                    logging.warning("Catalog could not read %s", error.filename)

            for root, children, names in os.walk(folder, onerror=failed):
                directory = Path(root)
                if cache is not None and directory.is_relative_to(cache):
                    children.clear()
                    continue
                children[:] = [name for name in children if directory / name != cache
                               and not (directory / name).is_junction()]
                directories.add(str(directory))
                for name in names:
                    if cancelled and cancelled.is_set():
                        return None
                    path = directory / name
                    key = str(path)
                    if key in found or path.suffix.casefold() not in MEDIA_FORMATS:
                        continue
                    try:
                        stat = path.stat()
                        previous = known.get(key)
                        if previous and previous["size"] == stat.st_size and previous["modified"] == stat.st_mtime_ns:
                            found.add(key)
                            continue
                        if path.suffix.casefold() in VIDEO_FORMATS:
                            metadata = inspect_video(path, stat, cache, cancelled)
                        else:
                            metadata = inspect_image(path)
                        if metadata is None:
                            continue
                        after = path.stat()
                        if (stat.st_size, stat.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                            uncertain.add(path)
                            continue
                        updates.append((key, stat.st_size, stat.st_mtime_ns, *metadata, time.time_ns(),
                                        int(key.casefold() in legacy_favorites)))
                        found.add(key)
                    except OSError as error:
                        failed(error)
                        if not isinstance(error, FileNotFoundError):
                            uncertain.add(path)

        untracked = [key for key in known if (cache is not None and Path(key).is_relative_to(cache))
                     or not any(Path(key).is_relative_to(folder) for folder in folders)]
        inactive = set(untracked)
        missing = [key for key, row in known.items() if key not in inactive and not row["missing"] and key not in found
                   and not any(Path(key) == path or Path(key).is_relative_to(path) for path in uncertain)]
        restored = [key for key in found & known.keys() if known[key]["missing"]]
        if cancelled and cancelled.is_set():
            return None
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            # A folder edit may supersede this scan while image metadata is being read.
            active = {row[0] for row in db.execute("SELECT path FROM folders")}
            if active != {str(folder) for folder in folders}:
                return None
            db.executemany("""
                INSERT INTO wallpapers(path, size, modified, width, height, digest, hue, added, favorite)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET size=excluded.size, modified=excluded.modified,
                    width=excluded.width, height=excluded.height, digest=excluded.digest, hue=excluded.hue,
                    missing=0
            """, updates)
            db.executemany("UPDATE wallpapers SET tracked=0 WHERE path=? AND tracked=1", ((key,) for key in untracked if known[key]["tracked"]))
            db.executemany("UPDATE wallpapers SET tracked=1 WHERE path=? AND tracked=0",
                           ((key,) for key in known.keys() - inactive if not known[key]["tracked"]))
            db.executemany("UPDATE wallpapers SET missing=1 WHERE path=?", ((key,) for key in missing))
            db.executemany("UPDATE wallpapers SET missing=0 WHERE path=?", ((key,) for key in restored))
        return sorted(directories)


def inspect_image(path):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    size = reader.size()
    if not size.isValid() or size.isEmpty():
        return None
    width, height = size.width(), size.height()
    if reader.transformation().value & 4:
        width, height = height, width
    reader.setScaledSize(QSize(32, 32))
    image = reader.read()
    if image.isNull():
        return None
    return image_metadata(path, image, width, height)


def inspect_video(path, stat, cache, cancelled):
    image, resolution = read_poster(path, QSize(1440, 900), cancelled)
    if image.isNull():
        return None
    if cache is not None:
        write_preview(preview_file(cache, path, stat), image)
    return image_metadata(path, image.scaled(QSize(32, 32)), resolution.width(), resolution.height())


def image_metadata(path, image, width, height):
    weights = [0.0] * 13
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            saturation = color.hsvSaturationF()
            value = color.valueF()
            if saturation < .19 or value < .13:
                weights[12] += .35 * color.alphaF()
            else:
                index = int(color.hsvHueF() * 12 + .5) % 12
                weights[index] += (.5 + saturation * value) * color.alphaF()
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return width, height, digest, max(range(13), key=weights.__getitem__)

