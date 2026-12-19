# Changelog

## Video wallpaper on startup

- Restore the last successfully played video and its display selection when Studio starts.
- Clear the saved video when stopping playback or applying a static wallpaper.

## Daily downloads

- Show a tray notification when automatic wallpaper downloads start or resume.
- Add individual Add and Remove controls with an explicit save for daily keywords.

## Phase 5.2 picker refinements

- Added an edge-aligned circular Radial Fan dial with the selected wallpaper number and filtered total.
- Added a picker toolbar action that confirms and moves the selected file to the Recycle Bin.
- Rebuilt Radial Fan as fullscreen wedges sharing a right-edge pivot. The focused wedge expands to fill the screen when applying an image.

## Phase 5.2 picker styles

- Added a picker media filter for all wallpapers, static images or videos.
- Added Radial Fan, Expanding Accordion, Floating Carousel and Cinematic Fullscreen to Picker Studio.

## Phase 5.1 follow-up

- Apply video to every connected display when All displays is selected, using one decoder.
- Added Static wallpapers and Video wallpapers views in Library.
- Apply the native wallpaper behind the transition surface before animating to avoid showing the previous wallpaper during the final handoff.

## Phase 5.1 transition foundation

- Added GPU image-to-image Crossfade, Slide and Push, Diagonal Wipe, Circular Reveal and Cinematic Zoom, with Instant as the existing default.
- Added persisted effect and duration controls. Desktop transitions preload images, cancel superseded work and fall back to native instant apply if the transition surface is unavailable.

## Video wallpaper scaling fix

- Map both monitor corners into Explorer’s desktop coordinates and resize the video renderer to fill its native parent on scaled displays.

## Video wallpapers preview

- Added local MP4 and WebM indexing, cached stills, and a Videos library view.
- Added single-display muted looping playback with a static wallpaper fallback and configurable fullscreen and battery pausing.

## Picker to Library handoff

- Hide the floating picker when the Library opens.

## Picker options and confirmation

- Added a silent visual confirmation after successful wallpaper application, with a toggle in Picker Studio.
- Grouped picker actions into a compact option bar and added direct dominant-color swatches.

## Phase 4 Windows wallpaper recovery

- Reconnect to the Windows wallpaper service and retry once if Explorer disconnects the COM connection.

## Phase 4 download progress update

- Added a progress bar across the main Studio window and a Windows tray notification when the queue finishes. Clicking the notification opens Downloads.

## Phase 4 Wallhaven downloader

- Added Wallhaven Discover with category, minimum resolution, aspect ratio, purity, sorting and pagination controls.
- Added a persistent single-transfer queue with batch selection, progress, cancellation, retry and deduplication by Wallhaven ID and SHA-256.
- Added download settings, optional Windows-protected API credentials, and opt-in SFW daily downloads with a per-day quota and custom keywords.
- Completed downloads are indexed into the shared library and appear in the picker.

## Phase 3 Windows wallpaper handling

- Identify Windows sample wallpapers in the Library and offer exclusion for those copies. Report access-denied errors with a clear message.

## Phase 3 Recycle Bin fix

- Moved Recycle Bin operations to the catalog worker, added brief retries for files in use, and reported the result in the Library. The confirmation shows the exact file path.

## Phase 3 wallpaper library

- Added a SQLite catalog with local folder migration, image metadata, dominant color, and SHA-256 duplicate groups.
- Added the Library window with favorites, collections, tags, recent views, missing and excluded files, and storage controls.
- Added asynchronous recursive indexing with directory watchers and a periodic refresh for existing file edits and missed events.
- Added shared picker catalog filters and preserved the two-tier lazy thumbnail cache.

## Phase 2 Dynamic Island update

- Added a draggable Dynamic Island grip and saved screen-relative placement. Toggle it under Picker Studio → Controls.

## Phase 2 picker framework

- Added nine alternatives to Parallelogram Slice, with shared navigation, local filtering, favorites and wallpaper application.
- Added live layout cards and tabbed controls in Picker Studio, with named and portable JSON presets.
- Added Obsidian Red Glass, Cinematic Adaptive Glass and Cyberpunk Crimson, including configurable accent, glass, wallpaper blur and solid panels.
- Added live global shortcut changes, optional hover and single-click controls, and a compact disk-backed thumbnail tier for alternate layouts.

## Phase 1 apply behavior

- Hide the picker after a successful wallpaper change and keep the tray app running. Keep the picker open when applying fails.

## Phase 1 startup fix

- Pass an explicit zero timeout to PySide6's single-instance lock before opening the picker.

## Phase 1 prototype

- Added the transparent Qt Quick slice picker with cyclic selection, shared accordion motion, aspect-preserving previews and adjustable geometry.
- Added the optional toolbar, live tuning, persistent settings, folder scanning and disk-backed previews.
- Added Windows wallpaper COM integration, all/display targeting, global hotkey, basic tray lifecycle and single-instance protection.
- Added PowerShell setup and build scripts, design notes, phase plan and automated checks.
