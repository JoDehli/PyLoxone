# Audio Server features

PyLoxone uses PyLoxone-Audio for Audio Server playback and source handling. Keep music accounts configured in Loxone; no second Home Assistant integration or separate audio login is needed.

## Required setup

In **Settings → Devices & services → Loxone**, open the existing entry's options, set **Audioserver host**, enable **Use Audio Server player play/pause (experimental; off by default)** (`audioserver_playback`), and save.

That option also enables Browse/Search, source return, supported seeking, Shuffle/Repeat, announcements and enhanced grouping. **Audio diagnostics** is a separate optional setting, not a playback prerequisite.

Room players retain their existing identities. Config fixed groups have group-named **Media Controls** and fixed membership; temporary groups and presets are managed through **Audioserver Management**. Line-In mutes/unmutes rather than pausing external equipment. Available actions depend on the current source and player capability.

Announcements target the explicitly selected speaker, dynamic group or Config fixed group. Previous-source bookmarks are process-local and can be lost on reload or restart; return does not reconstruct an entire queue. Multiple target types do not imply arbitrary simultaneous announcements.

## Updates

Update the matching host adapter and PyLoxone-Audio dependency together. Updating a Python package does not replace host files or browser resources. Preserve a complete backup and Home Assistant configuration backup before replacing component files; rollback restores both files and migrated configuration.

The integrated management module is registered for enabled audio entries during setup, Options changes and upgrades. If an older manual early-module or dashboard resource is retained, update both to the same new resource URL or remove only the obsolete audio duplicate, preserving unrelated resources.

## API contract

The host requires the guarded-send/observer extension to the extracted communication API; stock `pyloxone-api==0.6.1` lacks that interface. Use the exact compatible API version selected by the host release. The standalone audio library does not itself depend on pyloxone-api.

Support downloads are local files; downloading does not upload them. Inspect their contents before sharing. The audio module does not replace native Loxone safety functions.
