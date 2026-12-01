# legacy-doc-to-design-token-extractor

`dtx`는 레거시 페이지의 HTML·CSS 또는 PNG/JPEG 화면 캡처에서 관측한 디자인 값을 모읍니다. 색 하나, 버튼 높이 하나마다 어디에서 관측했는지 `tokens.json`에서 추적할 수 있습니다. 같은 관측으로 한국어 디자인 명세와 Stitch용 영문·한국어 프롬프트를 생성합니다.

## 설치와 첫 실행

Python 3.10 이상에서 저장소 루트를 기준으로 실행합니다. 의존성을 설치한 뒤에는 로컬 추출과 테스트에 네트워크나 API 키가 필요하지 않습니다.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'

dtx extract --url tests/fixtures/index.html -o out/web
dtx extract --image tests/fixtures/capture.png -o out/image
dtx diff samples/out/tokens.json out/web/tokens.json
pytest -q
```

`--url`에는 로컬 HTML 경로 또는 `file:///.../index.html`을 지정할 수 있습니다. 저장한 HTML과 외부 CSS의 상대 경로를 유지하면 원래 디렉터리 구조에서 스타일시트를 찾습니다. 실제 사이트에 HTTP(S) 요청을 보내려면 `--live`를 명시합니다.

```sh
dtx extract --url https://example.com/ --live --max-stylesheets 8 --viewport-width 1024 -o out/live
dtx diff out/previous/tokens.json out/live/tokens.json
```

`--max-stylesheets N`으로 외부 CSS 수를 제한합니다. 기본값은 12이며, 링크와 중첩된 `@import`가 한도를 공유합니다. 실패한 참조도 시도 횟수에 포함됩니다. 0을 주면 HTML 내부의 스타일만 분석합니다. HTML/CSS 파일 하나의 상한은 8 MiB입니다. `--viewport-width`의 기본값은 1280 CSS px입니다. `diff`는 두 입력의 스키마를 먼저 검증한 뒤 범주와 값별로 추가·삭제·빈도·신뢰도·출처 변화를 표시합니다. 배열 순서만 바뀌면 같은 토큰으로 취급합니다.

## 결과 읽기

| 파일 | 내용 |
| --- | --- |
| [`tokens.json`](samples/out/tokens.json) | 정규화된 값, 사용 빈도, 관측 위치, 신뢰도 |
| [`DESIGN.md`](samples/out/DESIGN.md) | 토큰 표, 사용 규칙, 관측 위치, 재현 시 주의점과 한계 |
| [`stitch-prompt.md`](samples/out/stitch-prompt.md) | 같은 관측값으로 만든 영어·한국어 프롬프트 각 1개 |

`samples/out`은 저장소에 포함한 HTML/CSS fixture를 기본 옵션으로 분석한 결과입니다. 재생성 명령은 `dtx extract --url tests/fixtures/index.html -o samples/out`입니다. CLI 테스트가 세 파일을 다시 생성해 커밋된 내용과 비교합니다.

## 토큰 스키마

스키마 버전은 `1.0`입니다. 최상위 `mode`는 `url` 또는 `image`이고, `input`은 입력 이름입니다. URL 결과에는 분석한 너비 `viewport_width`가 기록됩니다. `warnings`에는 읽지 못한 자료와 구문 복구 등 결과 해석에 필요한 메시지가 담깁니다. 다음 표의 각 값 목록은 관측이 없으면 빈 배열입니다. `component`는 관측한 종류와 속성만 포함합니다. 전체 형식은 [JSON Schema](dtx/tokens.schema.json)에 정의되어 있습니다.

| 경로 | 측정 대상 |
| --- | --- |
| `color.primary`, `color.neutral`, `color.semantic`, `color.accent` | 대표색, 무채색 계열, 상태색, 기타 강조색의 HEX |
| `typography.family`, `typography.size`, `typography.weight`, `typography.line_height` | 글꼴 목록, 크기 계층, 굵기, 줄 높이 |
| `spacing`, `radius`, `shadow`, `breakpoint` | 여백·간격 스케일, 모서리 반경, 그림자, 반응형 분기점 |
| `component.<종류>.<CSS 속성>` | 버튼 등의 높이·패딩 같은 개별 규격 |
| `contrast` | 캡처에서 인접한 색상의 명암 대비율 |

