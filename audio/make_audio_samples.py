#!/usr/bin/env python3
"""
보갑사 법문집 오디오 음질 비교 샘플 생성 스크립트 (96k / 128k / 192k M4A 3종 일괄 변환)

사용법:
  1) 특정 WAV 파일을 지정해서 3종 샘플 만들기:
       python make_audio_samples.py "평상심이_도다_6_보갑사_법문집_책머리에_—_평상심시도_여섯_번째_이야기_Leda.wav"

  2) 파일명 없이 실행 (현재 폴더 또는 audio/ 폴더의 WAV 파일을 자동 선택):
       python make_audio_samples.py

  3) 앞부분 30초만 빠르게 잘라서 비교하고 싶을 때:
       python make_audio_samples.py --seconds 30
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

BITRATES = ["96k", "128k", "192k"]


def find_ffmpeg() -> str | None:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def find_default_wav() -> Path | None:
    # 1. 현재 폴더의 WAV 파일 우선 탐색 (가장 가벼운 파일 우선)
    cwd_wavs = sorted(Path(".").glob("*.wav"), key=lambda p: p.stat().st_size)
    if cwd_wavs:
        return cwd_wavs[0]

    # 2. audio/ 폴더 내 파일 탐색 (짧은 preface 파일 우선)
    audio_dir = Path("audio")
    if audio_dir.is_dir():
        pref = audio_dir / "pyeong6_preface.wav"
        if pref.exists():
            return pref
        dir_wavs = sorted(audio_dir.glob("*.wav"), key=lambda p: p.stat().st_size)
        if dir_wavs:
            return dir_wavs[0]

    return None


def encode_sample(
    ffmpeg_bin: str,
    src_wav: Path,
    dst_m4a: Path,
    bitrate: str,
    seconds: int | None = None,
) -> bool:
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(src_wav),
    ]
    if seconds and seconds > 0:
        cmd.extend(["-t", str(seconds)])
    cmd.extend([
        "-c:a", "aac",
        "-b:a", bitrate,
        "-movflags", "+faststart",
        str(dst_m4a),
    ])
    res = subprocess.run(cmd)
    return res.returncode == 0 and dst_m4a.exists() and dst_m4a.stat().st_size > 0


def main():
    parser = argparse.ArgumentParser(
        description="WAV 파일 1개를 96k, 128k, 192k M4A 3종 샘플로 한 번에 변환합니다."
    )
    parser.add_argument(
        "wav_file",
        nargs="?",
        default=None,
        help="변환할 원본 WAV 파일 경로 (생략 시 현재 폴더 또는 audio/ 폴더에서 자동 선택)",
    )
    parser.add_argument(
        "--out-dir",
        default="samples",
        help="샘플이 저장될 폴더 이름 (기본값: samples)",
    )
    parser.add_argument(
        "--seconds",
        type=int,
        default=None,
        help="앞부분 N초만 잘라서 테스트할 때 지정 (기본값: 전체 길이 변환)",
    )
    args = parser.parse_args()

    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        print("[오류] ffmpeg가 설치되어 있지 않습니다.")
        print("터미널에서 아래 명령어를 먼저 실행해 주세요:")
        print("  pip install imageio-ffmpeg")
        sys.exit(1)

    if args.wav_file:
        src_wav = Path(args.wav_file)
    else:
        src_wav = find_default_wav()

    if not src_wav or not src_wav.exists():
        print("[오류] 변환할 .wav 파일을 찾을 수 없습니다.")
        print('실행 예시: python make_audio_samples.py "파일이름.wav"')
        sys.exit(1)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    orig_mb = src_wav.stat().st_size / (1024 * 1024)
    clip_note = f"앞부분 {args.seconds}초 구간" if args.seconds else "전체 길이"

    print(f"원본 파일 : {src_wav.resolve()}")
    print(f"원본 용량 : {orig_mb:.2f} MB ({clip_note})")
    print(f"저장 폴더 : {out_dir.resolve()}\n")

    results = []
    for br in BITRATES:
        suffix = f"_{args.seconds}s_{br}.m4a" if args.seconds else f"_{br}.m4a"
        dst_m4a = out_dir / f"{src_wav.stem}{suffix}"
        ok = encode_sample(ffmpeg_bin, src_wav, dst_m4a, bitrate=br, seconds=args.seconds)
        if ok:
            sz_mb = dst_m4a.stat().st_size / (1024 * 1024)
            saved_pct = (1 - (dst_m4a.stat().st_size / src_wav.stat().st_size)) * 100
            results.append((br, dst_m4a.name, sz_mb, saved_pct))
            print(f"[완료] {br:>4s} -> {dst_m4a.name} ({sz_mb:.2f} MB, -{saved_pct:.0f}%)")
        else:
            print(f"[실패] {br:>4s} 변환 중 오류가 발생했습니다.")

    if results:
        print("\n" + "=" * 62)
        print(f"{'비트레이트':<10} | {'용량':>8} | {'절감률':>7} | {'생성된 파일명'}")
        print("-" * 62)
        for br, name, sz_mb, pct in results:
            print(f"{br:<10} | {sz_mb:>5.2f} MB | {pct:>6.1f}% | {name}")
        print("=" * 62)
        print(f"\n'{out_dir}/' 폴더 안의 3개 파일을 순서대로 들어보시고 원하는 음질을 선택하세요!")


if __name__ == "__main__":
    main()
