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

def Ls(k, text, x0, y0, x1, y1, **kw):
    """Same as L, but the box was read off a preview that was shown k times smaller than 1024 px wide."""
    return L(text, x0 * k, y0 * k, x1 * k, y1 * k, **kw)


K1, K2, K3, K4 = 1.285, 1.359, 1.343, 1.441   # previews of a1..a4 were 796/753/762/710 px wide
labels.update({
    "a1": [
        Ls(K1, "1  불러오기\nURDF · MJCF · CAD · USD", 262, 168, 660, 268, size=13),
        Ls(K1, "2  시뮬레이션\nPhysX · Newton 물리", 262, 339, 660, 439, size=13),
        Ls(K1, "3  센서\nRTX 카메라 · 라이다", 262, 510, 660, 610, size=13),
        Ls(K1, "4  활용\n합성 데이터 · ROS 2 연동", 262, 681, 660, 781, size=13),
    ],
    "a2": [
        Ls(K2, "학습된\n로봇 정책", 15, 175, 262, 245, size=13, align="right"),
        Ls(K2, "Isaac Lab\n학습 프레임워크", 15, 360, 240, 430, size=13, align="right"),
        Ls(K2, "Isaac Sim · 시뮬레이터", 175, 552, 580, 578, size=12, align="center"),
    ],
    "a3": [
        Ls(K3, "정책", 262, 76, 500, 104, size=13, align="center"),
        Ls(K3, "관측", 53, 268, 145, 296, size=13, align="center"),
        Ls(K3, "행동", 618, 268, 708, 296, size=13, align="center"),
        Ls(K3, "환경\nH1 휴머노이드", 545, 560, 758, 640, size=13),
        Ls(K3, "보상", 490, 750, 680, 790, size=13),
    ],
    "a4": [
        Ls(K4, "병렬 환경\n수천 개", 8, 150, 150, 215, size=12, align="right"),
        Ls(K4, "경험\n모으기", 8, 395, 205, 465, size=12, align="right"),
        Ls(K4, "PPO로\n정책 개선", 8, 640, 150, 710, size=12, align="right"),
    ],
    "a5": [
        L("공식 영상", 82, 258, 450, 302, size=14, align="center"),
        L("재생목록", 575, 258, 942, 302, size=14, align="center"),
        L("공식 문서", 82, 628, 450, 672, size=14, align="center"),
        L("학습 과정", 575, 628, 942, 672, size=14, align="center"),
    ],
    "a6": [
        L("시뮬레이션", 480, 48, 840, 88, size=13, align="right"),
        L("종류", 425, 380, 600, 440, size=12, align="center"),
        L("동역학", 425, 455, 600, 515, size=12, align="center"),
        L("관측", 425, 530, 600, 590, size=12, align="center"),
        L("구동", 425, 605, 600, 665, size=12, align="center"),
        L("과제", 425, 680, 600, 740, size=12, align="center"),
        L("소프트웨어", 425, 755, 600, 815, size=12, align="center"),
        L("현실  실제 로봇", 205, 852, 480, 892, size=13),
    ],
    "a7": [
        L("차이 줄이기\n현실에 맞춤", 255, 195, 470, 290, size=13),
        L("차이 견디기\n정책을 튼튼하게", 672, 195, 950, 290, size=13),
        L("시스템 식별\n실측으로 보정", 215, 395, 462, 520, size=12),
        L("액추에이터\n모델 보정", 228, 612, 462, 735, size=12),
        L("도메인\n랜덤화", 675, 395, 920, 520, size=12),
        L("견고한\n정책 설계", 675, 612, 920, 735, size=12),
        L("실기 검증\n같은 지표로 비교", 232, 880, 445, 1010, size=13),
    ],
})


OUT.write_text(json.dumps(labels, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", OUT)
