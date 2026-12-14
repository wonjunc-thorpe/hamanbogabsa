#!/usr/bin/env python3
"""
보갑사 법문집 오디오 고음질 변환 스크립트 (WAV -> M4A AAC 192kbps)
- 원본 WAV의 음질과 샘플레이트를 그대로 유지하면서 용량을 1/7~1/9로 줄입니다.
- -movflags +faststart 옵션으로 모바일 스트리밍 시작 및 탐색(Seek) 지연을 없앱니다.
- 원본 WAV 파일은 안전하게 유지되며, 변환 완료 후 GitHub에 올릴 때 .wav 파일만 따로 백업/삭제하시면 됩니다.

사용법:
  1) 이 파일을 보갑사 저장소 최상단 폴더(audio 폴더가 있는 위치)에 둡니다.
  2) 터미널(명령 프롬프트 / PowerShell)에서 실행:
       python convert_wav_to_m4a.py
  3) 기존 .m4a 파일을 덮어쓰려면:
       python convert_wav_to_m4a.py --overwrite
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_ffmpeg() -> str | None:
    # 1. 시스템 PATH에서 ffmpeg 찾기
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    # 2. imageio-ffmpeg 패키지가 설치되어 있으면 내장 ffmpeg 사용
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def convert_file(ffmpeg_bin: str, wav_path: Path, m4a_path: Path, bitrate: str = "192k") -> bool:
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel", "error",
        "-i", str(wav_path),
        "-c:a", "aac",
        "-b:a", bitrate,
        "-movflags", "+faststart",
        str(m4a_path),
    ]
    res = subprocess.run(cmd)
    return res.returncode == 0 and m4a_path.exists() and m4a_path.stat().st_size > 0


def main():
    parser = argparse.ArgumentParser(description="audio 폴더의 WAV 파일을 고음질 M4A(AAC 192kbps)로 일괄 변환합니다.")
    parser.add_argument("--dir", default="audio", help="WAV 파일이 들어 있는 폴더 경로 (기본값: audio)")
    parser.add_argument("--bitrate", default="192k", help="AAC 비트레이트 (기본값: 192k, 원본급 음질)")
    parser.add_argument("--overwrite", action="store_true", help="이미 .m4a 파일이 있어도 다시 변환")
    args = parser.parse_args()

    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        print("[오류] ffmpeg가 설치되어 있지 않습니다.")
        print("아래 명령어 중 하나를 실행한 뒤 다시 시도해 주세요:")
        print("  방법 1 (가장 간편): pip install imageio-ffmpeg")
        print("  방법 2 (Windows):  winget install Gyan.FFmpeg")
        sys.exit(1)

    audio_dir = Path(args.dir)
    if not audio_dir.is_dir():
        print(f"[오류] '{audio_dir}' 폴더를 찾을 수 없습니다.")
        print("이 스크립트를 audio 폴더가 있는 저장소 최상단에서 실행하거나 --dir 옵션으로 경로를 지정해 주세요.")
        sys.exit(1)

    wav_files = sorted(audio_dir.glob("*.wav"))
    if not wav_files:
        print(f"[안내] '{audio_dir}' 폴더에 .wav 파일이 없습니다.")
        sys.exit(0)

    print(f"총 {len(wav_files)}개의 WAV 파일을 M4A (AAC {args.bitrate})로 변환합니다...\n")

    total_wav = 0
    total_m4a = 0
    converted = 0
    skipped = 0
    failed = 0

    for i, wav_path in enumerate(wav_files, 1):
        m4a_path = wav_path.with_suffix(".m4a")
        wav_sz = wav_path.stat().st_size
        total_wav += wav_sz

        if m4a_path.exists() and not args.overwrite:
            m4a_sz = m4a_path.stat().st_size
            total_m4a += m4a_sz
            skipped += 1
            print(f"[{i:02d}/{len(wav_files):02d}] 건너뜀 (이미 존재): {m4a_path.name} ({m4a_sz/1024/1024:.2f} MB)")
            continue

        ok = convert_file(ffmpeg_bin, wav_path, m4a_path, bitrate=args.bitrate)
        if ok:
            m4a_sz = m4a_path.stat().st_size
            total_m4a += m4a_sz
            converted += 1
            ratio = (1 - m4a_sz / wav_sz) * 100 if wav_sz > 0 else 0
            print(f"[{i:02d}/{len(wav_files):02d}] 변환 완료: {wav_path.name} ({wav_sz/1024/1024:.2f} MB) -> {m4a_path.name} ({m4a_sz/1024/1024:.2f} MB, -{ratio:.0f}%)")
        else:
            failed += 1
            print(f"[{i:02d}/{len(wav_files):02d}] 변환 실패: {wav_path.name}")

    print("\n" + "=" * 56)
    print(f"변환 완료: {converted}개 | 건너뜀: {skipped}개 | 실패: {failed}개")
    if total_wav > 0 and total_m4a > 0:
        saved_pct = (1 - total_m4a / total_wav) * 100
        print(f"전체 용량 변화: {total_wav/1024/1024:.1f} MB -> {total_m4a/1024/1024:.1f} MB ({saved_pct:.1f}% 절감)")
    print("=" * 56)
    print("\n[다음 단계]")
    print("1) 변환된 .m4a 파일 1~2개를 재생해 음질을 확인하세요.")
    print("2) 원본 .wav 파일은 PC의 별도 백업 폴더로 옮기고, GitHub 저장소의 audio/ 폴더에는 .m4a 파일만 남긴 뒤 Push하세요.")


if __name__ == "__main__":
    main()
