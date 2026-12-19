import argparse
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

from PySide6.QtCore import QLockFile, QSettings, QStandardPaths, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon

from studio.controller import Studio
from studio.library import PreviewProvider
from studio.windows import DesktopWallpaper, Hotkey


def main():
    parser = argparse.ArgumentParser(description="Raniel Wallpaper Studio")
    parser.add_argument("--folder", type=Path, help="Local folder of wallpaper images")
    parser.add_argument("--discover", action="store_true", help="Open Wallhaven Discover on startup")
    parser.add_argument("--library", action="store_true", help="Open the wallpaper library on startup")
    parser.add_argument("--background", action="store_true", help="Start with the picker hidden")
    arguments = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Raniel Wallpaper Studio")
    app.setOrganizationName("Raniel")
    app.setQuitOnLastWindowClosed(False)
    data = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    data.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        handlers=[RotatingFileHandler(data / "studio.log", maxBytes=500_000, backupCount=2, encoding="utf-8")],
    )
    lock = QLockFile(str(data / "studio.lock"))
    if not lock.tryLock(0):
        logging.warning("Another instance is active")
        return 2

    try:
        desktop = DesktopWallpaper()
    except OSError:
        logging.exception("Could not initialize native wallpaper service")
        desktop = None

    settings = QSettings(str(data / "settings.ini"), QSettings.IniFormat)
    studio = Studio(settings, desktop)
    qml = Path(__file__).resolve().parent / "studio" / "qml"
    engine = QQmlApplicationEngine()
    engine.addImageProvider("preview", PreviewProvider(data / "previews"))
    engine.setInitialProperties({"studio": studio})
    engine.load(QUrl.fromLocalFile(str(qml / "Picker.qml")))
    if not engine.rootObjects():
        logging.error("Picker QML failed to load")
        studio.close()
        return 1
    studio.attach(engine.rootObjects()[0])
    studio.attachTransitions(engine, qml / "DesktopTransition.qml")
    library_window = None

    def show_library(page=None):
        nonlocal library_window
        if library_window is None:
            previous_count = len(engine.rootObjects())
            engine.load(QUrl.fromLocalFile(str(qml / "Library.qml")))
            if len(engine.rootObjects()) <= previous_count:
                logging.error("Library QML failed to load")
                return
            library_window = engine.rootObjects()[-1]
        studio.refreshMonitors()
        if page:
            library_window.setProperty("page", page)
        library_window.show()
        if library_window.isVisible() and studio.window.isVisible():
            studio.window.hide()
        library_window.raise_()
        library_window.requestActivate()

    studio.libraryRequested.connect(show_library)

    hotkey = Hotkey(studio.toggle, studio.shortcut)
    studio.hotkey = hotkey
    app.installNativeEventFilter(hotkey)
    if not hotkey.registered:
        logging.error("RegisterHotKey failed with Windows error %s", hotkey.error)
        studio.showMessage(f"{studio.shortcut} is unavailable. Use the tray icon.")

    tray = QSystemTrayIcon(app.style().standardIcon(QStyle.SP_DesktopIcon))
    tray.setToolTip("Raniel Wallpaper Studio")
    menu = QMenu()
    menu.addAction("Open Wallpaper Library", studio.openLibrary)
    menu.addAction("Discover Wallhaven", lambda: show_library("discover"))
    menu.addAction("Downloads", lambda: show_library("downloads"))
    menu.addAction("Open Wallpaper Picker", studio.show)
    menu.addAction("Choose Wallpaper Folder", studio.chooseFolder)
    menu.addAction("Picker Studio", studio.openStudio)
    stop_video = menu.addAction("Stop video wallpaper", studio.stopVideo)
    stop_video.setVisible(False)
    studio.videoChanged.connect(lambda: stop_video.setVisible(studio.videoActive))
    menu.addSeparator()
    menu.addAction("Exit", app.quit)
    tray.setContextMenu(menu)

    def notify_downloads(summary, failed):
        if tray.isVisible() and QSystemTrayIcon.supportsMessages():
            icon = QSystemTrayIcon.Warning if failed else QSystemTrayIcon.Information
            tray.showMessage("Wallpaper downloads", summary, icon, 5000)

    studio.downloads.notificationRequested.connect(notify_downloads)
    tray.messageClicked.connect(lambda: show_library("downloads"))
    tray.activated.connect(lambda reason: studio.toggle() if reason == QSystemTrayIcon.Trigger else None)
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show()

    studio.restoreVideo()
    if arguments.folder:
        studio.load(arguments.folder)
    else:
        studio.library.refresh()
    if not arguments.background or (not tray.isVisible() and not hotkey.registered):
        if arguments.discover:
            show_library("discover")
        elif arguments.library:
            show_library()
        else:
            studio.show()

    try:
        return app.exec()
    finally:
        tray.hide()
        app.removeNativeEventFilter(hotkey)
        hotkey.close()
        studio.close()
        lock.unlock()


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--video-poster":
        from studio.video_frames import poster_main

        sys.exit(poster_main(sys.argv[2:]))
    sys.exit(main())
