지적 있음
반영: 보류 (해제 조건: 지적 1(승인 전제)을 A안 또는 B안으로 해결하고 지적 2·3을 반영한 뒤 재리뷰를 통과한다)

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

## 재리뷰 1 (중간 기록, 미완: 사용자 지시로 중단하고 다른 PC에서 이어서 한다)

- 대상: PR #31, HEAD `3031ea0`, 범위 `d0f9768..3031ea0`(8532c5f 표식, 6873b35 시험, 3031ea0 문서). PR은 OPEN·MERGEABLE·CLEAN이고 CI 7개가 통과했다(run 48262761220).
- 첫 두 줄은 재리뷰를 마칠 때 갱신한다. 지금은 첫 리뷰 판정(보류)을 그대로 둔다.

### 확인한 것
1. **5종 검증(`3031ea0`):** 모두 exit 0이다. pytest는 **1173 passed, 14 skipped**, ruff format은 45개 파일이다. CI 기준인 ruff `.`(72개 파일)도 통과했다. 0.6.2 배포물 42개 항목에 예상 밖 파일이 없다.
2. **`claude plugin validate --strict`:** marketplace와 plugin 모두 통과했다. plugin 출력은 `uvx ["upnote-mcp==0.6.2"]`, mcpServerEnv `UPNOTE_MCP_ENABLE_CREATE`, ICON_MISSING 안내뿐이다.
3. **격리 설치 시험:** 격리 `CLAUDE_CONFIG_DIR`, `--scope project`, 합성 DB, 로컬 0.6.2 wheel(`UV_FIND_LINKS`) 조건이다.
   - main 사본으로 0.6.1 설치 → `3031ea0` 사본으로 marketplace update·plugin update("updated from 0.6.1 to 0.6.2")
   - 설치본 `.mcp.json`: `==0.6.2`와 `UPNOTE_MCP_ENABLE_CREATE=1`
   - MCP 클라이언트의 tools/list: 서버 0.6.2, Tool 9개, **create_note `_meta` = `{"anthropic/requiresUserInteraction": true}`**, 나머지 8개에는 `_meta`가 없다.
   - create와 open 계열 Tool은 호출하지 않았다.
4. **`claude -p` init:** 자격 증명이 없어 "Not logged in"으로 끝나므로 모델 호출은 없다. 셸은 `UPNOTE_MCP_ENABLE_CREATE=0`이다.
   - 업데이트 뒤 Tool 9개다.
   - deny 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`(settings.local.json)를 넣으면 8개로 줄고 create_note만 빠진다. 문서가 안내하는 끄기 방법이 이 Plugin에서도 동작한다.
5. **설치 전 화면:** `plugin list --available`에 새 설명이 보인다("…create new ones through the UpNote app (asks before each note; never writes the database; …)").
6. **Claude Code CHANGELOG:** 2.1.246 항목에 "requiresUserInteraction 표식 Tool이 'don't ask again'을 보여 주던 문제를 수정(그 옵션이 쓴 allow 규칙을 Tool이 무시)"이 있다.
   - 따라서 표식은 2.1.246 이전부터 지원됐다. 지원 시작 버전은 확인 필요다.
   - auto가 기본 모드가 된 2.1.283보다는 앞선다.
7. **원상태**
   - 사용자 파일 3개의 sha256이 같고, 임시 폴더는 삭제했다.
   - 사용자 `ddooby-upnote` 캐시 비교는 "다름"으로 나왔다. 바뀐 것은 `0.6.1/.in_use` 폴더의 시각뿐이고, 그 안의 파일은 실행 중인 claude 프로세스 PID 2개다. Plugin 파일은 그대로다.
   - 이 시험의 claude 명령은 모두 격리 설정으로 실행했다. 그래서 이 변화는 다른 실행 중 세션의 사용 표시로 본다. 다음에는 `.in_use`를 비교에서 뺀다.

### 잠정 관찰 (판정 아님)
- 지적 1~6: diff상 요청한 위치가 모두 바뀌었다. 수용 기준과의 최종 대조는 남았다.
- 새로 본 것 4건: 모두 문서이고 차단 사유로 보이지 않는다. 심각도는 미정이다.
  - a. 기본 auto 모드에서는 규칙이 없는 읽기 Tool 호출을 분류기가 결정한다. 그런데 `plugins/upnote-mcp/README.md:6` "asks before each tool call unless you allow the tools yourself"와 `docs/INSTALL.md:56` "asks before the first tool call"은 항상 묻는다고 쓴다. 지적 1과 같은 계열의 기존 문장이다.
  - b. `docs/TASKS.md:146`에는 "(서버 코드 변경 없음)"이 남아 있는데, 바로 아래 147행은 "서버 코드 변경"이다.
  - c. `plugins/upnote-mcp/README.md:60`과 `docs/INSTALL.md:144`는 deny 규칙을 "test server only"로 확인했다고 쓴다. 위 4에서 이 Plugin으로도 확인했다(문서가 틀린 것은 아니다).
  - d. 표식은 서버 변경이므로 수동 등록(`UPNOTE_MCP_ENABLE_CREATE=1`)에서도 0.6.2부터 `claude -p`·dontAsk의 create_note가 거부된다. CHANGELOG 문장은 일반 서술이라 맞지만, 이 영향이 드러나지는 않는다.
- 대화형 auto 확인을 게시 후로 미루는 문제:
  - 남은 위험은 승인 창이 뜨지 않는 경우다. 그러면 업데이트한 Plugin 사용자 모두가 지적 1의 상태가 된다.
  - 무해한 표식 Tool을 가진 시험용 서버로 대화형 확인을 하면 병합 전에 이 위험을 닫을 수 있다. 실제 앱도 실행되지 않는다. 최종 판정에서 정한다.

### 남은 일
- 지적별 수용 기준 대조, 판정, 첫 두 줄 갱신
- 승인 없이 실행되는 경로 정리: PreToolUse hook "allow"가 표식을 넘는지, Agent SDK canUseTool, 표식 지원 전 버전과 allow 규칙·수동 auto, 병합부터 PyPI 게시까지의 공백
- Codex 등 다른 클라이언트에 대한 서술을 Codex 승인 설정 문서와 대조
