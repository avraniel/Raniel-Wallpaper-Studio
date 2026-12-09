# Phase 5.0 investigation

## Baseline and checkpoint

Local baseline `58a6ba7` is the Phase 4 build with the video wallpaper and screen-fit updates. There is no separate semantic-version tag. The checkpoint is `checkpoint-phase-5.0`. The Windows baseline ran 22 tests with 20 passing and two skipped because this session could not access DPAPI and native desktop wallpaper COM.

## Architecture and reusable components

- `run_studio.py` owns the PySide6 runtime, QML engine, tray, and window handoffs. `Studio` coordinates native wallpaper application and persisted preferences.
- `Picker.qml`, `SliceDeck.qml`, `OtherLayouts.qml` and `WallpaperTile.qml` separate navigation from drawing and use GLSL compiled with Qt Shader Tools. Picker Studio already has an option schema, a live preview and versioned presets.
- `catalog.py`, `shelf.py` and `library.py` handle SQLite metadata, shared filters and bounded asynchronous images. Wallhaven, downloads and credentials are independent modules.
- `windows.py` owns IDesktopWallpaper, monitor identities and hotkeys. `video_playback.py` uses Qt Multimedia. `video_windows.py` already places click-through windows in Explorer’s desktop hierarchy, including DPI conversion. The test suite covers picker layouts, startup, persistence, download/libraries and video playback with a simulated host.
- The repository does not include an MPV or Windhawk runtime. Video is a Qt Multimedia desktop surface.

## SKWD-Wall V2

The V2 picker’s item shader samples near and far texture arrays and receives per-instance geometry. Its separate effect-preview shader samples a source texture through uniforms. Sandy uses its own shader path with progress, previous-image textures and per-instance generated quads. This suggests separating the frame compositor from the picker and passing timing and geometry as uniforms. Particle rendering belongs to a later milestone.

SKWD-Wall’s original V2 source is MIT. Its licensing inventory preserves the individual terms of dependencies, fonts and icons. This phase implements its shaders and Windows integration independently.

- [V2 shader directory](https://github.com/liixini/skwd-wall/tree/v2/shaders)
- [V2 license inventory](https://github.com/liixini/skwd-wall/blob/v2/LICENSING.md)

## Reference clip

The file became available in the project folder after the baseline and initial implementation. FFprobe reports 58.47 seconds, 1280 × 720, and 30 fps. I reviewed every 0.5 seconds and sampled the major reveals at 0.1-second intervals. The timings below are approximate. The footage reveals timing and visual ordering, but it does not identify an exact easing function.

| Time | What the footage shows |
| --- | --- |
| 0–16 s | Fullscreen artwork gives way to triangular slices around a pivot near the right edge. The featured wedge opens wide while neighbors remain narrow. Artwork changes as angular boundaries move. Near 13–16 s the selected dark wedge expands to occupy the screen. |
| 16–23 s | A low, centered ribbon shows a wide selected card and compressed vertical neighbors. Incoming cards glide laterally and widen as the former card contracts. The desktop remains visible outside the ribbon. |
| 23.2–26.0 s | The ribbon retracts first. Pale shapes fragment into fine gray grains, coalesce into an offset moving cloud, then shift red. The horizontal subject resolves before a broader red grain field fills the surrounding desktop. This is a staged disintegration and reconstruction with spatial movement and density changes. |
| 29.8–31.8 s | An outlined foreground silhouette gains texture and fill while the outgoing wallpaper remains behind it. The red field then retracts in skewed sections, exposing the incoming full image. The outline, subject and background operate on separate layers. |
| 36–39 s | Fine grain interrupts the dark scene, revealing a pink type layer and the new seated figure. The background lightens and resolves after the foreground. |
| 43.9–45.5 s | Several staggered diagonally cut bands introduce a light sketch and then the colored image. The leading cuts move rapidly and settle as the last seams close. |
| 54.1–55.6 s | A flat orange subject mask grows in steps, texture fills the cutouts, and a larger rectangular reveal replaces the remaining background. The foreground holds its position while the surrounding wallpaper changes. |

The ribbon’s movement reads as a brisk start with a softer settle. The reveal timings include visible holds and overlapping stages. Phase 5.1 supplies the basic smooth clock and single diagonal boundary. The fan geometry, successive slats, moving particles and subject masks belong to the later phases. The reference footage and extracted contact sheets are local review material.

## Phase 5.1 implementation plan and risks

- Add a small coordinator and QML surface. Sample two aspect-preserving textures with a QSB shader. Use asynchronous source loading, a deadline and a shared start after all supported target displays are prepared.
- Keep the native image change as the final commit. On an unsupported desktop, failed load, non-GPU renderer or lost host, use the existing native instant path. A newer selection cancels older work before it can commit.
- Add a persisted transition selector and duration to the existing Picker Studio. Default to Instant for existing configurations. Reuse monitor IDs and physical bounds. Keep video application on its existing path.
- Update the launcher, controller, options, QSB build script, Picker Studio, automated tests and Windows manual checks. Package in a separate build directory.

Explorer hosting depends on an internal window hierarchy. The main risks are Explorer restarts, DPI coordinate mismatch, native wallpaper fill mode differences, texture upload latency, and Windows taking time to repaint the final wallpaper. The managed test rendered all five shaders with 1080p and 4K input files. A separate 160 ms slide with two simulated display hosts logged 11 presentations per display and 174–190 ms to coordinator completion. The count includes the priming frame. These small-window measurements do not benchmark the target hardware. Desktop icons, context menu, Win+D, hotplug and RX 580 performance require interactive verification. The managed session cannot establish a full Windows desktop baseline.
