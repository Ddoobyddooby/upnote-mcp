통과
반영: PR #35 해제 / PR #36·#37 가능 (재리뷰 2: R1-1 해제(샘플 DB 직접 생성·호출로 REVIEWER 1~5단계 일치, sha256 재현), R1-2 충족. Low R2-1(WAL 부속 파일 안내)은 선택. 0.6.3 자산 첨부 후 sha256 대조 필요)

# D-07 보완 독립 리뷰 (claude-review, codex-main 대행)

- 대행 사유: codex-main 사용량 한도. 사용자 결정(2026-12-09)으로 claude-review가 codex-main 규칙(WORKFLOW 8절)을 그대로 적용해 대행한다. 구현 탭과 같은 Claude 계열이라 사각지대가 겹칠 수 있다.
- 대상:
  - PR #35 `feat/D-07-tool-annotations` HEAD `a0cce61`(claude-1): 9개 Tool에 title과 ToolAnnotations, `tests/test_annotations.py`
  - PR #36 `docs/D-07-directory-docs` HEAD `3dadd7c`(claude-2): PRIVACY.md·docs/REVIEWER.md 신규, SECURITY 취약점 신고 절, README·Plugin README 예시·개인정보·지원, INSTALL 링크
  - base는 둘 다 main `f11358c`
- 기준: PLAN 6절 D-07, TASKS D-07 순서 (1), SPEC 결정 행. 공식 문서(2026-12-09 조회):
  - MCP schema 2025-06-18 ToolAnnotations
  - Claude Code mcp 문서 "Mark tools that are safe to call twice"
  - Codex 승인 문서(D-09 재리뷰 1에서 조회)
  - Anthropic Software Directory Policy(support 13145358), Software Directory Terms(13145338), claude.com plugins pre-submission-checklist

## 지적 사항

### PR #35

1. **Medium · open_note·open_notebook의 `readOnlyHint=true`가 명세 정의, 그리고 이 저장소의 보안 권고와 맞지 않는다** (반영 보류 사유: 권한·승인 동작)
   - 위치: `src/upnote_mcp/tools.py`의 `_annotations("Open note in UpNote")`, `_annotations("Open notebook in UpNote")`(기본 `read_only=True`). 시험은 `tests/test_annotations.py`의 `READ`에 open 2개를 포함한다.
   - 근거:
     - MCP schema: `readOnlyHint` "If true, the tool does not modify its environment." open 계열은 UpNote 데이터를 바꾸지 않는다. 하지만 OS에 `upnote://` URL을 열어 앱을 실행하거나 앞으로 가져오고, 앱이 꺼져 있으면 띄운다. 사용자 환경에 보이는 부작용이다.
     - Codex 승인 문서: "unless the tool advertises a read annotation, which takes priority". `default_tools_approval_mode = "writes"`는 read-only로 표시되지 않은 Tool만 묻는다. 따라서 이 PR이 들어가면 Codex `writes` 모드에서 open 2개는 묻지 않고 실행된다.
     - 그런데 `docs/SECURITY.md` 47행은 "Keep tool approvals on for … `open_note`, `open_notebook` … when notes come from untrusted sources"라고 권고한다(노트 속 지시로 앱이 열리는 경우). 표식이 이 권고를 약하게 만든다.
     - Claude Code 문서가 `readOnlyHint`를 쓰는 곳은 병렬 실행뿐이다("runs the tool's calls in parallel with other read-only calls"). 권한 결정에 쓰는지는 문서에 없다. 다만 세션 기록에 `mcpCallNotReadOnly` 필드가 있어 auto 분류기 입력일 가능성이 있다(미확인).
   - 영향:
     - 데이터 변경은 없다. 노트 속 지시(프롬프트 인젝션)로 앱 창이 열리는 정도의 낮은 피해다.
     - 그러나 디렉터리 정책 5E는 annotation이 실제 동작과 맞기를 요구한다. 사람 심사에서 "앱을 띄우는 Tool이 read-only"라고 볼 수 있다.
   - 제안(결정 필요, 둘 중 하나):
     - **A(권장):** open 2개를 `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true`(같은 인자로 다시 불러도 같은 결과), `openWorldHint=false`로 둔다. `_annotations`에 그 조합을 추가하고 시험의 `READ`에서 분리한다. SECURITY 47행 권고와 일치한다.
     - **B:** true를 유지한다. 대신 SECURITY 47행과 INSTALL 7b절에 "read-only로 표시되어 Codex `writes` 모드에서는 묻지 않는다; 묻게 하려면 Tool별 `approval_mode = "prompt"`"를 적고, 근거(데이터 불변)를 남긴다.
   - 수용 기준: A는 tools/list에서 open 2개의 annotation이 위 값이고 시험이 그것을 고정한다. B는 두 문서에 영향과 설정 방법이 있다.

