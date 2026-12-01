# 디자인 토큰 관측 보고서

입력 `index.html` · 분석 방식 HTML·CSS · 미디어 조건 평가 너비 1280 CSS px

표에는 각 값의 관측 위치를 최대 두 곳까지 표시합니다. 신뢰도는 0~1 범위이며, 여러 관측을 합친 값은 가장 낮은 신뢰도를 표시합니다. 모든 위치와 관측별 빈도는 [tokens.json](tokens.json)에 있습니다.

## 색상

| 항목 | 값 | 빈도 | 신뢰도 | 관측 위치 |
| --- | --- | ---: | ---: | --- |
| 주요 색상 후보 | `#234A72` | 1 | 0.85 | `css/controls.css:18` · `.btn-primary` · `background-color` · 대상 `button.btn.btn-primary` |
| 중립색 | `#CCCCCC` | 12 | 0.85 | `css/controls.css:4` · `.btn, input[type="text"]` · `border` → `border-bottom-color` · 대상 `button.btn`<br>`css/controls.css:4` · `.btn, input[type="text"]` · `border` → `border-left-color` · 대상 `button.btn`<br>외 10곳 |
| 중립색 | `#FFFFFF` | 3 | 0.85 | `css/controls.css:17` · `.btn-primary` · `color` · 대상 `button.btn.btn-primary`<br>`css/legacy.css:11` · `.masthead` · `color` · 대상 `header.masthead`<br>외 1곳 |
| 중립색 | `#222222` | 2 | 0.85 | `css/base.css:6` · `body` · `color` · 대상 `body.archive`<br>`css/controls.css:11` · `.btn` · `color` · 대상 `button.btn` |
| 중립색 | `#444444` | 1 | 0.85 | `index.html:27` · `[style]` · `color` · 대상 `small` |
| 중립색 | `#EEEEEE` | 1 | 0.85 | `css/controls.css:12` · `.btn` · `background-color` · 대상 `button.btn` |
| 중립색 | `#F4F4F4` | 1 | 0.85 | `css/base.css:5` · `body` · `background-color` · 대상 `body.archive` |
| 의미색 후보 | `#267450` | 1 | 0.85 | `css/legacy.css:20` · `.record .status-success` · `color` · 대상 `p.status-success` |
| 강조색 후보 | `#14263829` | 1 | 0.85 | `css/legacy.css:16` · `.record` · `box-shadow` · 대상 `main.record` |
| 강조색 후보 | `#234A72` | 1 | 0.85 | `css/legacy.css:10` · `.masthead` · `background-color` · 대상 `header.masthead` |

## 타이포그래피

| 항목 | 값 | 빈도 | 신뢰도 | 관측 위치 |
| --- | --- | ---: | ---: | --- |
| 글꼴 목록 | `Arial, sans-serif` | 3 | 0.96 | `css/controls.css:2` · `.btn, input[type="text"]` · `font-family` · 대상 `button.btn`<br>`css/controls.css:2` · `.btn, input[type="text"]` · `font-family` · 대상 `button.btn.btn-primary`<br>외 1곳 |
| 글꼴 목록 | `"Malgun Gothic", Arial, sans-serif` | 1 | 0.96 | `css/base.css:2` · `body` · `font-family` · 대상 `body.archive` |
| 크기 계층 | `12px` | 2 | 0.96 | `css/base.css:12` · `.subtitle, small` · `font-size` · 대상 `p.subtitle`<br>`css/base.css:12` · `.subtitle, small` · `font-size` · 대상 `small` |
| 크기 계층 | `14px` | 3 | 0.96 | `css/controls.css:3` · `.btn, input[type="text"]` · `font-size` · 대상 `button.btn`<br>`css/controls.css:3` · `.btn, input[type="text"]` · `font-size` · 대상 `button.btn.btn-primary`<br>외 1곳 |
| 크기 계층 | `16px` | 1 | 0.96 | `css/base.css:3` · `body` · `font-size` · 대상 `body.archive` |
| 크기 계층 | `20px` | 1 | 0.96 | `css/base.css:11` · `h2` · `font-size` · 대상 `h2` |
| 크기 계층 | `28px` | 1 | 0.96 | `css/base.css:10` · `h1` · `font-size` · 대상 `h1` |
| 굵기 | `700` | 3 | 0.96 | `css/base.css:10` · `h1` · `font-weight` · 대상 `h1`<br>`css/base.css:11` · `h2` · `font-weight` · 대상 `h2`<br>외 1곳 |
| 줄 높이 | `1.5` | 1 | 0.96 | `css/base.css:4` · `body` · `line-height` · 대상 `body.archive` |

