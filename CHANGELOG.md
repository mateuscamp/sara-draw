# Changelog

All notable consumer-facing changes to `sara-draw` are recorded here.

While in `0.x` ([ADR-0012](docs/adr/0012-versionamento-releases-e-demandas-externas.md)):
- **Patch (`0.Y.Z`)**: crashes, CLI/I/O fixes without pixel changes, false-positive removals in `lint`, and internal improvements that keep rendered pixels identical and the public API intact.
- **Minor (`0.Y.0`)**: any change that can alter rendered pixels of existing scenes, any stricter `lint` check that can fail inputs that previously passed, new features, or public API/CLI changes.

Impact markers for projects pinning a tag:
- `[pixels]` — may alter rendered pixels of existing scenes; review or diff outputs when upgrading.
- `[lint]` — changes `sara-draw lint` output (stricter checks bump minor; false-positive fixes may ship in a patch).
- `[api]` — adds, changes, or removes public Python API or CLI options.

## [Unreleased]

## [0.1.0] - 2026-12-10

Initial tagged release (`v0.1.0`).

- `[api]` Package, import (`sara_draw`), and CLI command (`sara-draw`) with Python 3.11+ support (`numpy` and `Pillow`).
- `[api]` `geometry` (`path`, `transform`, `midline`, `turns`), `grid` (`Canvas`, `Canvas.overlay`, `from_rows`/`to_rows`, `outline`, `palette`, `compare`, `noise`), `pixel` (fill, thin-shape midline, 1-px line, N-px stroke, rounded rect, cleanup, defect detectors), `smooth` (exact area coverage and round-cap/join strokes), and `io` (`png`, `scene`, `live`).
- `[api]` `[lint]` CLI subcommands `render`, `watch`, `palette`, and `lint` (including `--scale` for enlarged PNGs and `--width` with edge-bump detection for multi-pixel strokes).
