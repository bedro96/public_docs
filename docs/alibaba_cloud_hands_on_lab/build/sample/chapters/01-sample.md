---
title: 샘플 장 — 모든 문법 한눈에
subtitle: 빌드 시스템 시험용 가짜 장입니다 (진짜 장이 아닙니다)
minutes: 25
level: 입문
---

이 장은 `build.py` 가 지원하는 모든 문법을 한 번씩 쓰는 **시험용 원고**입니다. 한국어 문장 안에 `inline_code()` 와 `DASHSCOPE_API_KEY` 같은 식별자가 섞여도 줄바꿈이 어색하지 않아야 합니다. 외부 링크는 [Alibaba Cloud Model Studio 문서](https://www.alibabacloud.com/help/en/model-studio) 처럼 아이콘이 붙습니다.

> [!NOTE] 참고 상자입니다. 아이콘, 라벨, 색이 함께 쓰여서 색을 못 보는 사람도 종류를 알 수 있어야 합니다.

> [!TIP] 요령 상자입니다. 목록도 들어갈 수 있습니다.
>
> - 첫째 항목
> - 둘째 항목 `code`

> [!WARNING] 주의 상자입니다. 키를 코드에 직접 쓰지 마세요. (출처: 공식 문서 · 확인일 2026-12-19)

> [!COST] 비용 상자입니다. 호출마다 토큰 요금이 붙습니다.

> [!KOREA] 한국 사용자 상자입니다. 개인정보를 국외로 보내기 전에 점검하세요.

## 1. 코드 블록 네 가지 배지

네 가지 검증 배지를 모두 보여 줍니다. 먼저 `live` 입니다.

{{code: labs/ch01/01_hello.py | status=live | title=OpenAI 호환 엔드포인트로 Qwen 호출}}

일부 줄만 싣는 경우 (`lines=` 옵션) 줄 번호가 원래 파일 기준으로 이어집니다.

{{code: labs/ch01/01_hello.py | status=mock | lines=22-36 | title=설정 읽기와 모델 만들기}}

아주 긴 줄은 블록 안에서만 가로로 스크롤됩니다.

{{code: labs/ch01/02_long_lines.py | status=signature | title=긴 줄 시험}}

{{code: labs/ch01/03_graph.py | status=illustrative | title=LangGraph 의 모양}}

파이썬이 아닌 파일은 확장자로 언어를 찾습니다.

{{code: labs/data/.env.example | status=mock | title=환경 변수 예시}}

## 2. 명령과 출력

{{run: python labs/ch01/01_hello.py}}

{{output: 예시 출력
Qwen 은 Alibaba Cloud 가 만든 대규모 언어 모델 계열입니다.
}}

{{output:
실제로 실행해서 얻은 출력은 이렇게 "출력" 이라고만 표시합니다.
exit code: 0
}}

## 3. 표

| 리전 | 리전 ID | 배포 범위 | 무료 쿼터 | 배치 할인 | 한국 사용자 메모 |
|---|---|---|--:|:-:|---|
| 싱가포르 | `ap-southeast-1` | 글로벌 · 미국 · 유럽 | 1,000,000 토큰 | 50% | 가장 현실적인 선택. 이 실습이 씁니다 |
| 도쿄 | `ap-northeast-1` | 일본 | 없음 | 50% | 지연 시간이 짧을 수 있지만 모델 목록이 적을 수 있음 |
| 버지니아 | `us-east-1` | 미국 | 없음 | 해당 없음 | 거리가 멉니다 |

## 4. 다이어그램

%% alt: 사용자 질문이 리트리버와 Qwen 모델을 거쳐 답변이 되는 흐름
```dot
digraph G {
  rankdir=LR;
  q [label="사용자 질문"];
  r [label="리트리버", style="rounded,filled", fillcolor="#dcebfb"];
  m [label="Qwen 모델", style="rounded,filled", fillcolor="#fde7d3"];
  a [label="답변", style="rounded,filled", fillcolor="#dff2e6"];
  q -> r [label="검색"];
  r -> m [label="문맥 + 질문"];
  m -> a;
}
```

## 5. 목록과 체크리스트

- [x] 가입 완료
- [ ] API 키 발급
- [ ] 첫 호출 성공 확인

1. 환경 변수를 설정합니다.
2. 스크립트를 실행합니다.
3. 결과를 확인합니다. 다른 장은 [두 번째 샘플 장](02-second.md) 과 [그 장의 정리](02-second.md#정리) 로 연결됩니다.

같은 장 안의 절로 가는 링크: [표 절로](#3-표) 입니다.

(출처: Alibaba Cloud 공식 문서 · 확인일 2026-12-19)

### 더 깊은 소제목

문단 사이 소제목도 앵커가 붙습니다. 키보드 단축키는 <kbd>Ctrl</kbd> + <kbd>C</kbd> 처럼 씁니다.

## 정리

- 코드는 실제 파일에서 가져옵니다.
- 배지는 얼마나 확인했는지를 뜻합니다.

## 직접 해보기

1. `01_hello.py` 의 `temperature` 를 바꿔 보세요.
2. 모델 이름을 바꿔 호출해 보세요.