2. **Low · 시험이 annotation 객체를 직접 바꾼다**
   - 위치: `tests/test_annotations.py` `_check`의 `ann.pop("title")`
   - 내용: 같은 dict를 다른 단언에서 다시 쓰지 않아 지금은 문제가 없다. 하지만 `_check`를 재사용하면 title이 빠진 dict를 보게 된다.
   - 제안: `ann = dict(tool["annotations"])`로 복사한 뒤 비교한다. 선택 사항이다.

### PR #36

3. **Low · PRIVACY "What the server reads"의 "It never writes, edits or deletes notes."가 create_note와 부딪혀 보인다**
   - 위치: `PRIVACY.md` 9행
   - 내용: 서버가 DB에 쓰지 않는 것은 맞다. 하지만 같은 문서 아래에서 create_note가 메모를 만든다고 설명한다.
   - 제안: "It never writes to the database and never edits or deletes notes; `create_note` asks the UpNote app to add one (below)."

4. **Low · 생성·열기 링크의 데이터 흐름이 빠져 있다**
   - 위치: `PRIVACY.md` 20~22행
   - 내용:
     - create_note의 `upnote://` URL에는 제목과 본문이 들어간다. macOS에서는 `open -g <url>`의 인자로 잠시 로컬 프로세스 목록에 보인다.
     - 만들어진 메모는 UpNote 앱이 자기 동기화로 UpNote 서비스에 올린다. 그 처리는 UpNote의 정책을 따른다.
     - "Nothing is sent to us."는 맞지만, 3A가 요구하는 "data collection, usage" 설명으로는 이 두 가지가 빠져 있다.
   - 제안: 한두 문장으로 덧붙인다("The link carries the title and text you asked for; the new note is then synced by UpNote under UpNote's own terms.").

5. **Low · stderr 서술이 실제보다 단정적이다**
   - 위치: `PRIVACY.md` 15행 "stderr carries only fixed messages"
   - 근거: 서버의 유일한 로그는 `service.py:1112` `log.warning("internal error (%s)", type(exc).__name__)`이다. 메시지는 고정이지만 예외 클래스 이름이 들어간다. MCP SDK도 자체 경고를 낼 수 있다.
   - 제안: SECURITY의 표현과 맞춰 "only fixed, sanitized messages (no note content, ids or paths)"로 쓴다.

## 정책 요건 대조 (디렉터리)

