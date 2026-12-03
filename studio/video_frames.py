"""Decode one still with Qt Multimedia for a local video preview."""
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QEventLoop, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QImage, QTransform
from PySide6.QtMultimedia import QMediaPlayer, QVideoSink

VIDEO_FORMATS = {".mp4", ".webm"}


def read_poster(path, maximum, cancelled=None):
    if cancelled and cancelled.is_set():
        return QImage(), QSize()
    with TemporaryDirectory(prefix="raniel-poster-") as directory:
        output = Path(directory) / "poster.png"
        entry = ["--video-poster"] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve())]
        command = [sys.executable, *entry, str(path), str(output), str(maximum.width()), str(maximum.height())]
        with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW) as child:
            deadline = monotonic() + 10
            while child.poll() is None:
                if (cancelled and cancelled.is_set()) or monotonic() >= deadline:
                    child.kill()
                    child.wait()
                    return QImage(), QSize()
                try:
                    child.wait(timeout=.15)
                except subprocess.TimeoutExpired:
                    continue
            if child.returncode != 0:
                return QImage(), QSize()
        try:
            width, height = (int(value) for value in output.with_suffix(".size").read_text().split())
        except (OSError, ValueError):
            return QImage(), QSize()
        return QImage(str(output)), QSize(width, height)


def decode_frame(path, maximum):
    loop = QEventLoop()
    player = QMediaPlayer()
    sink = QVideoSink()
    player.setVideoSink(sink)
    image = QImage()
    resolution = QSize()

    def frame_ready(frame):
        nonlocal image, resolution
        if not frame.isValid() or not image.isNull():
            return
        still = frame.toImage()
        if still.isNull():
            return
        rotation = frame.rotation().value
        if rotation:
            still = still.transformed(QTransform().rotate(rotation))
        if frame.mirrored():
            still = still.mirrored(True, False)
        resolution = still.size()
        if still.width() > maximum.width() or still.height() > maximum.height():
            still = still.scaled(maximum, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        image = still
        loop.quit()

    sink.videoFrameChanged.connect(frame_ready)
    player.errorOccurred.connect(loop.quit)
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    deadline.start(4500)
    player.setSource(QUrl.fromLocalFile(str(path)))
    player.play()
    if player.error() == QMediaPlayer.Error.NoError and image.isNull():
        loop.exec()
    player.stop()
    player.setVideoSink(None)
    player.setSource(QUrl())
    return image, resolution


def poster_main(arguments):
    source, output, width, height = arguments
    # Decode just one frame. Avoid waking a hardware decoder for each thumbnail.
    os.environ["QT_FFMPEG_DECODING_HW_DEVICE_TYPES"] = ","
    app = QGuiApplication([sys.argv[0]])
    image, resolution = decode_frame(Path(source), QSize(int(width), int(height)))
    if image.isNull() or not image.save(output, "PNG"):
        return 2
    Path(output).with_suffix(".size").write_text(f"{resolution.width()} {resolution.height()}")
    return 0


if __name__ == "__main__":
    sys.exit(poster_main(sys.argv[1:]))
