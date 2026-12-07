# Legacy Doc to Design Token Extractor (`dtx`)

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-2563eb)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/pytest-64%20passed-16a34a)](tests/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0f172a)](LICENSE)

디자인 시스템 문서가 남아 있지 않은 레거시 HTML·CSS 화면이나 UI 캡처 이미지(`PNG`/`JPEG`)에서 **컬러 팔레트, 타이포그래피 계층, 간격·모서리 반경, 그림자, 인접 색상 명도 대비**를 추출해 `tokens.json`, `DESIGN.md`, AI UI 생성 프롬프트(`stitch-prompt.md`), 그리고 즉시 임포트 가능한 CSS 변수 파일(`tokens.css`, `--css`)로 변환하는 도구입니다.

![Extracted Design Tokens & CSS Variables](assets/token-preview.png)

## 핵심 기능

- **이중 추출 엔진 (`--url` & `--image`)**: 로컬/라이브 HTML+CSS 구문 분석(`tinycss2`)뿐 아니라 화면 스크린샷 픽셀 군집 분석을 통한 주요 색상·텍스트 잉크 높이 추정을 모두 지원합니다.
- **프론트엔드 즉시 이식 (`--css`)**: 추출된 표준 토큰 스키마(`tokens.json`)와 함께 `:root { --dtx-color-primary-1: ... }` 형태의 `tokens.css` 및 한국어 디자인 가이드(`DESIGN.md`)를 한 번에 생성합니다.
- **버전 간 시맨틱 토큰 비교 (`dtx diff`)**: 개편 전후 두 `tokens.json` 간의 색상·타이포그래피·간격 변경 내역을 마크다운 비교표로 출력합니다.

## 파이프라인

```mermaid
flowchart LR
  A["레거시 HTML/CSS (--url) 또는 캡처 (--image)"] --> B["토큰 추출 및 WCAG 명도 대비 계산"]
  B --> C["tokens.json (정규화 스키마)"]
  B --> D["DESIGN.md & stitch-prompt.md"]
  B --> E["tokens.css (--css :root 변수)"]
  C --> F["dtx diff (버전 간 변경점 리포트)"]
```

## 빠른 시작

```bash
pip install -e .

# 1) 로컬 HTML에서 디자인 토큰 3종 + CSS Custom Properties(tokens.css) 추출
python -m dtx extract --url tests/fixtures/index.html -o out/tokens --css

# 2) 화면 캡처 이미지에서 시각 토큰 추출
python -m dtx extract --image samples/capture.png -o out/from_image --css

# 3) 두 버전의 토큰 스냅샷 비교
python -m dtx diff samples/tokens.json out/tokens/tokens.json
```

## 테스트

```bash
pytest
```

## 라이선스

[MIT License](LICENSE)