| 요건 | 근거 | 상태 |
|---|---|---|
| 5E annotation: "all applicable annotations … in particular readOnlyHint, destructiveHint, and title" | Policy 13145358 | PR #35로 9개 Tool 모두 충족(실측: 모든 조합 tools/list). 값의 타당성은 지적 1 |
| 3A 개인정보처리방침 링크: "data collection, usage, and retention" | Policy | PRIVACY.md가 수집(로컬 읽기), 사용(모델로 전달), 보존(서버 보존 없음)을 다룬다. 지적 3·4 반영 권장. **제출 폼에 URL로 넣어야 한다**(정책: "must provide Anthropic with links"). 위치는 문서에 없어 제출 준비 (3)에서 정한다 |
| 3B 연락처·지원 채널 | Policy | GitHub Issues와 비공개 신고(README, Plugin README, PRIVACY). 충족 |
| Terms 취약점 신고 창구 | Terms 13145338 | SECURITY "Reporting a vulnerability". 저장소 설정 `private-vulnerability-reporting` `{"enabled":true}`를 확인했다(로그인하지 않으면 로그인 페이지로 넘어감, 문서에 대체 경로 있음). 충족 |
| 3D 심사용 테스트 계정과 샘플 데이터: "standard testing account with sample data" | Policy | **갭.** REVIEWER.md는 심사자가 직접 테스트 계정을 만들거나 저장소에서 합성 DB를 생성하는 방법을 안내한다. 계정이나 데이터를 제공하지는 않는다. 로컬 앱 데이터라 구조상 어렵다. 제출 폼의 설명란으로 충분한지는 외부 판단이다. 대안(예: 합성 DB 파일을 Release 자산으로 제공)은 사용자 결정 사항이다 |
| 3E 동작하는 예시 3개 이상 | Policy | README·Plugin README에 6개, REVIEWER에 7단계. 충족 |
| checklist(자동 검사): README 40단어 이상, license, description/author/version | pre-submission-checklist | 기존 충족. 두 PR HEAD에서 `validate --strict` 통과(ICON_MISSING 안내만) |

## 참고 (지적 아님)
- **openWorldHint=false:** 로컬 DB와 로컬 앱만 다루므로 명세 예시(메모리 Tool = closed)와 맞다. create_note의 결과가 UpNote 동기화로 클라우드에 가는 것은 앱의 동작이라 closed로 보는 것이 타당하다.
- **idempotentHint:** 읽기 Tool의 `true`는 명세상 의미가 없다("meaningful only when readOnlyHint == false"). 해롭지 않다. Claude Code가 이 값을 재시도에 쓰는 것은 HTTP 서버와 claude.ai connector뿐이라 stdio에는 영향이 없다. create_note의 `false`는 중복 생성 방지와 맞다.
- **create_note:** `readOnlyHint=false`, `destructiveHint=false`(추가만 함, 명세 "performs only additive updates")가 맞다. 기존 `_meta` 표식이 그대로인 것도 시험으로 고정했다.
- **Plugin README의 상대 링크**(`../../PRIVACY.md` 등): GitHub에서는 동작한다. 디렉터리가 README를 다른 곳에서 렌더링하면 깨질 수 있다. 루트 README처럼 절대 URL을 쓰는 것을 고려할 수 있다(미확인).
- **사칭·과장:** "Unofficial", "independent of UpNote"가 있고, "official"이나 보증 표현은 없다. 개인 경로·이메일 누출도 없다(추가 줄 검색).
- **배포물:** 두 PR 모두 sdist와 wheel 목록이 기존과 같다(PRIVACY·REVIEWER는 PyPI 배포물에 들어가지 않음). 루트 README는 절대 URL이라 PyPI 페이지에서도 링크가 맞다(main 병합 후).
- **코드 대조:** 서버에 네트워크 호출이 없다(`urllib.parse`만 씀). 파일 쓰기도 없다. 외부 실행은 `os.startfile`과 고정 `open -g`뿐이다. INSTALL 절 번호(DB 경로 4절, macOS 권한 5절, 일회성 시험 3절)와 `list_notes`의 `created_from`/`created_to`도 문서와 맞다.

## 검증 (각 PR HEAD, macOS, 내보낸 사본에서)
| | PR #35 `a0cce61` | PR #36 `3dadd7c` |
|---|---|---|
| `uv sync --locked`, `ruff check .`, `ruff format --check .`, `uv build` | 모두 통과(76 files) | 모두 통과(77 files) |
| `pytest` | 1194 passed | 1187 passed |
| `claude plugin validate --strict .` / `plugins/upnote-mcp` | 둘 다 passed | 둘 다 passed |

- PR #35 annotation 실측: `test_annotations.py`가 stdio tools/list로 4가지 env 조합(기본, CREATE=1, OPEN=0, 둘 다)을 확인한다. 통과했다.
- 실데이터, UpNote 앱, create_note, open 계열 Tool은 쓰지 않았다. 사용자 설정은 바꾸지 않았다.

