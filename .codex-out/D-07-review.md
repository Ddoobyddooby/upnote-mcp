지적 있음
반영: PR #35 보류 (해제 조건: 지적 1에서 open_note·open_notebook의 readOnlyHint를 정하고 반영한 뒤 재리뷰 통과) / PR #36 가능 (Low 지적은 0.6.3 전에 반영 권장)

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
