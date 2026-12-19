# Video wallpaper startup verification

- Point the Windows Startup shortcut to the video-restore build with the `--background` argument. Exit the old copy, open the new build, and apply a video. Restart Windows and verify muted playback resumes on the last applied display selection.
- Stop the video from the tray or apply a static wallpaper, then relaunch Studio and verify the video stays stopped.
- Move an expendable saved video while Studio is closed, then launch Studio. Verify the native desktop background stays visible and the picker still opens.

# Phase 5.2 Radial Fan and Recycle Bin verification

Exit the old copy from the tray and run:

```powershell
& 'C:\Projects\wallpaper\phase5-radial-recycle\RanielWallpaperStudio\RanielWallpaperStudio.exe'
```

- Open **F2 → Radial Fan**, then close Picker Studio. Confirm the seams meet on the right edge, and that keyboard and mouse selection move the seams. Confirm Enter expands the selected image wedge and applies the wallpaper.
- Select an expendable imported image and click the Recycle Bin button. Cancel once to verify the file remains, then confirm and check that the picker updates and Windows lists the file in the Recycle Bin.

# Phase 5.2 picker verification

Exit the old copy from the tray, then run:

```powershell
& 'C:\Projects\wallpaper\phase5-picker-styles\RanielWallpaperStudio\RanielWallpaperStudio.exe'
```

- In the picker toolbar, switch between **All types**, **Static** and **Video** with a mixed library. On compact layouts or when the toolbar is hidden, press **Ctrl+F** to reach the type filter.
- Press **F2** and choose Radial Fan, Expanding Accordion, Floating Carousel and Cinematic Fullscreen. Close the studio controls to test each layout at its normal size. Navigate by mouse, wheel and keyboard. Try rapid direction changes and Reduced motion.
- Check empty results, a single wallpaper, and a library larger than the visible card count. Verify that applying from a new layout still changes the desktop and returns focus to it.

# Phase 5.1 transition verification

Close the existing copy from the tray, then run:

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
..\phase5-foundation-fixes\RanielWallpaperStudio\RanielWallpaperStudio.exe --library
```

- Import a folder with two distinct static wallpapers. Set Windows’ desktop background to **Picture → Fill**. Open the picker and go to **F2 → Controls**. Test Instant, Smooth Crossfade, Slide and Push, Diagonal Wipe, Circular Reveal and Cinematic Zoom. Check start and end frames for gaps or flashes.
- Check **All displays** and one display at a time, including mismatched resolutions and DPI. Apply rapidly from the Library. The final request should win. Test 1080p, 1440p and 4K images and test a different Windows background fit mode for instant fallback.
- Verify that icons remain clickable, desktop right-click and Win+D work, and hotplug or restarting Explorer leaves the static or latest wallpaper visible. Try missing files, Reduced motion, and switching to and from video.
- On the RX 580, record frame pacing and CPU/GPU/memory use before, during and after a 1-second transition. Studio logs elapsed animation time and Qt-presented frames per display to the existing log. The managed tests can exercise Qt rendering and simulated Windows placement but do not establish RX 580 performance.

# Video wallpaper verification

Exit the old copy from the tray, then run:

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
..\phase5-foundation-fixes\RanielWallpaperStudio\RanielWallpaperStudio.exe --library --folder .\tests\fixtures
```

Open **Video wallpapers**, select an MP4 or WebM, and apply with **All displays** selected. Confirm the same clip plays on both monitors, then select Display 2 and apply again. Check that the **Static wallpapers** view contains only images. Confirm desktop icons stay visible and clickable, playback loops silently, and the picker closes after the first frame when applying from the picker. Try your own 1080p video for an ordinary playback test. Check fullscreen pause and resume with a single display selected and battery pause on a laptop. Use **Stop video wallpaper** to verify the static background returns. Try applying to a second display if available.

The included tiny red MP4 and blue WebM are synthetic decoder fixtures. Tests exercise real thumbnail decoding and muted playback with a simulated desktop host. Actual Explorer placement, screen DPI behavior and GPU usage require interactive review.

# Phase 4 verification

Exit an older copy from the tray, then run:

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
.\dist\phase4-progress\RanielWallpaperStudio\RanielWallpaperStudio.exe --discover
```

1. Search for **Samurai** or **Cinematic landscapes** with SFW selected. Change category, minimum resolution and aspect ratio, then page through results. Check that thumbnails load and the layout stays interactive.
2. Download one image, switch between Discover and Library, and check that the progress bar stays visible during the transfer. When the tray notification appears, click it to open **Downloads**, then check the new image in **Library** and **Ctrl+Alt+W**. The picker uses its current filters, so clear those filters to see all new arrivals. Confirm the file is in the configured folder.
3. Queue a batch, cancel a queued or active item, then retry it. Add a wallpaper again and check that Studio recognizes the Wallhaven ID. To check content deduplication, import a byte-identical copy before downloading the same image.
4. In **Settings**, try a smaller per-file limit and confirm an oversized image fails clearly. Optionally add and remove your own API key. Start with a low daily quota and a custom keyword, save settings, and check that restarting on the same day does not queue the quota again.

Thirteen tests passed and two Windows integration tests skipped. Automated tests use controlled responses and disposable images to verify queries, key headers, image validation, limits, Discover rendering, queue actions, library indexing, and daily quotas. The managed session could not reach Wallhaven, and its Windows user context did not allow the DPAPI round-trip or native COM monitor check. Live Wallhaven, thumbnail delivery and key storage need an interactive Windows check.

# Phase 3 verification

Exit an older copy from the tray, then run:

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
.\dist\phase3-windows-wallpapers\RanielWallpaperStudio\RanielWallpaperStudio.exe --library --folder "$env:WINDIR\Web\Wallpaper"
```