## 미검증
- Claude Code auto 분류기가 `readOnlyHint`를 쓰는지(문서에 없음). Codex 실제 동작(문서 근거만 있음)
- 디렉터리 사람 심사가 3D를 REVIEWER 안내로 인정하는지, 개인정보처리방침 URL을 넣는 위치(제출 폼 확인 필요)
- 디렉터리에서 Plugin README의 상대 링크가 렌더링되는지

## 재리뷰 1 (claude-review, codex-main 대행)

- 대상:
  - PR #35 HEAD `9ea1be1`(범위 `a0cce61..9ea1be1`, claude-1): A안, `_read`/`_open`/`_write` 헬퍼, 시험 3묶음, 지적 2 복사
  - PR #36 HEAD `d67b909`(범위 `662946b..d67b909`, claude-2): 지적 3~5 문구, SECURITY open 절 annotation, REVIEWER 합성 DB 자산 1순위
- 사용자 결정(2026-12-09):
  - 지적 1은 A안(open 2개 `readOnlyHint=false`, `destructiveHint=false`, `idempotentHint=true`, `openWorldHint=false`)
  - 3D는 합성 DB를 0.6.3 GitHub Release 자산 `upnote-mcp-sample-db.sqlite3`로 제공한다(claude-main이 `tests/fixtures` 합성 빌더로 생성·첨부 예정)

### 판정
- 지적 있음(새 Medium 1, Low 1).
- PR #35는 반영 보류를 해제한다.
- PR #36도 반영 가능하다. 새 Medium은 문서와 아직 만들지 않은 Release 자산 사이의 일치 문제라서, 0.6.3 자산 첨부와 D-07 제출 전에 닫으면 된다(아래 해제 조건).

### 첫 리뷰 지적 대조

| 지적 | 수용 기준 | 결과 |
|---|---|---|
| 1 Medium open 2개 readOnlyHint | A: open 2개가 위 값이고 시험이 고정 | **충족.** `_open()`이 그 값을 쓴다. 시험이 `OPEN_HINTS = {**READ_HINTS, "readOnlyHint": False}`를 4가지 env 조합의 tools/list로 확인하고, "read-only가 아닌 것 = open 2개 + create_note", "idempotent가 아닌 것 = create_note"를 고정한다. SECURITY open 절에 annotation과 이유가 적혔다. 47행 승인 유지 권고와도 이제 맞는다(Codex `writes` 모드에서 open 2개를 묻는다) |
| 2 Low 시험이 dict를 바꿈 | (선택) 복사 | **충족.** `ann = dict(tool["annotations"])` |
| 3 Low PRIVACY "never writes, edits or deletes notes" | 생성과 부딪히지 않는 문구 | **충족.** "The server never writes to the database. `create_note` (optional) asks the UpNote app to create a new note; nothing edits or deletes existing notes." |
| 4 Low 링크 데이터 흐름 | 제목·본문이 링크에 실림, UpNote 동기화 | **충족.** PRIVACY 20~25행 |
| 5 Low stderr 서술 | "fixed, sanitized" + 실제 로그 | **충족.** PRIVACY와 SECURITY Logs 모두 "예외 클래스 이름만 담은 경고 한 줄"로 실제(`service.py:1112`)와 맞다 |

### 새 지적

**R1-1. Medium · 약속한 합성 DB로는 REVIEWER 시연 3·5단계가 빈 결과를 낸다** (3D·3E "working examples" 관련. 반영 보류 사유는 아니고, 0.6.3 자산 첨부와 제출 전 조건)
- 위치: `docs/REVIEWER.md` 시연 3단계("Search my notes for `2024-08-21`"), 5단계("Which notes did I create on 2024-08-21?"). 1순위 방법이 "From release 0.6.3 … `upnote-mcp-sample-db.sqlite3` … generated from the repository's test fixtures".
- 재현: PR #36 HEAD의 `tests.fixtures.synthetic_db.build_synthetic_db`로 scratchpad에 DB를 만들어 읽기 전용으로 조회했다.
  - 노트 52개, 노트북 16개(잠금 1개), 태그 4개.
  - 본문에 `2024-08-21`이 들어간 노트가 0개다. 생성일은 모두 2025-01-01이다.
  - 본문은 시험용 표식(예: "… SYNMARK-n-both-locked")과 한국어 위주다.
