지적 없음
반영: 해제 (재리뷰 2: 해제 조건 1 충족 확정(대화형 auto·allow 규칙에서 승인 창, 거절 시 미실행), R1-1 되돌림 절차 명시, R1-2~R1-4 반영. 병합 전 PR CI 7개 성공 확인 필요)

# D-09 독립 리뷰 (claude-review, codex-main 대행)

- 대상: PR #31, `feat/D-09-plugin-create`, HEAD `d0f9768`, 범위 `2c358d0..d0f9768`(4커밋, base = origin/main)
- 기준: 사용자 결정(2026-12-09) 자체는 판정하지 않는다. 위험이 문서에 정확히 드러나 있는지, 구현이 결정과 맞는지를 본다.
- 처음 보고(msg_8652d0f3a1c5)는 사용 한도 때문에 부분 리뷰였다. 빠졌던 검증은 같은 HEAD로 마치고 맨 아래 `## 보완 검증`에 적었다. 판정은 바뀌지 않는다. 지적의 근거는 diff, 코드, Claude Code 공식 문서(2026-12-09 조회), 보완 검증의 실측이다.

## 지적 사항

1. **High · "Claude Code가 호출마다 승인을 묻는다"는 기본 설정에서 성립하지 않는다**
   - 위치: `plugins/upnote-mcp/README.md:47`, `docs/INSTALL.md:138`, `docs/SECURITY.md:30-31`, `CHANGELOG.md:21`, `docs/PLAN.md:125`
   - 근거(공식 문서 permission-modes·permissions):
     - 터미널과 VS Code에서 시작하는 세션은 v2.1.283부터 기본 권한 모드가 `auto`다. auto 모드에서는 규칙에 걸리지 않는 Tool 호출을 사람이 아니라 분류기가 검토한다.
     - allow 규칙 `mcp__plugin_upnote-mcp_upnote__*`나 `mcp__plugin_upnote-mcp_upnote`가 있으면 create_note도 묻지 않고 실행된다. `bypassPermissions`에서는 모두 실행된다.
     - 이 PC는 Claude Code 2.1.340이고, 사용자 설정의 기본 모드도 `auto`다(값만 확인).
     - `docs/INSTALL.md:56-57`도 수동 등록에 `mcp__upnote__*` 허용을 안내한다.
   - 영향:
     - 사용자 결정의 전제("호출할 때마다 승인을 묻는다")가 기본 설정에서 성립하지 않는다. 사용자 본인의 설정도 마찬가지다.
     - 노트 본문에 섞인 지시(프롬프트 인젝션)나 모델의 오판으로, 사람이 승인하지 않은 채 create_note가 실행될 수 있다. auto 모드에서는 분류기가 막을 수도 있지만 보장되지는 않는다.
     - 피해 범위: 새 메모 생성으로 한정된다(수정·삭제 없음). 다만 사용자 데이터에 기록이 남고, 그 메모가 이후 조회 때 다시 모델에 들어간다.
   - 제안(제품 결정 필요, 둘 중 하나):
     - **A안(권장): create_note에 `requiresUserInteraction` 표식을 단다.**
       - 방법: `meta={"anthropic/requiresUserInteraction": True}`. MCP SDK `MCPServer.tool()`이 `meta` 인자를 받는다(시그니처 확인).
       - 공식 문서(mcp "Require approval for a specific tool")에 따르면 이 표식이 있으면 acceptEdits·auto·bypassPermissions에서도 호출마다 묻고, "don't ask again"도 없으며, allow 규칙도 건너뛰지 못한다. `-p`와 dontAsk에서는 거부된다.
       - 그러면 문서 문장이 사실이 된다("`-p`/dontAsk에서는 거부됨"만 덧붙이면 된다).
       - 서버 코드가 바뀌므로 CHANGELOG의 "No server code change"를 고치고, tools/list에 `_meta`가 실리는지 테스트를 추가해야 한다.
     - **B안: 코드는 그대로 두고 5곳 문서를 실제 동작으로 고친 뒤, 사용자가 이 전제로 결정을 다시 확인한다.**
       - 고칠 내용: auto 모드에서는 분류기가 검토하고, allow 규칙과 bypass 모드에서는 묻지 않는다는 점.
       - 함께 안내할 것: 항상 묻게 하려면 ask 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`(모든 모드에서 물음), Tool을 없애려면 같은 이름의 deny 규칙(Claude의 Tool 목록에서 빠지고 모든 모드에 적용).
       - 사용자 재확인은 위험 수용에 해당한다(WORKFLOW 8.3).
   - 수용 기준:
     - A안: 테스트로 `_meta["anthropic/requiresUserInteraction"] is True`를 확인하고, 대화형 auto 모드에서 승인 창이 뜨는 것을 확인한다(거절하면 메모가 생성되지 않음).
     - B안: 5곳을 고치고, 사용자 재확인을 TASKS D-09에 기록한다.
   - 반영 보류 사유: 인증·권한·보안. 병합하는 즉시 marketplace(main HEAD) 사용자에게 공개되므로, 병합 전에 해결해야 한다.

2. **Medium · 설치 시점 설명이 여전히 "read-only"다**
   - 위치:
     - `plugins/upnote-mcp/.claude-plugin/plugin.json:4`(description), `:9`(keyword `read-only`)
     - `.claude-plugin/marketplace.json:4`, `:9`
     - `plugins/upnote-mcp/README.md:3`("the same read-only `upnote-mcp` server"), `:52`("## Read-only" 제목)
     - `SPEC.md:39`("기존 Python 패키지와 동일한 읽기 전용 서버")
   - 재현 조건: `plugin list --available`과 `/plugin` 화면은 이 설명을 그대로 보여 준다(D-08 공개 후 재검증에서 확인). 사용자는 메모 생성 기능이 켜진다는 사실을 모른 채 "read-only"를 보고 설치한다.
   - 제안:
     - 설명 예: "Search and read your local UpNote notes, and create new ones (create_note is on in this plugin)…"
     - keyword `read-only`는 빼거나 바꾼다.
     - README의 Read-only 절은 "DB에는 쓰지 않고, 생성은 UpNote 앱이 한다"는 뜻으로 바꾼다.
     - SPEC 39행에 D-09 예외를 적는다(SPEC가 문서 중 최우선이다).
   - 수용 기준: Plugin 전체를 read-only라고 설명하는 메타데이터가 없고, SPEC가 결정과 맞는다.

3. **Medium · 업데이트하면 생성 기능이 켜진다는 사실이 눈에 띄지 않는다**
   - 위치: `CHANGELOG.md:20-21`(Changed의 세 번째 항목), `plugins/upnote-mcp/README.md:23-27`(업데이트 안내)
   - 재현 조건:
     - 0.6.1 사용자가 `plugin update`를 실행해도 "updated from 0.6.1 to 0.6.2 … Restart to apply changes"만 나온다(D-08에서 로컬 사본으로 확인).
     - 0.6.1 때 서버 전체를 허용해 둔 사용자(README:5 "unless you allow the tools yourself")는 업데이트 뒤 create_note도 묻지 않고 실행된다. A안을 쓰면 이 문제는 사라진다.
   - 제안: 0.6.2 항목 맨 위와 Plugin README의 업데이트 문단에 굵은 안내를 넣는다("Plugin 사용자: 업데이트하면 메모 생성이 켜진다" + ask/deny 규칙 안내).
   - 수용 기준: CHANGELOG 0.6.2와 Plugin README에서 첫눈에 보인다.

4. **Low · "Plugin 안에서 끌 수 없으니 제거 후 직접 등록하라"는 안내가 지나치게 무겁다**
   - 위치: `plugins/upnote-mcp/README.md:48-50`, `docs/INSTALL.md:139-141`, `CHANGELOG.md:21`
   - 근거(permissions 문서): Tool 이름만 쓴 deny 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`는 Plugin을 유지한 채 그 Tool만 Claude의 Tool 목록에서 뺀다. ask 규칙은 항상 묻게 한다.
   - 선택안: plugin.json `userConfig`로 켜고 끄는 옵션을 두고 `.mcp.json` env에서 `${user_config.KEY}`로 받는다(`/config` 행은 v2.1.269 이상, `options`는 v2.1.271 이상).
   - 제안: deny·ask 규칙을 첫 번째 대안으로 적는다. 실측은 미검증이고 문서 근거다.