1. Import two folders, including a subfolder. Add a wallpaper while the app is running and confirm that it appears in the Library and picker. Test removal with a disposable copy and confirm that it appears under **Missing files**.
2. Select an image, favorite it, add tags and assign it to a collection. Search by tag, filter by dominant color, then open the picker and try **Ctrl+F → Refine**. Restart the app and confirm that favorites and assignments persist.
3. Put byte-identical copies in two watched folders and check **Duplicates**. Exclude one copy, confirm it disappears from the picker, then reinclude it. To test the Recycle Bin action, import a writable folder under Pictures with two disposable copies. Confirm the selected path, check the result in the header, and verify the other copy remains on disk. Selecting a built-in Windows wallpaper should explain that it can be excluded and disable the Recycle Bin action.
4. Apply from the picker and from the Library. Check **Recently used** and the selected display. Under **Storage**, check file and cache size totals, clear thumbnails, and unwatch a folder. Confirm that unwatching leaves its original files on disk.
5. Scroll a large catalog and try keyboard navigation while previews load. Initial indexing time depends on file sizes and drive speed.

Automated tests cover folder and favorites migration, real directory watcher events, virtualized filtering with 6,000 records, metadata, duplicate groups, collection and tag persistence, missing/restored files, and previous picker behavior. The native COM monitor check remains skipped in the managed session. Use interactive Windows to check the Recycle Bin and actual per-monitor application.

# Phase 2 verification

Run the rebuilt package on the desktop with:

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
.\dist\phase2-island\RanielWallpaperStudio\RanielWallpaperStudio.exe --folder "$env:WINDIR\Web\Wallpaper"
```

1. Press **F2**, select each layout, and navigate in the live preview. Close Studio and check the chosen mode in its normal size. Check grid row navigation, both edge drawer sides, and opening and collapsing Dynamic Island. Drag its grip, reopen the picker, then toggle dragging off and back on in **Controls**.
2. In **Appearance**, try all three themes with several wallpapers. Check custom accent, solid panels, wallpaper blur and Dock reflections. In **Controls**, try a new global hotkey and a conflicting shortcut, then return to your preferred shortcut.
3. Search from two different layouts and check that both use the same search and favorites. Restart and confirm favorites and the chosen layout persist. Save a preset, change the layout and theme, reload the preset, then export and import the JSON.
4. Check successful apply and tray reopen from multiple layouts, plus display targeting while a second monitor is connected. Review animation, capture and monitor placement interactively.

Six automated tests passed and the native COM test skipped because of managed-session access. The render test loaded all 30 layout and theme combinations, checked both preview sizes, adaptive and custom accents, search, favorites, native apply argument forwarding and picker dismissal, and round-tripped named and JSON presets. The hotkey test registered and replaced a Windows shortcut and exercised message dispatch.

# Phase 1 verification

## Automated

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
.\.venv\Scripts\python.exe .\compile_shader.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests cover launcher startup with and without an existing instance lock, circular indexing, folder filtering, thumbnail size and loading, a rendered shader frame, rapid navigation, mouse wheel input, display ID forwarding, hiding on successful apply, keeping the picker open on failure, geometry reset, and native hotkey registration with injected `WM_HOTKEY` dispatch. A read-only native test enumerates monitors and reads their wallpaper paths when Windows grants COM access. In the managed session, the native test skipped after COM activation returned access denied. The other five tests passed on Python 3.13.15 and PySide6 6.11.0. PyInstaller built the one-folder bundle. The bundled QML and shader matched the source build, and the Qt Quick Controls Basic module was present. Interactive packaged launch remains part of the Windows review.

## Interactive Windows checks

```powershell
Set-Location C:\Projects\wallpaper\Raniel-Wallpaper-Studio
$wallpapers = "$env:USERPROFILE\Pictures"
.\.venv\Scripts\python.exe .\run_studio.py --folder $wallpapers
```

1. Try folders with one image, a few images and many images. Check negative and positive angles, image proportions, overlap, rounding, glow and screen position. Try both mouse wheel directions and hold an arrow key, then reverse.
2. Use **F2** to change geometry with the toolbar visible and hidden. Change the motion mode and check that settings survive Exit and relaunch.
3. On a second monitor if available, choose that display and press **Enter**. Verify that only that display changes and the picker closes. Reopen with **Ctrl+Alt+W** and repeat with **All displays**. Use Windows personalization to restore the prior wallpaper as needed.
4. Exit from the tray, relaunch with `--background`, and press the physical **Ctrl+Alt+W** shortcut from a different application. Verify the picker opens on the pointer's monitor and **Escape** hides it. Try a second process and verify the first remains the only instance.
5. Check on a mixed-DPI setup and with a cold cache. Visual quality, physical shortcut behavior, real desktop changes and sustained frame rate require this interactive pass.

Diagnostics are in `%LOCALAPPDATA%\Raniel\Raniel Wallpaper Studio\studio.log`.