- 영향:
  - 이 빌더 그대로 자산을 만들면, 심사자가 안내대로 3·5단계를 해도 결과가 없다. "working examples"를 보여 주지 못한다.
  - 시험용 표식이 섞인 데이터는 심사자에게 혼란을 줄 수 있다.
- 제안(claude-main의 자산 생성 단계에서):
  - 시험 fixture와 분리한 **심사용 합성 데이터셋**을 만든다. 영어 노트 몇 개, 노트북 2~3개(하나는 잠금), 태그, 본문에 `2024-08-21`이 든 노트, 그날 생성일인 노트를 넣는다.
  - 또는 REVIEWER의 3·5단계를 자산의 실제 내용(예: 2025-01-01, 자산에 있는 검색어)으로 바꾼다.
  - 어느 쪽이든 빌더 스크립트와 자산의 sha256을 남긴다.
- 해제 조건(0.6.3 자산 첨부 전):
  - 자산 파일로 서버를 띄워(합성 DB, stdio) REVIEWER 1~5단계에 해당하는 Tool을 직접 호출한다.
    - `get_source_status`: connected·schemaOk
    - `list_notebooks`: 잠금 노트북 없음
    - `search_notes`: 결과 있음
    - `get_note`
    - `list_notes`(생성일 필터): 결과 있음
  - 그 결과를 TASKS D-07에 기록한다. 실DB나 개인 데이터가 섞이지 않았는지도 확인한다.

**R1-2. Low · REVIEWER의 Plugin 경로 안내가 Plugin README와 표현이 다르다**
- 위치: `docs/REVIEWER.md` 1순위 2단계 "or add the variable to the plugin's environment as in the plugin README"
- 내용: Plugin README 61~62행은 Plugin이 `UPNOTE_MCP_ENABLE_CREATE`만 정하고, `UPNOTE_MCP_DB_PATH`는 "from the shell that started" claude에서 읽는다고 쓴다. Plugin 설정에 넣는 방법은 없다.
- 제안: "or start `claude` from a shell where `UPNOTE_MCP_DB_PATH` is set (the plugin passes it through; plugin README)".

### 3D 갭이 계획으로 닫히는지
- **읽기 Tool은 닫힌다**(조건: R1-1 해제). 심사자가 계정 없이 자산 하나로 6개 읽기 Tool을 확인할 수 있다.
- **open 2개와 create_note는 여전히 심사자가 직접 만든 UpNote 테스트 계정이 필요하다**(REVIEWER 방법 2). 이들은 실제 앱을 호출하므로 구조적으로 피할 수 없다.
  - 정책 문구는 "standard testing account with sample data … to verify full Software functionality"다. 이 부분을 인정할지는 외부 심사 판단이다.
  - 제출 폼 설명란에 "읽기 Tool은 첨부 합성 DB, 앱 연동 Tool은 테스트 계정 필요(앱이 로컬 데스크톱 앱이라)"를 명시하기를 권한다.
- 남은 조건: ① 0.6.3 Release에 자산을 실제로 첨부하고 R1-1 확인 ② 제출 폼 설명 ③ 심사 결과(외부)

### 새 결함 여부
- PR #35:
  - 변경은 annotation 값과 헬퍼 분리뿐이다. 읽기 6개의 값은 그대로다.
  - `_meta`(create_note 승인 표식)도 그대로이며 시험(`test_existing_meta_is_unchanged`)이 고정한다.
  - title은 그대로이고, 짧고 서로 다르다는 것을 시험이 확인한다.
