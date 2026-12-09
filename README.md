<div align="center">

# Raniel Wallpaper Studio

**Discover. Collect. Switch. Make your desktop your own.**

![Platform](https://img.shields.io/badge/Platform-Windows%2011-2563EB?style=for-the-badge) ![Technology](https://img.shields.io/badge/Technology-PySide6-E63946?style=for-the-badge)

[Releases](https://github.com/avraniel/Raniel-Wallpaper-Studio/releases) · [Issues](https://github.com/avraniel/Raniel-Wallpaper-Studio/issues)

</div>

---

Raniel Wallpaper Studio is a Windows 11 Wallhaven downloader, wallpaper library, and picker with ten layouts, three themes and a live Picker Studio. It uses Python 3.13, PySide6 and Qt Quick. Start it with an existing folder of JPG, PNG or BMP wallpapers. The library indexes watched folders and their subfolders in place. It keeps wallpaper metadata and preferences in a local SQLite database.

## Run from source

From PowerShell:

```powershell
git clone https://github.com/avraniel/Raniel-Wallpaper-Studio.git
Set-Location Raniel-Wallpaper-Studio
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
.\.venv\Scripts\python.exe .\run_studio.py --folder "$env:USERPROFILE\Pictures"
```

If the Python launcher does not list 3.13, pass your installed interpreter:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -Python "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
```

- **Ctrl+Alt+W** toggles the picker anywhere in the current Windows session.
- **Left / Right** or the mouse wheel navigates. Click a slice to select it.
- **Enter** or double-click applies the selection and returns the app to the tray. **R** selects a random entry.
- **Escape** hides the picker. **F2** opens Picker Studio, even with the toolbar hidden.
- **Ctrl+L** opens the Library and hides the picker. **Ctrl+F** opens wallpaper search. **F** toggles the selected wallpaper’s favorite flag. Use the search bar to show favorites only.
- Use the toolbar to select an individual display or all displays. The picker itself opens on the monitor under the pointer.
- Use the tray menu to reopen the picker, open Picker Studio, or exit. For background launch during testing, add `--background`.

In Dynamic Island, drag the grip to move the pill. Picker Studio → Controls can lock its position.

Use the picker’s option bar to navigate, choose a random wallpaper, favorite, search, or open Studio. Under **Search → Refine**, select a color swatch. After applying a wallpaper, Studio shows a silent confirmation. Turn it off under **Picker Studio → Controls**.

In Picker Studio, select a layout card and try it in the live preview above the panel. **Appearance** controls the theme, accent, glass, glow and optional wallpaper blur. **Controls** includes display targeting, motion, and the global hotkey. **Presets** saves named configurations and imports or exports versioned JSON.

Windows stores settings, cached previews and the rotating diagnostic log in Qt's per-user local application data location, normally `%LOCALAPPDATA%\Raniel\Raniel Wallpaper Studio`.

## Download from Wallhaven

1. Open **Discover**, enter a keyword, and click **Search**. The default purity is SFW.
2. Click **Download** on a result, or select several results and click **Queue selected**.
3. Watch the progress bar at the bottom of Studio, or open **Downloads** to cancel or retry a transfer. The tray notification summarizes the queue when it finishes. Finished downloads are indexed into the shared library and picker.
4. Open **Settings** to choose a download folder, change batch and file limits, or enable optional daily downloads. The default folder is `Pictures\Raniel Wallpapers`. Daily downloads run while Studio is open, including in the tray, and use SFW searches. An API key is optional for SFW searches.

## Desktop transitions

In the picker, press **F2 → Controls** to choose a wallpaper transition and duration. Instant is the default. The other options animate image-to-image changes with Windows’ Fill setting on supported Explorer desktop surfaces. Unsupported cases and Reduced motion use instant application.

## Video wallpapers

Import a folder with local MP4 or WebM files, then select a video from **Library → Video wallpapers** or in the picker. Studio shows a still thumbnail and plays the selected video muted. Choose **All displays** to show the same clip on every connected display, or choose a specific display. Use **Static wallpapers** to browse images only. To stop playback, apply an image or choose **Stop video wallpaper** from the tray.

The battery and fullscreen pause controls are under **F2 → Controls**. Video playback uses a separate Windows desktop surface and depends on Explorer’s desktop layout. If Explorer’s wallpaper layer disappears, the previous static wallpaper is visible and you can apply the video again.

## Start with Windows

Keep the packaged app in a stable folder. Press **Win+R**, enter `shell:startup`, and create a shortcut to `RanielWallpaperStudio.exe` there. Append `--background` to the shortcut target to start in the tray. When upgrading, keep the same executable path or update the shortcut to point to the new build.

## Build

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -DistPath 'dist\phase4-progress'
.\dist\phase4-progress\RanielWallpaperStudio\RanielWallpaperStudio.exe --discover
```

Keep the entire executable directory together. Use `--discover` for Wallhaven, `--library` for the library, or launch without arguments for the picker. Each is also available from the tray. Imported folders and Phase 2 favorites carry forward. See [TESTING.md](TESTING.md) for phase checks and [PROJECT_PLAN.md](PROJECT_PLAN.md) for the phase gates.