## 간격과 형태

| 항목 | 값 | 빈도 | 신뢰도 | 관측 위치 |
| --- | --- | ---: | ---: | --- |
| 간격 척도 | `0px` | 17 | 0.96 | `css/base.css:7` · `body` · `margin` → `margin-bottom` · 대상 `body.archive`<br>`css/base.css:7` · `body` · `margin` → `margin-left` · 대상 `body.archive`<br>외 15곳 |
| 간격 척도 | `4px` | 6 | 0.96 | `css/controls.css:13` · `.btn` · `padding` → `padding-bottom` · 대상 `button.btn`<br>`css/controls.css:13` · `.btn` · `padding` → `padding-top` · 대상 `button.btn`<br>외 4곳 |
| 간격 척도 | `8px` | 9 | 0.96 | `css/base.css:11` · `h2` · `margin` → `margin-bottom` · 대상 `h2`<br>`css/controls.css:22` · `input[type="text"]` · `padding` → `padding-left` · 대상 `input#year`<br>외 7곳 |
| 간격 척도 | `12px` | 4 | 0.96 | `css/controls.css:13` · `.btn` · `padding` → `padding-left` · 대상 `button.btn`<br>`css/controls.css:13` · `.btn` · `padding` → `padding-right` · 대상 `button.btn`<br>외 2곳 |
| 간격 척도 | `16px` | 6 | 0.96 | `css/legacy.css:6` · `.masthead, .record` · `margin-bottom` · 대상 `header.masthead` · 원래 값 `15px`<br>`css/legacy.css:6` · `.masthead, .record` · `margin-bottom` · 대상 `main.record` · 원래 값 `15px`<br>외 4곳 |
| 간격 척도 | `24px` | 4 | 0.96 | `css/legacy.css:25` · `.record` · `padding` → `padding-bottom` · 대상 `main.record` · 조건 `screen and (min-width: 768px)`<br>`css/legacy.css:25` · `.record` · `padding` → `padding-left` · 대상 `main.record` · 조건 `screen and (min-width: 768px)`<br>외 2곳 |
| 모서리 반경 | `3px` | 12 | 0.96 | `css/controls.css:5` · `.btn, input[type="text"]` · `border-radius` → `border-bottom-left-radius` · 대상 `button.btn`<br>`css/controls.css:5` · `.btn, input[type="text"]` · `border-radius` → `border-bottom-right-radius` · 대상 `button.btn`<br>외 10곳 |
| 모서리 반경 | `6px` | 4 | 0.96 | `index.html:9` · `.archive .record` · `border-radius` → `border-bottom-left-radius` · 대상 `main.record`<br>`index.html:9` · `.archive .record` · `border-radius` → `border-bottom-right-radius` · 대상 `main.record`<br>외 2곳 |
| 그림자 | `0 2px 4px rgba(20, 38, 56, .16)` | 1 | 0.96 | `css/legacy.css:16` · `.record` · `box-shadow` · 대상 `main.record` |

## 반응형 조건

| 항목 | 값 | 빈도 | 신뢰도 | 관측 위치 |
| --- | --- | ---: | ---: | --- |
| 분기점 | `768px` | 1 | 0.96 | `css/legacy.css:24` · `@media screen and (min-width: 768px)` · `min-width` |

