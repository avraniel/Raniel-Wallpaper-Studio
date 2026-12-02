"""Local catalog and disk-backed, bounded Qt Quick previews."""
import hashlib
import os
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QColor, QImage, QImageReader
from PySide6.QtQuick import QQuickImageProvider

FORMATS = {".jpg", ".jpeg", ".png", ".bmp"}


def scan(folder):
    paths = []
    for root, _, names in os.walk(folder):
        for name in names:
            path = Path(root) / name
            if path.suffix.casefold() in FORMATS and QImageReader(str(path)).canRead():
                paths.append(path)
    return sorted(paths, key=lambda path: str(path).casefold())


class PreviewProvider(QQuickImageProvider):
    def __init__(self, cache):
        super().__init__(self.ImageType.Image, self.Flag.ForceAsynchronousImageLoading)
        self.cache = cache

    def requestImage(self, identifier, size, requested):
        small = identifier.startswith("small/")
        encoded_path = identifier.removeprefix("small/") if small else identifier
        if encoded_path.startswith("v/"):
            _, _, encoded_path = encoded_path.split("/", 2)
        path = Path(QUrl.fromPercentEncoding(encoded_path.encode()))
        maximum = QSize(480, 300) if small else QSize(1440, 900)
        image = QImage()
        try:
            stat = path.stat()
            key = hashlib.sha256(f"{path}|{stat.st_mtime_ns}|{stat.st_size}".encode()).hexdigest()
            target = self.cache / (key + ("-small.jpg" if small else ".jpg"))
            image = QImage(str(target))
            if image.isNull():
                cached_large = self.cache / (key + ".jpg")
                source = cached_large if small and cached_large.is_file() else path
                reader = QImageReader(str(source))
                reader.setAutoTransform(True)
                bounds = reader.size()
                if bounds.isValid() and (bounds.width() > maximum.width() or bounds.height() > maximum.height()):
                    scaled = bounds.scaled(maximum, Qt.KeepAspectRatio)
                    reader.setScaledSize(scaled)
                image = reader.read()
                if not image.isNull():
                    try:
                        self.cache.mkdir(parents=True, exist_ok=True)
                        temporary = target.with_suffix(f".{uuid4().hex}.tmp")
                        try:
                            if image.save(str(temporary), "JPEG", 88):
                                temporary.replace(target)
                        finally:
                            temporary.unlink(missing_ok=True)
                    except OSError:
                        pass
        except OSError:
            pass
        if image.isNull():
            image = QImage(16, 9, QImage.Format_RGB32)
            image.fill(QColor("#302027"))
        size.setWidth(image.width())
        size.setHeight(image.height())
        return image

