# Design specification

## Reference review

The previous changer at `C:\WallpaperChanger` has a launcher, a wallpaper/download coordinator, and a separate Tkinter/pystray shuffler. It uses the Windows system parameters API. Studio uses its own settings and calls the documented `IDesktopWallpaper` interface for monitor targeting.

SKWD v1 uses a current-item width and OutCubic expansion, configurable collapsed and expanded widths, height, spacing and skew. Its delegates preserve aspect ratio and use a mask for the angled silhouette. It caches around the visible list, offers a favorites filter, and exposes twelve hue bands plus a neutral group. Its selector settings expose geometry presets. The Reddit post describes the favorites workflow and desktop-integrated parallelogram aesthetic. The attached images were unavailable in this session. The source and post informed the interaction. The implementation uses original code and artwork supplied by the user through their wallpaper folder.

- [SKWD v1 selector](https://github.com/liixini/skwd-wall/blob/v1/qml/wallpaper/WallpaperSelector.qml)
- [SKWD v1 slice delegate](https://github.com/liixini/skwd-wall/blob/v1/qml/wallpaper/SliceDelegate.qml)
- [SKWD v1 color filter](https://github.com/liixini/skwd-wall/blob/v1/qml/wallpaper/ColorFilterStrip.qml)
- [SKWD v1 settings](https://github.com/liixini/skwd-wall/blob/v1/qml/wallpaper/SettingsPanel.qml)
- [SKWD Reddit reference](https://www.reddit.com/r/unixporn/comments/1s0pti8/oc_skwd/)
- [Windows IDesktopWallpaper](https://learn.microsoft.com/en-us/windows/win32/api/shobjidl_core/nn-shobjidl_core-idesktopwallpaper)

## Parallelogram Slice

Obsidian glass controls float above a transparent deck. The selected wallpaper sits on a crimson frame. Its neighbors recede in size and brightness. An optional smoked backdrop lets the user make the deck more opaque. The live controls expose angle, collapsed and expanded widths, height, spacing, overlap, radius, border, selected scale, visible count, toolbar and backdrop opacity, shadow, glow, vertical placement and transition timing.

A shared continuous cursor drives each card's position, width, emphasis and edge fade. The fixed pool wraps outside the visible deck. Small folders can repeat wallpaper slices on either side to preserve continuous navigation. The fragment shader builds an antialiased rounded mask and samples the original preview at a uniform scale. It derives the sampling coordinates from the unskewed card bounds so the mask can move without stretching the image.

Local catalog scans run off the UI thread. Qt Quick loads neighboring textures asynchronously. Cached previews are bounded at 1440 × 900. On a cold cache the card can briefly show a smoked fallback while its image decodes. Only an explicit Apply action changes the wallpaper. Picker Studio clicks and keyboard navigation preview the configuration inside the app.

## Shared layout and appearance

Every layout feeds the same circular selection, filtered catalog, display target and application action. Straight Accordion reuses the slice deck with zero skew. Cover Flow, Glass Bar and Dock use bounded rails. Honeycomb uses a hexagonal shader mask. Spotlight and the edge drawer virtualize their tiles. Fullscreen Cinematic and Dynamic Island reuse the same preview provider and selection state. Smaller cards request 480 × 300 cached thumbnails. Large cards request the original 1440 × 900 preview tier.

Picker Studio configures the active layout with a live preview and versioned JSON presets. Palette transitions apply to the shader accent and picker surfaces. The adaptive theme extracts one of twelve weighted hue bands from the selected wallpaper on the existing worker. Optional blur samples the selected wallpaper inside the glass surface. Solid panels bypass the blur. Downloader theming belongs to a later phase. Phase 3 supplies the SQLite catalog and collection filters, and uses the stored dominant hue for adaptive theming.

## Wallpaper library

Catalog records identify original files by absolute path. Recursive scans compare size and modified time and extract resolution, color and SHA-256 only for changed and newly seen files. The write transaction preserves user metadata and checks that the folder set is current before publishing results. Unwatching a folder keeps its metadata available for future reimport. A file moved or renamed outside the app appears as a missing record and a newly indexed path.

The Library window uses a role-based virtualized gallery. The picker shares the same records, favorite flags, collection assignments, and recent application timestamps. It excludes missing and manually excluded items. The Library can display those records independently. Working image pixels come from the same lazy disk cache used by the picker. Clearing thumbnails leaves wallpaper originals and SQLite metadata in place.

## Video wallpaper preview

Local MP4 and WebM files share the image catalog and picker. A bounded subprocess decodes one frame for the disk-backed thumbnail cache. One Qt Multimedia player renders the active clip without audio on a single Windows display. Explorer layer discovery is compatibility-dependent. Studio attaches its own window behind icons and leaves the static wallpaper in place underneath. The fallback removes the video surface if that layer disappears. Fullscreen and battery checks pause decoding while leaving the last frame in place.

## Wallhaven downloader

Discover sends explicit category and purity masks to the Wallhaven API. API credentials are stored with user-scoped Windows DPAPI and sent only in the API request header. Discover thumbnails use the CDN URLs supplied by Wallhaven. Full images transfer on a separate worker, validate their type and size, and are staged next to the destination before an atomic rename. The library indexes the resulting file through its existing watcher and scanner.

SQLite persists the queue and completed identities. A transfer interrupted by shutdown is queued again on startup. Download IDs and content digests are checked against active jobs, download history and indexed files. Optional daily downloads check the local date while the app runs, balance saved keywords, and reserve up to the configured number of queue entries for that date. Downloads use SFW results and do not change the active wallpaper.
