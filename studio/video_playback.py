"""One muted decoder, with a video surface for each selected display."""
from PySide6.QtCore import QObject, QTimer, Qt, QUrl, Signal
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget

from studio.video_windows import DesktopSurface


class VideoWallpaper(QObject):
    started = Signal(str)
    failed = Signal(str)
    changed = Signal()

    def __init__(self, options, parent=None):
        super().__init__(parent)
        self.options = options
        self.desktop = DesktopSurface()
        self.player = None
        self.views = []
        self.host = None
        self.path = None
        self.presented = False
        self.poll = QTimer(self, interval=1100)
        self.poll.timeout.connect(self.check)
        self.deadline = QTimer(self, interval=9000, singleShot=True)
        self.deadline.timeout.connect(lambda: self.fail("The video did not start playing."))

    def start(self, path, targets):
        host = self.desktop.find_host()
        self.stop()
        self.path, self.host = path, host
        try:
            with self.desktop.creation_context(host):
                for bounds in targets:
                    widget = QVideoWidget()
                    widget.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus |
                                          Qt.WindowTransparentForInput)
                    widget.setAttribute(Qt.WA_ShowWithoutActivating)
                    widget.setAspectRatioMode(Qt.KeepAspectRatioByExpanding)
                    hwnd = int(widget.winId())
                    self.views.append((widget, hwnd, bounds))
                    self.desktop.attach(hwnd, host, bounds)
                self.player = QMediaPlayer(self)
                self.player.setVideoOutput(self.views[0][0])
        except OSError:
            self.stop()
            raise
        self.player.setLoops(QMediaPlayer.Loops.Infinite.value)
        self.player.errorOccurred.connect(self.on_error)
        self.views[0][0].videoSink().videoFrameChanged.connect(self.present_frame)
        self.deadline.start()
        self.changed.emit()
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        if self.player:
            self.player.play()

    def present_frame(self, frame):
        if not self.player or not frame.isValid():
            return
        for widget, _, _ in self.views[1:]:
            widget.videoSink().setVideoFrame(frame)
        if self.presented:
            return
        self.deadline.stop()
        try:
            with self.desktop.creation_context(self.host):
                for widget, hwnd, _ in self.views:
                    if not self.desktop.attached(hwnd, self.host):
                        raise OSError("Explorer’s wallpaper layer changed.")
                    widget.show()
            for _, hwnd, bounds in self.views:
                if not self.desktop.attached(hwnd, self.host):
                    raise OSError("The video window could not stay on the desktop layer.")
                self.desktop.place(hwnd, self.host, bounds)
                self.desktop.fit_content(hwnd, self.host, bounds)
        except OSError as error:
            self.fail(str(error))
            return
        self.presented = True
        self.poll.start()
        self.check()
        if self.path:
            self.started.emit(str(self.path))

    def check(self):
        if not self.player:
            return
        try:
            for _, hwnd, bounds in self.views:
                if not self.desktop.attached(hwnd, self.host):
                    raise OSError("Explorer’s wallpaper layer changed. Apply the video again.")
                self.desktop.fit_content(hwnd, self.host, bounds)
        except OSError as error:
            self.fail(str(error))
            return
        options = self.options()
        paused = ((options["videoPauseBattery"] and self.desktop.on_battery()) or
                  (options["videoPauseFullscreen"] and
                   all(self.desktop.fullscreen(bounds) for _, _, bounds in self.views)))
        state = self.player.playbackState()
        if paused and state == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        elif not paused and state == QMediaPlayer.PlaybackState.PausedState:
            self.player.play()

    def on_error(self, _, message):
        self.fail(message or "Windows could not decode this video.")

    def fail(self, message):
        if self.path is not None:
            self.stop()
            self.failed.emit(message)

    def stop(self):
        self.deadline.stop()
        self.poll.stop()
        if self.path is None:
            return
        player, views = self.player, self.views
        self.player, self.views, self.path = None, [], None
        self.presented = False
        if player:
            player.errorOccurred.disconnect(self.on_error)
            views[0][0].videoSink().videoFrameChanged.disconnect(self.present_frame)
            player.stop()
            player.setVideoOutput(None)
            player.setSource(QUrl())
            player.deleteLater()
        for widget, _, _ in views:
            widget.hide()
            widget.deleteLater()
        self.changed.emit()
