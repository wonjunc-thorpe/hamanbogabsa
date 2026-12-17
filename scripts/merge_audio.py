#!/usr/bin/env python3
"""
Bogapsa Dharma Digital Library — Automatic Audio Merger
Scans `audio/` and `en/audio/` for split chapter audio files, merges each volume
into a single gapless M4A file (`<dir>/merged/<prefix>_full.m4a`), and writes
exact chapter timestamps to `<dir>/merged/chapters.json`.

Supported filename patterns (case-insensitive):
  1. Standard split files:
       <prefix>_preface.(m4a|wav|mp3)
       <prefix>_ch1.(m4a|wav|mp3) ... <prefix>_ch99.(m4a|wav|mp3)
       <prefix>_appendix.(m4a|wav|mp3)
  2. English Leda / NotebookLM raw WAV files (inside `en/audio/`):
       Vol<N>_..._Preface...wav      -> en_vol<N> / preface
       Vol<N>_..._Chapter_<M>...wav  -> en_vol<N> / ch<M>
       Vol<N>_..._Appendix...wav     -> en_vol<N> / appendix

Incremental build:
  Uses SHA-256 fingerprint of source files so unchanged volumes are skipped.
  Pass `--force` to rebuild all volumes.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path

AUDIO_DIRS = [
    Path("audio"),
    Path("en") / "audio",
]

STANDARD_RE = re.compile(
    r"^(?P<prefix>.+?)_(?P<part>preface|ch\d+|appendix)\.(?P<ext>m4a|mp3|wav)$",
    re.IGNORECASE,
)

LEDA_RE = re.compile(
    r"^Vol(?P<vol>\d+)_.*?(?P<part>Preface|Chapter_(?P<ch>\d+)|Appendix).*\.(?P<ext>wav|m4a|mp3)$",
    re.IGNORECASE,
)

EXT_PRIORITY = {"wav": 3, "m4a": 2, "mp3": 1}

TARGET_SAMPLE_RATE = 44100
TARGET_CHANNELS = 1
TARGET_BITRATE = "96k"


def part_sort_key(part_id: str):
    p = part_id.lower()
    if p == "preface":
        return (0, 0)
    if p.startswith("ch"):
        return (1, int(p[2:]))
    if p == "appendix":
        return (2, 0)
    return (3, 0)


def parse_audio_filename(filename: str, is_en_dir: bool):
    m = STANDARD_RE.match(filename)
    if m:
        return m.group("prefix"), m.group("part").lower(), m.group("ext").lower()

    if is_en_dir:
        m2 = LEDA_RE.match(filename)
        if m2:
            vol = int(m2.group("vol"))
            raw_part = m2.group("part").lower()
            if raw_part.startswith("preface"):
                part = "preface"
            elif raw_part.startswith("appendix"):
                part = "appendix"
            else:
                part = f"ch{int(m2.group('ch'))}"
            return f"en_vol{vol}", part, m2.group("ext").lower()

    return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_group_hash(ordered_items) -> str:
    h = hashlib.sha256()
    h.update(f"sr={TARGET_SAMPLE_RATE}|ch={TARGET_CHANNELS}|br={TARGET_BITRATE}|v1\n".encode())
    for part_id, fpath in ordered_items:
        h.update(f"{part_id}:{fpath.name}:{sha256_file(fpath)}\n".encode("utf-8"))
    return h.hexdigest()[:24]


def run_cmd(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stderr}")
    return res


def merge_volume(prefix: str, ordered_items, out_m4a: Path):
    chapters = []
    with tempfile.TemporaryDirectory(prefix=f"merge_{prefix}_") as tmp:
        tmp_dir = Path(tmp)
        combined_wav = tmp_dir / "combined.wav"
        meta_file = tmp_dir / "ffmetadata.txt"

        total_frames = 0
        with wave.open(str(combined_wav), "wb") as w_out:
            w_out.setnchannels(TARGET_CHANNELS)
            w_out.setsampwidth(2)
            w_out.setframerate(TARGET_SAMPLE_RATE)

            for part_id, src_path in ordered_items:
                seg_wav = tmp_dir / f"{part_id}.wav"
                run_cmd([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(src_path),
                    "-vn",
                    "-ac", str(TARGET_CHANNELS),
                    "-ar", str(TARGET_SAMPLE_RATE),
                    "-c:a", "pcm_s16le",
                    str(seg_wav),
                ])

                with wave.open(str(seg_wav), "rb") as w_in:
                    n_frames = w_in.getnframes()
                    start_sec = total_frames / TARGET_SAMPLE_RATE
                    end_sec = (total_frames + n_frames) / TARGET_SAMPLE_RATE
                    dur_sec = n_frames / TARGET_SAMPLE_RATE

                    chunk_frames = 262144
                    remaining = n_frames
                    while remaining > 0:
                        to_read = min(chunk_frames, remaining)
                        w_out.writeframes(w_in.readframes(to_read))
                        remaining -= to_read

                    total_frames += n_frames
                    chapters.append({
                        "id": part_id,
                        "start": round(start_sec, 3),
                        "end": round(end_sec, 3),
                        "duration": round(dur_sec, 3),
                    })

        meta_lines = [";FFMETADATA1", f"title={prefix}"]
        for ch in chapters:
            start_ms = int(round(ch["start"] * 1000))
            end_ms = max(start_ms + 1, int(round(ch["end"] * 1000)))
            meta_lines.extend([
                "[CHAPTER]",
                "TIMEBASE=1/1000",
                f"START={start_ms}",
                f"END={end_ms}",
                f"title={ch['id']}",
            ])
        meta_file.write_text("\n".join(meta_lines) + "\n", encoding="utf-8")

        out_m4a.parent.mkdir(parents=True, exist_ok=True)
        tmp_m4a = tmp_dir / f"{prefix}_full.m4a"
        run_cmd([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(combined_wav),
            "-i", str(meta_file),
            "-map_metadata", "1",
            "-map", "0:a",
            "-c:a", "aac",
            "-b:a", TARGET_BITRATE,
            "-ac", str(TARGET_CHANNELS),
            "-ar", str(TARGET_SAMPLE_RATE),
            "-movflags", "+faststart",
            str(tmp_m4a),
        ])
        shutil.move(str(tmp_m4a), str(out_m4a))

    total_duration = round(total_frames / TARGET_SAMPLE_RATE, 3)
    return chapters, total_duration


def process_audio_dir(audio_dir: Path, force: bool = False) -> bool:
    if not audio_dir.exists() or not audio_dir.is_dir():
        print(f"[SKIP] Directory does not exist: {audio_dir}")
        return False

    is_en_dir = audio_dir.as_posix().startswith("en/")
    groups = {}

    for entry in sorted(audio_dir.iterdir()):
        if not entry.is_file():
            continue
        parsed = parse_audio_filename(entry.name, is_en_dir)
        if not parsed:
            continue
        prefix, part, ext = parsed
        cur = groups.setdefault(prefix, {})
        prev = cur.get(part)
        if prev is None or EXT_PRIORITY.get(ext, 0) > EXT_PRIORITY.get(prev[1], 0):
            cur[part] = (entry, ext)

    if not groups:
        print(f"[INFO] No split audio groups found in {audio_dir}")
        return False

    merged_dir = audio_dir / "merged"
    manifest_path = merged_dir / "chapters.json"
    existing_books = {}
    if manifest_path.exists():
        try:
            old_data = json.loads(manifest_path.read_text(encoding="utf-8"))
            existing_books = old_data.get("books", {})
        except Exception:
            existing_books = {}

    new_books = {}
    changed = False

    for prefix in sorted(groups.keys()):
        parts_dict = groups[prefix]
        if len(parts_dict) < 2:
            print(f"[SKIP] {audio_dir}/{prefix}: only {len(parts_dict)} track found (need >=2 to merge)")
            continue

        ordered_items = [
            (part_id, parts_dict[part_id][0])
            for part_id in sorted(parts_dict.keys(), key=part_sort_key)
        ]
        source_hash = compute_group_hash(ordered_items)
        out_m4a = merged_dir / f"{prefix}_full.m4a"
        rel_web_path = f"audio/merged/{prefix}_full.m4a"

        prev_meta = existing_books.get(prefix)
        if (
            not force
            and prev_meta
            and prev_meta.get("sourceHash") == source_hash
            and out_m4a.exists()
            and out_m4a.stat().st_size > 1024
        ):
            print(f"[UP-TO-DATE] {out_m4a} ({len(ordered_items)} tracks)")
            new_books[prefix] = prev_meta
            continue

        print(f"[MERGING] {audio_dir}/{prefix} ({len(ordered_items)} tracks) -> {out_m4a} ...")
        chapters, total_dur = merge_volume(prefix, ordered_items, out_m4a)
        size_mb = out_m4a.stat().st_size / (1024 * 1024)
        print(f"[DONE]    {out_m4a} ({total_dur/60:.1f} min, {size_mb:.2f} MB)")

        new_books[prefix] = {
            "file": rel_web_path,
            "duration": total_dur,
            "trackCount": len(chapters),
            "sourceHash": source_hash,
            "chapters": chapters,
        }
        changed = True

    if merged_dir.exists():
        valid_names = {f"{p}_full.m4a" for p in new_books.keys()}
        for f in merged_dir.glob("*_full.m4a"):
            if f.name not in valid_names:
                print(f"[CLEAN] Removing stale merged file: {f}")
                f.unlink()
                changed = True

    if new_books and (changed or not manifest_path.exists() or set(existing_books.keys()) != set(new_books.keys())):
        merged_dir.mkdir(parents=True, exist_ok=True)
        manifest_obj = {
            "version": 1,
            "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "books": new_books,
        }
        manifest_path.write_text(
            json.dumps(manifest_obj, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"[MANIFEST] Wrote {manifest_path} ({len(new_books)} volume(s))")
        return True

    return changed


def main():
    parser = argparse.ArgumentParser(description="Merge Bogapsa split chapter audio into single per-volume M4A files.")
    parser.add_argument("--force", action="store_true", help="Force re-encoding all volumes even if unchanged.")
    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        print("[ERROR] ffmpeg is not installed or not on PATH.", file=sys.stderr)
        sys.exit(1)

    any_changed = False
    for adir in AUDIO_DIRS:
        if process_audio_dir(adir, force=args.force):
            any_changed = True

    if any_changed:
        print("Audio merge completed with updates.")
    else:
        print("All merged audio files are already up to date.")


if __name__ == "__main__":
    main()