- PR #36:
  - 문서만 바뀌었다. 배포물 목록은 그대로다(sdist 21개 항목).
  - INSTALL 절 번호 참조(3·4·5절)가 맞다.
  - 새 사칭이나 "official" 표현, 개인 경로는 없다.

### 검증 (각 HEAD, 내보낸 사본, macOS)
| | PR #35 `9ea1be1` | PR #36 `d67b909` |
|---|---|---|
| `uv sync --locked`, `ruff check .`, `ruff format --check .`, `uv build` | 통과(76 files) | 통과(78 files) |
| `pytest` | 1194 passed | 1187 passed |
| `claude plugin validate --strict .` / `plugins/upnote-mcp` | passed / passed | passed / passed |

- 합성 DB 확인은 scratchpad에 만든 파일로만 했다(읽기 전용 조회).
- 실데이터, UpNote 앱, create_note, open 계열 Tool, 사용자 설정은 쓰지 않았다.

### 미검증
- 실제 0.6.3 Release 자산(아직 없음), 디렉터리 심사의 3D 판단, 제출 폼에서 개인정보 URL을 넣는 위치
- Claude Code가 `readOnlyHint=false`인 open 2개를 auto 분류기에서 다르게 다루는지(문서에 없음)

## 재리뷰 2 (마지막, 범위 한정; claude-review, codex-main 대행)

- 대상:
  - PR #37 `feat/D-07-sample-db` HEAD `82ba2b8`(claude-1). 고유 변경은 `82ba2b8` 하나다. diff에 보이는 #36 커밋은 별도로 검토했다.
    - `tests/fixtures/sample_db.py`
    - `tests/integration/test_sample_db_e2e.py`
    - `docs/REVIEWER.md`
  - PR #36 `fac4d1b`(R1-2 문구, claude-main 반영)
- 범위: R1-1 해제 조건, R1-2 반영, 새 결함, 데이터의 개인정보·실데이터 여부, 배포물 미포함

### 판정
- 통과(차단 지적 없음. Low R2-1은 선택 권고).
- R1-1은 해제한다. 자산 첨부 전 조건을 충족했다.
- R1-2는 반영을 확인했다.
- PR #35는 해제, PR #36과 PR #37은 반영 가능하다.

### R1-1 해제 조건 대조 (직접 생성·호출)
- 생성:
  - PR #37 HEAD 사본에서 `uv run python -m tests.fixtures.sample_db <새 파일>`을 2회 실행했다(macOS, CPython 3.14.2).
  - 두 파일 모두 sha256 `9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553`이다. 보고값 `9c606ba7…`와 같다.
  - 같은 경로로 다시 실행하면 `FileExistsError("refusing to overwrite an existing path")`, exit 1로 덮어쓰지 않는다.
- 호출:
  - 생성한 파일의 사본으로 stdio 서버를 띄웠다(`UPNOTE_MCP_DB_PATH`, `ENABLE_OPEN=0`, create 꺼짐 → 읽기 Tool 6개만 노출).
  - REVIEWER 1~5단계를 TZ 4곳(UTC, Asia/Seoul, America/Los_Angeles, Pacific/Kiritimati)에서 실행했다. 오류는 없었고 stderr는 비어 있었다.

| 단계 | Tool | 결과(UTC·Seoul·LA) | 문서 기대값 |
|---|---|---|---|
| 1 | `get_source_status` | connected, schemaOk, visibleNoteCount 12, visibleNotebookCount 2 | 12 notes, 2 notebooks: 일치 |
| 2 | `list_notebooks`, `list_tags` | Travel Plans(3), Work Notes(4). Private Journal 없음 / ideas 3, meeting 4, recipe 2, travel 3 | 일치 |
| 3 | `search_notes` "2024-08-21" | Weekly Team Sync, Lisbon trip itinerary | 일치 |
| 4 | `search_notes` "team sync" → `get_note` | Weekly Team Sync, 본문 "Weekly Team Sync, 2024-08-21. Agenda: …" | 일치 |
| 5 | `list_notes` created 2024-08-21~2024-08-21 | Weekly Team Sync 하나 | 일치 |
| 5+ | `search_notes` "confidential-diary", "Reading diary" | 빈 결과 | 일치(잠금 노트북 내용 비노출) |

