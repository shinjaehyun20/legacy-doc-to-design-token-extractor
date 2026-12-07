# Stitch용 디자인 프롬프트

## English

Recreate the supplied legacy interface in Stitch. Use the observed tokens below for their listed roles. Keep the original units and component-specific measurements.
Apply conditional values within their CSS media conditions. Check the original selectors before assigning an accent or semantic state.
The styles were evaluated at a viewport width of 1280 CSS px.

- Primary color candidates — `#234A72` (e.g. `.btn-primary` · `background-color`)
- Neutrals — `#CCCCCC` (e.g. `.btn, input[type="text"]` · `border`), `#FFFFFF` (e.g. `.btn-primary` · `color`, `.masthead` · `color`), `#222222` (e.g. `.btn` · `color`, `body` · `color`), `#444444` (e.g. `[style]` · `color`), `#EEEEEE` (e.g. `.btn` · `background-color`), `#F4F4F4` (e.g. `body` · `background-color`)
- Semantic color candidates — `#267450` (e.g. `.record .status-success` · `color`)
- Accent color candidates — `#14263829` (e.g. `.record` · `box-shadow`), `#234A72` (e.g. `.masthead` · `background-color`)
- Font stacks — `Arial, sans-serif` (e.g. `.btn, input[type="text"]`), `"Malgun Gothic", Arial, sans-serif` (e.g. `body`)
- Type size scale — `12px` (e.g. `.subtitle, small`), `14px` (e.g. `.btn, input[type="text"]`), `16px` (e.g. `body`), `20px` (e.g. `h2`), `28px` (e.g. `h1`)
- Font weights — `700` (e.g. `.record .status-success`, `h1`)
- Line heights — `1.5` (e.g. `body`)
- Spacing scale — `0px`, `4px`, `8px`, `12px`, `16px`, `24px` (observed under `screen and (min-width: 768px)`)
- Corner radii — `3px`, `6px`
- Shadows — `0 2px 4px rgba(20, 38, 56, .16)`
- Breakpoints — `768px` (e.g. `@media screen and (min-width: 768px)`)
- `button` · `height` — `32px` (e.g. `.btn, input[type="text"]`)
- `button` · `padding-bottom` — `4px` (e.g. `.btn`)
- `button` · `padding-left` — `12px` (e.g. `.btn`)
- `button` · `padding-right` — `12px` (e.g. `.btn`)
- `button` · `padding-top` — `4px` (e.g. `.btn`)
- `input` · `height` — `32px` (e.g. `.btn, input[type="text"]`)
- `input` · `padding-bottom` — `4px` (e.g. `input[type="text"]`)
- `input` · `padding-left` — `8px` (e.g. `input[type="text"]`)
- `input` · `padding-right` — `8px` (e.g. `input[type="text"]`)
- `input` · `padding-top` — `4px` (e.g. `input[type="text"]`)
- `input` · `width` — `96px` (e.g. `input[type="text"]`)

Ask for a reference wherever the observations leave a design decision open.

## 한국어

Stitch에서 제공된 레거시 화면을 재현해 주세요. 아래 관측 토큰을 표시된 용도에 맞춰 적용하고, 원래 단위와 컴포넌트별 규격을 유지해 주세요.
조건부 값은 원본 CSS의 미디어 조건에서 적용해 주세요. 강조색이나 상태의 의미를 정할 때는 원래 선택자를 확인해 주세요.
미디어 조건을 평가한 뷰포트 너비는 1280 CSS px입니다.

- 주요 색상 후보 — `#234A72` (관측 예 `.btn-primary` · `background-color`)
- 중립색 — `#CCCCCC` (관측 예 `.btn, input[type="text"]` · `border`), `#FFFFFF` (관측 예 `.btn-primary` · `color`, `.masthead` · `color`), `#222222` (관측 예 `.btn` · `color`, `body` · `color`), `#444444` (관측 예 `[style]` · `color`), `#EEEEEE` (관측 예 `.btn` · `background-color`), `#F4F4F4` (관측 예 `body` · `background-color`)
- 의미색 후보 — `#267450` (관측 예 `.record .status-success` · `color`)
- 강조색 후보 — `#14263829` (관측 예 `.record` · `box-shadow`), `#234A72` (관측 예 `.masthead` · `background-color`)
- 글꼴 목록 — `Arial, sans-serif` (관측 예 `.btn, input[type="text"]`), `"Malgun Gothic", Arial, sans-serif` (관측 예 `body`)
- 크기 계층 — `12px` (관측 예 `.subtitle, small`), `14px` (관측 예 `.btn, input[type="text"]`), `16px` (관측 예 `body`), `20px` (관측 예 `h2`), `28px` (관측 예 `h1`)
- 굵기 — `700` (관측 예 `.record .status-success`, `h1`)
- 줄 높이 — `1.5` (관측 예 `body`)
- 간격 척도 — `0px`, `4px`, `8px`, `12px`, `16px`, `24px` (관측 조건 `screen and (min-width: 768px)`)
- 모서리 반경 — `3px`, `6px`
- 그림자 — `0 2px 4px rgba(20, 38, 56, .16)`
- 분기점 — `768px` (관측 예 `@media screen and (min-width: 768px)`)
- `button` · `height` — `32px` (관측 예 `.btn, input[type="text"]`)
- `button` · `padding-bottom` — `4px` (관측 예 `.btn`)
- `button` · `padding-left` — `12px` (관측 예 `.btn`)
- `button` · `padding-right` — `12px` (관측 예 `.btn`)
- `button` · `padding-top` — `4px` (관측 예 `.btn`)
- `input` · `height` — `32px` (관측 예 `.btn, input[type="text"]`)
- `input` · `padding-bottom` — `4px` (관측 예 `input[type="text"]`)
- `input` · `padding-left` — `8px` (관측 예 `input[type="text"]`)
- `input` · `padding-right` — `8px` (관측 예 `input[type="text"]`)
- `input` · `padding-top` — `4px` (관측 예 `input[type="text"]`)
- `input` · `width` — `96px` (관측 예 `input[type="text"]`)

관측만으로 결정할 수 없는 디자인 값은 원본 자료에서 확인해 주세요.
