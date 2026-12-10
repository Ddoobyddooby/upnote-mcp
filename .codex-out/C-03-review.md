통과

# C-03 Markdown 생성 확인 독립 QA

**main 반영 보류.** 대상은 PR #50 `5cf6806afc74ebfb0cfbf222bed4da7cb11152ff`(구현 `2314f16`, 보완 `5cf6806`), 기준 `09d1337`이다. SPEC F-10/AC-10와 PLAN의 C-03 본문 확인 규칙을 대조했다.

## 지적

### 1. High · 백슬래시를 먼저 없애 리터럴 내용과 서식 표식을 구분하지 못한다

- 위치 `src/upnote_mcp/create.py:115`–`:119`, `src/upnote_mcp/service.py:958`–`:968`. 요청의 `\# literal`은 Markdown에서 리터럴 `# literal`이다. 새 키는 백슬래시 제거 뒤 앞의 `#`까지 제목 표식으로 지워 `literal`만 남긴다. 인라인 코드 안에 `\# literal`이 들어간 요청도 백슬래시를 잃어, 백슬래시 없는 `# literal`과 같은 키가 된다. [CommonMark 백슬래시 이스케이프](https://spec.commonmark.org/0.31.2/#backslash-escapes)
- 각 사례에서 요청과 제목만 같고 본문은 다른 새 합성 메모를 가짜 앱 실행기가 추가하도록 했다. 이전 서비스는 `unconfirmed`와 ID 없음이었고, 후보는 다른 메모의 ID로 `created`를 반환했다.
- 블록 구문을 인식할 때 이스케이프 여부를 반영하고 코드 스팬 내부를 보존한다. 두 입력에서 실제 변환된 본문만 확인하고, 동명 대조 메모만 보이면 `unconfirmed`가 되는지 검증한다.

### 2. High · 길이만 맞는 백틱과 비문단 뒤의 등호 줄에서 본문 글자를 버린다

- 위치 `src/upnote_mcp/create.py:57`–`:59`, `:93`–`:114`. 한 줄의 삼중 백틱 인라인 코드(내용 `kept`) 다음에 빈 줄과 `rest`가 오면, 여는 줄의 나머지를 검사하지 않아 인라인 코드 줄을 펜스 여는 줄로 버린다. `# Heading` 뒤의 `===`도 앞줄이 ATX 제목인데 `prev_text=true`여서 setext 밑줄로 버린다. 새 후보는 각각 `rest`만 있는 메모와 `Heading\nrest`만 있는 메모를 `created`로 잘못 확인했다. 이전 서비스는 둘 다 `unconfirmed`였다. [CommonMark 코드 펜스](https://spec.commonmark.org/0.31.2/#fenced-code-blocks) · [CommonMark setext 제목](https://spec.commonmark.org/0.31.2/#setext-headings)
- 여는 펜스의 전체 문법을 판별하고 setext는 같은 문단이 열려 있을 때만 제거한다. 경계 판단을 확정할 수 없는 입력에서는 본문 정보를 보존한다. 정상 펜스, 정상 setext, 두 동명 대조를 함께 검증한다.

### 3. High · 펜스 안의 리터럴 링크를 실제 링크처럼 줄여 다른 메모를 확인한다

- 위치 `src/upnote_mcp/create.py:93`–`:105`, `:124`–`:126`. 링크 치환이 펜스 분기 전에 전체 문자열에 적용된다. 합성 txt 코드 블록에 링크 문법을 평문으로 쓰면 내용에는 문법과 주소가 남아야 한다. 새 후보는 코드 펜스 줄까지 지워 링크 표시 글자 하나만 있는 동명 메모를 `created`로 확인했다. 이전 서비스는 `unconfirmed`였다. 일반 Markdown 링크의 주소가 저장 plain text에 없다는 기존 위험 수용과 달리, 이 사례의 주소는 코드의 리터럴 내용이다. [CommonMark 코드 펜스](https://spec.commonmark.org/0.31.2/#fenced-code-blocks)
- 펜스 및 코드 스팬 내부에는 링크·이스케이프 정규화를 적용하지 않는다. 실제 코드 본문과 표시 글자만 같은 다른 메모를 분리해 시스템 수준에서 확인한다.

## 검증과 해제 조건

- 두 커밋의 소스를 같은 환경에 분리해 실제 `NoteService.create_note`를 비교했다. 가짜 앱 실행기가 호출 직후에 다른 본문의 동명 메모 한 건만 추가한 다섯 사례에서 기준은 모두 `unconfirmed`, 후보는 모두 해당 다른 ID로 `created`였다. 실제 UpNote 또는 원본 DB는 사용하지 않았다.
- locked sync·`git diff --check`·Ruff 검사/포맷, 생성 단위 **120개**, 생성 stdio 통합 **15개** 통과. 기존 테스트의 실제 앱 기반 정상 변환 fixture도 이 단위 결과에 포함된다. PR CI는 조회 시 6개 성공·1개 대기였다. 위 다섯 입력의 최신 UpNote 저장 형태를 직접 실측하지는 않았다.
- 다섯 동명 오인 사례가 `unconfirmed`로 돌아가고, 정상 C-03 사례의 `created`·plain 경로·불확실 시 재시도 금지 계약이 유지되는 것이 해제 조건이다.

## 재리뷰 1

**지적 있음 · main 반영 보류 유지.** 대상 PR #50 `59d4cc72b3be3cecf6375b6ad5e3d1bb06edf4bf`, 비교 `5cf6806`. 이전 지적의 다섯 합성 사례를 동일한 가짜 앱 실행기로 재검증했다. 모두 `unconfirmed`, ID 없음으로 복구됐다. 줄을 넘는 코드 스팬에서는 동명 메모를 잘못 확정하는 경로가 남아 있다.

### High · 여러 줄 코드 스팬의 가운데 줄을 일반 Markdown으로 정규화한다

- 위치 `src/upnote_mcp/create.py:101`–`:133`, `:158`–`:183`. 닫는 백틱이 같은 줄에 없으면 그 줄은 보존하지만, 뒤따르는 줄에 코드 상태를 전달하지 않는다. 닫히기 전의 백슬래시는 이스케이프로 처리되고 가로줄 모양의 코드도 가로줄로 제거될 수 있다. 코드 스팬 내부의 줄바꿈은 공백으로 바뀌며 다른 문자는 리터럴이다. [CommonMark 코드 스팬](https://spec.commonmark.org/0.31.2/#code-spans)
- 한 백틱으로 연 뒤 `alpha`, 줄바꿈, `\# literal`, 줄바꿈, `omega` 순서로 작성하고 마지막을 백틱으로 닫았다. 가짜 앱 실행기가 새 동명 메모 한 건에 백슬래시 없는 `alpha # literal omega`만 저장하면 후보는 그 ID로 `created`를 반환했다. `09d1337` 및 `5cf6806`의 키는 이 대조 메모와 모두 달랐다. 같은 구조에서 가운데 줄이 `---`인 요청도 `alpha omega`만 가진 메모를 `created`로 잘못 확인했다.
- 코드 스팬 범위를 줄 단위 처리 전에 결정하거나, 줄을 넘는 상태가 불명확하면 해당 요청의 정규화를 보수적으로 제한한다. 위 두 동명 대조는 `unconfirmed`이고, 기존 다섯 사례 및 정상 형식은 계속 통과해야 한다.

`git diff --check`, locked sync, Ruff 검사·포맷, 생성 관련 단위/stdio **149개**를 직접 확인했다. 새 사례는 가짜 앱과 합성 데이터로 실행했으며 실제 UpNote 저장 형태는 확인 필요다.

## 재리뷰 2

**지적 있음 · main 반영 보류 유지.** 대상 PR #50 `d0f8bd28f80bdd3c039c5b88da9ae147b7c89390`, 비교 `59d4cc7`. 재리뷰 1의 여러 줄 코드 스팬 두 건과 여러 줄 링크 대조는 `unconfirmed`·ID 없음으로 확인했다. 들여쓴 코드 블록에서는 PR이 추가한 이스케이프 처리로 동명 오인이 발생한다.

- 여러 줄 강조의 첫 줄과 끝 줄을 굵게 표시하고 가운데 줄에 이스케이프된 리터럴 제목 기호를 넣었다. 정상 합성 본문만 추가하면 `created`, 제목 기호가 빠진 동명 본문만 추가하면 `unconfirmed`였다. 강조는 코드처럼 백슬래시를 보존해야 하는 리터럴 구간을 만들지 않는다. 이 범위에서 여러 줄 강조를 별도 예외로 처리할 필요는 관찰되지 않았다. 블록 구조는 인라인 구조보다 먼저 결정된다. [CommonMark 블록과 인라인 우선순위](https://spec.commonmark.org/0.31.2/#precedence)

### High · 들여쓴 코드 블록의 리터럴 백슬래시를 없애 동명 메모를 잘못 확인한다

- 위치 `src/upnote_mcp/create.py:101`–`:133`, `:194`–`:225`. 문서 시작의 공백 네 칸 뒤에 `\# literal`을 적으면 들여쓴 코드 블록이다. 이 경우 백슬래시는 코드 내용이다. 새 로직은 펜스나 닫히지 않은 인라인 구문을 찾지 못하고 일반 인라인 이스케이프 규칙을 적용한다. [CommonMark 들여쓴 코드 블록](https://spec.commonmark.org/0.31.2/#indented-code-blocks)
- 가짜 앱 실행기가 요청 직후 동명 메모 한 건을 추가하도록 했다. 본문이 백슬래시 없는 `# literal`이면 새 후보가 이 ID로 `created`를 반환했다. 반대로 리터럴 백슬래시가 남은 합성 저장 본문을 넣었을 때는 `unconfirmed`였다. 기준 `09d1337`의 키는 앞의 다른 본문과 불일치했고 뒤의 리터럴 본문과 일치했다.
- 들여쓴 코드 본문에 인라인 정규화를 적용하지 않거나, 코드인지 판별하기 어려운 입력은 보수적으로 유지한다. 다른 본문의 동명 메모가 `unconfirmed`가 되고 기존 정상 C-03 사례와 여러 줄 대조가 유지되어야 한다.

`git diff --check`, locked sync, Ruff 검사·포맷, pytest **1,269개**를 직접 확인했다. 실제 UpNote가 이 입력을 저장하는 형태는 확인 필요다. 두 차례 재리뷰를 모두 마쳤다.

## 추가 리뷰 (claude-review 대행)

**지적 있음 · main 반영 보류 유지.**
- 대행 사유: codex-main이 OpenAI 보안 요청 필터에 막혀 진행할 수 없다(2026-12-11). 사용자 결정(2026-12-11)으로 재리뷰 한도 예외인 추가 리뷰 1회이며, 이번 판정이 마지막이다. claude-review는 구현 탭과 같은 Claude 계열이라 사각지대가 겹칠 수 있다.
- 대상: PR #50 `8cc1998`, 비교 `d0f8bd2`. 변경은 `create.py`의 `_indented()`다. 펜스 밖에 탭 또는 공백 4칸으로 시작하는 비공백 줄이 있으면 본문 전체를 원문 그대로 키로 쓴다.
- 결과:
  - 재리뷰 2의 재현(문서 시작의 공백 4칸 + `\# literal`)은 해소됐다. 백슬래시 없는 동명 메모 → `unconfirmed`, 리터럴 백슬래시 본문 → `created`.
  - 같은 종류의 들여쓴 코드가 줄 첫 글자가 아닌 곳에서 시작하면 여전히 잘못 확인한다. 아래 High.

### High · 인용·목록 표식 뒤의 들여쓴 코드, 공백+탭 들여쓰기에서 리터럴 백슬래시를 없애 동명 메모를 잘못 확인한다

- 위치: `src/upnote_mcp/create.py:166`–`:185`(`_indented`, `_crosses_lines`), `:208`–`:225`(`_BLOCK_MARK` 제거 뒤 `_inline`)
- 원인:
  - `_indented`는 줄이 `\t` 또는 공백 4칸으로 **시작**할 때만 참이다.
  - CommonMark에서 들여쓴 코드 블록은 컨테이너 표식 뒤에서도 열린다(`>` 뒤 공백 4칸 이상, 목록 표식 뒤 공백 5칸 이상).
  - 탭은 열 4로 계산되므로 공백 1~3칸 + 탭도 들여쓴 코드다. [CommonMark 탭](https://spec.commonmark.org/0.31.2/#tabs) · [들여쓴 코드 블록](https://spec.commonmark.org/0.31.2/#indented-code-blocks)
  - 이 줄들은 `_BLOCK_MARK`가 표식과 공백을 지운 뒤 `_inline`이 `\#`의 백슬래시를 없앤다.
- 파서 확인: markdown-it-py(commonmark 프리셋)로 7개 입력이 모두 `<pre><code>\# literal`(백슬래시 리터럴)로 렌더링되는 것을 확인했다.
  - `>     \# literal`, `-     \# literal`, `1.     \# literal`
  - ` \t\# literal`, `  \t\# literal`, `   \t\# literal`
  - `> a\n>\n>     \* item`
- 재현(합성): 시험의 `FakeSource`·`_app_storing`과 실제 `NoteService.create_note`를 썼다. 가짜 앱 실행기가 요청 직후 동명 메모 한 건만 추가한다.

| 요청 | 다른 본문(백슬래시 없음) | `8cc1998` | `d0f8bd2` | 기준 `09d1337` 키 |
|---|---|---|---|---|
| `>     \# literal` | `# literal` | **created**(다른 ID) | created | 불일치 → 안전 |
| `-     \# literal` | `# literal` | **created** | created | 불일치 |
| `1.     \# literal` | `# literal` | **created** | created | 불일치 |
| 공백 1~3칸 + 탭 + `\# literal` | `# literal` | **created**(3건) | created | 불일치 |
| `> a\n>\n>     \* item` | `a\n* item` | **created** | created | 불일치 |
| (대조) `    \# literal` | `# literal` | unconfirmed | created | 불일치 |

  - 모든 사례에서 리터럴 백슬래시가 남은 본문(CommonMark 렌더링과 같은 형태)은 HEAD에서 `unconfirmed`였다.
  - 기준 `09d1337`은 7건 모두 다른 본문과는 불일치하고 리터럴 본문과는 일치했다. 이 PR이 만든 회귀다.
- 제안:
  - 들여쓰기를 줄 시작이 아니라 **컨테이너 표식(`>`, 목록 표식)을 벗긴 뒤의 열 수(탭 = 다음 4의 배수)**로 판정한다.
  - 또는 더 보수적으로, 펜스 밖 줄의 선행 영역(`^(?:[ \t]*(?:>|[-*+]|\d+[.)]))*[ \t]*`)에 탭이 있거나 공백 4칸 이상이 이어지면 본문 전체를 원문 그대로 둔다.
- 해제 조건:
  - 위 7개 요청이 다른 본문의 동명 메모에 `unconfirmed`·ID 없음을 반환한다.
  - 기존 `_OTHER_BODY_CASES`와 정상 C-03 `created` 사례가 계속 통과한다.
  - 이 7개를 `_OTHER_BODY_CASES`에 추가한다.

### 참고 (지적 아님)
- `8cc1998`부터 공백 4칸·탭으로 중첩한 목록(`- a\n    - b`, `1. a\n    1. b`, `- a\n\t- b`)은 본문 전체가 원문 키가 된다.
  - 저장 본문이 `a\nb` 형태라면 `unconfirmed`가 된다(`d0f8bd2`에서는 `created`). 공백 2칸 중첩은 영향이 없다.
  - 안전한 쪽(잘못된 `created` 아님)이지만 정상 메모의 확인률이 낮아진다. 위 제안처럼 열 단위로 판정하면 목록 중첩과 들여쓴 코드를 구분할 수 있다.
  - 실제 UpNote 저장 형태는 미검증이다.

### 검증
- `8cc1998` 내보낸 사본(macOS, CPython 3.14.2): `uv sync --locked`, `ruff check .`, `ruff format --check .`(82 files), pytest **1,273 passed**, `uv build` 통과
- 비교용 `d0f8bd2`, `09d1337`은 같은 방식으로 별도 사본을 만들었다.
- 실제 UpNote 앱·DB, create_note 실호출, 사용자 설정은 쓰지 않았다(합성 입력과 가짜 앱 실행기만).
- 미검증: 위 입력을 실제 UpNote가 어떻게 저장하는지, PR CI 상태

## 지적 해소 확인 (claude-review 대행)

**지적 있음 · main 반영 보류 유지.**
- 사용자 결정(2026-12-11): 추가 리뷰 지적의 해소 여부만 확인한다(전체 재리뷰 아님).
- 대상: PR #50 `74e8bf5`, 비교 `8cc1998`. 변경은 `_indented`다. 펜스 밖 어느 줄이든 탭 또는 연속 공백 4칸이 있으면 본문 전체를 원문 그대로 키로 쓴다.
- 결과: 추가 리뷰 High의 해제 조건은 충족했다. 다만 요청받은 같은 계열 우회 점검에서 줄 구분 문자 경로가 남았다.

### 추가 리뷰 High 해제 조건 대조
- 지적한 7개 입력이 다른 본문(백슬래시 없음)의 동명 메모에 모두 `unconfirmed`·ID 없음을 반환한다. 시험에도 들어갔다. **충족.**
  - `>     \# literal`, `-     \# literal`, `1.     \# literal`
  - 공백 1~3칸 + 탭 3건
  - `> a\n>\n>     \* item`
- 정상 확인 경로:
  - BODY_1/BODY_2는 `created`다(`test_c03_bodies_are_reported_created`와 직접 호출).
  - 공백+탭 3건의 리터럴 본문은 `created`다. 표식 뒤 코드 4건의 리터럴 본문은 `unconfirmed`(원문 키, 안전 쪽)다.
- 우회 후보 점검:
  - NBSP·전각 공백 들여쓰기(` `×4, `　`×2 + `\# literal`): CommonMark에서 들여쓰기가 아니라 문단이며 이스케이프가 적용된다(markdown-it-py `<p># literal</p>`). 키 `# literal`은 올바른 변환과 같다. 오인 아님.
  - CR 줄바꿈(`a\r    \# literal`): CommonMark에서도 줄 끝이다. 연속 공백 4칸이 있어 원문을 유지한다. `unconfirmed`, 안전.

### High · CommonMark가 줄 끝으로 보지 않는 문자에서 줄을 나눠 다른 메모를 확인한다
- 위치: `src/upnote_mcp/create.py`의 `body_key`(`_breaks_to_space(text).splitlines()`), `_breaks_to_space`(`text.splitlines()`)
- 원인: `str.splitlines()`는 `\n`, `\r` 외에도 줄 구분으로 자른다.
  - 자르는 문자: `\x0b`, `\x0c`(form feed), `\x1c`–`\x1e`, `\x85`, ` `, ` `
  - CommonMark의 줄 끝은 `\n`, `\r`, `\r\n`뿐이다. [CommonMark 줄](https://spec.commonmark.org/0.31.2/#line-ending)
  - 그래서 같은 줄의 뒷부분이 새 줄로 판정되어 펜스 닫힘·setext 밑줄·블록 표식으로 처리된다.
- 재현(합성, 가짜 앱 실행기):

| 요청 | CommonMark 렌더링(markdown-it-py·commonmark.py) | 다른 본문 | `74e8bf5` | 기준 `09d1337` |
|---|---|---|---|---|
| ```` ```\nA ```\n\# x\n``` ```` | 코드 `A ```\n\# x`(백슬래시 리터럴) | `A\n# x` | **created**(다른 ID) | 불일치(안전) |
| 같은 구조, `\x0c` 또는 `\x85` | 같음 | `A\n# x` | **created** | 불일치 |
| `a ---` | 문단 `a ---` | `a` | **created** | 불일치 |
| `a # b` | 문단 `a # b` | `a\nb` | created | **일치(기존 main에도 있음)** |

  - 위 펜스 사례에서 리터럴 백슬래시가 남은 본문은 HEAD에서 `unconfirmed`였다.
  - 펜스와 setext 사례는 이 PR(이스케이프·펜스 처리)에서 생겼다. `8cc1998`과 `d0f8bd2`도 같다. 블록 표식 사례는 기준 커밋에도 있다.
- 영향: 요청 본문에 form feed(PDF에서 복사한 텍스트)나 U+2028/U+0085가 들어갈 때만 생긴다. 드물지만 결과는 기존 High와 같은 잘못된 `created`다.
  - UpNote의 Markdown 파서가 이 문자들을 어떻게 다루는지는 미검증이다. 그래서 어느 쪽으로든 단정할 수 없는 입력이다.
- 제안(최소): 본문에 `\x0b\x0c\x1c\x1d\x1e\x85  ` 중 하나라도 있으면 본문 전체를 원문 그대로 키로 쓴다. 기존 원문 유지 경로와 같은 안전 쪽이다.
  - 또는 줄 나누기를 `re.split(r"\r\n|\r|\n", …)`로 바꾸고 위 문자를 원문 유지 조건에 넣는다.
- 해제 조건:
  - 위 4개 요청(펜스 3종, setext, 블록 표식)이 다른 본문의 동명 메모에 `unconfirmed`·ID 없음을 반환한다.
  - BODY_1/BODY_2와 기존 `_OTHER_BODY_CASES`가 유지된다.

### 검증
- `74e8bf5` 내보낸 사본(macOS, CPython 3.14.2): `uv sync --locked`, `ruff check .`, `ruff format --check .`(82 files), pytest **1,280 passed**, `uv build` 통과
- PR CI는 6개 성공, macOS py3.12 1개 대기(조회 시점)
- 합성 입력만 사용했다. 실제 UpNote 앱·DB, create_note 실호출, 사용자 설정은 쓰지 않았다.

## 지적 해소 확인 2 (claude-review 대행)

**통과 · main 반영 보류 해제** (조건: PR CI 7/7 성공 확인).
- 대상: PR #50 `7f5b994`(claude-2), 비교 `74e8bf5`. 전체 재리뷰가 아니라 해소 확인이다.
- 변경:
  - 줄 분리를 `\r\n`, `\r`, `\n`만으로 하도록 바꿨다(`_split_lines`, `_breaks_to_space`와 `body_key` 모두).
  - `\x0b \x0c \x1c-\x1e \x85 U+2028 U+2029`가 하나라도 있으면 본문 전체를 원문 키로 쓴다.

### 해제 조건 대조
- 지적한 4개 요청이 다른 본문의 동명 메모에 대해 모두 `unconfirmed`다(직접 호출, 가짜 앱 실행기). **충족.**
  - 펜스 3종: ```` ```\nA\u2028```\n\# x\n``` ````, 그리고 `\x0c`, `\x85` 변형
  - setext: `a\u2028---`
  - 블록 표식: `a\u2028# b`
- 시험(`_OTHER_BODY_CASES`)의 펜스 3건은 리뷰의 재현과 같은 입력이다. "A + 구분 문자 + 펜스"가 CommonMark에서는 펜스 닫힘이 아니라는 의도와 같다.
- setext는 시험에 `a\x0b---`로 들어갔다. 리뷰의 `a\u2028---`와 `a\x0c---`는 직접 호출로 `unconfirmed`를 확인했다.
- 추가 대조도 모두 `unconfirmed`였다: `a\u2029# b`, `a\x1e===`, 앞선 7개 들여쓴 코드 입력.
- 정상 경로:
  - BODY_1/BODY_2는 `created`다.
  - CRLF 정상 setext(`a\r\n---\r\nb` → 저장 `a\nb`)도 `created`다. markdown-it-py에서 `<h2>a</h2><p>b</p>`로 렌더링되므로 올바른 확인이다.

### 같은 계열 잔여 경로 (이 PR이 만든 것 아님, 별도 추적 권장)
- **pre_existing · 블록 표식 뒤의 NBSP·전각 공백을 공백으로 본다**
  - 위치: `create.py`의 `_BLOCK_MARK`(`^\s*(?:#+|…|[-*+]|\d+[.)]…)(?:\s+|$)`)
  - 원인: CommonMark의 ATX 제목과 목록 표식 뒤에는 공백이나 탭이 와야 한다. `#\u00a0title`, `-\u00a0item`, `1.\u00a0item`, `##\u3000t`는 문단이다(markdown-it-py `<p>#\xa0title</p>` 등). 그런데 Python `\s`가 NBSP와 전각 공백을 포함해 표식을 지운다.
  - 결과: 다른 본문(`title`, `item`, `t`)의 동명 메모를 `created`로 확인한다.
  - 기준 `09d1337`에서도 같은 키가 일치하므로 이미 main에 있는 경로다. 이 PR의 반영 보류 사유가 아니다.
  - 실제 UpNote 파서가 NBSP 뒤 표식을 어떻게 다루는지는 미검증이다.
  - 제안: `_BLOCK_MARK`의 `\s`를 `[ \t]`로 바꾼다. 또는 줄의 표식 영역에 비ASCII 공백이 있으면 원문을 유지한다. 위 4개를 `_OTHER_BODY_CASES`에 추가한다.

### 검증
- `7f5b994` 내보낸 사본(macOS, CPython 3.14.2): `ruff check .`, `ruff format --check .`(82 files), pytest **1,284 passed**, `uv build` 통과
- PR CI는 조회 시 2개 성공, 5개 대기다. 병합 전 7/7을 확인해야 한다.
- 합성 입력만 사용했다. 실제 UpNote 앱·DB, create_note 실호출, 사용자 설정은 쓰지 않았다.