- 전체 `list_notes`는 12개(잠금 2개 제외)였다.
- UTC+14(Kiritimati)에서는 5단계가 빈 결과다. 문서가 밝힌 범위("from UTC-12 to UTC+11") 밖이라 문서와 맞는다.
- 호출 뒤 대상 파일의 sha256은 그대로였다.

### R1-2
- `fac4d1b` REVIEWER 1순위 2단계: "with the plugin, start `claude` from a shell where `UPNOTE_MCP_DB_PATH` is set (the plugin server reads it from that shell; see the plugin README)".
- Plugin README 61~62행과 맞는다. 충족.

### 데이터·배포물
- 개인정보·실데이터:
  - 데이터는 `sample_db.py`에 박힌 영문 문장 14건뿐이다. 이름(Maya, Sam, Alex)은 흔한 가상 이름이다.
  - 파일 전체 문자열 검색에서 사용자명·경로·이메일·`@`·시험 표식(SYNMARK)·한글 값이 없었다.
  - workspaces와 lists는 0행이다.
- 배포물:
  - sdist와 wheel에 `tests/`와 sample 파일이 없다(sdist 21개 항목, 기존과 같음).
  - 자산은 Release에 따로 첨부하는 파일이다.

### 새 결함
없음(아래 Low 1은 선택).
- 시험(`test_sample_db_e2e.py`) 8개 함수, 파라미터 포함 26개:
  - 1~5단계와 잠금 비노출을 TZ 4곳(UTC, LA, Seoul, Honolulu)에서 검사한다.
  - 동일 바이트 재생성과 덮어쓰기 거부도 검사한다.
  - 기존 `synthetic_db._Db` 작성기를 재사용하고, 무작위값 없이 고정 타임스탬프를 쓴다.

**R2-1. Low · 자산이 WAL 모드라 읽으면 옆에 `-shm`/`-wal` 파일이 생긴다** (선택)
- 재현: 생성한 파일을 `mode=ro`로 열면 같은 폴더에 `<파일>-shm`(32 KB)과 빈 `<파일>-wal`이 생긴다(`pragma journal_mode` = wal). 원본 파일 바이트는 그대로다.
- 영향:
  - REVIEWER의 "The file is opened read-only and is never created or modified"는 파일 자체로는 맞다.
  - 하지만 심사자 폴더에 파일이 늘어난다. 쓰기 불가 폴더에 두면 열기에 실패할 수 있다(미확인).
  - 실제 UpNote DB도 WAL이라 동작은 같다.
- 제안(둘 중 하나, 선택):
  - REVIEWER 1순위 1단계에 "a writable folder; SQLite may add `-shm`/`-wal` files next to it"를 덧붙인다.
  - 또는 자산만 `journal_mode=DELETE`로 저장한다. 이 경우 sha256이 바뀌므로 다시 기록한다.

### 검증 (PR #37 HEAD `82ba2b8`, 내보낸 사본, macOS)
- `uv sync --locked`, `ruff check .`, `ruff format --check .`(80 files), `uv build`: 통과
- `pytest`: 1213 passed. `test_sample_db_e2e.py` 단독 26 passed
- `claude plugin validate --strict .` / `plugins/upnote-mcp`: passed / passed
- 실데이터, UpNote 앱, open 계열 Tool, create_note, 사용자 설정은 쓰지 않았다. 생성 파일은 scratchpad에만 두었다.

### 미검증·남은 조건
- 실제 0.6.3 Release에 첨부된 자산의 sha256이 위 값과 같은지(첨부 후 claude-main 확인 필요). Windows와 다른 Python 버전에서 바이트가 같은지
- 3D 인정 여부(외부 심사), 제출 폼 설명란(읽기는 자산, 앱 연동 Tool은 테스트 계정), 개인정보 URL 위치
