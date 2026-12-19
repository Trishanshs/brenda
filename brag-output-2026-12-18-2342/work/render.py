import argparse
import subprocess
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

WORK_DIR = Path(__file__).resolve().parent
OUT_DIR = WORK_DIR.parent
FRAMES_DIR = WORK_DIR / "frames"
STILLS_DIR = WORK_DIR / "stills"
HTML_PATH = WORK_DIR / "video.html"
AUDIO_PATH = WORK_DIR / "audio.wav"

FPS = 30
DURATION = 22.0
TOTAL_FRAMES = int(FPS * DURATION)


def capture_frames(times, out_dir: Path, prefix="frame"):
    out_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.goto(HTML_PATH.as_uri(), wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.evaluate(
            """async () => {
                const imgs = Array.from(document.querySelectorAll('img'));
                await Promise.all(imgs.map(img => img.complete ? Promise.resolve() : new Promise(r => { img.onload = r; img.onerror = r; })));
            }"""
        )
        for idx, t in times:
            page.evaluate(f"window.setTime({t:.4f})")
            path = out_dir / f"{prefix}_{idx:04d}.png"
            page.screenshot(path=str(path), type="png")
        browser.close()


def synthesize_audio():
    sr = 44100
    n = int(sr * DURATION)
    t = np.arange(n, dtype=np.float64) / sr
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # Soft ambient warm chords (Fmaj7 -> Dm9 -> Bbmaj7 -> C6)
    chords = [
        (0.0, 6.2, [174.61, 220.00, 261.63, 329.63]),    # Fmaj7
        (6.2, 10.6, [146.83, 220.00, 261.63, 329.63]),   # Dm9 (dark slate)
        (10.6, 14.6, [116.54, 174.61, 220.00, 293.66]),  # Bbmaj7
        (14.6, 22.0, [130.81, 196.00, 220.00, 261.63]),  # C6
    ]
    for start, end, freqs in chords:
        mask = (t >= start) & (t < end)
        lt = t[mask] - start
        env = np.minimum(1.0, lt / 0.45) * np.minimum(1.0, (end - t[mask]) / 0.5)
        for f in freqs:
            l_sig = np.sin(2 * np.pi * (f * 0.999) * lt) * 0.055 * env
            r_sig = np.sin(2 * np.pi * (f * 1.001) * lt) * 0.055 * env
            left[mask] += l_sig
            right[mask] += r_sig

    # Gentle soft ambient pulse every 0.6s (100 BPM)
    rng = np.random.default_rng(7)
    for pt in np.arange(0.0, 21.4, 0.6):
        i0 = int(pt * sr)
        dur = int(0.16 * sr)
        if i0 + dur >= n:
            continue
        pa = np.arange(dur) / sr
        pulse = np.sin(2 * np.pi * 62.0 * pa) * np.exp(-18.0 * pa) * 0.16
        left[i0:i0 + dur] += pulse
        right[i0:i0 + dur] += pulse

    # Crisp UI click + soft whoosh on scene transitions (2.8, 6.2, 10.6, 14.6, 18.4)
    for ct in [2.8, 6.2, 10.6, 14.6, 18.4]:
        i0 = int(ct * sr)
        dur = int(0.22 * sr)
        if i0 + dur >= n:
            continue
        ca = np.arange(dur) / sr
        click = np.sin(2 * np.pi * 880.0 * ca) * np.exp(-95.0 * ca) * 0.08
        whoosh = np.diff(rng.standard_normal(dur), prepend=0.0) * np.exp(-22.0 * ca) * 0.045
        left[i0:i0 + dur] += click + whoosh
        right[i0:i0 + dur] += click + whoosh

    # Soft UI clicks on module tab switches in Scene 5
    for mt in [14.6, 15.55, 16.5, 17.45]:
        i0 = int(mt * sr)
        dur = int(0.025 * sr)
        if i0 + dur >= n:
            continue
        ma = np.arange(dur) / sr
        tick = np.sin(2 * np.pi * 1046.5 * ma) * np.exp(-140.0 * ma) * 0.05
        left[i0:i0 + dur] += tick
        right[i0:i0 + dur] += tick

    fade_in = np.minimum(1.0, t / 0.03)
    fade_out = np.minimum(1.0, (DURATION - t) / 0.7)
    left = np.tanh(left * fade_in * fade_out) * 0.85
    right = np.tanh(right * fade_in * fade_out) * 0.85

    stereo = np.stack([left, right], axis=-1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(AUDIO_PATH), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {AUDIO_PATH}")


def encode_video():
    ffmpeg = subprocess.check_output(
        ["uv", "run", "--with", "imageio-ffmpeg", "python", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
        text=True,
    ).strip()

    poster_jpg = OUT_DIR / "brag.jpg"
    final_mp4 = OUT_DIR / "brag.mp4"

    # Poster from Scene 2 settled (t = 4.6s -> frame 138) on crisp daylight #fcfbf7
    subprocess.run([ffmpeg, "-y", "-i", str(FRAMES_DIR / "frame_0138.png"), "-q:v", "2", str(poster_jpg)], check=True)

    # Bake brag.jpg as frame 0 without changing total frames (660)
    frame0_backup = WORK_DIR / "frame_0000_orig.png"
    if not frame0_backup.exists():
        (FRAMES_DIR / "frame_0000.png").rename(frame0_backup)
    subprocess.run([ffmpeg, "-y", "-i", str(poster_jpg), str(FRAMES_DIR / "frame_0000.png")], check=True)

    subprocess.run(
        [
            ffmpeg, "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES_DIR / "frame_%04d.png"),
            "-i", str(AUDIO_PATH),
            "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"Encoded {final_mp4} and {poster_jpg}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stills", action="store_true")
    parser.add_argument("--audio", action="store_true")
    parser.add_argument("--frames", action="store_true")
    parser.add_argument("--from-frame", type=int, default=0)
    parser.add_argument("--encode", action="store_true")
    args = parser.parse_args()

    if args.stills:
        sample_times = [
            (0, 1.5),   # Scene 1 Hook
            (1, 4.6),   # Scene 2 Reveal (Poster)
            (2, 8.4),   # Scene 3 Dark Slate Security
            (3, 12.6),  # Scene 4 Hybrid RAG
            (4, 16.0),  # Scene 5 Modules (Ledger)
            (5, 19.7),  # Scene 6 Outro (mid-sweep)
        ]
        capture_frames(sample_times, STILLS_DIR, prefix="still")
    if args.audio:
        synthesize_audio()
    if args.frames:
        capture_frames([(i, i / FPS) for i in range(args.from_frame, TOTAL_FRAMES)], FRAMES_DIR, prefix="frame")
    if args.encode:
        encode_video()
