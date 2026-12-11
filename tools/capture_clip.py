"""Render a replay to an MP4 (or GIF) clip, offscreen and headless.

The tool restores a ``.msreplay`` file, plays it in lockstep at a fixed
time step, draws the showcase view of every frame and pipes raw frames
to ``ffmpeg``. Unless ``--no-audio`` is given it also mixes a soundtrack
from the sound effects that :class:`~minesim.audio.manager.AudioManager`
logged while rendering, plus the music loop of the viewed layer, and
muxes it into the clip.

Examples::

    uv run python tools/capture_clip.py --replay demo.msreplay \\
        --seconds 20 --size 1080x1920 --fps 30 --speed 5 --out clip.mp4

``ffmpeg`` must be on ``PATH``; the tool prints a clear error otherwise.
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "1")

__all__ = [
    "capture_clip",
    "frame_count",
    "has_ffmpeg",
    "main",
    "mix_offline_audio",
    "parse_size",
    "read_wav",
    "render_frames",
    "write_wav",
]

FALLBACK_MOOD = "surface"


def parse_size(value: str) -> tuple[int, int]:
    """Parse ``WIDTHxHEIGHT`` into a positive ``(width, height)``."""
    text = str(value).lower().replace("×", "x").strip()
    parts = text.split("x")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(f"invalid size: {value!r} (expected WIDTHxHEIGHT)")
    try:
        width, height = int(parts[0]), int(parts[1])
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid size: {value!r} (expected WIDTHxHEIGHT)"
        ) from None
    if width <= 0 or height <= 0 or width % 2 or height % 2:
        raise argparse.ArgumentTypeError("size must be positive and even")
    return width, height


def has_ffmpeg() -> bool:
    """Return True when ``ffmpeg`` is available on PATH."""
    return shutil.which("ffmpeg") is not None


def frame_count(seconds: float, fps: int) -> int:
    """Return the number of frames in a clip."""
    return max(1, int(round(float(seconds) * max(1, int(fps)))))


def _require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError(
            "ffmpeg was not found on PATH; install ffmpeg to capture clips "
            "(for example 'sudo apt install ffmpeg' or 'brew install ffmpeg')"
        )
    return ffmpeg


# -- audio mixing --------------------------------------------------------------


def read_wav(path: str | Path) -> tuple[Any, int]:
    """Read a WAV file as a float32 ``(frames, channels)`` numpy array."""
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        channels = int(handle.getnchannels())
        width = int(handle.getsampwidth())
        rate = int(handle.getframerate())
        raw = handle.readframes(handle.getnframes())
    if width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:  # pragma: no cover - unusual WAV
        raise ValueError(f"unsupported WAV sample width: {width}")
    if channels > 1:
        data = data.reshape(-1, channels)
        data = data.mean(axis=1)
    return data, rate


def _resample(data: Any, src_rate: int, dst_rate: int) -> Any:
    import numpy as np

    if src_rate == dst_rate or len(data) == 0:
        return data
    count = max(1, int(round(len(data) * float(dst_rate) / float(src_rate))))
    old = np.linspace(0.0, 1.0, num=len(data), endpoint=False)
    new = np.linspace(0.0, 1.0, num=count, endpoint=False)
    return np.interp(new, old, data).astype(np.float32)


def mix_offline_audio(
    log: Sequence[Any],
    *,
    cache: Any = None,
    music_path: str | Path | None = None,
    duration: float = 0.0,
    sample_rate: int = 44100,
    music_volume: float = 0.25,
    sfx_volume: float = 1.0,
) -> Any:
    """Mix logged SFX and a music loop into a stereo float32 array.

    ``log`` is the ``AudioManager.sfx_log`` list (objects with
    ``sound_id``, ``time``, ``gain``, ``pan`` and ``pitch_steps``). The
    result has ``int(duration * sample_rate)`` frames and two channels.
    """
    import numpy as np

    total = max(0, int(round(float(duration) * int(sample_rate))))
    mix = np.zeros((total, 2), dtype=np.float32)
    if total == 0:
        return mix
    if music_path is not None and Path(music_path).is_file():
        music, rate = read_wav(music_path)
        music = _resample(music, rate, sample_rate)
        if len(music):
            repeats = int(math.ceil(total / len(music)))
            track = np.tile(music, repeats)[:total]
            mix[:, 0] += track * float(music_volume)
            mix[:, 1] += track * float(music_volume)
    for event in log:
        sound_id = str(getattr(event, "sound_id", "") or "")
        if not sound_id or cache is None:
            continue
        pitch = int(getattr(event, "pitch_steps", 0) or 0)
        try:
            if pitch > 0:
                path = cache.render_pitched_sfx(sound_id, pitch)[0]
            else:
                path = cache.sfx_path(sound_id, 0)
                if not Path(path).is_file():
                    path = cache.render_sfx(sound_id)[0]
            samples, rate = read_wav(path)
        except Exception:
            continue
        samples = _resample(samples, rate, sample_rate)
        start = int(round(float(getattr(event, "time", 0.0) or 0.0) * sample_rate))
        if start >= total:
            continue
        end = min(total, start + len(samples))
        if end <= start:
            continue
        gain = float(getattr(event, "gain", 1.0) or 0.0) * float(sfx_volume)
        pan = max(-1.0, min(1.0, float(getattr(event, "pan", 0.0) or 0.0)))
        left = gain * math.sqrt((1.0 - pan) / 2.0)
        right = gain * math.sqrt((1.0 + pan) / 2.0)
        chunk = samples[: end - start]
        mix[start:end, 0] += chunk * left
        mix[start:end, 1] += chunk * right
    return np.clip(mix, -1.0, 1.0)


def write_wav(path: str | Path, samples: Any, sample_rate: int = 44100) -> Path:
    """Write a stereo float array to a 16-bit WAV file."""
    import numpy as np

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = np.asarray(samples, dtype=np.float32)
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    pcm = np.clip(data, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype("<i2")
    with wave.open(str(target), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(int(sample_rate))
        handle.writeframes(pcm.tobytes())
    return target


# -- rendering -----------------------------------------------------------------


def _prepare_window(player: Any, size: tuple[int, int]) -> tuple[Any, Any, Any]:
    from PySide6.QtWidgets import QApplication

    from minesim.audio.backend import NullBackend
    from minesim.audio.cache import AudioCache
    from minesim.audio.manager import AudioManager
    from minesim.audio.settings import AudioSettings
    from minesim.ui.audio_bridge import AudioBridge
    from minesim.ui.main_window import MainWindow
    from minesim.ui.theme import apply_theme

    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    window = MainWindow(
        player.game,
        manager=player.manager,
        scripts_dir=player.scripts_dir,
    )
    window._autosave_timer.stop()
    window._goals_timer.stop()
    window.game_loop.stop()
    window.world_view._anim_timer.stop()
    try:
        window.game.tutorial.dismiss()
        window.tutorial_overlay.hide_step()
        window.tutorial_overlay._sync_timer.stop()
        window.tutorial_overlay._pulse_timer.stop()
    except Exception:
        pass
    window.resize(int(size[0]), int(size[1]))
    window.show()
    window.toggle_showcase(True)

    cache = AudioCache()
    clock_state = [0.0]

    def clock() -> float:
        return clock_state[0]

    manager = AudioManager(AudioSettings(), NullBackend(), cache, clock=clock)
    bridge = AudioBridge(
        player.game,
        manager,
        world_view=window.world_view,
        content=getattr(player.game, "content", None),
        clock=clock,
    )
    return window, manager, (bridge, cache, clock_state)


def render_frames(
    replay: str | Path,
    *,
    seconds: float = 20.0,
    size: tuple[int, int] = (1080, 1920),
    fps: int = 30,
    speed: int = 5,
    max_ticks: int | None = None,
) -> Iterator[bytes]:
    """Yield raw RGBA frames of the replayed showcase view."""
    from PySide6.QtGui import QImage

    from minesim.scripting.replay import ReplayPlayer

    player = ReplayPlayer(replay, max_ticks=max_ticks)
    window = None
    try:
        window, manager, extras = _prepare_window(player, size)
        bridge, cache, clock_state = extras
        tick_hz = int(getattr(player.replay, "tick_hz", 10) or 10)
        total_frames = frame_count(seconds, fps)
        total_ticks = max(0, int(round(float(seconds) * tick_hz * max(1, int(speed)))))
        played = 0
        for index in range(total_frames):
            clock_state[0] = index / float(max(1, fps))
            target = int(round((index + 1) * total_ticks / total_frames))
            wanted = max(0, target - played)
            if wanted:
                played += player.advance(wanted)
            window.world_view.follow_miner = True
            window.world_view._advance_visual()
            window.repaint()
            QApplication_process_events()
            image = window.grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
            width, height = size
            if image.width() != width or image.height() != height:
                image = image.scaled(width, height)
            yield bytes(image.constBits())
        bridge.close()
    finally:
        if window is not None:
            try:
                window.close()
            except Exception:
                pass
        player.close()


def QApplication_process_events() -> None:
    """Process pending Qt events (without importing Qt at module import)."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.processEvents()


