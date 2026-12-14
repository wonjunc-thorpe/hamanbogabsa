#!/usr/bin/env python3
"""제8권(평상심이 도다 6) WAV 파일 7개를 audio/pyeong6_*.wav 이름으로 자동 정리합니다."""
import os, shutil
from pathlib import Path

MAPPING = {
    "평상심이_도다_6_보갑사_법문집_책머리에_—_평상심시도_여섯_번째_이야기_Leda.wav": "pyeong6_preface.wav",
    "평상심이_도다_6_보갑사_법문집_제1장._종교의_본분과_육문이_열리던_세월_Leda.wav": "pyeong6_ch1.wav",
    "평상심이_도다_6_보갑사_법문집_제2장._시어머니의_천주교식_장례와_8만_4천_법문_Leda.wav": "pyeong6_ch2.wav",
    "평상심이_도다_6_보갑사_법문집_제3장._20년_한이_녹아내린_밤과_평상심의_화엄경_Leda.wav": "pyeong6_ch3.wav",
    "평상심이_도다_6_보갑사_법문집_제4장._등을_돌린_인과와_가뭄의_물_한_동이_Leda.wav": "pyeong6_ch4.wav",
    "평상심이_도다_6_보갑사_법문집_제5장._나를_부수어야_탄생하는_참나와_조율의_지혜_Leda.wav": "pyeong6_ch5.wav",
    "평상심이_도다_6_보갑사_법문집_부록._마음속에_새기는_오늘의_법어_7선_Leda.wav": "pyeong6_appendix.wav",
}

os.makedirs("audio", exist_ok=True)
ok = 0
for src_name, dst_name in MAPPING.items():
    for candidate in [Path(src_name), Path("audio") / src_name]:
        if candidate.exists():
            dst = Path("audio") / dst_name
            shutil.move(str(candidate), str(dst))
            print(f"[완료] {candidate} -> {dst}")
            ok += 1
            break
    else:
        print(f"[건너뜀] 파일을 찾지 못함: {src_name}")

print(f"\n총 {ok}/7개 파일 정리 완료!")
