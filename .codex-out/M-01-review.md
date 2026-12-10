통과

# M-01 Markdown 읽기 독립 QA

**main 반영 보류.** 대상은 PR #49 `b61c2532b8d5d1c7e6ac38230c53bf2ac3a1bb6e`, 기준은 `09d1337`. SPEC F-15/AC-15, PLAN §3.15, TASKS M-01을 대조했다.

## 지적

### 1. High · 평문 느낌표와 일반 링크가 합쳐져 Markdown 이미지가 생성된다

- 위치 `src/upnote_mcp/markdown.py:175`, `:409`–`:417`, `:598`–`:602`. 합성 메모에서 평문 느낌표 바로 다음에 일반 HTTPS 링크를 두고 MCP에서 Markdown을 읽으면 링크가 이미지 문법으로 바뀐다. 반환 결과를 Markdown으로 렌더링하는 클라이언트는 이미지로 해석할 수 있다. 확인에는 예약 도메인만 사용했고 원격 리소스는 요청하지 않았다. [CommonMark 이미지 문법](https://spec.commonmark.org/0.31.2/#images)
- 평문과 생성된 인라인 토큰을 합칠 때 Markdown 이스케이프를 적용한다. 이스케이프된 평문 느낌표와 일반 링크로 유지되며 이미지 URI가 새로 만들어지지 않는지 검증한다.

### 2. High · 정상 CSS 주석이 붙은 display:none 요소의 내용이 반환된다

- 위치 `src/upnote_mcp/markdown.py:151`–`:154`, `:469`–`:487`. MCP 호출의 합성 메모에서 `display: none` 선언 뒤에 CSS 주석이 붙은 span의 숨김 텍스트가 결과에 포함됐고 `lossy`도 비어 있었다. 일반 `display:none` 및 hidden 속성을 검사하는 기존 테스트는 이 경우를 다루지 않는다. [CSS 주석 토큰 처리](https://www.w3.org/TR/css-syntax-3/#consume-comments)
- 표시 여부를 판정할 때 CSS 주석을 포함한 정상 선언을 인식하고 테스트한다. 동일 조건을 일반 서브트리와 코드 블록 텍스트 추출에서 적용한다. 실제 UpNote가 이 형태를 저장하는지는 확인 필요다.

### 3. Medium · 문단 정리 중 허용된 링크의 주소가 바뀐다

- 위치 `src/upnote_mcp/markdown.py:198`–`:205`, `:598`–`:602`. 합성 일반 링크의 HTTPS 경로 끝에 물결표 4개를 넣었다. MCP 반환 Markdown은 그 4개를 제거했다. 포맷 구분 표시를 정리하는 치환이 완성된 링크 주소에까지 작용한다.
- 정리 대상은 실제 강조 토큰으로 제한하고 허용 목록을 통과한 주소의 의미를 유지한다. 링크를 포함한 문단·표에 리터럴 물결표와 별표 대조를 추가한다.

### 4. Medium · 많은 인라인 조각의 누적 문자열 복사가 입력 크기보다 빠르게 증가한다

- 위치 `src/upnote_mcp/markdown.py:409`–`:417`. 짧은 span이 연속될 때 기존 문자열 전체에 다음 조각을 붙인다. 1·2·4·8만 span(HTML 약 0.23·0.46·0.92·1.84M자), 로컬 중앙값 0.087·0.183·0.449·1.206초(각 3회). 입력 8배에서 시간 약 13.9배였다. 측정은 서버 왕복을 제외했다.
- 조각을 모아 한 번 결합하고 깊이·출력 상한을 조립 중에도 유지한다. 동일 규모에서 스케일링을 재측정한다.

### 5. Low · Markdown 응답의 lossy가 도구 출력 스키마에 선언되지 않았다

- 위치 `src/upnote_mcp/tools.py:132`–`:139`, `src/upnote_mcp/models.py:67`–`:78`. 실제 `tools/list`의 `get_note.outputSchema`에는 `lossy` 속성이 없고 Markdown `structuredContent`에는 있다. 스키마가 추가 속성을 허용해 설치된 JSON Schema 2020-12 검증은 성공했다. 스키마에서 필드를 생성하는 클라이언트에 `lossy` 계약이 보이는지는 미확인이다.
- plain의 기존 응답 키를 유지하면서 스키마에서 Markdown의 `lossy`를 발견할 수 있는지 출력 검증을 추가한다.

## 직접 검증과 한계

- 같은 합성 DB에서 기준 커밋의 stdio와 후보의 `format` 생략·명시 plain 응답 텍스트를 바이트로 대조했다. 세 결과가 동일했다. 소스상 plain 조회는 HTML SELECT를 호출하지 않는다. Markdown 5개 조각의 offset·길이·동일 토큰과 plain 토큰을 사용했을 때의 `note_changed`를 직접 확인했다.
- HTML 읽기 및 내부 링크 주소는 저장소 가시성 집합을 거친다. 전체 스위트에서 잠금·스페이스·미존재·부적합 주소·이미지·첨부 변환·고정 변환 오류와 분할/64KiB 검증이 통과했다. 직접 확인에는 합성 DB만 사용했다.
- `git diff --check`, locked sync, Ruff 검사·포맷, pytest **1,406개**, `uv build`, wheel/sdist의 `twine check --strict` 통과. 조회 시 PR CI는 6개 성공, 1개 실행 중이었다. 실제 앱 재생성 및 Windows는 이 리뷰에서 확인하지 않았다.

## 재리뷰 1

**지적 있음 · main 반영 보류 유지.** 대상 PR #49 `259df38c6c4ec0a09b0d189ec8077b6d6e6f53b1`, 비교 `b61c253`. 기존 재현 사례는 수정됐다. 숨김 스타일의 표준 CSS 이스케이프가 처리되지 않는 경로가 남아 있다.

- 기존 1·3은 해소됐다. 동일한 MCP 합성 사례에서 평문 느낌표가 이스케이프되고 링크는 일반 링크로 유지됐다. 허용된 HTTPS 주소 끝의 물결표 4개도 보존됐다.
- 기존 2의 CSS 주석 사례에서는 합성 비공개 문구가 빠지고 `lossy`에 `unknown`이 표시됐다. 아래의 CSS 이스케이프와 코드 블록 추출 사례는 남아 있다.
- 기존 4의 인라인 span 합성 입력은 1·2·4·8만 조각에서 중앙값 0.074·0.142·0.284·0.570초(각 3회)였다. 입력 8배에 약 7.7배로 증가했고, 8만 조각에서 이전 1.206초보다 줄었다. 로컬 변환 구간 측정이다.
- 기존 5는 해소됐다. 실제 `tools/list`의 출력 스키마에 선택적 `lossy`가 선언됐고 plain·Markdown 모두 JSON Schema 검증을 통과했다. 기준 `09d1337`의 stdio 출력과 후보의 생략·명시 plain 응답을 대조해 바이트 일치를 확인했다.

### High · 유효한 CSS 이스케이프로 표시한 숨김 선언을 놓친다

- 위치 `src/upnote_mcp/markdown.py:531`–`:558`. CSS 식별자의 16진수 이스케이프가 디코딩되기 전에 원문에서 `none` 또는 `hidden` 등의 문자열을 찾으며, 후속 분기도 역슬래시만 제거한다. 일반 표시 금지 속성의 값에 CSS 표준 16진수 이스케이프를 사용한 합성 span에서, 표준 해석은 `display: none`이지만 실제 MCP 응답에는 숨김 합성 문구가 그대로 나타났고 `lossy=[]`였다. [CSS 식별자 이스케이프](https://www.w3.org/TR/css-syntax-3/#escaping)
- CSS 식별자 이스케이프를 해석한 뒤 숨김 선언을 실제와 같은 의미로 판정하거나, 판정할 수 없는 스타일에서 비노출 쪽으로 처리한다. 기존 CSS 주석 사례와 이스케이프 값·속성명 사례 모두에서 합성 숨김 문구가 빠지는 것이 보류 해제 조건이다. 실제 UpNote가 이 형식을 저장하는지는 확인 필요다.

### Low · 코드 블록 안에서는 hidden 줄바꿈이 남는다

- 위치 `src/upnote_mcp/markdown.py:336`–`:351`. 코드 블록의 두 단어 사이에 숨김 속성이 적용된 줄바꿈 요소를 넣으면 새로운 줄이 반환됐다. 텍스트 추출이 줄바꿈 여부를 숨김 판정보다 먼저 적용한다. 줄바꿈을 추가하기 전에 해당 요소의 숨김 여부를 확인한다.

`git diff --check`, locked sync, Ruff 검사·포맷, pytest **1,449개**, `uv build`, wheel·sdist `twine check --strict`를 직접 확인했다. 원격 CI는 조회 시 완료 전이었다. 합성 DB만 사용했다.

## 재리뷰 2

**지적 있음 · main 반영 보류 유지.** 대상 PR #49 `e24fe2148038b34b6019416e0ee33e8fb4cf6a20`, 비교 `259df38`. 재리뷰 1의 CSS 16진수 이스케이프와 hidden 줄바꿈 재현은 통과했다. 다른 유효한 CSS 입력에서 숨김 판단이 잘못되는 사례 두 건을 확인했다.

### High · CSS 문자열의 주석 모양 문자 사이에 있는 숨김 선언이 통째로 사라진다

- 위치 `src/upnote_mcp/markdown.py:567`–`:588`. style의 사용자 정의 속성 두 개에 각각 인용된 주석 시작·끝 문자를 쓰고 그 사이에 독립적인 `display: none` 선언을 두었다. CSS 규격에 따라 각각 문자열 값이고 실제 숨김 선언도 존재한다. 별도의 CSS 토크나이저로 세 선언을 확인했다. 정규식의 전역 주석 제거는 세 부분을 하나의 주석처럼 지운다. [CSS 문자열 토큰](https://www.w3.org/TR/css-syntax-3/#consume-string-token)
- 합성 DB의 MCP Markdown 응답에 숨겨져야 할 합성 문구가 그대로 남았다. 같은 입력은 초기 `b61c253`에서 숨겨졌고, 주석 처리가 들어간 `259df38` 및 이번 후보에서 나타났다. 실제 주석이 붙은 `display:none` 대조군은 이번 후보에서도 가려졌다.
- 인용 문자열을 구분해 실제 주석만 제거하고, 독립 선언을 판정한다. 양쪽이 따옴표인 사례, 실제 주석 대조 및 기존 16진수 이스케이프에서 모두 숨김 문구가 빠지는 것이 보류 해제 조건이다.

### Medium · 문자열 안의 이스케이프된 세미콜론을 선언 구분자로 취급해 보이는 본문을 소거한다

- 위치 `src/upnote_mcp/markdown.py:524`–`:529`, `:538`–`:570`. 사용자 정의 속성의 인용 문자열에 이스케이프된 세미콜론이 포함된 합성 사례다. 독립 토크나이저는 커스텀 속성 하나만 읽었다. 이번 구현은 style 전체를 먼저 디코딩하고 모든 세미콜론으로 나누면서 문자열 속의 표시 관련 문구를 독립 선언으로 오인했다. `b61c253`·`259df38`의 변환 결과에는 보이는 합성 문구가 있었지만, 이번 MCP 응답에는 문구가 빠지고 `unknown`이 붙었다. [CSS 문자열 및 이스케이프](https://www.w3.org/TR/css-syntax-3/#consume-string-token)
- 주석·선언 구분자는 문자열 밖에서 토큰으로 인식하고 식별자의 이스케이프를 해당 문맥에서 해석한다. 유효한 인용 문자열과 실제 숨김 선언을 각각 넣은 대조에서 값 보존과 비노출을 확인한다.

이전과 같은 합성 MCP 입력에서 CSS 이스케이프 숨김 문구가 빠졌고, 코드 블록의 hidden 줄바꿈도 제거됐다. `git diff --check`, locked sync, Ruff 검사·포맷, pytest **1,482개**, `uv build`, 두 산출물의 `twine check --strict`, PR CI **7/7**을 직접 확인했다. 실제 UpNote 앱·DB는 사용하지 않았다. 두 차례 재리뷰를 모두 마쳤다.

## 추가 리뷰 (claude-review 대행)

**지적 있음 · main 반영 보류 유지.**
- 대행 사유: codex-main이 OpenAI 보안 요청 필터에 막혀 진행할 수 없다(2026-12-11). 사용자 결정(2026-12-11)으로 재리뷰 한도 예외인 추가 리뷰 1회이며, 이번 판정이 마지막이다. claude-review는 구현 탭과 같은 Claude 계열이라 사각지대가 겹칠 수 있다.
- 대상: PR #49 `991f9f7`, 비교 `e24fe21`. CSS 해석(주석 제거·이스케이프 디코딩)을 없애고 `_SIMPLE_STYLE` 문법만 통과시킨다. 문법 밖은 숨김으로 처리한다.
- 재리뷰 2 두 건은 숨김으로 처리돼 비노출 쪽은 해소됐다. 다만 새 문법 정규식에 지수적 역추적이 있다.

### 재리뷰 2 지적과 대조 (합성 HTML, `to_markdown`)

| 사례 | `e24fe21` | `991f9f7` |
|---|---|---|
| 인용된 주석 문자 사이의 `display: none` | 노출, lossy `[]` | **숨김**, `unknown` |
| 문자열 안 이스케이프 세미콜론(보이는 문구) | 노출 | 숨김, `unknown`(아래 Medium) |
| 실제 주석, 16진수 이스케이프, `display:none`, `visibility: hidden !important` | 숨김 | 숨김 |
| 음성: `color: red`, `display: block; color: rgb(1, 2, 3)`, `color: red;` | 노출 | 노출 |

### High · `_SIMPLE_STYLE`이 문법에 맞지 않는 style에서 지수 시간이 걸린다 (변환 중단·회귀)

- 위치: `src/upnote_mcp/markdown.py:151`–`:155`(`_SIMPLE_STYLE`), `:528`–`:540`(`_declarations`의 `fullmatch`)
- 원인:
  - `:[ws]*` 뒤 값 `[a-z0-9 \t\n\r\f#%.,()-]+`가 공백으로 시작할 수 있다. 그래서 콜론 뒤 공백 k칸을 나누는 방법이 k+1가지다.
  - 끝에서 실패하면(따옴표 등) 선언마다 이 분할을 모두 다시 시도한다. (k+1)^선언수다.
- 재현:
  - `"a: x;" * m + "'"`: m = 16, 18, 20, 22에서 0.020, 0.079, 0.321, **1.258초**. 선언 2개마다 약 4배다.
  - 웹에서 붙여 넣은 흔한 모양(`color: rgb(34, 34, 34); font-size: 14px; …` 선언 n개 + `font-family: "Helvetica Neue", Arial`)의 span 하나를 `to_markdown`에 넣었다.
    - n = 16, 18, 20, 22(style 375~455자)에서 0.100, 0.264, 1.214, **4.518초**
    - 추세상 30개면 수십 분이다. span마다 반복된다.
  - 같은 입력을 `e24fe21`은 모두 0.000초에 처리했다(노출, lossy `color`/`font`/`highlight`/`unknown`). 이 커밋이 만든 회귀다.
- 영향:
  - `get_note(format="markdown")`이 그 메모에서 사실상 끝나지 않고 CPU를 점유한다. 변환에 시간 상한이 없다(`service._markdown` → `to_markdown`).
  - MCP 서버를 거친 실측은 하지 않았다. 함수 수준에서 측정했다.
- 제안:
  - 값의 첫 글자를 공백이 아닌 문자로 제한해 분할 모호성을 없앤다.
  - 또는 문법이 `;`를 값에 허용하지 않으므로 `;`로 먼저 나누고 선언마다 짧은 정규식으로 `fullmatch`한다(선형).
  - 원자 그룹이나 소유 수량자(Python 3.11+)도 가능하다.
- 해제 조건:
  - 선언 1,000개 + 끝 따옴표 style이 50 ms 안에 숨김으로 판정된다.
  - 위 웹 붙여넣기 모양 n = 30을 시험으로 고정한다.
  - 재리뷰 2 사례와 음성 대조가 위 표와 같다.

### Medium · 따옴표가 든 흔한 style의 보이는 본문이 Markdown에서 통째로 사라진다 (위험 수용 결정 필요)

- 위치: 같은 `_is_hidden`(`:541`–`:557`). 문법 밖이면 숨김.
- 재현: `font-family: "Helvetica Neue"` 하나만 있는 span의 보이는 문구가 HEAD에서 빠진다(`unknown`). `e24fe21`에서는 노출됐다(`font`).
  - 재리뷰 2 Medium(문자열 안 세미콜론)도 같은 방식으로 숨겨진다. 보이는 본문이 사라지는 증상은 남는다.
- 영향: claude-main 집계로는 메모 571개 중 1개다. 웹에서 붙여 넣은 메모에서는 `font-family`의 따옴표가 흔하다. plain 형식과 `lossy: unknown` 표시는 남는다.
- 제안(둘 중 하나):
  - 사용자 위험 수용으로 기록한다(TASKS·SPEC AC-15의 "보이는 내용" 기준과의 관계 명시).
  - 또는 문법에 `;`·`\`·`/*`가 없는 단순 따옴표 문자열을 허용해 과잉 숨김을 줄인다(위 High 수정과 함께, 선형 유지).

### 검증
- `991f9f7` 내보낸 사본(macOS, CPython 3.14.2): `uv sync --locked`, `ruff check .`, `ruff format --check .`(86 files), pytest **1,508 passed**, `uv build` 통과
- 비교용 `e24fe21`은 별도 사본을 만들었다.
- 합성 HTML만 사용했다. 실제 UpNote 앱·DB, 사용자 설정은 쓰지 않았다.
- 미검증: MCP stdio 경유 시간, 실제 메모 1건의 style 형태와 소요 시간(실DB 미사용), PR CI 상태, twine check

## 지적 해소 확인 (claude-review 대행)

**통과 · 반영 보류 해제(이 리뷰의 판정 범위에서).**
- 사용자 결정(2026-12-11): 추가 리뷰 지적의 해소 여부만 확인한다. 따옴표 값 숨김(Medium)은 사용자 결정 대기라 판정에서 제외했다. 병합 전에 그 결정과 PR CI 완료를 확인해야 한다.
- 대상: PR #49 `7160d02`, 비교 `991f9f7`. `_SIMPLE_STYLE` 전체 정규식을 없앴다. style을 `;`로 나누고 선언마다 속성 `[a-z-]+`와 값 단일 문자 클래스를 `fullmatch`한다. `!important`는 문자열로 처리하고, 실패하면 숨긴다.

### 추가 리뷰 High(지수 역추적) 해제 조건 대조

| 입력 | `991f9f7` | `7160d02` |
|---|---|---|
| `"a: x;" * 1000 + "'"` | (22개에서 1.26초, 지수) | **0.59 ms**, 숨김 |
| `"a:  x;" * 1000 + "'"` | (12개에서 0.13초) | 0.49 ms, 숨김 |
| `"a:" + 공백 10만 + "'"` | — | 0.09 ms |
| `";" * 10만 + "display:none"` | — | 9.4 ms, 숨김 |
| 웹 붙여넣기 모양 30개 + `font-family: "Helvetica Neue"`, `to_markdown` 전체 | 추정 수십 분 | **0.1 ms** |

- 시험이 선언 1,000개를 고정한다(`tests/test_markdown.py` +42줄). **충족.**

### 숨김 판정이 느슨해졌는지
- 차등 비교 20만 건: 숨김 관련 조각(`display`, `none`, `!important`, 따옴표, 주석, 백슬래시, NBSP, 전각 공백, U+2028, `ſ`, Kelvin `K` 등)을 1~9개 이어 붙인 style을 무작위로 만들었다. `991f9f7`, `7160d02`, CSS 기준 파서(tinycss2, display:none·visibility:hidden/collapse 선언 판정)를 비교했다.
  - 이전에는 숨김이었는데 지금은 보이는 경우가 4,612건 있었다. 모두 tinycss2 기준으로도 숨김이 아니다.
    - 예: 빈 조각만 있는 `;`, `;\n`
    - 예: Python `strip()`이 지우는 NBSP·전각 공백·U+2028만 있는 style
  - **tinycss2가 숨김인데 새 코드가 보이게 한 경우는 0건이다.**
- 수동 대조(추가 리뷰 표)와 같은 결과다.
  - 재리뷰 2 두 사례, 실제 주석, 16진수 이스케이프, `display:none`, `visibility: hidden !important`, `display: none ! important`는 숨김이다.
  - `color: red`, `display: block; color: rgb(1, 2, 3)`, `color: red;`는 노출이다.
- 참고: `strip()`은 유니코드 공백도 지운다. 그래서 `display:none\u00a0`처럼 CSS에서는 숨김이 아닌 값도 숨긴다. 과잉 숨김(안전 쪽)이다.

### 검증
- `7160d02` 내보낸 사본(macOS, CPython 3.14.2): `uv sync --locked`, `ruff check .`, `ruff format --check .`(86 files), pytest **1,519 passed**, `uv build` 통과
- PR CI는 6개 성공, macOS py3.12 1개 대기(조회 시점)
- 합성 HTML만 사용했다. 실제 UpNote 앱·DB, 사용자 설정은 쓰지 않았다.
- 미검증: MCP stdio 경유 시간, twine check

## 따옴표 허용 변경 확인 (claude-review 대행)

**통과 · 반영 보류 해제** (조건: PR CI 7/7 성공. 현재 실행은 시간 측정 시험의 불안정으로 1개 실패, 1개 취소. 아래 Low 참고)
- 사용자 결정(2026-12-11)은 "단순 따옴표 허용"이다. 이 반영분만 확인했다(전체 재리뷰 아님).
- 대상: PR #49 `160e146`(claude-1), 비교 `7160d02`.
- 변경:
  - 값은 단순 문자, `"…"`, `'…'`의 반복이다. 따옴표 안에는 영숫자, 공백, `,`, `.`, `-`만 허용한다.
  - `display`나 `visibility` 값에 따옴표가 있으면 숨긴다.
  - `;`로 먼저 나누는 방식은 그대로다.

### 숨김 판정이 느슨해졌는지
- 원리: 허용된 따옴표 문자열에는 `;`, `:`, 따옴표, 백슬래시, 줄바꿈, 주석 문자가 없다. 그래서 `;` 선분리로 나눈 각 조각 안에서 따옴표가 항상 닫힌다. CSS 토크나이저가 보는 선언 경계와 코드의 경계가 어긋날 수 없다.
- 직접 대조: 26개 사례를 새 코드와 tinycss2(CSS 기준: display:none, visibility:hidden/collapse 선언)로 비교했다. **CSS 기준 숨김인데 노출된 경우는 0건이다.**
  - 따옴표 값 뒤의 실제 숨김 선언은 숨김이다: `font-family: "x"; display: none`, `display: none; font-family: "x"`, `--a: "/*"; display: none; --b: "*/"`, `background: url("a"); display: none`.
  - 따옴표로 경계나 속성을 속이는 입력은 모두 숨김이다(CSS 기준 노출, 과잉 숨김이라 안전 쪽): `--a: "x; display: none"`, `font-family: "unclosed; display: none`, `"display": none`, `font-family: "a" display: none`, `font-family: "a\"; …`, 줄바꿈 든 따옴표.
  - `display: "none"`, `visibility: 'hidden'`, `display: inline "x"`처럼 따옴표 든 값도 숨김이다(CSS 기준 노출, 안전 쪽).
  - 노출: `font-family: "a"; display: block`, `background: url(x; display: none)`(CSS도 노출).
- 차등 퍼징 60만 건(따옴표, `url(`, 괄호, 주석, 백슬래시, 중괄호 조각 포함, 시드 2개):
  - 7160d02는 숨김인데 160e146은 노출한 경우가 92건이다. 모두 CSS 기준으로도 노출이다.
  - 160e146이 노출했는데 CSS 기준 숨김인 경우는 **0건**이다.

### 선형 시간과 font-family 노출
- 각 대안이 다른 첫 글자로 시작하고 따옴표 본문에 따옴표가 없어 모호성이 없다. 실측도 선형이다.

| 입력 | 시간 |
|---|---|
| `"` × 20만 | 0.07 ms |
| `"a"` × 10만 | 0.10 ms |
| `font-family:` + `"a b",` × 5만 + `'` | 6.7 ms |
| `'a'"b"` × 5만 + `"` | 8.7 ms |
| `a: x;` × 1000 + `'` | 0.61 ms |

- `font-family: "Helvetica Neue", Arial; color: red` span의 문구가 Markdown에 나온다(lossy `color`, `font`). 사용자 결정대로 반영됐다.

### Low · 시간 측정 시험이 CI와 전체 스위트에서 불안정하다 (반영 전 CI 녹색 필요)
- PR CI(실행 48660293365)는 ubuntu py3.12가 실패했고 macOS py3.14는 취소됐다.
  - 실패 시험은 `test_many_inline_pieces_scale_roughly_linearly`(`(0.646 / 0.055) < 11`, 비율 11.7)이다. 이번 변경과 무관한 기존 확장성 시험이다.
  - 7160d02 실행에서는 macOS py3.12가 취소됐었다.
- 로컬 Python 3.12.16 전체 스위트에서는 `test_hostile_style_shapes_are_judged_in_linear_time[style1]`(`"a:" + "x " * 100000 + "'"`)이 1회 58 ms로 실패했다. 기준은 50 ms다.
  - 같은 입력을 단독으로 재면 3.12에서 약 8.5 ms, 3.14에서 약 7 ms다. 그 파일만 3회 돌리면 모두 통과했다.
  - 코드는 선형이다. 전체 스위트의 GC나 부하가 겹친 측정 노이즈로 판단한다.
- 제안:
  - 절대 시간 기준을 넉넉히 한다(예: 0.5초, 기존 역추적 재현 시험과 같게).
  - 또는 여러 번 재서 최솟값을 쓰거나, 측정 중 `gc.disable()`을 한다.
  - 확장성 비율 시험은 크기를 키우고 비율 기준을 완화한다.
  - 우선은 CI를 다시 실행해 7/7을 확인한다.

### 검증
- `160e146` 내보낸 사본:
  - macOS CPython 3.14.2: `ruff check .`, `ruff format --check .`(86 files), pytest **1,547 passed**, `uv build` 통과
  - CPython 3.12.16: 전체 1회는 위 시간 시험 1건 실패, 나머지 1,546 통과. `tests/test_markdown.py`만 2회는 276 passed.
- 합성 입력만 사용했다. 실제 UpNote 앱·DB, 사용자 설정은 쓰지 않았다.