## 컴포넌트 규격

| 항목 | 값 | 빈도 | 신뢰도 | 관측 위치 |
| --- | --- | ---: | ---: | --- |
| `button` · `height` | `32px` | 2 | 0.96 | `css/controls.css:6` · `.btn, input[type="text"]` · `height` · 대상 `button.btn`<br>`css/controls.css:6` · `.btn, input[type="text"]` · `height` · 대상 `button.btn.btn-primary` |
| `button` · `padding-bottom` | `4px` | 2 | 0.96 | `css/controls.css:13` · `.btn` · `padding` → `padding-bottom` · 대상 `button.btn`<br>`css/controls.css:13` · `.btn` · `padding` → `padding-bottom` · 대상 `button.btn.btn-primary` |
| `button` · `padding-left` | `12px` | 2 | 0.96 | `css/controls.css:13` · `.btn` · `padding` → `padding-left` · 대상 `button.btn`<br>`css/controls.css:13` · `.btn` · `padding` → `padding-left` · 대상 `button.btn.btn-primary` |
| `button` · `padding-right` | `12px` | 2 | 0.96 | `css/controls.css:13` · `.btn` · `padding` → `padding-right` · 대상 `button.btn`<br>`css/controls.css:13` · `.btn` · `padding` → `padding-right` · 대상 `button.btn.btn-primary` |
| `button` · `padding-top` | `4px` | 2 | 0.96 | `css/controls.css:13` · `.btn` · `padding` → `padding-top` · 대상 `button.btn`<br>`css/controls.css:13` · `.btn` · `padding` → `padding-top` · 대상 `button.btn.btn-primary` |
| `input` · `height` | `32px` | 1 | 0.96 | `css/controls.css:6` · `.btn, input[type="text"]` · `height` · 대상 `input#year` |
| `input` · `padding-bottom` | `4px` | 1 | 0.96 | `css/controls.css:22` · `input[type="text"]` · `padding` → `padding-bottom` · 대상 `input#year` |
| `input` · `padding-left` | `8px` | 1 | 0.96 | `css/controls.css:22` · `input[type="text"]` · `padding` → `padding-left` · 대상 `input#year` |
| `input` · `padding-right` | `8px` | 1 | 0.96 | `css/controls.css:22` · `input[type="text"]` · `padding` → `padding-right` · 대상 `input#year` |
| `input` · `padding-top` | `4px` | 1 | 0.96 | `css/controls.css:22` · `input[type="text"]` · `padding` → `padding-top` · 대상 `input#year` |
| `input` · `width` | `96px` | 1 | 0.96 | `css/controls.css:23` · `input[type="text"]` · `width` · 대상 `input#year` |

## 사용 규칙과 재현 시 주의점

- 색상과 규격의 빈도는 정적 HTML에서 선언이 적용된 요소와 CSS 속성의 조합을 셉니다. 화면에서 차지하는 면적이나 사용자가 해당 요소를 본 횟수와는 단위가 다릅니다.
- 먼저 관측 위치의 선택자와 요소를 확인하세요. 컴포넌트의 높이·패딩은 해당 요소의 선언값이며, 실제 외곽 크기는 박스 모델과 레이아웃의 영향을 받습니다.
- 분기점은 스타일시트에 적힌 조건입니다. 화면 너비가 달라질 때는 원래 미디어 조건과 상대 단위를 함께 적용하세요.
- 자바스크립트로 바뀌는 상태, 브라우저의 실제 글꼴 선택과 최종 배치는 정적 입력만으로 확인하기 어렵습니다.
- 색상 역할은 분류 후보입니다. 같은 의미나 상태에 색을 배정하기 전에 해당 관측 위치의 문맥을 확인하세요.
- 근접한 간격을 묶은 경우 척도의 대표값을 사용하고, 특정 화면을 그대로 재현할 때는 해당 위치의 원래 관측값을 확인하세요.
