"""Transcribe a video with Alibaba Cloud NLS (智能语音交互).

Uses the official nls-python-sdk for real-time speech recognition.
Output format is compatible with video-use's pack_transcripts.py.

Usage:
    python helpers/transcribe_aliyun.py <video_path>
    python helpers/transcribe_aliyun.py <video_path> --edit-dir /custom/edit
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from nls.token import getToken
from nls.speech_transcriber import NlsSpeechTranscriber

# ── Audio config ─────────────────────────────────────────────────────────
SAMPLE_RATE = 16000
CHUNK_MS = 100
CHUNK_BYTES = SAMPLE_RATE * 2 * CHUNK_MS // 1000


def load_config() -> dict[str, str]:
    """Load Alibaba Cloud credentials from .env or environment."""
    keys = {
        "ALIBABA_ACCESS_KEY_ID": "",
        "ALIBABA_ACCESS_KEY_SECRET": "",
        "ALIBABA_NLS_APP_KEY": "",
    }
    for candidate in [Path(__file__).resolve().parent.parent / ".env", Path(".env")]:
        if candidate.exists():
            for line in candidate.read_text().splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k in keys:
                    keys[k] = v
    for k in list(keys):
        keys[k] = keys[k] or os.environ.get(k, "")
    missing = [k for k, v in keys.items() if not v]
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}")
    return keys


def extract_audio(video_path: Path, dest: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-i", str(video_path),
        "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le",
        str(dest),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def transcribe_one(
    video: Path,
    edit_dir: Path,
    config: dict[str, str],
    verbose: bool = True,
) -> Path:
    transcripts_dir = edit_dir / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    out_path = transcripts_dir / f"{video.stem}.json"

    if out_path.exists():
        if verbose:
            print(f"cached: {out_path.name}")
        return out_path

    t0 = time.time()

    with tempfile.TemporaryDirectory() as tmp:
        audio_path = Path(tmp) / f"{video.stem}.wav"
        if verbose:
            print(f"  extracting audio from {video.name}", flush=True)
        extract_audio(video, audio_path)
        audio_data = audio_path.read_bytes()
        pcm_data = audio_data[44:]  # skip WAV header
        total_sec = len(pcm_data) / (SAMPLE_RATE * 2)
        if verbose:
            print(f"  audio: {total_sec:.1f}s", flush=True)
            print(f"  fetching NLS token...", flush=True)

        # ── Get token ──────────────────────────────────────────────────
        ak_id = config["ALIBABA_ACCESS_KEY_ID"]
        ak_secret = config["ALIBABA_ACCESS_KEY_SECRET"]
        app_key = config["ALIBABA_NLS_APP_KEY"]

        token = getToken(ak_id, ak_secret)
        if verbose:
            print(f"  token: {token[:8]}...", flush=True)

        # ── Thread-safe result collection ──────────────────────────────
        collected_sentences: list[dict] = []
        sentence_boundaries: list[float] = []  # end times of each sentence
        done_event = threading.Event()
        error_msg: list[str] = []

        def on_start(message, *args):
            if verbose:
                print(f"  recognition started", flush=True)

        def on_sentence_begin(message, *args):
            pass

        def on_sentence_end(message, *args):
            """Called at end of each sentence with full result."""
            try:
                data = json.loads(message) if isinstance(message, str) else message
                payload = data.get("payload", {})
                result_text = payload.get("result", "")
                words = payload.get("words", [])
                # Record sentence boundary from last word end time
                if words:
                    last_end = words[-1].get("endTime", 0)
                    sentence_boundaries.append(last_end / 1000.0)
                collected_sentences.append({
                    "result": result_text,
                    "words": words,
                    "boundary_end": last_end / 1000.0 if words else None,
                })
            except Exception:
                pass

        def on_result_changed(message, *args):
            """Called with partial/final results during recognition."""
            try:
                data = json.loads(message) if isinstance(message, str) else message
                payload = data.get("payload", {})
                result_text = payload.get("result", "")
                words = payload.get("words", [])
                if words:
                    collected_sentences.append({
                        "result": result_text,
                        "words": words,
                    })
            except Exception:
                pass

        def on_completed(message, *args):
            if verbose:
                print(f"  recognition completed", flush=True)
            done_event.set()

        def on_error(message, *args):
            error_msg.append(str(message))
            print(f"\n  NLS error: {message}", file=sys.stderr)
            done_event.set()

        def on_close(*args):
            done_event.set()

        # ── Create transcriber ─────────────────────────────────────────
        transcriber = NlsSpeechTranscriber(
            token=token,
            appkey=app_key,
            on_start=on_start,
            on_sentence_begin=on_sentence_begin,
            on_sentence_end=on_sentence_end,
            on_result_changed=on_result_changed,
            on_completed=on_completed,
            on_error=on_error,
            on_close=on_close,
        )

        # ── Start with enable_words for word-level timestamps ──────────
        transcriber.start(
            aformat="pcm",
            sample_rate=SAMPLE_RATE,
            enable_intermediate_result=False,
            enable_punctuation_prediction=True,
            enable_inverse_text_normalization=True,
            timeout=15,
            ex={"enable_words": True},
        )

        # ── Stream audio chunks ────────────────────────────────────────
        offset = 0
        while offset < len(pcm_data):
            chunk = pcm_data[offset : offset + CHUNK_BYTES]
            if not chunk:
                break
            transcriber.send_audio(chunk)
            offset += len(chunk)
            time.sleep(0.01)  # yield to callback thread

        # ── Stop and wait ──────────────────────────────────────────────
        transcriber.stop(timeout=10)
        done_event.wait(timeout=max(total_sec + 10, 15))
        transcriber.shutdown()

    # ── Build Scribe-compatible output ─────────────────────────────────
    # Deduplicate sentences: on_result_changed and on_sentence_end may both fire.
    seen_starts: set = set()
    all_words_raw: list[dict] = []
    boundary_ends: set[float] = set()

    for s in collected_sentences:
        words = s.get("words", [])
        if not words:
            continue
        first_start = words[0].get("startTime", 0) if words else 0
        if first_start not in seen_starts:
            seen_starts.add(first_start)
            for w in words:
                all_words_raw.append(w)
        # Track sentence boundaries for spacing injection
        b = s.get("boundary_end")
        if b is not None:
            boundary_ends.add(b)

    # If no word-level data, fall back to character-level from result text
    if not all_words_raw:
        for s in collected_sentences:
            text = s.get("result", "")
            if not text:
                continue
            # Simple fallback — will be low quality but won't crash
            for i, ch in enumerate(text):
                all_words_raw.append({
                    "text": ch,
                    "startTime": int(i * 300),
                    "endTime": int((i + 1) * 300),
                })

    # Build Scribe-format words array with spacing entries
    collected_words: list[dict] = []
    last_end_ms: int | None = None

    for w in all_words_raw:
        w_start = w.get("startTime", 0)
        w_end = w.get("endTime", 0)
        w_text = (w.get("text") or "").strip()
        if not w_text:
            continue

        if last_end_ms is not None:
            end_sec = last_end_ms / 1000.0
            gap = w_start - last_end_ms
            # Check if this word starts at or after a sentence boundary
            is_sentence_boundary = any(
                abs(end_sec - b) < 0.15 for b in boundary_ends
            )
            if is_sentence_boundary:
                # Inject a sentence-level break (≥0.5s virtual gap for packer)
                collected_words.append({
                    "type": "spacing",
                    "start": end_sec,
                    "end": end_sec + 0.6,
                })
            elif gap > 50:
                collected_words.append({
                    "type": "spacing",
                    "start": end_sec,
                    "end": w_start / 1000.0,
                })

        collected_words.append({
            "type": "word",
            "text": w_text,
            "start": w_start / 1000.0,
            "end": w_end / 1000.0,
        })
        last_end_ms = w_end

    # ── Add trailing spacing ───────────────────────────────────────────
    if collected_words:
        final_end = collected_words[-1].get("end", total_sec)
        collected_words.append({
            "type": "spacing",
            "start": final_end,
            "end": final_end + 0.3,
        })

    output = {
        "words": collected_words,
        "language_code": "zh",
        "_transcriber": "aliyun_nls_sdk",
    }

    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    dt = time.time() - t0

    if verbose:
        kb = out_path.stat().st_size / 1024
        wc = sum(1 for w in collected_words if w.get("type") == "word")
        print(f"  saved: {out_path.name} ({kb:.1f} KB) in {dt:.1f}s")
        print(f"    words: {wc}")

    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Transcribe with Alibaba Cloud NLS")
    ap.add_argument("video", type=Path, help="Path to video file")
    ap.add_argument("--edit-dir", type=Path, default=None, help="Edit output directory")
    args = ap.parse_args()

    video = args.video.resolve()
    if not video.exists():
        sys.exit(f"video not found: {video}")

    edit_dir = (args.edit_dir or (video.parent / "edit")).resolve()
    config = load_config()

    transcribe_one(video=video, edit_dir=edit_dir, config=config)


if __name__ == "__main__":
    main()
