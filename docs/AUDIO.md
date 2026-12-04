# Audio Server features

PyLoxone uses PyLoxone-Audio for Audio Server playback and source handling. Keep music accounts configured in Loxone; no second Home Assistant integration or separate audio login is needed.

This current-base contribution targets public **PyLoxone-Audio 0.2.1**, with the
backend and management UI reviewed together. It remains draft pending a compatible
published communication API; do not install it as an ordinary released host yet.

## Required setup

In **Settings → Devices & services → PyLoxone**, open the existing entry's options, set **Audioserver host (optional; port 7091)**, enable **Use Audio Server player play/pause (experimental; off by default)** (`audioserver_playback`), and save.

That option also enables Browse/Search, source return, supported seeking, Shuffle/Repeat, announcements and enhanced grouping. **Audio diagnostics** is a separate optional setting, not a playback prerequisite.

Room players retain their existing identities. Config fixed groups have group-named **Media Controls** and fixed membership; temporary groups and presets are managed through **Audioserver Management**. Line-In mutes/unmutes rather than pausing external equipment. Available actions depend on the current source and player capability.

Announcements target the explicitly selected speaker, dynamic group or Config fixed group. Previous-source bookmarks are process-local and can be lost on reload or restart; return does not reconstruct an entire queue. Multiple target types do not imply arbitrary simultaneous announcements.

## Updates

Update the matching host adapter and PyLoxone-Audio dependency together. Updating a Python package does not replace host files or browser resources. Preserve a complete backup and Home Assistant configuration backup before replacing component files; rollback restores both files and migrated configuration.

The integrated management module is registered automatically for enabled audio
entries during setup, Options changes and upgrades. There is no manual resource
copy step. The exact known legacy registration is hidden reversibly while the
bundled module is active; saved dashboard resources and unrelated custom modules
are not rewritten. Already-open browsers may need a refresh after an update.

In 0.2.1, Pause does not send another command when fresh feedback confirms the
exact room, or every participant in its current group, is already paused or
stopped. Active players still receive Pause. Uncertain, stale or unavailable
state is not treated as success; failures do not trigger an automatic retry.

## API contract

The host requires the guarded-send/observer extension to the extracted communication API; stock `pyloxone-api==0.6.1` lacks that interface. The current draft's immutable CI-only prerequisite is not a normal-install release. Maintainers must publish and pin the compatible API before adoption; see [the maintainer checklist](AUDIO-MAINTAINER.md). The standalone audio library does not itself depend on pyloxone-api.

Support downloads are local files; downloading does not upload them. Inspect their contents before sharing. The audio module does not replace native Loxone safety functions.
