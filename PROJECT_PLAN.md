# Project plan

| Phase | Deliverable | Gate |
| --- | --- | --- |
| 1 | Original angled accordion, live geometry, local catalog, Qt Quick previews, native wallpaper interface, global hotkey and display targeting | Approve the signature picker on Windows |
| 2 · ready for review | Shared picker framework, Picker Studio, visual presets and themes, plus Straight Accordion, Cinematic Cover Flow, Floating Glass Bar, Wallpaper Dock, Hexagonal Honeycomb, Spotlight Grid, Vertical Edge Picker, Fullscreen Cinematic and Dynamic Island Picker alongside Parallelogram Slice | Approve layout switching and preview workflow |
| 3 · ready for review | SQLite catalog, cached previews, folder monitoring, favorites, collections, tags, colors, recent items, duplicate and storage management | Verify responsiveness and persistence on a large library |
| 4 · ready for review | Wallhaven discover, filters, secure optional key storage, queue, retries, downloads and optional daily quota | Verify downloads integrate with the live picker |
| 5 | Startup and recovery, full tray controls, monitor handling, wallpaper history, live preview rollback and optional interval shuffle | Verify fresh login, Explorer restart, resume and mixed DPI |
| 6 | Performance profiling, accessibility, polish and portable Windows packaging | Approve a release candidate |

Phase 1 uses the requested stack. The local catalog exposes its images to the picker through a bounded preview provider. The controller coordinates the view and wallpaper engine. The on-disk library and downloader belong in their own modules when those phases begin.
