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

Close and reopen the overlay after installing. The live configuration is
under `files/home/sahil/.config/wayscriber/` in this snapshot.