5. **Low · CHANGELOG 0.6.2 항목이 0.6.1 고정 버전을 적고 있다**
   - 위치: `CHANGELOG.md:17` "pins its server (`uvx upnote-mcp==0.6.1`)". 0.6.2에서 고정 버전은 `==0.6.2`다.
   - 제안: "pins its server to the matching release (`==0.6.2` here)". 0.6.1 기록은 바뀌지 않았다(diff로 확인).

6. **Low · 릴리스 창 절차가 D-09에 연결돼 있지 않다**
   - 위치: `docs/TASKS.md:145-147`(D-09 완료 기준), `docs/TASKS.md:118`(D-04 절차)
   - 내용: 병합하면 marketplace가 아직 PyPI에 없는 `uvx upnote-mcp==0.6.2`를 바로 배포한다(D-08 지적 7). 게시 전까지 틀리게 되는 곳은 `plugins/upnote-mcp/README.md:4`, `docs/INSTALL.md:117`, README 상태 줄이다. 이 창은 구조상 피할 수 없다.
   - 제안: D-09에 다음을 적는다.
     - D-04 절차대로 병합 직후 태그 → `pypi` 승인 → 게시 뒤 설치·update 확인(Tool 9개, create_note 승인 동작)
     - 게시에 실패하면 되돌린다.

## 참고 (지적 아님)
- **서버 보호 장치(코드 확인)**
  - create가 켜지면 instructions가 "Read-only access"를 "Access"로 바꾸고 생성 규칙을 덧붙인다(`src/upnote_mcp/server.py:22-29`, `:149-152`).
  - Tool 설명에 "Only use this when the user explicitly asks"가 있다(`src/upnote_mcp/tools.py:185-186`).
  - 지원하지 않는 인자는 실행 전에 거부한다(`server.py:52-61`). StrictStr을 쓰고 제목은 1~200자다. SDK 검증 오류는 입력값을 되돌려 주지 않는다(`server.py:41-104`).
  - URL은 Windows `os.startfile`, macOS `open -g`로 연다(셸 없음, SPEC F-10).
- **테스트:** `.mcp.json`의 env가 정확히 같은지 비교하고, env를 적용했을 때 create_note가 노출되는지 확인한다(`tests/test_plugin.py`). 문제없다.
- **D-07:** 제출은 claude.ai/directory/manage에서 한다(공식 저장소 README). 제출 문구에 read-only를 쓰면 안 된다(지적 2). A안은 안전성 설명에 유리하다. create_note에는 MCP annotations(readOnlyHint, destructiveHint)가 없는데, 디렉터리가 이를 요구하는지는 확인 필요다.
- **문서 일관성**
  - `docs/INSTALL.md:187` §7 "Off by default"에는 Plugin이 이 기능을 켠다는 언급이 없다.
  - `:193-194`의 "Keep the CLI's tool approval prompt on for create_note" 권고가 Plugin README에는 없다(지적 1·4와 함께 반영 권장).
- **기존 문제(D-09 아님):** `docs/INSTALL.md:26` "publishes it from 0.6.1 on, not live yet"은 Registry가 이미 공개됐으므로 사실과 다르다.
- **SPEC과의 관계:** `SPEC.md:71` KI-04의 "쓰기 Tool 기본 비활성 및 승인·복구" 원칙과 다르다. 사용자 결정에 따른 예외로 기록할 것을 권한다.

## 직접 확인한 것
- PR #31: head `d0f9768`, MERGEABLE/CLEAN, CI 7개 pass(run 48255564054). 범위는 4커밋이고 base는 origin/main `2c358d0`이다.
- 전체 diff(uv.lock 제외)를 읽었다. `read-only`와 `0.6.1` 잔존 여부를 검색했다. 서버·Tool 코드의 보호 장치를 확인했다.
- 공식 문서 permissions, permission-modes, mcp, plugins-reference(2026-12-09 조회): 기본 auto 모드, MCP 규칙 문법, ask·deny 우선순위, `requiresUserInteraction`, `userConfig`.
- MCP SDK `MCPServer.tool` 시그니처에 `meta` 인자가 있다(QA venv). Claude Code 버전은 2.1.340이다.