# -- ffmpeg --------------------------------------------------------------------


def _encode_video(
    ffmpeg: str,
    frames: Iterator[bytes],
    target: Path,
    size: tuple[int, int],
    fps: int,
) -> None:
    command = [
        ffmpeg,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        f"{size[0]}x{size[1]}",
        "-r",
        str(int(fps)),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        str(target),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        assert process.stdin is not None
        for frame in frames:
            process.stdin.write(frame)
        process.stdin.close()
        process.wait()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    if process.returncode != 0:
        raise RuntimeError(f"ffmpeg failed with exit code {process.returncode}")


def _mux_audio(ffmpeg: str, video: Path, audio: Path, target: Path) -> None:
    command = [
        ffmpeg,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(target),
    ]
    subprocess.run(command, check=True)


def capture_clip(
    replay: str | Path,
    out: str | Path,
    *,
    seconds: float = 20.0,
    size: tuple[int, int] = (1080, 1920),
    fps: int = 30,
    speed: int = 5,
    gif: bool = False,
    audio: bool = True,
    max_ticks: int | None = None,
) -> Path:
    """Render ``replay`` into ``out`` and return the written path."""
    ffmpeg = _require_ffmpeg()
    target = Path(out)
    if gif and target.suffix.lower() != ".gif":
        target = target.with_suffix(".gif")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="minesim-clip-") as tmp:
        temp_dir = Path(tmp)
        video_path = temp_dir / "video.mp4"
        window: Any = None
        manager: Any = None
        cache: Any = None
        player: Any = None
        log: list[Any] = []
        mood = FALLBACK_MOOD
        try:
            from minesim.scripting.replay import ReplayPlayer

            player = ReplayPlayer(replay, max_ticks=max_ticks)
            window, manager, extras = _prepare_window(player, size)
            bridge, cache, clock_state = extras
            tick_hz = int(getattr(player.replay, "tick_hz", 10) or 10)
            total_frames = frame_count(seconds, fps)
            total_ticks = max(0, int(round(float(seconds) * tick_hz * max(1, int(speed)))))
            played = 0

            def frames() -> Iterator[bytes]:
                nonlocal played, mood
                from PySide6.QtGui import QImage

                for index in range(total_frames):
                    clock_state[0] = index / float(max(1, fps))
                    wanted = int(round((index + 1) * total_ticks / total_frames)) - played
                    if wanted > 0:
                        played += player.advance(wanted)
                    window.world_view.follow_miner = True
                    window.world_view._advance_visual()
                    window.repaint()
                    QApplication_process_events()
                    image = window.grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
                    if image.width() != size[0] or image.height() != size[1]:
                        image = image.scaled(size[0], size[1])
                    yield bytes(image.constBits())
                mood = str(manager.mood or FALLBACK_MOOD)
                log.extend(manager.sfx_log)

            _encode_video(ffmpeg, frames(), video_path, size, fps)
            bridge.close()
        finally:
            if window is not None:
                try:
                    window.close()
                except Exception:
                    pass
            if player is not None:
                player.close()

        if audio:
            audio_path = temp_dir / "audio.wav"
            music_path = None
            if cache is not None:
                try:
                    music_path = cache.render_music(mood)
                except Exception:
                    music_path = None
            samples = mix_offline_audio(
                log,
                cache=cache,
                music_path=music_path,
                duration=float(seconds),
            )
            write_wav(audio_path, samples)
            muxed = temp_dir / "muxed.mp4"
            _mux_audio(ffmpeg, video_path, audio_path, muxed)
            source = muxed
        else:
            source = video_path
        if gif:
            _encode_gif(ffmpeg, source, target, fps)
        else:
            shutil.copyfile(source, target)
    return target


