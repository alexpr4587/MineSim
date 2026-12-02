# Showcase and sharing

MineSim is easy to show off: share a seed, replay a run, capture a clip
without a screen, or save a clean screenshot from showcase mode.

## Share a seed

Every world is generated from a single 64-bit seed. To start a world
from a seed someone gave you:

1. Open **File → New game…**.
2. Paste the seed into the field. **Random** picks a fresh seed and
   **Copy** puts the current one on the clipboard.
3. Press **OK**.

From a terminal, start directly in a seeded world with `minesim --seed N`.
The current seed is shown in the **About MineSim** dialog and in the
tooltip of the HUD bar, so it is always easy to share.

## Record and play replays

**File → Export replay…** asks for a duration and writes a `.msreplay`
file. A replay is a zip containing one `replay.json` with the seed, the
game version, a save-game snapshot at the start, the scripts, which
miner runs which script from which tick, and the number of ticks.
Manual UI actions are never recorded.

Play a replay with:

```sh
minesim --replay demo.msreplay
minesim --replay demo.msreplay --ticks 600
```

Replays play in deterministic lockstep with a **Replay** banner and
read-only scripts. Playing the same file twice reaches the same engine
state.

## Showcase mode and screenshots

Press **F9** (or **View → Showcase mode**) to hide the HUD, menus and
floating panels. The camera follows the selected miner slowly with a
tiny zoom breath; reduce motion turns the breath off.

- **View → Showcase preset → Portrait 9:16** resizes to 1080×1920.
- **View → Showcase preset → Widescreen 16:9** resizes to 1920×1080.
- **P** (or **View → Photo mode**) pauses the game and frees the camera
  for panning.
- **F12** saves a PNG to your Pictures folder and shows a toast.
- **Ctrl+F12** saves a PNG with the UI hidden.

Screenshots are written to the platform Pictures folder, for example
`~/Pictures/MineSim` on Linux. The screenshot tool in `tools/screenshot.py`
still produces the deterministic press images in `docs/press/`.

## Capture a clip on a server (headless)

`tools/capture_clip.py` renders a replay offscreen, without a display.
It needs `ffmpeg` on `PATH`; it prints a clear error when ffmpeg is
missing.

```sh
uv run python tools/capture_clip.py \
  --replay demo.msreplay \
  --seconds 20 \
  --size 1080x1920 \
  --fps 30 \
  --speed 5 \
  --out clip.mp4
```

Options:

- `--gif` writes an animated GIF instead of an MP4.
- `--no-audio` skips the soundtrack.
- `--ticks N` limits the replay before rendering.

The renderer always advances in fixed time steps and feeds raw RGBA
frames to `ffmpeg` (`libx264`, `yuv420p`). By default it mixes an audio
track offline from the sound effects logged by the audio manager (with
their timestamps) and the music loop of the viewed layer, using the
cached synthesized buffers. Effects and audio are driven by the same
deterministic seeds as the replay, so the same replay gives the same
clip.

## Checklist for a good 20-second clip

- **Hook in the first two seconds.** Show the bot doing something
  surprising immediately: a rich vein, a near-overheat escape, or a
  spawn wave.
- **One clear idea.** Pick a single mechanic (mining combo, fleet
  logistics, market timing) and let the clip explain it.
- **Readable code on screen.** Keep the editor lines short and zoom in
  enough that the API calls are legible; use the portrait preset for
  social video.
- **No dead time.** Trim the intro and outro; start on action and stop
  right after the payoff.
- **Sound on.** The synthesized SFX and the layer music carry the
  game-feel; only use `--no-audio` for silent autoplay platforms.
- **End on a shareable frame.** Finish on a clean showcase frame (F12)
  to use as the thumbnail.
