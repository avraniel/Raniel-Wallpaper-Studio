"""Coordinate temporary image transitions and commit through Windows."""
from enum import IntEnum
import logging
from pathlib import Path
from time import perf_counter

from PySide6.QtCore import QObject, QTimer, QUrl
from PySide6.QtQml import QQmlComponent
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface

from studio.video_windows import DesktopSurface


class Effect(IntEnum):
    INSTANT = 0
    CROSSFADE = 1
    SLIDE = 2
    DIAGONAL = 3
    CIRCLE = 4
    ZOOM = 5


EFFECT_LABELS = ("Instant", "Smooth Crossfade", "Slide and Push", "Diagonal Wipe",
                 "Circular Reveal", "Cinematic Zoom")


class Transitions(QObject):
    def __init__(self, engine, source, desktop, commit, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.source = QUrl.fromLocalFile(str(source))
        self.desktop = desktop
        self.commit = commit
        self.surface = None
        self.component = None
        self.windows = []
        self.pending = None
        self.host = None
        self.targets = []
        self.phase = ""
        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self.tick)

    def start(self, path, monitor, effect, duration):
        self.cancel()
        if QQuickWindow.graphicsApi() in (QSGRendererInterface.GraphicsApi.Software,
                                          QSGRendererInterface.GraphicsApi.Null):
            return False
        try:
            targets = [item for item in self.desktop.monitors() if not monitor or monitor == item.device_id]
            if not targets or self.desktop.position() != 4:  # DWPOS_FILL
                return False
            sources = [(target, Path(self.desktop.current(target.device_id))) for target in targets]
            if any(not current.is_file() for _, current in sources) or all(current == path for _, current in sources):
                return False
            if self.surface is None:
                self.surface = DesktopSurface()
            self.host = self.surface.find_host()
            if self.component is None:
                self.component = QQmlComponent(self.engine, self.source)
            if not self.component.isReady():
                raise OSError(self.component.errorString() or "Transition QML could not load.")
            self.pending = (path, monitor)
            self.targets = targets
            with self.surface.creation_context(self.host):
                for target, previous in sources:
                    left, top, right, bottom = target.rectangle
                    width, height = right - left, bottom - top
                    if min(width, height) <= 0:
                        raise OSError("Invalid monitor bounds.")
                    win = self.component.createWithInitialProperties({
                        "before": QUrl.fromLocalFile(str(previous)), "after": QUrl.fromLocalFile(str(path)),
                        "effectMode": int(effect), "duration": duration,
                        "width": width, "height": height, "displayAspect": width / height,
                    })
                    if win is None:
                        raise OSError(self.component.errorString())
                    hwnd = int(win.winId())
                    self.windows.append((win, hwnd, target.rectangle))
                    self.surface.attach(hwnd, self.host, target.rectangle)
            self.phase = "loading"
            self.deadline = perf_counter() + 2.0
            self.timer.start()
            return True
        except (OSError, RuntimeError) as error:
            logging.info("Desktop transition using instant fallback: %s", error)
            self.cancel()
            return False

    def tick(self):
        now = perf_counter()
        if self.phase == "hold":
            if now >= self.deadline:
                self.cancel()
            return
        try:
            if not self.host or not all(self.surface.attached(hwnd, self.host)
                                        for _, hwnd, _ in self.windows):
                raise OSError("Explorer desktop layer changed.")
            if self.phase == "loading":
                if any(win.property("failed") for win, _, _ in self.windows) or now >= self.deadline:
                    raise OSError("Wallpaper texture could not be prepared.")
                if all(win.property("ready") for win, _, _ in self.windows):
                    with self.surface.creation_context(self.host):
                        for win, hwnd, bounds in self.windows:
                            win.show()
                            if not self.surface.attached(hwnd, self.host):
                                raise OSError("Transition surface could not stay on the desktop.")
                            self.surface.place(hwnd, self.host, bounds)
                    self.phase = "priming"
                    self.deadline = now + .5
            elif self.phase == "priming":
                if any(win.property("failed") for win, _, _ in self.windows) or now >= self.deadline:
                    raise OSError("Transition renderer could not present a frame.")
                if all(win.property("presented") for win, _, _ in self.windows):
                    path, monitor = self.pending
                    current_targets = [item for item in self.desktop.monitors()
                                       if not monitor or monitor == item.device_id]
                    if set(current_targets) != set(self.targets):
                        raise OSError("Display topology changed.")
                    # The first presented frame masks the native wallpaper repaint.
                    self.pending = None
                    if not self.commit(path, monitor):
                        self.cancel()
                        return
                    for win, hwnd, bounds in self.windows:
                        self.surface.place(hwnd, self.host, bounds)
                    for win, _, _ in self.windows:
                        win.setProperty("running", True)
                    self.phase = "playing"
                    self.play_started = perf_counter()
                    self.deadline = self.play_started + self.windows[0][0].property("duration") / 1000 + 1
            elif self.phase == "playing":
                if now >= self.deadline:
                    raise OSError("Transition render deadline exceeded.")
                if all(win.property("complete") for win, _, _ in self.windows):
                    # The animation's clock and Qt presentation callbacks are both observable.
                    logging.info("Desktop transition %.0f ms, Qt presented frames per display: %s",
                                 (now - self.play_started) * 1000,
                                 [win.property("presentedFrames") for win, _, _ in self.windows])
                    self.phase = "hold"
                    self.deadline = perf_counter() + .25
        except (OSError, RuntimeError) as error:
            logging.info("Desktop transition using instant fallback: %s", error)
            pending = self.pending
            self.cancel()
            if pending:
                self.commit(*pending)

    def cancel(self):
        self.timer.stop()
        self.pending = None
        self.phase = ""
        self.host = None
        self.targets.clear()
        for win, _, _ in self.windows:
            win.hide()
            win.deleteLater()
        self.windows.clear()
