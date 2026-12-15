"""Write labels.json: text labels (pixel boxes on the 1024x1232 images) as fractions.

The images contain only blank boxes and icons; every word on them is an editable
pptx text box placed from what is actually visible in each PNG.
"""

import json
from pathlib import Path

W, H = 1024, 1232
OUT = Path(__file__).resolve().parent / "labels.json"


def L(text, x0, y0, x1, y1, **kw):
    d = {"text": text, "x": round(x0 / W, 4), "y": round(y0 / H, 4),
         "w": round((x1 - x0) / W, 4), "h": round((y1 - y0) / H, 4)}
    d.update(kw)
    return d


labels = {
    "s02": [
        L("1  수집", 290, 203, 850, 310, size=14),
        L("2  증식 · 가공", 290, 386, 850, 494, size=14),
        L("3  학습", 290, 570, 850, 676, size=14),
        L("4  시뮬레이션 검증", 290, 752, 850, 858, size=14),
        L("5  배포 (Jetson Thor)", 290, 934, 850, 1041, size=14),
    ],
    "s03": [
        L("개발 · 시뮬레이션\nRTX 워크스테이션", 62, 540, 385, 650),
        L("대규모 학습\nDGX · 클라우드", 650, 560, 962, 650, align="right"),
        L("로봇 탑재\nJetson AGX Thor", 62, 972, 465, 1080),
        L("데이터 수집\nXR 헤드셋 등", 560, 972, 962, 1080),
    ],
    "s04": [
        L("원격조종", 54, 372, 337, 470, align="center"),
        L("사람 영상", 370, 372, 654, 470, align="center"),
        L("시뮬레이션\n합성", 687, 372, 970, 470, align="center"),
        L("학습 데이터", 286, 1000, 739, 1085, align="center"),
    ],
    "s05": [
        L("1  소량 시연 녹화\nIsaac Lab 원격조종", 330, 159, 880, 323),
        L("2  궤적 증식\nGR00T-Mimic", 330, 408, 880, 573),
        L("3  영상 보강\nCosmos Transfer", 330, 657, 880, 822),
        L("4  데이터셋 정리\nLeRobot 형식", 330, 906, 880, 1071),
    ],
    "s06": [
        L("Isaac Sim · Lab\n시뮬레이션 환경", 290, 128, 735, 315, align="center"),
        L("강화학습 (RL)", 70, 416, 490, 446, align="center", size=12),
        L("모방학습 · VLA", 533, 416, 955, 446, align="center", size=12),
        L("학습된\n로봇 정책", 215, 880, 450, 1000, align="center"),
    ],
    "s07": [
        L("Isaac Sim · Lab", 345, 222, 785, 350),
        L("Newton 물리 엔진", 325, 376, 805, 516),
        L("Cosmos", 315, 542, 835, 681),
        L("Isaac GR00T", 290, 704, 865, 847),
        L("TensorRT · Jetson Thor", 255, 870, 900, 1016),
    ],
    "s08": [
        L("학습된 모델", 20, 110, 305, 290, align="right"),
        L("TensorRT\n최적화", 20, 350, 305, 530, align="right"),
        L("Jetson Thor", 20, 590, 305, 770, align="right"),
        L("휴머노이드", 20, 830, 305, 1117, align="right"),
    ],
    "s09": [
        L("1  설치\nIsaac Sim · Lab", 410, 830, 720, 910),
        L("2  보행 학습\nIsaac Lab RL", 600, 685, 930, 765),
        L("3  데이터 학습\nGR00T post-training", 40, 505, 440, 590, align="right"),
        L("4  배포\nJetson Thor", 250, 350, 630, 435, align="right"),
    ],
}

OUT.write_text(json.dumps(labels, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", OUT)
