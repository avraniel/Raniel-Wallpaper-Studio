"""Bridge between the local catalog, Windows services and the picker."""
import json
import logging
import time
from pathlib import Path
from random import randrange

from PySide6.QtCore import QObject, QPoint, QPointF, Property, QSaveFile, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QCursor, QGuiApplication
from PySide6.QtWidgets import QFileDialog

from studio.geometry import GEOMETRY, cyclic_index
from studio.preferences import DEFAULTS, LAYOUTS, THEMES, option_value, preset_options
from studio.shelf import Library, RECENT, matches
from studio.downloads import Downloads
from studio.transitions import EFFECT_LABELS, Transitions
from studio.video_frames import VIDEO_FORMATS
from studio.video_playback import VideoWallpaper


class Studio(QObject):
    optionsChanged = Signal()
    selectionChanged = Signal()
    catalogChanged = Signal()
    monitorsChanged = Signal()
    messageChanged = Signal()
    libraryRequested = Signal()
    wallpaperApplied = Signal(str)
    videoChanged = Signal()
    paletteChanged = Signal()
    filtersChanged = Signal()
    presetsChanged = Signal()
    shortcutChanged = Signal()

    def __init__(self, settings, desktop):
        super().__init__()
        self.settings = settings
        self.desktop = desktop
        self._options = DEFAULTS.copy()
        for key, value in DEFAULTS.items():
            try:
                self._options[key] = option_value(key, settings.value(key, value, type=type(value)))
            except (TypeError, ValueError):
                logging.warning("Invalid stored picker option %s", key)
        self._paths = []
        self._library = Library(settings)
        self._downloads = Downloads(settings, self._library)
        self._library.changed.connect(self.filterCatalog)
        self._library.statusChanged.connect(self.onLibraryStatus)
        self._library.recycleResult.connect(self.onPickerRecycleResult)
        self._picker_recycle = ""
        self._collection = ""
        self._color = -1
        self._recent = ""
        self._catalog_version = 0
        self._query = ""
        self._favorites_only = False
        self._media_filter = ""
        self._presets = {}
        try:
            records = json.loads(settings.value("pickerPresets", "{}"))
            self._presets = {name: preset_options({"version": 1, "options": options})
                             for name, options in records.items()}
        except (AttributeError, TypeError, ValueError):
            logging.warning("Invalid stored picker presets")
        self._adaptive = ""
        self.hotkey = None
        self._shortcut = settings.value("shortcut", "Ctrl+Alt+W")
        self._position = 0
        self._monitors = []
        self._monitor_id = settings.value("monitor", "")
        self._message = ""
        self.window = None
        self._island_drag = None
        self._video = None
        self._hide_after_video = False
        self._video_monitor = ""
        self._restoring_video = False
        self._video_restore_attempts = 0
        self._video_restore_timer = QTimer(self, singleShot=True, interval=3000)
        self._video_restore_timer.timeout.connect(self.restoreVideo)
        self._transitions = None

        self.message_timer = QTimer(self, singleShot=True, interval=4400)
        self.message_timer.timeout.connect(lambda: self.showMessage(""))
        self.persistence = QTimer(self, singleShot=True, interval=250)
        self.persistence.timeout.connect(self.saveOptions)
        self.filterCatalog()

    @Property(QObject, constant=True)
    def library(self):
        return self._library

    @Property(QObject, constant=True)
    def downloads(self):
        return self._downloads

    @Slot()
    def openLibrary(self):
        self.libraryRequested.emit()

    @Slot()
    def onLibraryStatus(self):
        if self._library.status.startswith("Scanning") or self._message.startswith("Scanning"):
            self.showMessage(self._library.status)

    @Property("QVariantMap", notify=optionsChanged)
    def options(self):
        return self._options

    @Property("QVariantList", constant=True)
    def geometry(self):
        return [dict(key=key, label=label, minimum=minimum, maximum=maximum, step=step)
                for key, label, minimum, maximum, step, _ in GEOMETRY]

    @Property("QVariantList", constant=True)
    def layouts(self):
        return [dict(key=key, label=label) for key, label in LAYOUTS.items()]

    @Property("QVariantList", constant=True)
    def themes(self):
        return [dict(key=key, label=theme[0]) for key, theme in THEMES.items()]

    @Property(str, notify=paletteChanged)
    def accent(self):
        theme = self._options["theme"]
        return self._options["accent"] or (self._adaptive if theme == "adaptive" else "") or THEMES[theme][1]

    @Property(str, notify=paletteChanged)
    def glowColor(self):
        theme = self._options["theme"]
        if self._options["accent"] or theme == "adaptive":
            return QColor(self.accent).darker(120).name()
        return THEMES[theme][2]

    @Property(int, notify=catalogChanged)
    def catalogVersion(self):
        return self._catalog_version

    @Property(str, notify=filtersChanged)
    def query(self):
        return self._query

    @Property(bool, notify=filtersChanged)
    def favoritesOnly(self):
        return self._favorites_only

    @Property(bool, notify=selectionChanged)
    def favorite(self):
        return bool(self._paths and self._library.by_path[str(self._paths[self.ordinal - 1])]["favorite"])

    @Property("QStringList", notify=presetsChanged)
    def presetNames(self):
        return sorted(self._presets, key=str.casefold)

    @Property(str, notify=shortcutChanged)
    def shortcut(self):
        return self._shortcut

    @Slot(str)
    def setShortcut(self, value):
        try:
            if not self.hotkey:
                raise ValueError("Global shortcut is unavailable in this session.")
            self._shortcut = self.hotkey.configure(value)
        except (ValueError, OSError) as error:
            self.showMessage(str(error))
            return
        self.settings.setValue("shortcut", self._shortcut)
        self.shortcutChanged.emit()
        self.showMessage(f"Shortcut saved: {self._shortcut}")

    @Property(int, notify=catalogChanged)
    def count(self):
        return len(self._paths)

    @Property(int, notify=selectionChanged)
    def ordinal(self):
        return cyclic_index(self._position, self.count) + 1

    @Property(str, notify=selectionChanged)
    def title(self):
        return self._paths[self.ordinal - 1].stem if self.count else ""

    @Property(str, notify=selectionChanged)
    def selectedPath(self):
        return str(self._paths[self.ordinal - 1]) if self.count else ""

    @Slot(str)
    def recycleFromPicker(self, path):
        if not path or path not in self._library.by_path or self._library.recycling:
            return
        if self._video and str(self._video.path) == path:
            self.stopVideo()
        self._library.recycle(path)
        self._picker_recycle = path if self._library.recycling else ""
        self.showMessage(self._library.status)

    @Slot(str, object)
    def onPickerRecycleResult(self, path, _error):
        if path == self._picker_recycle:
            self._picker_recycle = ""
            self.showMessage(self._library.status)

    @Property(bool, notify=selectionChanged)
    def selectedVideo(self):
        return bool(self.count and self._paths[self.ordinal - 1].suffix.casefold() in VIDEO_FORMATS)

    @Property(bool, notify=videoChanged)
    def videoActive(self):
        return bool(self._video and self._video.path)

    @Property(str, notify=messageChanged)
    def message(self):
        return self._message

    @Property("QStringList", notify=monitorsChanged)
    def monitorLabels(self):
        return ["All displays"] + [
            f"Display {index} · {right - left}×{bottom - top}"
            for index, (left, top, right, bottom) in enumerate(
                (monitor.rectangle for monitor in self._monitors), 1)
        ]

    @Property(int, notify=monitorsChanged)
    def monitorIndex(self):
        return next((index for index, monitor in enumerate(self._monitors, 1)
                     if monitor.device_id == self._monitor_id), 0)

    @Slot(int)
    def setMonitor(self, index):
        self._monitor_id = self._monitors[index - 1].device_id if 0 < index <= len(self._monitors) else ""
        self.settings.setValue("monitor", self._monitor_id)
        self.monitorsChanged.emit()

    def refreshMonitors(self):
        try:
            self._monitors = self.desktop.monitors() if self.desktop else []
        except OSError:
            self._monitors = []
            logging.exception("Could not enumerate monitors")
        self.monitorsChanged.emit()

    def showMessage(self, value):
        self.message_timer.stop()
        self._message = value
        self.messageChanged.emit()
        if value and not value.startswith("Scanning"):
            self.message_timer.start()

    @Slot(str, "QVariant")
    def setOption(self, key, value):
        if key not in DEFAULTS:
            return
        try:
            value = option_value(key, value)
        except (TypeError, ValueError) as error:
            self.showMessage(str(error))
            return
        if self._options[key] != value:
            self.updateOptions(dict(self._options, **{key: value}))

    def updateOptions(self, options):
        old = self._options
        self._options = options
        self.optionsChanged.emit()
        self.persistence.start()
        if any(old[key] != options[key] for key in ("position", "layout", "edgeRight", "islandDrag")):
            if self.window and self.window.isVisible():
                self.positionWindow()
        if old["theme"] != options["theme"] or old["accent"] != options["accent"]:
            self.paletteChanged.emit()
            self.updateAdaptive()

    def saveOptions(self):
        for key, value in self._options.items():
            self.settings.setValue(key, value)
        self.settings.sync()

    @Slot()
    def reset(self):
        self.updateOptions(DEFAULTS.copy())

    @Slot(str)
    def savePreset(self, name):
        name = name.strip()[:64]
        if not name:
            self.showMessage("Enter a preset name.")
            return
        self._presets[name] = self._options.copy()
        self.settings.setValue("pickerPresets", json.dumps(self._presets))
        self.presetsChanged.emit()
        self.showMessage(f"Saved preset: {name}")

    @Slot(str)
    def loadPreset(self, name):
        if name in self._presets:
            self.updateOptions(preset_options({"version": 1, "options": self._presets[name]}))

    @Slot()
    def exportPreset(self):
        destination, _ = QFileDialog.getSaveFileName(None, "Export picker preset", "picker.json", "Picker preset (*.json)")
        if not destination:
            return
        file = QSaveFile(destination)
        payload = json.dumps({"version": 1, "options": self._options}, indent=2).encode()
        if file.open(QSaveFile.OpenModeFlag.WriteOnly) and file.write(payload) == len(payload) and file.commit():
            self.showMessage("Preset exported.")
        else:
            self.showMessage("Could not export the preset.")

    @Slot()
    def importPreset(self):
        source, _ = QFileDialog.getOpenFileName(None, "Import picker preset", "", "Picker preset (*.json)")
        if not source:
            return
        try:
            with Path(source).open("rb") as file:
                payload = file.read(65537)
            if len(payload) > 65536:
                raise ValueError("Preset is too large.")
            options = preset_options(json.loads(payload))
        except (OSError, ValueError, TypeError):
            self.showMessage("Could not read the picker preset.")
            return
        self.updateOptions(options)
        self.showMessage("Preset imported.")

    @Slot(int, result=QUrl)
    def preview(self, position):
        if not self.count:
            return QUrl()
        path = self._paths[cyclic_index(position, self.count)]
        return self.preview_url(path)

    @Slot(int, result=QUrl)
    def thumbnail(self, position):
        if not self.count:
            return QUrl()
        return self.preview_url(self._paths[cyclic_index(position, self.count)], small=True)

    @Slot(str, result=QUrl)
    def libraryPreview(self, path):
        return self.preview_url(path, small=True) if path in self._library.by_path else QUrl()

    def preview_url(self, path, small=False):
        prefix = b"image://preview/small/" if small else b"image://preview/"
        modified = self._library.by_path[str(path)]["modified"]
        return QUrl.fromEncoded(prefix + f"v/{modified}/".encode() + bytes(QUrl.toPercentEncoding(str(path))))

    @Slot(int)
    def select(self, position):
        self._position = position
        self.selectionChanged.emit()
        if self._options["theme"] == "adaptive":
            self.updateAdaptive()

    @Slot(str)
    def setQuery(self, query):
        if query != self._query:
            self._query = query
            self.filtersChanged.emit()
            self.filterCatalog()

    @Slot(bool)
    def setFavoritesOnly(self, enabled):
        if enabled != self._favorites_only:
            self._favorites_only = enabled
            self.filtersChanged.emit()
            self.filterCatalog()

    @Slot()
    def toggleFavorite(self):
        if not self._paths:
            return
        self._library.toggleFavorite(str(self._paths[self.ordinal - 1]))

    @Property(str, notify=filtersChanged)
    def mediaFilter(self):
        return self._media_filter

    @Slot(str)
    def setMediaFilter(self, kind):
        if kind in ("", "static", "videos") and kind != self._media_filter:
            self._media_filter = kind
            self.filtersChanged.emit()
            self.filterCatalog()

    def filterCatalog(self):
        query = self._query.strip().casefold()
        stamp = time.time_ns() - RECENT
        rows = [row for row in self._library.records if not row["missing"] and not row["hidden"]
                and (not self._favorites_only or row["favorite"])
                and (not self._media_filter or row["video"] == (self._media_filter == "videos"))
                and (not self._recent or row[self._recent] >= stamp)
                and matches(row, query, self._collection, self._color)]
        if self._recent:
            rows.sort(key=lambda row: row[self._recent], reverse=True)
        paths = [Path(row["path"]) for row in rows]
        revisions = [(row["path"], row["modified"]) for row in rows]
        if revisions == getattr(self, "_revisions", None):
            self.select(self._position)
            return
        self._revisions = revisions
        selected = self._paths[self.ordinal - 1] if self.count else None
        self._paths = paths
        self._position = paths.index(selected) if selected in paths else 0
        self._catalog_version += 1
        self.catalogChanged.emit()
        self.select(self._position)

    @Property(int, notify=selectionChanged)
    def position(self):
        return self._position

    @Property(str, notify=filtersChanged)
    def collectionFilter(self):
        return self._collection

    @Property(int, notify=filtersChanged)
    def colorFilter(self):
        return self._color

    @Property(str, notify=filtersChanged)
    def recentFilter(self):
        return self._recent

    @Slot(str, int, str)
    def setLibraryFilters(self, collection, hue, recent):
        self._collection = collection
        self._color = hue
        self._recent = recent if recent in ("added", "applied") else ""
        self.filtersChanged.emit()
        self.filterCatalog()

    def updateAdaptive(self):
        row = self._library.by_path.get(str(self._paths[self.ordinal - 1])) if self.count else None
        color = QColor.fromHsvF(row["hue"] / 12, .43, .99).name() if row and row["hue"] < 12 else ""
        if self._adaptive != color:
            self._adaptive = color
            self.paletteChanged.emit()

    @Slot(result=int)
    def randomOffset(self):
        return randrange(1, self.count) if self.count > 1 else 0

    @Slot()
    def chooseFolder(self):
        self._library.chooseFolder()

    def load(self, folder):
        if not self._library.importFolder(folder):
            self.showMessage(self._library.status)

    @Slot(int)
    def apply(self, position):
        if self.count:
            path = self._paths[cyclic_index(position, self.count)]
            if self.applyPath(str(path)):
                if path.suffix.casefold() in VIDEO_FORMATS:
                    self._hide_after_video = True
                elif self.window:
                    self.window.hide()

    @Slot(str, result=bool)
    def applyPath(self, value):
        if value not in self._library.by_path:
            return False
        if not self.desktop:
            self.showMessage("Windows wallpaper service is unavailable.")
            self._library.setStatus(self.message)
            return False
        path = Path(value)
        if not path.is_file():
            self.showMessage("The wallpaper file is missing.")
            self._library.setStatus(self.message)
            self._library.queueScan()
            return False
        if self._transitions:
            self._transitions.cancel()
        if path.suffix.casefold() in VIDEO_FORMATS:
            self._video_restore_timer.stop()
            return self.startVideo(path, self._monitor_id)
        monitor = self._monitor_id or None
        effect = self._options["wallpaperTransition"]
        if (effect and not self._options["reduced"] and not self.videoActive and self._transitions
                and self._transitions.start(path, monitor, effect, self._options["wallpaperTransitionDuration"])):
            return True
        return self.applyImage(path, monitor)

    def applyImage(self, path, monitor):
        try:
            self.desktop.apply(path, monitor)
        except OSError:
            logging.exception("Native wallpaper application failed")
            self.refreshMonitors()
            self.showMessage("Could not apply wallpaper to the selected display.")
            self._library.setStatus(self.message)
            return False
        self.stopVideo()
        self.markWallpaperApplied(path)
        return True

    def markWallpaperApplied(self, path):
        self._library.markApplied(str(path))
        self._library.setStatus("Wallpaper applied.")
        self.showMessage("")
        if self._options["appliedNotice"]:
            self.wallpaperApplied.emit(path.stem)

    def restoreVideo(self):
        stored = self.settings.value("activeVideoPath", "", type=str)
        if not stored or not self.desktop:
            return
        path = Path(stored)
        if path.suffix.casefold() not in VIDEO_FORMATS or not path.is_file():
            return
        monitor = self.settings.value("activeVideoMonitor", "", type=str)
        self._video_restore_attempts += 1
        if not self.startVideo(path, monitor, restoring=True) and self._video_restore_attempts < 5:
            self._video_restore_timer.start()

    def startVideo(self, path, monitor, *, restoring=False):
        self._hide_after_video = False
        self._video_monitor = monitor
        self._restoring_video = restoring
        try:
            if self._video is None:
                self._video = VideoWallpaper(lambda: self._options, self)
                self._video.started.connect(self.videoStarted)
                self._video.failed.connect(self.videoFailed)
                self._video.changed.connect(self.videoChanged.emit)
            monitors = self.desktop.monitors()
            targets = [item.rectangle for item in monitors
                       if not monitor or item.device_id == monitor]
            if not targets:
                raise OSError("Choose a connected display and try again.")
            self._video.start(path, targets)
            if not self._video.path:
                return False
            self.showMessage("Starting video wallpaper…")
            return True
        except OSError as error:
            self.videoFailed(str(error))
            return False

    @Slot(str)
    def videoStarted(self, path):
        if self._restoring_video:
            self.showMessage("")
        else:
            self.settings.setValue("activeVideoPath", path)
            self.settings.setValue("activeVideoMonitor", self._video_monitor)
            self.settings.sync()
            self.markWallpaperApplied(Path(path))
        self._restoring_video = False
        if self._hide_after_video and self.window:
            self.window.hide()
        self._hide_after_video = False

    @Slot(str)
    def videoFailed(self, message):
        self._hide_after_video = False
        logging.warning("Video wallpaper failed: %s", message)
        self.showMessage(message)
        self._library.setStatus(message)

    @Slot()
    def stopVideo(self):
        self._video_restore_timer.stop()
        if self.settings.contains("activeVideoPath"):
            self.settings.remove("activeVideoPath")
            self.settings.remove("activeVideoMonitor")
            self.settings.sync()
        self._stopVideoPlayback()

    def _stopVideoPlayback(self):
        self._hide_after_video = False
        if self._video:
            self._video.stop()

    @Slot(result="QRect")
    def noticeArea(self):
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    @Property("QStringList", constant=True)
    def transitionLabels(self):
        return list(EFFECT_LABELS)

    def attachTransitions(self, engine, source):
        if self.desktop:
            self._transitions = Transitions(engine, source, self.desktop, self.applyImage, self)

    def attach(self, window):
        self.window = window

    @Slot()
    def resizePicker(self):
        if self.window and self.window.isVisible():
            self.positionWindow()

    def islandArea(self):
        return self.window.screen().availableGeometry()

    def canDragIsland(self):
        return (self.window and self.window.isVisible() and not self.window.property("configuring")
                and self._options["layout"] == "island" and self._options["islandDrag"])

    @staticmethod
    def clampIsland(point, area, width, height):
        return QPoint(max(area.x(), min(area.x() + area.width() - width, point.x())),
                      max(area.y(), min(area.y() + area.height() - height, point.y())))

    @Slot(QPointF)
    def beginIslandDrag(self, point):
        if self.canDragIsland():
            self._island_drag = (point.toPoint(), self.window.position())

    @Slot(QPointF)
    def dragIsland(self, point):
        if self._island_drag and self.canDragIsland():
            origin, top_left = self._island_drag
            area = self.islandArea()
            self.window.setPosition(self.clampIsland(top_left + point.toPoint() - origin, area,
                                                     self.window.width(), self.window.height()))

    @Slot()
    def endIslandDrag(self):
        if self._island_drag and self.canDragIsland() and self.window.position() != self._island_drag[1]:
            area = self.islandArea()
            self.settings.setValue("islandX", (self.window.x() - area.x() + self.window.width() / 2) / area.width())
            self.settings.setValue("islandY", (self.window.y() - area.y() + self.window.height() / 2) / area.height())
        self._island_drag = None

    def positionWindow(self, screen=None):
        screen = screen or self.window.screen() or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        studio_open = bool(self.window.property("configuring"))
        layout = self._options["layout"]
        if layout in ("cinema", "cinematic", "radial") and not studio_open:
            self.window.setGeometry(screen.geometry())
            return
        if layout == "island" and not studio_open:
            roomy = self.window.property("islandRoomy")
            width = min(area.width(), 790 if roomy else 268)
            height = min(area.height(), 330 if roomy else 78)
            x_ratio = .5
            y_ratio = .5 + (self._options["position"] - .5) * max(0, 1 - 520 / area.height())
            if self._options["islandDrag"]:
                x_ratio = self.settings.value("islandX", x_ratio, type=float)
                y_ratio = self.settings.value("islandY", y_ratio, type=float)
            desired = QPoint(area.x() + round(area.width() * x_ratio - width / 2),
                             area.y() + round(area.height() * y_ratio - height / 2))
            point = self.clampIsland(desired, area, width, height)
            self.window.setGeometry(point.x(), point.y(), width, height)
            return
        if layout == "edge" and not studio_open:
            width = min(area.width(), 410)
            x = area.x() + (area.width() - width if self._options["edgeRight"] else 0)
            self.window.setGeometry(x, area.y(), width, area.height())
            return
        width = min(area.width(), 1740)
        height = min(area.height(), 760 if studio_open else 610 if layout == "grid" else 520)
        self.window.setGeometry(area.x() + (area.width() - width) // 2,
                                area.y() + round((area.height() - height) * self._options["position"]),
                                width, height)

    @Slot()
    def show(self):
        self.refreshMonitors()
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.window.setScreen(screen)
        self.positionWindow(screen)
        self.window.show()
        self.window.raise_()
        self.window.requestActivate()

    @Slot()
    def openStudio(self):
        self.show()
        self.window.setProperty("configuring", True)

    @Slot()
    def toggle(self):
        if self.window.isVisible():
            self.window.hide()
        else:
            self.show()

    def close(self):
        if self._transitions:
            self._transitions.cancel()
        self._video_restore_timer.stop()
        self._stopVideoPlayback()
        self._downloads.close()
        self._library.close()
        self.saveOptions()
        if self.desktop:
            self.desktop.close()

