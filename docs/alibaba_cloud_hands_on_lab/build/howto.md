## 준비물

이 실습서의 코드는 파이썬 3.12 와 가상환경 하나로 돌아갑니다. 파이썬 패키지는 [uv](https://docs.astral.sh/uv/) 로 관리합니다. 아래 네 단계만 하면 오프라인 테스트까지 확인할 수 있습니다.

1. 가상환경을 만들고 켭니다: `uv venv --python 3.12 ~/.venvs/qwen-lab` 다음 `source ~/.venvs/qwen-lab/bin/activate`
2. 라이브러리를 설치합니다: `uv pip install -r labs/requirements.txt -e labs`
3. 오프라인 테스트를 돌립니다 (API 키 없이 통과해야 합니다): `cd labs && pytest -q`
4. 실제 Qwen 을 호출해 보려면 API 키를 환경 변수로 넣습니다: `export DASHSCOPE_API_KEY="sk-..."` (키 발급은 2장)

{{run: cd labs && pytest -q}}

> [!WARNING] API 키는 코드나 저장소에 적지 마세요. 이 실습서의 모든 스크립트는 `DASHSCOPE_API_KEY` 환경 변수에서만 키를 읽습니다.

## 읽는 법

- 코드 위의 **배지**를 먼저 보세요. `mock` 은 가짜 모델로 확인한 코드라서, 실제 서버 응답은 직접 확인해야 합니다.
- 표시된 "예시 출력"은 직접 만든 가짜 출력입니다. 실제 결과와 다를 수 있습니다.
- 가격·한도·모델 이름은 자주 바뀝니다. 숫자 옆의 `확인일` 을 함께 보세요.
- 모든 코드 블록 오른쪽 위에 **복사** 버튼이 있습니다. 긴 줄은 **줄바꿈** 버튼으로 접어 볼 수 있습니다.
