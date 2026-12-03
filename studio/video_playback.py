"""One muted wallpaper player with a safe static-wallpaper fallback."""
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
        self.widget = None
        self.host = None
        self.path = None
        self.presented = False
        self.poll = QTimer(self, interval=1100)
        self.poll.timeout.connect(self.check)
        self.deadline = QTimer(self, interval=9000, singleShot=True)
        self.deadline.timeout.connect(lambda: self.fail("The video did not start playing."))

    def start(self, path, bounds):
        host = self.desktop.find_host()
        self.stop()
        self.path, self.bounds, self.host = path, bounds, host
        try:
            with self.desktop.creation_context(host):
                self.widget = QVideoWidget()
                self.widget.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus |
                                           Qt.WindowTransparentForInput)
                self.widget.setAttribute(Qt.WA_ShowWithoutActivating)
                self.widget.setAspectRatioMode(Qt.KeepAspectRatioByExpanding)
                self.hwnd = int(self.widget.winId())
                self.desktop.attach(self.hwnd, host, bounds)
                self.player = QMediaPlayer(self)
                self.player.setVideoOutput(self.widget)
        except OSError:
            self.stop()
            raise
        self.player.setLoops(QMediaPlayer.Loops.Infinite.value)
        self.player.errorOccurred.connect(self.on_error)
        self.widget.videoSink().videoFrameChanged.connect(self.first_frame)
        self.deadline.start()
        self.changed.emit()
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        if self.player:
            self.player.play()

    def first_frame(self, frame):
        if not self.player or self.presented or not frame.isValid():
            return
        self.deadline.stop()
        try:
            if not self.desktop.attached(self.hwnd, self.host):
                raise OSError("Explorer’s wallpaper layer changed.")
            with self.desktop.creation_context(self.host):
                self.widget.show()
            if not self.desktop.attached(self.hwnd, self.host):
                raise OSError("The video window could not stay on the desktop layer.")
            self.desktop.place(self.hwnd, self.host, self.bounds)
            self.desktop.fit_content(self.hwnd, self.host, self.bounds)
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
        if not self.desktop.attached(self.hwnd, self.host):
            self.fail("Explorer’s wallpaper layer changed. Apply the video again.")
            return
        try:
            self.desktop.fit_content(self.hwnd, self.host, self.bounds)
        except OSError as error:
            self.fail(str(error))
            return
        options = self.options()
        paused = ((options["videoPauseBattery"] and self.desktop.on_battery()) or
                  (options["videoPauseFullscreen"] and self.desktop.fullscreen(self.bounds)))
        state = self.player.playbackState()
        if paused and state == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        elif not paused and state == QMediaPlayer.PlaybackState.PausedState:
            self.player.play()

    def on_error(self, _, message):
        self.fail(message or "Windows could not decode this video.")

    def fail(self, message):
        if self.widget is not None:
            self.stop()
            self.failed.emit(message)

    def stop(self):
        self.deadline.stop()
        self.poll.stop()
        if self.widget is None:
            return
        player, widget = self.player, self.widget
        self.player, self.widget, self.path = None, None, None
        self.presented = False
        if player:
            player.errorOccurred.disconnect(self.on_error)
            widget.videoSink().videoFrameChanged.disconnect(self.first_frame)
            player.stop()
            player.setVideoOutput(None)
            player.setSource(QUrl())
            player.deleteLater()
        widget.hide()
        widget.deleteLater()
        self.changed.emit()
