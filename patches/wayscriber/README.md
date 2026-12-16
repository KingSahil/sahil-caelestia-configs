# Wayscriber 0.9.32

This patch enables single-stroke Alt+drag, moves rectangles to Tab+drag and
ellipses to Ctrl+Tab+drag, respects Tool Preview for the stylus hover dot, and
clears stale rectangle and ellipse previews.

Apply it from a checkout of
[Wayscriber](https://github.com/devmobasa/wayscriber) at
`cd9bc5a75647efd7119cf787fe8c8fe8b84b24a9`:

```sh
git apply /path/to/drag-shortcuts-and-shape-previews.patch
cargo build --release --locked --bin wayscriber
install -Dm755 target/release/wayscriber ~/.local/bin/wayscriber
```

Restart the WayScriber daemon after installing. The live configuration is
under `files/home/sahil/.config/wayscriber/` in this snapshot.

## Tablet and screenshots

The patch adds Ctrl+Alt+drag rotation, Pen scribble-to-erase, a native
eraser cursor, optional capture and recognition feedback, and earlier overlay
removal during saves. F24 toggles Pen and Eraser. Keyboard D and F still
select individual tools.

Back up the current tablet profile before importing the S620 settings from
`files/home/sahil/.config/OpenTabletDriver/settings.json`. Install OpenTabletDriver
with the ScrollBindings 0.6.x plugin. Restore the WayScriber scripts and user
service, then run these commands in the Hyprland session.

```sh
systemctl --user daemon-reload
systemctl --user enable --now wayscriber-gaomon-binding.service
```

The first pen button scrolls outside the overlay and sends F24 inside it.
The watcher also pauses shake-to-find while drawing. Super+Q dismisses the
overlay first. Super+Shift+D toggles it.

Restore the user copy of Caelestia's area picker, the Hyprland user config,
and `~/.local/bin/caelestia-freeze-clean` together. Replace an existing
areapicker directory symlink with a local directory before copying the QML.
Super+Shift+S briefly hides the pointer during capture. A successful selection
dismisses WayScriber and opens Swappy. Cancelling keeps the drawing open.