## 미검증 (첫 보고 기준, 아래 보완 검증에서 갱신)
- 로컬 5종 검증(claude-main 보고 1172/14, 확인된 것은 CI뿐), `claude plugin validate --strict`
- 격리 설정에서 로컬 0.6.2 wheel(`UV_FIND_LINKS`)로 설치하는 시험: Tool 9개, `mcp list` Connected, env 우선순위(claude-2 보고), 0.6.1→0.6.2 update
- deny·ask 규칙의 실제 동작, `requiresUserInteraction`의 Claude Code 실제 동작, SDK가 tools/list에 `_meta`를 싣는지
- macOS

## 보완 검증 (같은 HEAD `d0f9768`)

1. **5종 검증** (QA venv)
   - sync, ruff check, ruff format(45개 파일), pytest(**1172 passed, 14 skipped**), build가 모두 exit 0이다. CI 기준인 ruff `.`(72개 파일)도 통과했다.
   - 배포물(wheel·sdist 42개 항목)에 허용 목록 밖 파일이나 Plugin 파일이 없다.
   - claude-main이 보고한 1172/14와 같다.
2. **`claude plugin validate --strict`:** marketplace와 plugin 모두 통과했다.
   - plugin 출력에 `uvx ["upnote-mcp==0.6.2"]`와 `mcpServerEnv: upnote ["UPNOTE_MCP_ENABLE_CREATE"]`가 표시되고, 경고는 ICON_MISSING뿐이다.
   - 출력에 "The directory also runs a safety scan and a policy review that this command does not"라는 문구가 있다. D-07 심사에서 생성 기능을 따로 볼 수 있다(확인 필요).
3. **SDK:** `MCPServer.tool(meta={"anthropic/requiresUserInteraction": True})`로 등록하면 tools/list에 `_meta: {"anthropic/requiresUserInteraction": true}`가 실린다. 표식 없는 Tool에는 `_meta`가 없다. 따라서 A안은 데코레이터 인자 하나로 구현할 수 있다.
4. **격리 설치 시험**
   - 조건: 격리한 `CLAUDE_CONFIG_DIR`, 신뢰한 임시 폴더, 합성 DB, 새 uv 캐시, `--scope project`, 셸 `UPNOTE_MCP_ENABLE_CREATE=0`
   - 0.6.2는 아직 게시 전이라 로컬 wheel을 `UV_FIND_LINKS`로 제공했다.

   | 단계 | 결과 |
   |---|---|
   | main(`2c358d0`) 사본으로 0.6.1 설치 | Connected. Tool 8개, create_note 없음, instructions "Read-only access…" |
   | 사본을 `d0f9768`로 바꾸고 `marketplace update` → `plugin update` | 출력은 "updated from 0.6.1 to 0.6.2 … Restart to apply changes"뿐이다(생성 기능 안내 없음, 지적 3). 설치 사본 `.mcp.json`에 env `UPNOTE_MCP_ENABLE_CREATE=1`이 들어 있다 |
   | 0.6.2 서버 | Connected. 서버 0.6.2, Tool 9개(create_note 포함). instructions가 "Access to local UpNote notes…"로 바뀌고 생성 규칙이 붙는다. get_source_status connected·schemaOk |
   | 지우고 새로 설치 | Connected |

