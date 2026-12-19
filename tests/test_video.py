from contextlib import nullcontext
import ctypes as ct
from ctypes import wintypes as wt
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QSettings, QSize
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtTest import QTest

from studio.controller import Studio
from studio.video_frames import read_poster
from studio.video_windows import DesktopHost, DesktopSurface, covers_monitor
from studio.windows import Monitor
from test_catalog import wait_for

FIXTURES = Path(__file__).parent / "fixtures"


class TestDesktop:
    def monitors(self):
        return [Monitor("display", (0, 0, 640, 480)), Monitor("second", (-320, 0, 0, 240))]

    def close(self):
        pass


class TestSurface:
    battery = False
    full = False
    lost = False

    def find_host(self):
        return DesktopHost(1)

    def cursor_point(self):
        return 10, 10

    def creation_context(self, host):
        return nullcontext()

    def fit_content(self, hwnd, host, bounds):
        pass

    def attach(self, hwnd, host, bounds):
        pass

    def attached(self, hwnd, host):
        return not self.lost

    def place(self, hwnd, host, bounds):
        pass

    def on_battery(self):
        return self.battery

    def fullscreen(self, bounds):
        return self.full


class VideoTests(unittest.TestCase):
    def test_mp4_and_webm_posters(self):
        for name in ("video-test.mp4", "video-test.webm"):
            with self.subTest(name=name):
                poster, size = read_poster(FIXTURES / name, QSize(32, 32))
                self.assertEqual(size, QSize(64, 48))
                self.assertEqual(poster.size(), QSize(32, 24))
                color = poster.pixelColor(10, 10)
                self.assertGreater(color.red() if name.endswith(".mp4") else color.blue(), 200)

    def test_fullscreen_geometry_per_monitor(self):
        display = (-1920, 0, 0, 1080)
        self.assertTrue(covers_monitor(display, display))
        self.assertFalse(covers_monitor((0, 0, 1920, 1080), display))
        self.assertFalse(covers_monitor((-1920, 0, 0, 1040), display))

    def test_desktop_placement_converts_both_monitor_corners(self):
        surface = DesktopSurface.__new__(DesktopSurface)
        surface.user = Mock()
        surface.dpi_context = Mock(return_value=nullcontext())

        def to_client(_, address):
            point = ct.cast(address, ct.POINTER(wt.POINT)).contents
            point.x = round((point.x + 1920) / 1.5)
            point.y = round(point.y / 1.5)
            return True

        surface.user.ScreenToClient.side_effect = to_client
        surface.place(1, DesktopHost(2, 3), (-1920, 0, 0, 1080))
        surface.dpi_context.assert_called_once_with(-4)
        surface.user.SetWindowPos.assert_called_once_with(1, 3, 0, 0, 1280, 720, 0x30)

    def test_native_video_child_is_resized_to_fill_parent(self):
        surface = DesktopSurface.__new__(DesktopSurface)
        surface.user = Mock()
        surface.user.FindWindowExW.side_effect = [2, None, None]

        def client_rect(_, address):
            rect = ct.cast(address, ct.POINTER(wt.RECT)).contents
            rect.right, rect.bottom = 2560, 1440
            return True

        def window_rect(_, address):
            rect = ct.cast(address, ct.POINTER(wt.RECT)).contents
            rect.right, rect.bottom = 1707, 960
            return True

        surface.user.GetClientRect.side_effect = client_rect
        surface.user.GetWindowRect.side_effect = window_rect
        surface.resize_children(1)
        surface.user.SetWindowPos.assert_called_once_with(2, None, 0, 0, 2560, 1440, 0x14)

    def test_video_catalog_and_muted_playback_lifecycle(self):
        with TemporaryDirectory() as directory:
            home = Path(directory)
            folder = home / "media"
            folder.mkdir()
            path = folder / "sample.mp4"
            shutil.copyfile(FIXTURES / "video-test.mp4", path)
            studio = Studio(QSettings(str(home / "settings.ini"), QSettings.IniFormat), TestDesktop())
            surface = TestSurface()
            applied = []
            studio.wallpaperApplied.connect(applied.append)
            try:
                studio.load(folder)
                self.assertTrue(wait_for(lambda: studio.count == 1, 12000))
                self.assertTrue(studio.selectedVideo)
                studio.setMediaFilter("static")
                self.assertEqual(studio.count, 0)
                studio.setMediaFilter("videos")
                self.assertEqual(studio.count, 1)
                studio.setMediaFilter("")
                studio.library.setView("videos", "", "", -1)
                self.assertEqual(studio.library.wallpaperModel.rowCount(), 1)
                studio.library.setView("static", "", "", -1)
                self.assertEqual(studio.library.wallpaperModel.rowCount(), 0)
                self.assertTrue(list((home / "previews").glob("*.jpg")))
                with patch("studio.video_playback.DesktopSurface", return_value=surface):
                    self.assertTrue(studio.applyPath(str(path)))
                self.assertTrue(wait_for(lambda: applied == ["sample"], 10000), studio.message)
                video = studio._video
                self.assertIsNone(video.player.audioOutput())
                self.assertEqual(video.player.loops(), -1)
                self.assertEqual([bounds for _, _, bounds in video.views],
                                 [display.rectangle for display in studio.desktop.monitors()])
                secondary = video.views[1][0].videoSink()
                self.assertTrue(wait_for(lambda: secondary.videoFrame().isValid()))
                studio.refreshMonitors()
                studio.setMonitor(2)
                self.assertEqual(studio.monitorIndex, 2)
                self.assertTrue(studio.applyPath(str(path)))
                self.assertTrue(wait_for(lambda: video.presented))
                self.assertEqual([bounds for _, _, bounds in video.views], [(-320, 0, 0, 240)])

                surface.battery = True
                video.check()
                self.assertTrue(wait_for(lambda: video.player.playbackState() == QMediaPlayer.PlaybackState.PausedState))
                surface.battery = False
                video.check()
                self.assertTrue(wait_for(lambda: video.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState))
                surface.full = True
                video.check()
                self.assertTrue(wait_for(lambda: video.player.playbackState() == QMediaPlayer.PlaybackState.PausedState))
                surface.full = False
                video.check()
                surface.lost = True
                video.check()
                self.assertFalse(studio.videoActive)
                self.assertIn("Explorer", studio.message)
                self.assertEqual(studio.settings.value("activeVideoPath"), str(path))
                self.assertEqual(studio.settings.value("activeVideoMonitor"), "second")
                studio.setMonitor(0)
                studio.close()
                QTest.qWait(250)
                studio = Studio(QSettings(str(home / "settings.ini"), QSettings.IniFormat), TestDesktop())
                resumed = []
                studio.wallpaperApplied.connect(resumed.append)
                with patch("studio.video_playback.DesktopSurface", return_value=TestSurface()):
                    studio.restoreVideo()
                self.assertTrue(wait_for(lambda: studio._video.presented), studio.message)
                self.assertEqual([bounds for _, _, bounds in studio._video.views], [(-320, 0, 0, 240)])
                self.assertEqual(resumed, [])
                studio.stopVideo()
                self.assertFalse(studio.settings.contains("activeVideoPath"))
                studio.restoreVideo()
                self.assertFalse(studio.videoActive)
            finally:
                studio.close()
                QTest.qWait(250)