def _encode_gif(ffmpeg: str, source: Path, target: Path, fps: int) -> None:
    command = [
        ffmpeg,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(source),
        "-vf",
        f"fps={int(fps)},scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=lanczos",
        "-loop",
        "0",
        str(target),
    ]
    subprocess.run(command, check=True)


# -- cli -----------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Capture a MineSim replay to a clip")
    parser.add_argument("--replay", required=True, type=Path, help="a .msreplay file")
    parser.add_argument("--seconds", type=float, default=20.0, help="clip length in seconds")
    parser.add_argument("--size", type=parse_size, default=(1080, 1920), help="WIDTHxHEIGHT")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--speed", type=int, default=5, help="game speed multiplier")
    parser.add_argument("--out", type=Path, default=Path("clip.mp4"))
    parser.add_argument("--gif", action="store_true", help="write an animated GIF instead")
    parser.add_argument("--no-audio", action="store_true")
    parser.add_argument("--ticks", type=int, default=None)
    args = parser.parse_args(argv)
    if not has_ffmpeg():
        print(
            "error: ffmpeg was not found on PATH; install ffmpeg to capture clips",
            file=sys.stderr,
        )
        return 1
    try:
        path = capture_clip(
            args.replay,
            args.out,
            seconds=args.seconds,
            size=args.size,
            fps=args.fps,
            speed=args.speed,
            gif=args.gif,
            audio=not args.no_audio,
            max_ticks=args.ticks,
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