각 항목에는 `value`(문자열), `frequency`(양의 정수), `source`(하나 이상의 근거), `confidence`(0~1)가 있습니다. CSS의 `source`에는 `file`, 1부터 시작하는 `line`, `selector`, `property`가 들어갑니다. 이미지의 `box`는 원본 좌표 `[왼쪽, 위, 오른쪽, 아래]`이며 오른쪽·아래 경계는 포함하지 않습니다. `source[].count`를 합하면 항목의 `frequency`가 됩니다. 신뢰도는 관측 방법의 보수적인 휴리스틱 점수입니다. 병합 시 가장 낮은 점수를 남깁니다.

서로 가까운 같은 부호의 px 여백은 그룹 폭이 1px 이하일 때 묶습니다. 대표값은 그룹에서 가장 자주 관측한 값이며 동률이면 더 작은 값입니다. 0과 다른 단위는 구분하고, 묶인 출처의 `observed_value`에 원래 값을 보존합니다. `font-size`, 컴포넌트 치수 등 기타 스케일에는 이 여백 근사 규칙을 적용하지 않습니다.

## 분석 범위와 한계

### URL 모드

HTML을 파싱한 뒤 CSS 선택자를 문서의 요소에 매칭하고, 우선순위와 소스 순서를 반영해 값을 관측합니다. CSS 색은 불투명하면 `#RRGGBB`, 투명도가 있으면 `#RRGGBBAA`로 보존합니다. 알파 값을 흰색 배경에 임의로 합성하지 않습니다. 사용 빈도는 정적 DOM에서 선언이 적용된 요소와 개별 속성의 조합으로 셉니다. 예를 들어 한 버튼의 `padding: 8px`은 네 방향에서 8px이 관측됩니다. 부모의 글꼴을 상속한 모든 자식에서 같은 선언을 반복 집계하지 않습니다. 색상 역할은 대상 요소의 이름·id·클래스, 실제 참조된 CSS 변수 이름, RGB 채널 차이를 근거로 분류한 후보입니다. 같은 HEX가 서로 다른 맥락의 그룹에 나타날 수 있습니다.

`screen`·`all`과 px 단위 `width`·`min-width`·`max-width` 조건은 지정한 너비에서 평가합니다. 분기점은 DOM에 맞는 선택자를 포함하는 규칙의 조건에서 수집하므로 현재 너비에서 비활성인 조건도 나올 수 있습니다. 예를 들어 `min-width: 48em`은 분기점에 원래 단위로 남기고 해당 블록의 선언 평가는 생략합니다. 구문 오류가 있는 블록은 해석 가능한 형제 선언을 복구하고 복구 근거와 낮춘 신뢰도를 남깁니다. 선택자를 읽을 수 없으면 해당 규칙을 건너뛰고 나머지 CSS·인라인 스타일을 분석합니다.

스크립트가 생성한 DOM, 상호작용 이후의 상태, 브라우저가 계산한 최종 레이아웃이나 폰트 파일 로딩 결과까지 재현하지는 않습니다. 원본 선언의 단위와 `@media` 조건을 확인한 뒤 실제 화면에서 너비와 줄바꿈을 대조하세요.

### 캡처 모드

최대 1,600만 픽셀의 PNG/JPEG를 EXIF 방향에 맞춰 분석합니다. 중간 절단(median cut) 방식으로 최대 12색을 추출하고, 각 대표색에 배정된 불투명 픽셀 수를 집계합니다. 합성 배경이 필요한 반투명 픽셀은 제외합니다. RGB 채널의 최댓값과 최솟값 차이가 24 이하면 중립색으로, 그 밖의 색은 강조색 후보로 기록합니다. 캡처만으로는 브랜드색이나 상태색을 확정하지 않습니다. 색 대비는 실제 가로·세로 경계에서 관측한 두 대표색을 sRGB로 해석해 상대 휘도 비율로 계산합니다. 테두리·아이콘·배경 사이의 경계도 포함될 수 있으므로 본문 텍스트의 접근성 평가는 해당 영역에서 별도로 확인하세요.

글자 크기 계층은 OCR 없이 반복되는 명암 경계로 글줄을 찾아 잉크의 픽셀 높이로 추정합니다. 간격은 가장자리의 지배색이 화면 전체의 가로 또는 세로를 채운 2px 이상의 띠에서 측정합니다. 캡처 배율, 안티앨리어싱, 폰트의 실제 잉크 높이가 CSS `font-size`와의 차이를 만듭니다. 여백 추정에는 글자와 도형 사이의 빈 공간도 함께 나타날 수 있습니다. 한 장의 캡처로 특정할 수 없는 폰트명, CSS 그림자 선언, 반응형 분기점은 빈 값으로 남깁니다.
