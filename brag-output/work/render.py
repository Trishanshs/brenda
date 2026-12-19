import argparse
import math
import os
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
TOTAL_FRAMES = int(FPS * DURATION)  # 660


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
        # Ensure all images are decoded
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

    # 120 BPM = 0.5s per beat; D minor cinematic progression (D2, Bb1, G1, A1)
    # Frequencies in Hz
    bass_prog = [
        (0.0, 2.8, 73.42),   # D2 (tense hook)
        (2.8, 6.0, 73.42),   # D2
        (6.0, 10.5, 58.27),  # Bb1
        (10.5, 14.5, 49.00), # G1
        (14.5, 18.5, 55.00), # A1
        (18.5, 22.0, 73.42), # D2 resolve
    ]

    # Warm sub-bass + fifth harmonic pulse on 8th-note grid (every 0.25s)
    for start, end, freq in bass_prog:
        mask = (t >= start) & (t < end)
        lt = t[mask] - start
        # 8th note envelope
        beat_phase = (t[mask] % 0.5) / 0.5
        pulse = 0.55 + 0.45 * np.exp(-5.0 * beat_phase)
        sub = np.sin(2 * np.pi * freq * lt)
        harm = 0.22 * np.sin(2 * np.pi * (freq * 2.0) * lt) * np.exp(-3.0 * beat_phase)
        env = np.minimum(1.0, lt / 0.03) * np.minimum(1.0, (end - t[mask]) / 0.04)
        sig = (sub + harm) * pulse * env * 0.30
        left[mask] += sig
        right[mask] += sig

    # Cinematic D-minor pad (D3, A3, F4, C4) with gentle stereo detune
    pad_notes = [
        (2.8, 22.0, 146.83, 0.08),  # D3
        (2.8, 22.0, 220.00, 0.07),  # A3
        (6.0, 18.5, 349.23, 0.05),  # F4
        (10.5, 22.0, 293.66, 0.05), # D4
    ]
    for start, end, freq, amp in pad_notes:
        mask = (t >= start) & (t < end)
        lt = t[mask] - start
        env = np.minimum(1.0, lt / 0.35) * np.minimum(1.0, (end - t[mask]) / 0.6)
        l_wave = (np.sin(2 * np.pi * (freq * 0.9985) * lt) + 0.25 * np.sin(2 * np.pi * (freq * 1.997) * lt)) * env * amp
        r_wave = (np.sin(2 * np.pi * (freq * 1.0015) * lt) + 0.25 * np.sin(2 * np.pi * (freq * 2.003) * lt)) * env * amp
        left[mask] += l_wave
        right[mask] += r_wave

    # Beat-locked kick (0.5s grid starting at 3.0s, plus 0.0s) and crisp hi-hat (0.25s grid)
    rng = np.random.default_rng(42)
    kick_times = [0.0] + [round(3.0 + 0.5 * i, 3) for i in range(int((21.5 - 3.0) / 0.5) + 1)]
    for kt in kick_times:
        i0 = int(kt * sr)
        dur = int(0.18 * sr)
        if i0 + dur >= n:
            continue
        kt_arr = np.arange(dur) / sr
        f_sweep = 115.0 * np.exp(-32.0 * kt_arr) + 46.0
        phase = 2 * np.pi * np.cumsum(f_sweep) / sr
        k_env = np.exp(-16.0 * kt_arr)
        kick = np.sin(phase) * k_env * 0.36
        left[i0:i0 + dur] += kick
        right[i0:i0 + dur] += kick

    # Soft closed hat on off-beats (0.25s)
    hat_times = [round(3.25 + 0.5 * i, 3) for i in range(int((21.0 - 3.25) / 0.5) + 1)]
    for ht in hat_times:
        i0 = int(ht * sr)
        dur = int(0.045 * sr)
        if i0 + dur >= n:
            continue
        ht_arr = np.arange(dur) / sr
        noise = rng.standard_normal(dur)
        # simple high-pass via first difference
        hp = np.diff(noise, prepend=0.0)
        h_env = np.exp(-75.0 * ht_arr)
        hat = hp * h_env * 0.05
        left[i0:i0 + dur] += hat * 0.9
        right[i0:i0 + dur] += hat * 1.1

    # Sharp cinematic cut impacts at scene boundaries (2.8, 6.0, 10.5, 14.5, 18.5)
    cut_times = [2.8, 6.0, 10.5, 14.5, 18.5]
    for ct in cut_times:
        i0 = int(ct * sr)
        dur = int(0.45 * sr)
        if i0 + dur >= n:
            continue
        ct_arr = np.arange(dur) / sr
        sub_boom = np.sin(2 * np.pi * (85.0 * np.exp(-6.0 * ct_arr) + 38.0) * ct_arr) * np.exp(-7.5 * ct_arr)
        whoosh = np.diff(rng.standard_normal(dur), prepend=0.0) * np.exp(-18.0 * ct_arr) * 0.12
        impact = sub_boom * 0.34 + whoosh
        left[i0:i0 + dur] += impact
        right[i0:i0 + dur] += impact

    # Soft UI ticks on key badge/metric pops (blended quietly under music)
    tick_times = [0.15, 3.05, 6.22, 6.62, 7.02, 10.72, 11.05, 11.38, 14.7, 15.55, 16.4, 17.25, 18.7]
    for tt in tick_times:
        i0 = int(tt * sr)
        dur = int(0.03 * sr)
        if i0 + dur >= n:
            continue
        tt_arr = np.arange(dur) / sr
        tick = np.sin(2 * np.pi * 1174.66 * tt_arr) * np.exp(-110.0 * tt_arr) * 0.055  # D6 harmonic
        left[i0:i0 + dur] += tick
        right[i0:i0 + dur] += tick

    # Master fade-in (20ms) and fade-out (0.6s at end) + soft limiter
    fade_in = np.minimum(1.0, t / 0.02)
    fade_out = np.minimum(1.0, (DURATION - t) / 0.6)
    left = np.tanh(left * fade_in * fade_out * 1.15) * 0.88
    right = np.tanh(right * fade_in * fade_out * 1.15) * 0.88

    stereo = np.stack([left, right], axis=-1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(AUDIO_PATH), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {AUDIO_PATH} ({DURATION}s, {sr} Hz)")


def encode_video():
    ffmpeg = subprocess.check_output(
        ["uv", "run", "--with", "imageio-ffmpeg", "python", "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
        text=True,
    ).strip()

    raw_mp4 = WORK_DIR / "brag_raw.mp4"
    poster_jpg = OUT_DIR / "brag.jpg"
    final_mp4 = OUT_DIR / "brag.mp4"

    # 1. Encode all 660 frames + audio
    subprocess.run(
        [
            ffmpeg, "-y",
            "-framerate", str(FPS),
            "-i", str(FRAMES_DIR / "frame_%04d.png"),
            "-i", str(AUDIO_PATH),
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "16",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(raw_mp4),
        ],
        check=True,
    )

    # 2. Extract strongest settled frame (t = 4.5s -> frame 135, Scene 2 Reveal) as brag.jpg
    subprocess.run(
        [
            ffmpeg, "-y",
            "-i", str(FRAMES_DIR / "frame_0135.png"),
            "-q:v", "2",
            str(poster_jpg),
        ],
        check=True,
    )

    # 3. Bake brag.jpg as frame 0 by replacing frame_0000.png with poster_jpg and re-encoding cleanly
    # (keeps exact 660 frames and audio sync)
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
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "16",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    print(f"Encoded {final_mp4} and poster {poster_jpg}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stills", action="store_true")
    parser.add_argument("--audio", action="store_true")
    parser.add_argument("--frames", action="store_true")
    parser.add_argument("--encode", action="store_true")
    args = parser.parse_args()

    if args.stills:
        # Settled frames + mid-transition frames from each scene
        sample_times = [
            (0, 1.4),    # Scene 1 settled
            (1, 2.82),   # Scene 2 entry
            (2, 4.5),    # Scene 2 settled (poster candidate)
            (3, 6.25),   # Scene 3 mid-entry
            (4, 8.8),    # Scene 3 settled
            (5, 12.8),   # Scene 4 settled
            (6, 16.0),   # Scene 5 settled
            (7, 20.5),   # Scene 6 settled
        ]
        capture_frames(sample_times, STILLS_DIR, prefix="still")
        print(f"Captured {len(sample_times)} stills in {STILLS_DIR}")

    if args.audio:
        synthesize_audio()

    if args.frames:
        all_times = [(i, i / FPS) for i in range(TOTAL_FRAMES)]
        capture_frames(all_times, FRAMES_DIR, prefix="frame")
        print(f"Captured {TOTAL_FRAMES} frames in {FRAMES_DIR}")

    if args.encode:
        encode_video()
