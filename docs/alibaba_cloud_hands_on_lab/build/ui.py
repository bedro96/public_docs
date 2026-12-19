"""Small UI vocabulary shared by the build: authored SVG icons (one stroke weight), verification badges, callout kinds."""
from __future__ import annotations

import html

# 24x24, stroke=currentColor, round caps (style.css .ico). One consistent weight: no emoji, no glyph icons.
ICONS: dict[str, str] = {
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6"/>',
    "moon": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2.2"/><path d="M5 15V6.2A2.2 2.2 0 0 1 7.2 4H16"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "wrap": '<path d="M4 6h16M4 12h11a3 3 0 0 1 0 6h-4M12.5 15.5L10 18l2.5 2.5M4 18h3"/>',
    "ext": '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "arrow-l": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "arrow-r": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "route": '<path d="M6 19V8a3 3 0 0 1 3-3h6M6 19h6a3 3 0 0 0 3-3v-1"/><circle cx="18" cy="5" r="2"/><circle cx="18" cy="12.5" r="2"/>',
    # verification badges
    "live": '<path d="M3 12h4l2.2-6 4.2 12 2.2-6H21"/>',
    "mock": '<path d="M9 3h6M10 3v6.2L5.2 18.4A1.6 1.6 0 0 0 6.6 21h10.8a1.6 1.6 0 0 0 1.4-2.6L14 9.2V3M7.8 15h8.4"/>',
    "signature": '<path d="M8.5 4C6.5 4 6.5 6 6.5 8s0 3.2-2.5 4c2.5.8 2.5 2 2.5 4s0 4 2 4M15.5 4c2 0 2 2 2 4s0 3.2 2.5 4c-2.5.8-2.5 2-2.5 4s0 4-2 4"/>',
    "illustrative": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.6 10.8c.7.5 1.1 1.3 1.1 2.2h5c0-.9.4-1.7 1.1-2.2A6 6 0 0 0 12 3z"/>',
    # callouts
    "note": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6h.01"/>',
    "tip": '<path d="M12 3l2.1 5.4L19.5 10.5 14.1 12.6 12 18l-2.1-5.4L4.5 10.5 9.9 8.4z"/><path d="M19 17v4M17 19h4"/>',
    "warning": '<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4.5M12 17.4h.01"/>',
    "cost": '<circle cx="12" cy="12" r="9"/><path d="M7.5 9h9M7.5 13h9M8.5 7.5l1.6 9 1.9-7.5 1.9 7.5 1.6-9"/>',
    "korea": '<path d="M12 21s7-5.9 7-11.4A7 7 0 0 0 5 9.6C5 15.1 12 21 12 21z"/><circle cx="12" cy="9.6" r="2.4"/>',
}

# badge key -> (Korean one-liner for the legend, what it promises)
BADGES: dict[str, tuple[str, str]] = {
    "live": ("실제 Qwen 엔드포인트를 호출해 성공한 코드", "API 키로 실제 호출까지 확인했습니다."),
    "mock": ("가짜 모델·가짜 HTTP 전송으로 오프라인 실행한 코드", "pytest 로 실행했고, 요청 형태까지 단언합니다. 실제 서버 응답은 확인하지 않았습니다."),
    "signature": ("import·시그니처만 확인한 코드", "실행하지 않았습니다. 외부 서비스(예: Postgres)가 필요한 부분입니다."),
    "illustrative": ("개념 설명용 코드", "실행하지 않았습니다. 구조를 보여 주는 용도입니다."),
}
BADGE_ORDER = ("live", "mock", "signature", "illustrative")

CALLOUTS: dict[str, tuple[str, str]] = {  # kind -> (Korean label, icon)
    "NOTE": ("참고", "note"),
    "TIP": ("요령", "tip"),
    "WARNING": ("주의", "warning"),
    "COST": ("비용", "cost"),
    "KOREA": ("한국 사용자", "korea"),
}


def icon(name: str, extra: str = "") -> str:
    cls = f"ico {extra}".strip()
    return f'<svg class="{cls}" aria-hidden="true" focusable="false"><use href="#i-{name}"/></svg>'


def sprite() -> str:
    symbols = "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in ICONS.items())
    return f'<svg class="sr" width="0" height="0" aria-hidden="true" focusable="false">{symbols}</svg>'


def badge(status: str) -> str:
    return f'<span class="badge b-{status}">{icon(status)}<span class="sr">검증 라벨: </span>{html.escape(status)}</span>'