5. **Claude Code가 모델에 넘기는 Tool 목록**
   - 방법: `claude -p --output-format stream-json`의 init 메시지를 읽었다. 이 격리 설정에는 로그인 정보가 없어 "Not logged in"으로 끝나므로, 모델 호출과 Tool 호출은 일어나지 않는다.

   | 조건 | Plugin Tool |
   |---|---|
   | 셸 `UPNOTE_MCP_ENABLE_CREATE=0` | 9개, create_note 포함. Plugin의 env가 셸보다 우선한다(claude-2 보고 재현) |
   | 여기에 셸 `UPNOTE_MCP_ENABLE_OPEN=0` 추가 | 7개. open 계열 2개만 빠지고 create_note는 남는다. 다른 셸 변수는 그대로 합쳐진다(보고 재현) |
   | deny 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`(`.claude/settings.local.json`) | 8개, create_note만 빠진다. **Plugin을 그대로 두고 생성 기능만 끌 수 있다(지적 4를 실측으로 확인)** |

6. **서버가 받는 env:** marketplace 사본만 바꿔 env를 기록하는 대역 서버를 띄웠다.
   - 입력: 셸 `CREATE=0`·`OPEN=0`, Plugin env `CREATE=1`
   - 서버가 받은 값: `CREATE=1`, `OPEN=0`, DB는 합성 DB 경로
   - 5와 같은 결론이다.
7. **원상태**
   - 사용자 `~/.claude` 파일 3개의 sha256이 전후로 같다. 사용자 user 범위 `ddooby-upnote` 캐시의 파일 목록도 같다. 임시 폴더와 uv 캐시는 삭제했다.
   - 사용자 `upnote` 등록, 실DB, UpNote 앱은 건드리지 않았다. create_note와 open 계열 Tool은 호출하지 않았다.

### 판정 영향
- 지적 1~6과 판정은 그대로다. 지적 4는 문서 근거에 더해 실측으로도 확인됐다.
- 공식 문서상 deny 규칙은 bypassPermissions를 포함한 모든 모드에 적용된다. B안을 택하면 Plugin README에 이 규칙을 첫 번째 대안으로 적기를 권한다.
- 재리뷰 때는 init 메시지 방법으로 수정 결과(Tool 목록, deny 동작)를 모델 호출 없이 다시 확인할 수 있다. A안의 실제 승인 창은 대화형 세션에서만 확인된다(승인 창에서 거절하면 메모는 생성되지 않는다).

### 미검증 (보완 뒤)
- Claude Code의 실제 승인 동작: auto 모드 분류기 경로, allow 규칙, ask 규칙, `requiresUserInteraction` 표시. 공식 문서 근거이며 확인하려면 대화형 세션이 필요하다.
- PyPI에 게시된 0.6.2로 하는 설치(게시 전이라 로컬 wheel로 대신했다)
- macOS, 세션 안 `/plugin`

## 재리뷰 1 (claude-review, codex-main 대행)

- 대상: PR #31, 제품 기준 HEAD `3031ea0`, 범위 `d0f9768..3031ea0`(8532c5f 표식, 6873b35 시험, 3031ea0 문서). 이후 `dfe8d1e`까지는 `.codex-out` 리뷰 기록과 `docs/TASKS.md` 메모뿐이다(`git diff --stat 3031ea0..dfe8d1e`로 확인).
- 진행: 한 PC에서 시작해 사용자 지시로 중단했고, 다른 PC(macOS)에서 이어서 마쳤다. 재리뷰 횟수는 합쳐 1회다.
- 근거: diff, 현재 문서, 아래 실측, 공식 문서(2026-12-09 조회). Claude Code 문서는 mcp "Require approval for a specific tool", hooks PreToolUse 결정표, agent-sdk/permissions를 봤다. Codex는 MCP, 설정 레퍼런스, 승인·보안 문서를 봤다.

### 판정
- 지적 있음. 반영 보류를 유지한다.
- 해제 조건은 두 가지다. 모두 문서나 절차 수준이고 코드 변경은 필요 없다.
  1. 지적 1 수용 기준의 남은 절반: 병합 전에 시험용 서버로 대화형 auto 승인 창을 확인한다(아래 "대화형 확인 절차").
  2. R1-1: 게시 실패 시 되돌리는 절차가 env까지 함께 되돌리도록 고친다.
- 해제 확인은 재리뷰 2(마지막)로 하며, 범위는 위 두 가지로 한정한다.

### 첫 리뷰 지적별 대조

| 지적 | 수용 기준 | 결과 |
|---|---|---|
| 1 High 승인 전제 | A안: 테스트로 `_meta["anthropic/requiresUserInteraction"] is True` 확인 + 대화형 auto 모드에서 승인 창 확인 | **부분 충족.** 표식(`tools.py:201-202`)과 stdio 시험(`tests/test_mcp.py`, 나머지 Tool에는 `_meta` 없음)이 있다. 격리 설치본의 tools/list에서도 표식을 확인했다. claude-2는 시험용 서버에서 allow 규칙이 있어도 `-p`에서 거부되는 것을 실측했다(이 버전이 표식을 인식한다는 증거). 대화형 승인 창은 아직 확인하지 않았다. TASKS 계획은 이를 게시 후 (6)으로 둔다. **보류 유지** |
| 2 Medium read-only 설명 | Plugin 전체를 read-only라고 하는 메타데이터가 없고, SPEC가 결정과 맞음 | **통과.** plugin.json·marketplace.json 설명을 바꾸고 keyword를 뺐다. Plugin README 3~5행과 63행 제목, SPEC 39행 예외, F-10의 KI-04 예외를 확인했다. pyproject·server.json의 "Read-only MCP server"는 서버 패키지 설명이라 이 기준 밖이다(참고 4) |
| 3 Medium 업데이트 안내 | CHANGELOG 0.6.2와 Plugin README에서 첫눈에 보임 | **통과.** CHANGELOG 10행, Plugin README 24행이 굵은 글씨다 |
| 4 Low 끄는 방법 | deny·ask 규칙을 첫 대안으로 | **통과.** Plugin README 57~61행과 INSTALL 142~144행이 deny 규칙을 먼저 안내한다. 문구는 참고 2 |
| 5 Low 고정 버전 표기 | `==0.6.2` | **통과.** CHANGELOG 21행 |
| 6 Low 릴리스 절차 | D-09에 병합 직후 태그→승인→게시 확인, 실패 시 되돌림 | **통과.** TASKS 148행. 단, 되돌림 문구에서 새 문제가 나왔다(R1-1) |

### 새 지적

**R1-1. Medium · 게시 실패 때 고정 버전만 0.6.1로 되돌리면, 승인 표식 없는 create_note가 Plugin 사용자 모두에게 켜진다** (반영 보류 사유: 인증·권한·보안)
- 위치:
  - `docs/TASKS.md:158` "게시 실패 시 main의 고정 버전을 0.6.1로 되돌리고"
  - `docs/TASKS.md:148` "main의 버전을 되돌리거나 다음 patch로 정정한다"
  - 일반 절차인 `docs/TASKS.md:118`도 같은 문구다
- 재현 조건:
  - 이 절차대로 `.mcp.json`의 args만 `==0.6.1`로 바꾸면 env `UPNOTE_MCP_ENABLE_CREATE=1`이 남는다.
  - 0.6.1(PyPI 게시본)은 create_note를 노출하지만 표식이 없다.
  - 그러면 기본 auto 모드나 allow 규칙에서 첫 리뷰 지적 1의 상태가 그대로 배포된다.
- 제안: 되돌릴 때는 PR #31 전체를 revert하거나, 최소한 env 줄도 함께 지운다고 적는다. `plugin.json` 버전은 0.6.2에서 내리지 않는다. update가 내려간 버전을 전달하는지는 미확인이므로, 0.6.3으로 올리고 env 없이 0.6.1을 고정하는 쪽을 권한다. TASKS 158·148행을 고친다(118행은 일반 절차라 "create를 켠 env는 그 서버 버전의 표식과 짝"이라는 한 줄을 덧붙인다).
- 수용 기준: D-09 되돌림 절차에 env 제거(또는 전체 revert)가 명시돼 있다.

**R1-2. Low · "호출마다 묻는다"에 필요한 Claude Code 최소 버전이 없다**
- 근거: agent-sdk/permissions "The MCP annotation requires Claude Code v2.1.199 or later."
  - 그 이전 버전은 표식을 모른다. allow 규칙이나 bypass·auto에서는 create_note가 일반 Tool처럼 처리된다.
  - Plugin에는 최소 버전을 강제할 수단이 없다.
- 위치: CHANGELOG 10·18행, Plugin README 24·51행, INSTALL 138행, SECURITY 30~31행
- 제안: "Claude Code 2.1.199 or later"를 한 번씩 덧붙인다(Plugin README 51행과 CHANGELOG 18행이면 충분하다).

**R1-3. Low · 읽기 Tool도 "항상 묻는다"고 쓴다** (잠정 관찰 a 확정)
- 위치: Plugin README 6행 "asks before each tool call unless you allow the tools yourself", INSTALL 56행 "asks before the first tool call unless…"
- 근거: 기본 모드가 auto인 버전(2.1.283 이상)에서는 규칙이 없는 읽기 Tool 호출을 분류기가 결정한다.
- 비중: README 6행은 이번 PR에서 다시 쓴 문장이다. 피해는 읽기 결과가 모델에 가는 것으로, 이미 고지된 데이터 흐름 안이다.
- 제안: "asks before each tool call (in `auto` mode a classifier decides for read tools) …, and always for `create_note`".

**R1-4. Low · TASKS D-09 첫 메모가 A안과 어긋난다** (잠정 관찰 b 확정)
- 위치: `docs/TASKS.md:146` "(서버 코드 변경 없음)". 147행은 "서버 코드 변경"이다.
- 제안: 146행 괄호에 "→ A안으로 서버 변경(147행)"을 덧붙인다.

### 승인 없이 create_note가 실행되는 경로 점검

| 경로 | 결과 | 근거 |
|---|---|---|
| allow 규칙, `acceptEdits`·`auto`·`bypassPermissions` | 묻는다. "don't ask again" 없음 | mcp 문서. 대화형은 **미확인**(해제 조건 1). `-p`+allow 거부는 실측(claude-2) |
| `-p`·`dontAsk` | 거부 | mcp 문서, 실측(claude-2) |
| `--permission-prompt-tool`이 allow 반환 | deny로 바뀐다 | mcp 문서 |
| PreToolUse hook `permissionDecision: "allow"` | 넘지 못한다. `updatedInput`이 있어도 마찬가지다 | hooks 문서 "a hook can't skip its approval prompt with `"allow"`" |
| Agent SDK `canUseTool` | `bypassPermissions`나 `allowedTools`로는 승인되지 않는다. 호출은 콜백으로 가고, **앱이 승인할 수 있다**(앱이 사용자에게 보여 준다는 전제). `dontAsk`에서는 거부 | agent-sdk/permissions 3단계. 설계상 호스트 앱 책임이라 지적하지 않는다(참고 3) |
| Claude Code 2.1.199 미만 | 표식 미지원. 일반 규칙대로 처리 | R1-2 |
| 병합~PyPI 게시 공백 | `uvx upnote-mcp==0.6.2`가 없어 서버가 시작되지 않는다(Tool 없음). 승인 없는 실행은 생기지 않고 가용성 문제다(D-08 지적 7, 해당 창은 15분 재연결 없음) | 고정 버전 구조 |
| 게시 실패 뒤 되돌림 | 절차 문구대로면 표식 없는 0.6.1 + CREATE=1 | **R1-1** |
| 수동 등록 + `UPNOTE_MCP_ENABLE_CREATE=1` | 0.6.2부터는 Claude Code에서 같은 표식이 적용된다(기존 0.3.0~0.6.1은 표식 없음, 기존 동작) | 참고 5 |
| mod `tool.check` 승인(2.1.292 이상) | 사용자 상호작용이 필요한 Tool에 적용되는 별도 기능으로 보인다 | 문서 요약에서만 봤다. **미확인** |

### Codex 등 다른 클라이언트 서술 대조
- Plugin README 53~54행, CHANGELOG 20행, SECURITY, PLAN의 "Other clients (e.g. Codex CLI) may ignore the mark" 서술은 맞다.
  - Codex 문서는 `_meta`나 `anthropic/requiresUserInteraction`을 언급하지 않는다.
  - Codex의 승인은 `mcp_servers.<id>.default_tools_approval_mode`(값 `auto|prompt|writes|approve`), Tool별 `tools.<tool>.approval_mode`, 그리고 annotation(destructive면 항상 승인, read annotation 우선)으로 정해진다.
- Plugin은 Claude Code 전용이라 Codex에 D-09 영향은 없다. Codex에서 create가 켜지는 것은 수동 `UPNOTE_MCP_ENABLE_CREATE=1`뿐이며, 0.3.0부터의 기존 동작이다.
- INSTALL 108~112행은 `default_tools_approval_mode="approve"`가 서버의 모든 Tool을 묻지 않고 실행한다고 경고하고, 합성 DB 시험에 한정한다. 맞는 서술이다.
- 기본값(`default_tools_approval_mode` 미설정 시 동작)과 `codex exec`의 "approval unavailable"은 문서에 없다. INSTALL 73~74행의 실측 기록이 유일한 근거다.

### 잠정 관찰 확정
- a → R1-3(Low), b → R1-4(Low)
- c → 참고 2, d → 참고 5

### 참고 (지적 아님)
1. create_note에는 MCP annotation(`readOnlyHint`·`destructiveHint`)이 없다. Codex는 annotation이 없으면 `writes` 모드에서 묻는다. D-07 심사에서 요구하는지는 여전히 확인이 필요하다.
2. Plugin README 59~60행과 INSTALL 144행은 deny 규칙을 "test server only"로 확인했다고 쓴다. 이번 재리뷰에서 이 Plugin(격리 설치)에 `permissions.deny`(`.claude/settings.local.json`)를 넣어 Tool이 8개로 줄고 create_note만 빠지는 것을 init 메시지로 확인했다. 문서가 틀린 것은 아니므로, 고칠 때 "checked on this plugin too"로 바꿀 수 있다.
3. Agent SDK 앱에 이 Plugin을 싣는 경우 `canUseTool`이 승인할 수 있다. 앱이 사용자에게 보여 주도록 설계된 경로라 지적하지 않는다. 문서에 쓸 필요도 낮다.
4. pyproject.toml 4행과 server.json 5행의 "Read-only MCP server"는 PyPI·Registry 설명이다. 서버 기본값(create 꺼짐)에는 맞지만, 0.6.0부터 open 계열이 기본 켜짐이다. D-09 범위 밖이고, 다음 릴리스 때 함께 보기를 권한다.
5. 표식은 서버에 들어가므로, 수동 등록으로 create를 켠 Claude Code 사용자도 0.6.2부터 `-p`·`dontAsk`에서 거부된다. CHANGELOG 18~20행은 Plugin에 한정하지 않은 일반 서술이라 맞다. 다만 INSTALL §7(수동 등록 안내)에는 표식 언급이 없으니 한 줄을 권한다(`claude -p` 자동화로 create를 쓰던 사용자는 깨진다).
6. 루트 README는 Plugin을 언급하지 않는다. "Only if you set `UPNOTE_MCP_ENABLE_CREATE=1`" 서술은 서버 기준으로 맞다.

### 대화형 확인 절차 (해제 조건 1, 사용자 조작 필요 → claude-main에 요청)
- 목적: Plugin이 실제로 쓰는 Claude Code 버전에서, 대화형 `auto` 모드와 allow 규칙이 있을 때도 표식 Tool이 승인 창을 띄우는지 병합 전에 확인한다. 실제 UpNote 앱이나 DB는 쓰지 않는다.
- 절차:
  1. 임시 폴더에 무해한 시험용 stdio 서버를 만든다(MCP SDK `MCPServer`). Tool은 두 개다.
     - `echo_marked(text)`: `meta={"anthropic/requiresUserInteraction": True}`, 입력을 그대로 돌려준다.
     - `echo_plain(text)`: 표식 없음(대조군).
  2. 같은 폴더에 `.mcp.json`으로 서버 `t`를 등록하고, `.claude/settings.local.json`에 allow `mcp__t__*`를 넣는다. 사용자 user 범위 설정은 건드리지 않는다.
  3. 그 폴더에서 `claude --permission-mode auto`를 대화형으로 시작한다(프로젝트 `.mcp.json` 승인 필요). 이어서 "echo_plain을 'a'로, 그다음 echo_marked를 'b'로 호출해"라고 요청한다.
  4. 기대 결과:
     - echo_plain은 묻지 않고 실행된다(allow 규칙이 동작한다는 대조).
     - echo_marked는 승인 창을 띄우고, 창에 "don't ask again" 선택지가 없다.
     - 거절하면 Tool 결과가 없다.
  5. 선택: `--permission-mode bypassPermissions`로 4를 반복한다.
  6. Claude Code 버전과 결과를 TASKS D-09에 기록하고 임시 폴더를 지운다.
- 소요는 5분 안팎이다. 게시 후 (6)의 실제 Plugin 확인은 그대로 둔다(최종 확인).

### 이번 재리뷰에서 직접 확인한 것

이전 PC에서 한 것:
1. **5종 검증(`3031ea0`):** 모두 exit 0이다. pytest는 1173 passed, 14 skipped다. ruff `.`(72개 파일)도 통과했고, 배포물 42개 항목에 예상 밖 파일이 없다.
2. **`claude plugin validate --strict`:** marketplace와 plugin 모두 통과했다(ICON_MISSING 안내만 있음).
3. **격리 설치 시험:** 0.6.1을 설치한 뒤 0.6.2로 update했다. 설치본 `.mcp.json`은 `==0.6.2`와 CREATE=1이다. tools/list에서 Tool 9개, create_note만 `_meta` 표식을 확인했다. create와 open 계열 Tool은 호출하지 않았다.
4. **`claude -p` init(로그인 정보 없음, 모델 호출 없음):** 업데이트 뒤 Tool 9개, deny 규칙을 넣으면 8개다.
5. **설치 전 화면:** `plugin list --available`에 새 설명이 보인다.
6. **Claude Code CHANGELOG:** 2.1.246 항목에 표식 Tool의 "don't ask again" 수정 기록이 있다(2.1.199 지원 시작과 맞다).
7. **원상태:** 사용자 설정 파일 해시가 같다. Plugin 캐시의 `.in_use` 시각 변화는 다른 실행 중 세션의 사용 표시였다.

이번 PC(macOS, Claude Code 2.1.340)에서 한 것:
- 3031ea0 이후 제품 파일 변경이 없음, 지적별 현재 줄 번호, 되돌림 문구, Codex 관련 INSTALL 서술을 확인했다.
- 공식 문서를 대조했다(hooks, agent-sdk/permissions, mcp, Codex MCP·설정 레퍼런스·승인 문서).
- 이번 PC에서는 설치 시험이나 서버 실행을 하지 않았다. 사용자 설정과 실데이터는 건드리지 않았다.

### 미검증
- 대화형 승인 창(auto, allow 규칙, bypass): 해제 조건 1
- mod `tool.check`와 표식의 관계: 문서 요약만 봤다
- Codex `default_tools_approval_mode` 기본값, `codex exec`에서 승인이 필요한 호출의 동작(문서에 없음)
- PyPI 게시본 0.6.2로 하는 설치, 세션 안 `/plugin`, update가 내려간 Plugin 버전을 전달하는지(R1-1 대안과 관련)

## 해제 조건 1 조사 (claude-review, 재리뷰 2 전 단계)

- 배경: 사용자가 Orca 탭에서 Claude Code 2.1.340을 `--permission-mode auto`로 대화형 실행했을 때, echo_plain과 echo_marked가 모두 "승인 창 없이" 실행됐다는 보고가 있었다. 시험용 서버의 echo_marked에는 `meta={"anthropic/requiresUserInteraction": True}`가 있다.
- 방법:
  - python `pty`로 Claude Code를 대화형으로 띄우고 화면 출력을 읽었다. 사용자 인증을 썼고, 모델에게는 시험 서버의 echo Tool 2개만 호출하게 했다.
  - 사용자 설정 파일은 바꾸지 않았다. 설정 덮어쓰기는 `--settings`로만 했다(실DB 차단용 `permissions.deny: mcp__upnote` 포함).
  - 실제 UpNote 앱·DB·create_note는 쓰지 않았다. Orca 훅 스크립트는 읽기만 했다.

### 결론
- **표식은 2.1.340에서 문서대로 동작한다.** 대화형 auto 모드에서 allow 규칙이 있어도, 사용자 훅(Orca·OMC)이 켜져 있어도, ToolSearch로 지연 로드돼도 승인 창이 뜬다.
  - 창의 선택지는 "1. Yes / 2. No"뿐이고 "don't ask again"은 없다.
  - 거절하면 실행되지 않는다(C7). 승인하면 실행된다(C10).
- **사용자 실행에서도 승인 창은 떴고, 화면 입력으로 "Yes(이번만)"가 선택됐다.** 근거는 사용자 transcript의 echo_marked 결과 기록이다.
  - 기록: `permissionDecision: {"decision":"accept","source":"user_temporary","grantScope":"once"}`
  - echo_plain은 `{"source":"config","reasonType":"rule","ruleSource":"localSettings"}`(allow 규칙)로 따로 기록됐다.
  - C10에서 승인 창에 "1"을 입력했을 때와 같은 기록이다.
  - 호출에서 결과까지 6.0초가 걸렸다(C10 자동 입력은 1.9초). 사람이 응답한 시간과 맞는다.
- 누가 눌렀는지는 기록으로 구분할 수 없다. 사용자의 Enter일 수도 있고, Orca 화면을 통한 입력일 수도 있다. **사용자 확인이 필요하다.**
  - 참고: 승인 창은 기본 선택이 "1. Yes"라서 Enter 한 번으로 승인된다.
  - Orca 훅의 allow는 원인이 아니다. 훅 결정이었다면 `source`가 `user_temporary`가 아니어야 하고, PermissionRequest·PreToolUse의 allow는 표식을 넘지 못한다(C8·C9).

### 가설별 판정
| 가설 | 판정 | 근거 |
|---|---|---|
| H1 Orca PermissionRequest/PreToolUse 훅이 allow를 반환 | 기각 | C8: PermissionRequest 훅이 호출되어 allow를 반환해도 창이 뜸. C9: PreToolUse allow도 마찬가지(hooks 문서와 일치). 사용자 기록의 source는 `user_temporary`. Orca 탭 연결을 유지한 C3·C7에서도 창이 뜸 |
| H2 allow 규칙 `mcp__t__*`가 표식보다 우선 | 기각 | 모든 조합에 allow 규칙이 있었고 창이 떴다. echo_plain만 규칙으로 통과 |
| H3 auto 분류기가 표식을 무시 | 기각 | C7·C10은 transcript에 `auto` 모드로 기록됐고 창이 떴다 |
| H4 ToolSearch 지연 로드 시 `_meta` 유실 | 기각 | 모든 실행이 ToolSearch로 두 Tool을 불러왔다(C5~C7·C10은 지연 Tool 711개) |
| H5 2.1.340 회귀 | 기각 | 위와 같다 |

### 조합별 결과
공통 조건: Claude Code 2.1.340, 시험 서버 `t`, allow `mcp__t__*`, 프롬프트 "echo_plain을 'a'로, 그다음 echo_marked를 'b'로"

| # | 모드(transcript) | allow 위치 | 훅 | Orca 연결 | MCP 서버 | echo_marked |
|---|---|---|---|---|---|---|
| C1 | default* | `--settings` | 끔(`disableAllHooks`) | 없음 | `t`만 | 창 → 거절, 미실행 |
| C2 | default* | `--settings` | 사용자 훅 켬 | 없음 | `t`만 | 창 → 거절 |
| C3 | default* | `--settings` | 켬 | 유지 | `t`만 | 창 → 거절 |
| C5·C6 | default* | 프로젝트 `settings.local.json` | 켬 | 유지 | 전체(upnote deny) | 창 → 거절 |
| **C7** | **auto** | 프로젝트 | 켬 | 유지 | 전체(upnote deny) | **창 → 거절, 미실행**("The user doesn't want to proceed…") |
| C8 | auto | `--settings` + PermissionRequest 훅 allow | 켬 | 없음 | `t`만 | 창(훅 호출 기록 있음) → 거절 |
| C9 | auto | `--settings` + PreToolUse 훅 allow | 켬 | 없음 | `t`만 | 창(훅 호출 기록 있음) → 거절 |
| **C10** | **auto** | 프로젝트 | 켬 | 유지 | 전체(upnote deny) | **창 → "1" 승인, 실행**. `user_temporary`/`once`, 1.9초 |
| 사용자 실행 | auto | 프로젝트 | 켬 | 사용자 탭 | 전체 | 실행. `user_temporary`/`once`, 6.0초 |

\* C1~C6은 Claude Code 세션 안에서 띄운 중첩 세션이었다. `--permission-mode auto`를 줘도 화면에는 "auto mode on"이 보이지만 transcript에는 `default`로 기록됐다. 상속된 `CLAUDECODE`·`CLAUDE_CODE_*` 변수를 뺀 C7부터는 `auto`로 기록된다. C1~C6 결과는 default 모드의 결과로 본다.

### 해제 조건 1 판정
- **충족으로 본다.** 대화형 auto 모드와 allow 규칙 아래에서 표식 Tool은 승인 창을 띄웠고, "don't ask again"이 없었으며, 거절하면 실행되지 않았다(C7). 대조군(echo_plain)은 규칙대로 묻지 않았다.
- 확정은 재리뷰 2에서 한다. 해제 조건 2(R1-1 되돌림 절차)는 그대로 남는다.
- 미확인:
  - `bypassPermissions`: 처음 켤 때 확인 창이 사용자 설정에 기록을 남기므로 실행하지 않았다.
  - Orca 화면이 승인 입력을 대신 보내는 경로가 있는지.
  - PyPI 게시본 Plugin으로 하는 확인: 게시 후 (6)으로 유지한다.

### Plugin 기본 켜기에 주는 의미
- 결정의 전제("Claude Code가 create_note 호출마다 묻는다")는 이 버전에서 성립한다. allow 규칙, auto 모드, 사용자 훅으로는 넘어가지 않는다.
- 보호는 "사람이 승인 창을 읽고 답한다"는 데 달려 있다.
  - 이번 실패 보고처럼 창이 떠도 Enter 한 번(기본 선택 Yes)으로 승인될 수 있다. 그러면 사용자는 승인 창을 봤다고 인식하지 못할 수 있다.
  - 창에는 Tool 이름과 인자(제목·본문)가 표시된다.
- 문서 권장(지적 아님): Plugin README의 "Creating notes is on" 절에 "승인 창이 뜨면 제목과 본문을 확인하고 답하라. Enter는 Yes다"를 한 줄 넣는다.
- 사용자에게 확인할 것: 그 6초 사이에 승인 창을 보고 Enter나 1을 눌렀는지, 아니면 Orca 화면에서 응답했는지.

### 남은 산출물과 정리
- 이 조사로 생긴 것: 시험 폴더 2개(세션 scratchpad 아래, `d09-probe`·`d09-proj`), Claude Code 세션 기록(`~/.claude/projects` 아래 두 폴더의 transcript), 두 시험 폴더의 신뢰 기록.
- 사용자 설정 파일, user 범위 MCP·plugin, 실DB, UpNote 앱은 건드리지 않았다.
- 시험 폴더와 transcript는 증거로 남겨 두었다. 정리 여부는 claude-main이 정한다.

## 재리뷰 2 (마지막, 범위 한정, claude-review)

- 대상: PR #31, HEAD `2f189b5`, 범위 `2e0178a..2f189b5`
  - b6a2541: claude-2가 R1-1~R1-4와 참고 5를 반영했다.
  - 2f189b5: 해제 조건 1 조사 기록, 사용자 결정(Plugin 기본 켜기 유지), Plugin README 승인 창 안내 한 줄.
- 범위: 해제 조건 1·2, R1-2~R1-4 반영, 이번 변경의 새 결함 여부. 새 범위는 보지 않았다.

### 판정
- 지적 없음. **반영 보류를 해제한다.**
- 병합은 기존 운영 규칙대로 PR CI 7개 성공을 확인한 뒤 한다(아래 "검증" 참조).

### 항목별 확인

| 항목 | 수용 기준 | 결과 |
|---|---|---|
| 해제 조건 1 (지적 1 남은 절반) | 대화형 auto 모드와 allow 규칙 아래에서 승인 창이 뜨고, "don't ask again"이 없고, 거절하면 미실행 | **충족 확정.** "해제 조건 1 조사" C7(거절 → 미실행)과 C10(승인 → 실행, `user_temporary`/`once`)으로 확인했다. 사용자 실행도 같은 기록(승인 창에서 Yes 응답)이며, 사용자가 이 정리를 수용했다(TASKS D-09 기록) |
| R1-1 Medium 되돌림 절차 | D-09 되돌림 절차에 env 제거(또는 전체 revert)가 명시 | **충족.** TASKS 148행: "PR #31 전체를 revert하거나, 권장안으로 Plugin 0.6.3 + env 없이 `==0.6.1`" + args만 바꾸면 안 되는 이유 + `plugin.json` 버전을 내리지 않음. 159행 주의 문구도 같다. 일반 절차 118행에 "env는 그 서버 버전의 승인 표식과 짝" 원칙이 추가됐다 |
| R1-2 Low 최소 버전 | 2.1.199 명시 | **충족.** Plugin README 54행, CHANGELOG 20행, INSTALL §7 200행 |
| R1-3 Low auto 모드 문구 | 읽기 Tool은 auto에서 분류기가 결정 | **충족.** Plugin README 6~7행, INSTALL 56~58행 |
| R1-4 Low TASKS 불일치 | 146행 정정 | **충족.** "(서버 코드 변경 없음 → A안으로 서버 변경(표식), …)" |
| 참고 5 수동 등록 영향 | (권장) | 반영됨. CHANGELOG 21~22행, INSTALL §7 200~201행 |
| 승인 창 안내 (조사 권장) | (권장) | 반영됨. Plugin README 54행 "Read the title and text shown in the prompt before you answer: the default choice is Yes, so a single Enter approves." C7 화면의 선택지("1. Yes / 2. No", 기본 선택 Yes)와 맞다 |

### 새 결함 여부
- `3031ea0..2f189b5`에 `src`, `tests`, `.mcp.json`, `plugin.json`, `marketplace.json`, `pyproject.toml`, `server.json` 변경이 없다(`git diff --stat`). 코드와 배포 메타데이터는 재리뷰 1에서 본 그대로다.
- 버전이 일관된다: pyproject, server.json 2곳, plugin.json, `.mcp.json` `==0.6.2`.
- 새로 쓴 문서 문장을 조사 결과·공식 문서와 대조했다. 틀린 서술은 없다.
  - `bypassPermissions`에서도 묻는다는 서술은 실측이 아니라 공식 문서 근거다(조사에서 실행하지 않음). 이 근거는 이전 리뷰부터 같다.

### 참고 (지적 아님)
1. TASKS D-09의 "미확인" 줄(인수인계 메모 맨 끝)에 "auto·bypass 모드의 실제 승인 창, settings `permissions.deny`로 Plugin Tool 차단"이 남아 있다.
   - auto 승인 창과 deny 규칙은 이후 확인됐다(해제 조건 1 조사, 재리뷰 1 확인 4). 남은 미확인은 bypass다.
   - 완료 기록 PR(순서 (7))에서 정리하면 된다.
2. 조사 시험 폴더와 세션 기록의 정리는 claude-main이 따로 요청하기로 했다.

### 검증 (HEAD `2f189b5`, macOS, 이번 PC)
- 5종: `uv sync --locked`, `uv run ruff check .`(All checks passed), `uv run ruff format --check .`(75 files already formatted), `uv run pytest`(**1187 passed**, 이 PC에서는 skip 없음), `uv build`(sdist·wheel 0.6.2) 모두 성공
- `claude plugin validate --strict .`(marketplace)와 `claude plugin validate --strict plugins/upnote-mcp`(plugin): 모두 "Validation passed". plugin은 ICON_MISSING 안내만 있다(기존과 같음)
- PR #31 CI(run 48296983966, 마지막 확인 시점): 7개 중 6개 pass(ubuntu 3.12·3.13·3.14, macOS 3.12·3.14, windows 3.12), **windows 3.14는 pending**. MERGEABLE. 병합 전에 7개 성공을 확인해야 한다
- 사용자 설정, 실데이터, UpNote 앱, create_note는 쓰지 않았다

### 미검증 (병합 후 절차로 넘김)
- PyPI 게시본 0.6.2로 하는 설치와 `plugin update` 전달(순서 (4)~(5))
- 실제 Plugin의 create_note 승인 창(순서 (6))
- `bypassPermissions`의 실제 승인 창, 세션 안 `/plugin`
