지적 있음
사전 게이트: 해제

# D-08 사전 게이트 독립 리뷰 (QA 대행)

- 대상: PR #28 `feat/D-06-marketplace` (`2dfc017..9334565`, HEAD `9334565`), 그리고 main의 D-03~D-05 결과(0.6.1 배포 상태)
- 기준: SPEC DA-01~05·41~42행, PLAN 6.1절(121~125행), TASKS D-03~D-08, AGENTS.md 품질 게이트, WORKFLOW 8절
- 수행: codex-main 대신 별도 Claude 세션(TASKS D-08 사용자 예외, 2026-12-09). 요청서 6절의 "보고된 증거"는 결론의 근거로 쓰지 않았다. 직접 확인하지 못한 항목은 아래 "미검증"에 적었다.
- 환경: Windows 11, Claude Code 2.1.340, uv 0.13.13, Python 3.14.10

## 판정 요약

반영 보류 사유에 해당하는 결함은 없다. 보류 사유는 높은 심각도의 기능 결함, 데이터 손상·무결성, 인증·권한·보안 결함, 핵심 수용 기준 미충족, 중요한 회귀다. 따라서 사전 게이트를 해제한다.

다만 지적 1·2는 사용자 결정인 `uvx upnote-mcp@latest`(D-05, "항상 최신")에서 생기는 결과다. 공개, 즉 PR #28 병합을 승인할 때 사용자가 둘 중 하나를 정해야 한다.

- 이 위험을 명시적으로 수용한다.
- 문서 보완을 먼저 넣는다.

## 지적 사항

1. **Medium · PyPI에 닿지 못하면 Plugin 서버가 시작되지 않는다(문서 미기재)**
   - 위치: `plugins/upnote-mcp/.mcp.json:5`, `plugins/upnote-mcp/README.md:3-4`, `docs/INSTALL.md:117`, `docs/INSTALL.md:128-129`
   - **재현 조건:** 새 uv 캐시를 정상 네트워크에서 0.6.1로 채운다. 이어서 기본 인덱스(pypi.org)는 그대로 두고 `HTTPS_PROXY`·`HTTP_PROXY`를 연결을 거부하는 주소로 지정해 같은 명령을 실행했다.
     - `uvx upnote-mcp@latest`: 3회 재시도 뒤 `error: Request failed after 3 retries`, exit 2(약 13초)
     - 같은 조건의 `uvx upnote-mcp==0.6.1`과 `uvx upnote-mcp`: 캐시로 정상 시작(exit 0, 약 2초)
     - 즉 `@latest`는 시작할 때마다 PyPI를 조회한다.
   - **영향:** Claude Code는 API에 연결되는데 PyPI만 막힌 환경에서 Plugin의 모든 Tool이 사라진다. 회사 프록시·방화벽, PyPI 장애, 세션 시작 순간의 일시 장애가 해당한다.
     - 공식 문서(`code.claude.com/docs/en/mcp` "Plugin-provided MCP servers")에 따르면 plugin stdio 서버 연결이 한 번 실패하면 이후 15분 동안 새 세션도 연결을 건너뛴다. 복구는 `/mcp`의 Reconnect다.
     - 인증서 검사 프록시에서 `UV_SYSTEM_CERTS`가 필요한 환경도 같은 증상일 가능성이 있다(확인 필요). 이 PC에서는 새 캐시로 첫 설치할 때 `UV_SYSTEM_CERTS` 없이 성공했다.
   - **제안:** plugin README와 INSTALL 3절에 다음을 적는다.
     - 시작할 때마다 PyPI 접근이 필요하다.
     - 실패하면 `/mcp`에서 Reconnect하거나 15분을 기다린다.
     - PyPI 접근이 제한된 환경에서는 Plugin 대신 `uvx upnote-mcp`나 버전을 고정한 수동 등록을 쓴다.
     - 인증서 설정이 필요한 환경에서는 `claude`를 띄우는 셸에 `UV_SYSTEM_CERTS=1`을 둔다.
     - `@latest` 유지 여부는 사용자가 이 동작을 알고 다시 확인한다.
   - **수용 기준:** 문서에 네트워크 의존, 실패 증상, 복구 방법, 대안이 있다. TASKS에 사용자의 `@latest` 유지(또는 변경) 확인이 기록돼 있다.

2. **Medium · 사용자 위험 수용 필요: 새 PyPI 릴리스가 검토·업데이트 단계 없이 다음 세션에서 바로 실행된다**
   - 위치: `plugins/upnote-mcp/.mcp.json:5`, `docs/SECURITY.md`(해당 설명 없음), `docs/PLAN.md:124`
   - **근거:** 서버는 plugin.json 버전과 상관없이 시작할 때마다 PyPI 최신을 해석한다(지적 1의 재현, 새 캐시에서 `uvx --from upnote-mcp@latest`가 0.6.1로 해석됨). marketplace를 공개하면 `marketplace add`로 설치한 모든 사용자가 이후 게시되는 릴리스를 다음 세션 시작 때 자동으로 실행한다.
   - **완화 요소(확인함):** PyPI 게시는 다음 게이트를 모두 거친다(`.github/workflows/release.yml`, run 48230308667).
     - Trusted Publishing(OIDC, 저장 토큰 없음)
     - `pypi` 환경 승인
     - 태그 커밋이 main의 조상인지 확인
     - CI 성공 확인
     - 배포물 allow-list
   - **남는 위험:**
     - PyPI 계정, GitHub 계정, 게시 경로 중 하나가 탈취되면 피해가 모든 Plugin 사용자에게 바로 퍼진다.
     - 수동 `uvx upnote-mcp` 등록은 캐시된 버전을 계속 쓰므로 노출이 더 작다.
     - PLAN 6.1(124행)은 "검증된 버전을 uvx 인자로 고정"을 권장했지만 사용자 결정으로 바뀌었다. SECURITY.md에는 이 업데이트 모델 설명이 없다.
   - **제안:** 공개를 승인할 때 사용자가 이 위험의 수용 여부를 정하고 TASKS에 남긴다.
     - 유지한다면 SECURITY.md에 "Plugin은 시작할 때마다 최신 PyPI 릴리스를 실행한다. 고정하려면 Plugin 대신 버전을 고정해 수동 등록한다"를 적는다.
     - 대안은 PLAN 원안대로 `.mcp.json`을 검증 버전으로 고정하고 릴리스마다 plugin.json과 함께 올리는 방식이다.
   - **수용 기준:** TASKS에 사용자의 위험 수용(또는 고정 전환) 결정이 기록돼 있다. 유지하는 경우 SECURITY.md에 설명이 있다.

3. **Low · marketplace 항목으로 구성 요소를 덧붙이는 변경을 테스트가 잡지 못한다**
   - 위치: `tests/test_plugin.py:51-63`, `tests/test_plugin.py:26-40`
   - **근거:** 공식 plugins-reference "How entry fields combine with plugin.json"에 따르면, `plugin.json`이 있고 `strict`가 기본값일 때 marketplace 항목의 `commands`·`agents`·`skills`·`outputStyles`·`themes`가 추가되고 `hooks`도 합쳐진다. 현재 테스트의 범위는 다음뿐이다.
     - plugin.json의 키와 plugin 폴더를 제한한다.
     - marketplace 항목은 `name`·`source`·`version`만 확인한다.
   - **재현 조건:** 코드를 읽고 확인했다(실행은 하지 않음). marketplace 항목에 `"skills": [...]`나 `"hooks": {...}`를 넣어도 assert 대상이 아니므로 `tests/test_plugin.py`가 통과한다.
   - **제안:** 항목 키는 `{"name", "source", "description"}`로, 최상위 키는 `{"name", "owner", "description", "plugins"}`(필요하면 `$schema`·`metadata` 추가)로 제한하는 assert를 넣는다. 그러면 SPEC 39행·PLAN 124행의 "Skill·Hook·Agent·자동 권한 없음"이 marketplace 경로에서도 지켜진다.
   - **수용 기준:** 위 키 집합 밖의 필드를 넣으면 테스트가 실패한다.

4. **Low · 수동 등록과의 중복 안내 예시에 README의 기본 명령이 빠져 있다**
   - 위치: `plugins/upnote-mcp/README.md:29`, `docs/INSTALL.md:131-134`, `README.md:36`
   - **재현 조건:** 격리 설정, 신뢰한 임시 폴더, 합성 DB에서 Plugin을 설치한 뒤 local 범위에 수동 서버를 등록하고 `claude mcp list`를 확인했다.

     | local 범위 수동 등록 | `claude mcp list` 결과 |
     |---|---|
     | README 기본 명령 `uvx upnote-mcp` | `plugin:upnote-mcp:upnote`와 `upnote`가 모두 Connected(Tool 두 벌) |
     | `uvx upnote-mcp@latest` | 수동 서버만 남음 |

   - **영향:** 문서의 규칙("다른 명령줄이면 둘 다 실행")은 맞다. 하지만 예시가 `uv run --directory ...`와 버전 고정만 들고 있다. README를 따라 `uvx upnote-mcp`로 등록한 사용자(가장 흔한 경우)는 자기도 해당된다는 것을 알기 어렵다.
   - **제안:** 예시에 "README의 `uvx upnote-mcp` 등록도 여기에 해당한다"를 명시한다.
   - **수용 기준:** plugin README와 INSTALL 3절 예시에 `uvx upnote-mcp`가 나온다.

5. **Low · SSH 키가 없는 환경을 위한 안내가 없다**
   - 위치: `plugins/upnote-mcp/README.md:16`, `plugins/upnote-mcp/README.md:19`, `docs/INSTALL.md:121`
   - **재현 조건:** 셸에서 `claude plugin marketplace add Ddoobyddooby/upnote-mcp#feat/D-06-marketplace`를 실행하되 `GIT_SSH_COMMAND`로 SSH clone이 실패하게 만들었다. `SSH clone failed, retrying with HTTPS` 출력 뒤 성공했다. 셸 경로는 HTTPS로 대체된다.
   - **미검증 경로:**
     - 세션 안에서 `/plugin install ... --marketplace ...`를 쓰는 경로
     - SSH 사전 확인(`ssh -T`) 자체가 실패하는 경로
   - **공식 문서(host-marketplace):** SSH 키가 없는 사용자에게 `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`을 안내하라고 권한다. 공개 저장소는 `https://` URL로 추가하면 SSH를 아예 쓰지 않는다.
   - **제안:** 대안 한 줄을 추가한다: `claude plugin marketplace add https://github.com/Ddoobyddooby/upnote-mcp.git`(또는 `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`).
   - **수용 기준:** 문서에 SSH 없이 쓰는 경로가 있다.

6. **Low · 병합 뒤에도 남는 "병합되면 사용 가능" 문구**
   - 위치: `docs/INSTALL.md:119`, `plugins/upnote-mcp/README.md:12-14`
   - **재현 조건:** 병합 전인 지금 격리 설정에서 기본 ref로 `claude plugin marketplace add Ddoobyddooby/upnote-mcp`를 실행하면 `Marketplace file not found ... .claude-plugin/marketplace.json`으로 실패한다. 그러니 현재 문구는 정확하다.
   - **영향:** 이 문구가 main에 그대로 남으면 "this change"가 가리키는 대상이 사라져, 공개 뒤 독자가 혼란스러울 수 있다.
   - **제안:** 공개 뒤 재검증(D-06 완료 기록) 때 조건 문구를 지우고, 로컬 clone 경로 안내만 남긴다.
   - **수용 기준:** 공개 재검증 뒤 main 문서에 조건부 문구가 없다.

## 참고 (지적 아님)
- `docs/INSTALL.md:18`의 `uvx upnote-mcp  # latest release`는 첫 실행 때만 맞다. 캐시가 있으면 PyPI를 조회하지 않고 캐시된 버전을 실행한다(지적 1의 오프라인 재현에서 정상 시작). D-03 범위의 기존 문구다.
- `claude plugin update`를 적용하려면 재시작이 필요하다(CLI 도움말 "restart required to apply"). 직접 추가한 marketplace의 자동 업데이트는 기본으로 꺼져 있다(공식 문서). 문서에 한 줄 덧붙이면 좋다.
- 로컬 clone 경로로 추가한 marketplace는 버전과 상관없이 현재 파일을 그 자리에서 읽는다(공식 문서 host-marketplace "Release a new version"). INSTALL 129행 "`plugin update` only picks up a new plugin version"은 GitHub로 추가한 경우에만 해당한다.
- `create_note`는 Plugin이 환경 변수를 넣지 않으므로 기본으로 꺼져 있다(직접 확인: Tool 8개, `create_note` 없음).
  - 서버는 `claude`를 띄운 셸 환경을 물려받는다. 그래서 사용자가 셸 전역에 `UPNOTE_MCP_ENABLE_CREATE=1`을 두면 Plugin 서버에서도 켜진다.
  - 문서가 안내하는 활성화 방법은 등록할 때 `-e`로 주는 방식이라, 기본 경로에는 해당하지 않는다.
- uninstall 뒤 Claude Code는 plugin 캐시 사본을 `.orphaned_at` 표시와 함께 남긴다(격리 설정에서 관찰, 정리는 Claude Code가 한다). 문서의 제거 절차와 충돌하지 않는다.
- `claude plugin validate`는 CI에 없다(Claude Code가 필요). 매니페스트 스키마 검증은 수동 단계로 남는다.
- `ICON_MISSING` 경고와 `network.hosts` 미선언은 D-07에서 판단할 항목이다. 자체 marketplace 공개에는 영향이 없다.
- 루트 README에는 Plugin·marketplace 설치 경로 언급이 없다(선택 사항).

## 범위별 결과

### 1. D-06 (PR #28, 6개 파일 +59/-7)
- **사칭:** 문제 없다.
  - 이름 `ddooby-upnote`, owner `Ddooby`, 설명에 "Unofficial"이 있다. claude·anthropic·official 같은 단어가 없다(테스트로 고정).
  - plugin README에 "Unofficial; not affiliated with UpNote"가 있다.
- **개인정보:** PR 전체 diff에서 이메일·사용자 경로 패턴이 0건이다. owner와 author에 email이 없다.
- **공개 시점 문구:** 병합 전 기본 ref add가 실패하는 것을 확인했으므로 현재는 정확하다. 병합 뒤 정리는 지적 6에서 다룬다.
- **업데이트 경로:** 공식 문서(host-marketplace "Release a new version", plugins-reference "Metadata precedence")와 일치한다.
  - plugin.json 버전이 바뀔 때만 새 사본을 받는다.
  - 항목에 version이 없다(테스트로 고정).
  - 서버는 `@latest`다.
  - 설치 뒤 `claude plugin update`는 "already at the latest version (0.6.1)"이었다.
- **세션 안 설치 명령:** `/plugin install upnote-mcp --marketplace Ddoobyddooby/upnote-mcp`는 공식 문서 형식과 같다(v2.1.275 이상). 실행은 미검증이다.
- **설치 사본:** `.mcp.json`, `README.md`, `.claude-plugin/plugin.json` 3개 파일뿐이다.

### 2. D-05
- plugin.json 키는 name·version·description·author·homepage·repository·license·keywords 8개다.
- skills·hooks·agents·commands·settings.json과 userConfig가 없다. 권한 규칙도 없다.
- `claude plugin validate`의 Provides는 mcpServers 1개뿐이다.
- `.mcp.json`은 `uvx upnote-mcp@latest`다(사용자 결정). 설치된 사본의 같은 명령으로 서버를 띄우면 Tool 8개가 나오고 `create_note`는 없다. `get_source_status`는 합성 DB에서 connected·schemaOk였다.
- 중복 안내는 공식 문서(mcp "Scope hierarchy and precedence": plugin은 endpoint로 중복 판정) 및 직접 재현 결과와 일치한다. 예시 보완은 지적 4에서 다룬다.

### 3. D-04
- `registry` job은 다음 조건을 모두 만족한다. `tests/test_registry.py`가 순서와 고정을 검사한다.
  - `needs: publish`
  - `if: github.event_name == 'push' && github.ref_type == 'tag'`
  - 권한은 `contents: read`·`id-token: write`뿐이다.
  - 태그·server.json(최상위와 packages)·pyproject 버전을 대조한다.
  - PyPI의 해당 버전 JSON을 기다린다(최대 약 5분).
  - `MCP_PUBLISHER_VERSION: v1.8.1`을 고정한다.
  - cosign `verify-blob`(발급자와 인증서 ID를 registry release 워크플로의 태그로 고정) → `login github-oidc` → `publish` 순서로 실행한다.
- plugin.json 버전은 registry job이 아니라 build job의 pytest(`test_plugin.py`)가 pyproject와 대조한다. 그래서 버전이 다르면 PyPI 게시 전에 실패한다. 이는 TASKS D-04의 업데이트 절차와 일치한다.
- 정정 절차(같은 버전을 다시 게시하지 않고 새 patch 버전을 낸다)는 TASKS 기록만 확인했고, 실행은 미검증이다.

### 4. 채널 간 일치

| 위치 | 버전 |
|---|---|
| pyproject (`v0.6.1` 태그와 `9334565`) | 0.6.1 |
| server.json 최상위·packages (`v0.6.1`, `9334565`) | 0.6.1·0.6.1 |
| plugin.json (`v0.6.1`, `9334565`) | 0.6.1 |
| `__version__` | 0.6.1 |
| PyPI 최신 (`pypi.org/pypi/upnote-mcp/json`) | 0.6.1 (yanked 아님, 설명에 `mcp-name: io.github.Ddoobyddooby/upnote-mcp`) |
| MCP Registry (`v0.1/servers?search=upnote-mcp`) | 0.6.1, `pypi:upnote-mcp@0.6.1`, stdio, active, isLatest |
| GitHub `v0.6.1` | pre-release, 태그는 `452a985`(main) 가리킴 |

### 5. 배포물
- PyPI 0.6.1 wheel·sdist를 받아 확인했다. sha256이 PyPI digest와 같고, 파일 목록에는 패키지 파일만 있다.
- PR head로 로컬 빌드한 결과도 파일 구성이 같다.
- 둘 다 `plugins/`·`.claude-plugin/`·`server.json`·`.codex-out/`·`tests/`·DB 파일이 없다.

### 6. 보안·공급망
- 워크플로 권한이 최소다. 최상위 `contents: read`, build job은 `actions: read` 추가, publish job은 `id-token: write`, registry job은 `contents: read`·`id-token: write`.
- 서드파티 action 6종의 SHA가 모두 upstream 태그 주석과 일치한다(`gh api repos/<action>/commits/<tag>`).
- `secrets.`를 쓰지 않는다. OIDC와 실행 중에만 유효한 `github.token`만 쓴다. checkout은 `persist-credentials: false`다.
- mcp-publisher v1.8.1 릴리스와 `.sigstore.json` 번들이 실제로 존재한다.
- Plugin은 권한을 자동으로 허용하지 않는다.
- 읽기 전용 문구가 코드와 일치한다. DB 쓰기가 없고, `open_*`은 앱에 URL을 요청할 뿐이며, `create_note`는 기본으로 꺼져 있다.
- 남는 위험은 지적 2에서 다룬다.

### 7. D-03
- `2dfc017..9334565`에서 D-03 대상(README, INSTALL 1~2절, `src/`)은 바뀌지 않았다.
- 사용자 결정(2026-12-08)으로 수용된 미검증 목록은 그대로 유지된다.

## 직접 실행한 검증

1. **5종 검증** (리뷰 worktree, `UV_PROJECT_ENVIRONMENT`와 빌드 출력은 `%TEMP%` 아래)
   - `uv sync --locked`, `uv run ruff check src tests`, `uv run ruff format --check src tests`, `uv run pytest`(**1171 passed, 14 skipped**), `uv build`: 모두 exit 0
   - CI 기준인 `uv run ruff check .`과 `uv run ruff format --check .`도 exit 0
2. **매니페스트 검증**
   - `claude plugin validate <worktree> --strict`(marketplace): 통과
   - `claude plugin validate plugins/upnote-mcp --strict`: 통과(ICON_MISSING 경고 1개, 차단 아님)
   - `--profile directory`: exit 0
3. **공개 조회(GET만)**
   - PyPI JSON, Registry 검색
   - `gh pr view 28`: OPEN, MERGEABLE/CLEAN, head `9334565`
   - `gh pr checks 28`: 7개 pass, run 48237933994
   - `gh run view 48230308667`: 세 작업의 모든 단계 success
   - `gh release view v0.6.1`, `git ls-remote --tags`
4. **버전 대조:** `v0.6.1`과 `9334565`에서 pyproject, server.json(2곳), plugin.json, `__init__`을 대조했다.
5. **배포물:** PyPI 0.6.1 wheel·sdist를 받아 해시를 대조하고 파일 목록을 확인했다. 로컬 빌드 목록도 확인했다. 실행은 하지 않았다.
6. **action SHA:** 6종을 upstream 태그와 대조했다. mcp-publisher v1.8.1 릴리스 자산이 있는지 확인했다.
7. **설치 흐름** (`CLAUDE_CONFIG_DIR`를 `%TEMP%`의 임시 폴더로 격리, 임시 프로젝트에서 `--scope project`)
   - 기본 ref add: 실패(병합 전)
   - 브랜치 ref add: SSH clone 실패를 모사했고 HTTPS로 대체돼 성공
   - install → list(0.6.1, `uvx upnote-mcp@latest`) → 설치 사본의 명령으로 MCP 클라이언트 연결(합성 DB, Tool 8개, `create_note` 없음, `get_source_status` connected) → update(already latest) → disable → enable → uninstall → 재설치 → uninstall → marketplace remove: 모두 성공
   - 프로젝트 설정이 비워진 것을 확인했다.
8. **중복 처리** (격리 설정, 신뢰한 임시 폴더, 합성 DB, `claude mcp list`)
   - Plugin만: Connected
   - Plugin + 수동 `uvx upnote-mcp`: 둘 다 Connected
   - Plugin + 수동 `uvx upnote-mcp@latest`: 수동 서버만
9. **uvx 동작** (새 uv 캐시, `%TEMP%`)
   - `UV_SYSTEM_CERTS` 없이 첫 설치: 성공(0.6.1)
   - 연결을 막았을 때 형태별 비교: 지적 1의 표와 같다.
10. **원상태 확인:** 7·8 전후로 `~/.claude/settings.json`, `~/.claude/plugins/known_marketplaces.json`, `~/.claude/plugins/installed_plugins.json`의 sha256이 같았다. `~/.claude/plugins/cache/ddooby-upnote`는 없었다.
    - 사용자 user 범위 `upnote` 등록은 건드리지 않았다.
    - 실DB 읽기, UpNote 앱 실행, `create_note`·`open_*` 호출은 하지 않았다.
    - 임시 폴더와 캐시는 삭제했다.

## 보고된 증거(요청서 6절) 대조

| 보고 내용 | 대조 결과 |
|---|---|
| 5종 검증 1171/14 | 직접 재현, 일치 |
| CI 7개 성공 | gh로 확인, 일치 |
| validate --strict 통과 | 직접 재현, 일치 |
| add → … → remove | GitHub 브랜치 경로는 직접 재현(일치). 로컬 clone 경로는 재현하지 않음 |
| Plugin 서버 단독 `claude -p` 호출 | `claude -p`는 재현하지 않음. 대신 Claude Code `mcp list`의 Connected와 같은 명령의 MCP 클라이언트로 Tool 8개 확인(합성 DB) |
| PyPI 표식, Registry active·isLatest, run 48230308667 | 직접 확인, 일치 |
| mcp-publisher checksum·validate | 재현하지 않음. 릴리스와 sigstore 번들이 있는 것만 확인 |

## 미검증
- 세션 안 `/plugin` 동작: Discover 검색(DA-04의 "검색"), `/plugin install ... --marketplace ...`, 세션 안 SSH→HTTPS 대체
- `claude -p` 실제 Tool 호출, 실DB, macOS, TCC
- plugin.json 버전을 올렸을 때 update가 전달되는지. 공식 문서는 동작을 설명하지만 실행하지 않았다.
- 병합 뒤 기본 ref(main)로 add하는 경로. 공개 뒤 재검증 대상이다.
- SSH 키가 아예 없는 PC(`ssh -T` 사전 확인 자체가 실패하는 경우). SSH clone 실패만 모사했다.
- uvx·uv가 설치되지 않은 PC의 오류 경로. 인증서 검사 프록시가 있는 PC에서 `UV_SYSTEM_CERTS`가 필요한지.
- Registry·PyPI 게시를 다시 실행하는 것(관찰 결과만 확인)과 Registry 정정 절차의 실제 실행

## 보류·해제 조건
- **사전 게이트: 해제.** 보류 사유에 해당하는 결함이 없다.
- **공개(병합) 승인 때 사용자 확인 권고:** 지적 1·2. `@latest`를 유지한다면 네트워크 의존과 자동 실행 위험을 수용하는지 확인한다. 문서 보완(지적 1·2, 필요하면 3~5)을 병합 전 PR #28에 넣을지, 후속 PR로 할지도 결정한다.
- **공개 뒤 재검증(D-08 최종 판정 전):**
  - 깨끗한 설정에서 기본 ref로 `claude plugin marketplace add Ddoobyddooby/upnote-mcp` → `claude plugin install upnote-mcp@ddooby-upnote` → `claude mcp list` Connected → uninstall·remove를 확인한다.
  - 지적 3~6이 반영됐는지 확인한다.
  - D-07의 외부 심사 결과는 이 자체 채널 QA와 따로 기록한다.

## 재리뷰 1

- 대상: PR #28 HEAD `6592f24`. 지난 리뷰 이후 범위는 `9334565..6592f24`다.
  - `26173a7`: `.mcp.json` 버전 고정
  - `cc4ac2d`: 테스트
  - `6592f24`: 문서
  - `4e09ed7`: origin/main(PR #29, `40a28ce`) 병합. 들어온 변경은 AGENTS.md·CLAUDE.md·WORKFLOW.md의 claude-review 역할 규칙뿐이고, D-06 판정 대상이 아니다. 이 재리뷰는 그 규칙(codex-main 규칙·산출물 형식·품질 게이트를 그대로 적용)에 따라 수행했다.
- 판정: 파일 첫 두 줄은 이 재리뷰 기준이다.
  - 기존 Medium 1·2와 Low 3~5는 해소됐다.
  - 버전 고정 때문에 새 Medium 1건(지적 7)이 생겼다. 이번 공개(0.6.1은 이미 PyPI에 있음)에는 해당하지 않고 다음 릴리스부터 해당하므로, 사전 게이트 해제를 유지한다.
  - Low 6은 합의대로 공개 뒤 재검증 때 처리한다.

### 기존 지적 확인

| 지적 | 대응 | 확인 결과 |
|---|---|---|
| Medium 1 (PyPI에 닿지 못하면 시작 실패) | `.mcp.json`을 `uvx upnote-mcp==0.6.1`로 고정(사용자 결정) | **해소.** 새 uv 캐시에서 시험했다. 캐시 없이 연결을 막으면 exit 2로 실패한다(첫 설치는 네트워크 필요, 문서와 일치). 캐시가 있으면 연결을 막아도 exit 0으로 정상 시작한다(2.3초). Claude Code에서도 연결을 막은 상태로 `claude mcp list`를 실행하면 `plugin:upnote-mcp:upnote: uvx upnote-mcp==0.6.1 - Connected`였다. |
| Medium 2 (새 릴리스 자동 실행) | 버전 고정으로 새 서버 버전은 plugin update로만 전달 | **해소.** 서버 버전은 저장소가 plugin.json·`.mcp.json` 버전을 올리고, 사용자가 update하거나 스스로 켠 auto-update가 돌 때만 바뀐다. 문서(`plugins/upnote-mcp/README.md:24-27`, `docs/INSTALL.md:128-130`)와 일치한다. |
| Low 3 (marketplace 항목 키) | 항목 키를 `{name, source, description}`로 제한(`tests/test_plugin.py:64`) | **해소.** 최상위 키는 여전히 제한하지 않는다(아래 참고). |
| Low 4 (중복 안내 예시) | `plugins/upnote-mcp/README.md:32-36`, `docs/INSTALL.md:134-136` | **해소.** Plugin과 수동 `uvx upnote-mcp`는 둘 다 Connected였다. Plugin과 완전히 같은 수동 `uvx upnote-mcp==0.6.1`은 중복으로 처리돼 수동 서버만 남았다. 문서 예시(`uvx upnote-mcp`, `@latest`, `uv run`)는 모두 "둘 다 실행"에 해당해 정확하다. |
| Low 5 (SSH 없는 환경) | `plugins/upnote-mcp/README.md:20-22`, `docs/INSTALL.md:130-132` | **셸 경로는 해소.** 문서에 적힌 `https://github.com/Ddoobyddooby/upnote-mcp.git`(`#feat/D-06-marketplace` 추가)로 SSH 없이 HTTPS clone → add → install까지 성공했다. 세션 안 `/plugin`은 문서에 "unchecked"로 적힌 대로 미검증이다. |
| Low 6 (병합 뒤 남는 문구) | 공개 뒤 재검증 때 처리(합의) | **보류 유지.** `docs/INSTALL.md:119`, `plugins/upnote-mcp/README.md:12-14` |

- 릴리스 때 `.mcp.json`을 빠뜨리지 않는 것은 보장된다. `tests/test_plugin.py:43-53`이 `.mcp.json`의 고정 버전, plugin.json, pyproject가 같은지 강제하기 때문이다. 이 테스트는 CI와, release.yml build job의 pytest(PyPI 게시 전)에서 모두 돈다.
- 문서에 남은 `@latest`를 저장소 전체에서 찾아봤다(`.codex-out`·`dist` 등 제외). Plugin 동작을 `@latest`로 설명하는 문구는 없다. 남은 것은 다음뿐이다.
  - CHANGELOG의 Changed 항목과 0.6.1 기록
  - TASKS의 과거 기록
  - 수동 등록 예시
  - 테스트 주석

### 새 지적

7. **Medium · 릴리스 때마다 "main 병합 ~ PyPI 게시" 사이에 설치·업데이트하면 Plugin 서버가 시작되지 않는다**
   - 위치: `plugins/upnote-mcp/.mcp.json:5`, `tests/test_plugin.py:43-53`, `.github/workflows/release.yml:43-52`, `docs/TASKS.md:118`
   - **근거:**
     - 테스트가 고정 버전과 pyproject 버전이 같기를 강제한다. 그래서 버전 PR이 main에 병합되는 순간 main의 Plugin은 아직 PyPI에 없는 새 버전을 가리킨다.
     - release.yml의 "Tagged commit must be on origin/main" 게이트 때문에 버전 올림은 반드시 PyPI 게시보다 먼저 main에 들어간다.
     - marketplace는 기본으로 main HEAD를 따른다. 그래서 이 사이에 다음을 하면 게시되지 않은 버전을 고정한 Plugin을 받는다.
       - `claude plugin install`
       - `claude plugin marketplace update` 뒤 `claude plugin update`
       - 사용자가 켠 auto-update
   - **재현 조건:** PyPI에 없는 버전으로 `uvx upnote-mcp==0.6.2`를 실행하면 `error: No solution found when resolving tool dependencies ... there is no version of upnote-mcp==0.6.2`, exit 1(0.1초)이다. Plugin 서버도 같은 명령이므로 실패한다. 공식 문서상 실패한 plugin stdio 서버는 이후 15분 동안 연결을 건너뛴다.
   - **영향:**
     - 0.6.1 때는 main CI 시작(04:37:26)부터 Registry 게시(04:43:06)까지 약 6분이었다. 보통은 짧다.
     - 그러나 `pypi` 환경 승인이 늦어지거나 게시가 실패·중단되면, 그동안 새로 설치하거나 업데이트하는 모든 사용자의 Plugin이 동작하지 않는다. 바로잡을 때까지 main은 게시되지 않은 버전을 가리킨다.
     - 게시 뒤에도 15분 건너뛰기와 uv 인덱스 캐시 때문에 복구가 늦어질 수 있다(uv 쪽은 확인 필요).
     - `@latest`일 때는 없던 위험이다.
   - **제안:**
     - **최소 대응(절차):** TASKS D-04 업데이트 절차에 다음을 추가한다.
       - 버전 PR을 병합하면 바로 태그를 push하고 `pypi` 승인까지 지체 없이 진행한다.
       - 게시 뒤 `uvx upnote-mcp==<버전>`과 marketplace 설치를 확인한다.
       - 게시가 실패하거나 중단되면 main의 고정 버전을 바로 되돌리거나 다음 patch 버전으로 정정한다.
     - **구조적 대응(선택, 확인 필요):** 둘 중 하나를 쓴다. 어느 쪽이든 `tests/test_plugin.py`의 source 검사도 바꿔야 한다.
       - marketplace 항목의 source가 게시된 릴리스 ref를 가리키게 하고, 게시 뒤 ref를 올린다.
       - 게시 뒤에 갱신하는 `stable` 브랜치를 두고, 사용자가 `#stable`로 add하게 안내한다.
   - **수용 기준:** 다음 릴리스 전에 TASKS(또는 릴리스 절차 문서)에 위 절차가 있다. 다음 릴리스 기록에 게시 뒤 Plugin 설치 확인이 남는다.
   - 이번 공개(PR #28 병합)에는 해당하지 않는다. 0.6.1은 이미 PyPI에 있어 반영 보류 사유가 아니다.

### 참고 (지적 아님)
- 수동 등록이 Plugin과 완전히 같은 명령(`uvx upnote-mcp==0.6.1`)이면 중복으로 처리돼 수동 서버만 남는다(직접 확인). CHANGELOG 15행 "both servers now run"과 문서 예시는 흔한 등록 형태를 기준으로 정확하다.
  - TASKS 151행 기록상 사용자 본인의 등록은 `uvx upnote-mcp@latest`다. Plugin을 설치하면 둘 다 실행되므로 하나를 정리해야 한다(문서에 안내 있음).
- 버전을 고정하면 서버 보안 수정도 Plugin 업데이트를 거쳐야 전달된다. 직접 추가한 marketplace는 자동 업데이트가 기본으로 꺼져 있다(공식 문서). 필요하면 `/plugin` → Marketplaces에서 자동 업데이트를 켜는 방법을 안내할 수 있다.
- marketplace 최상위 키는 제한하지 않는다. 구성 요소를 덧붙일 수 있는 키는 항목에 있으므로 영향은 작다. 원하면 `{"name", "owner", "description", "plugins"}`로 제한할 수 있다.
- `4e09ed7`의 메시지는 `[merge(...)]` 형식이 아니다. 이미 push된 커밋이므로 규칙에 따라 고치지 않는 것이 맞다.
- 지난 리뷰의 나머지 참고 항목은 그대로다: INSTALL 18행 "latest release", update 뒤 재시작 필요, `validate`가 CI에 없음, ICON_MISSING, `network.hosts`.

### 직접 실행한 검증 (재리뷰 1)
1. **5종 검증** (`6592f24`): sync, ruff check, ruff format, pytest(**1171 passed, 14 skipped**), build가 모두 exit 0이다. CI 기준인 ruff `.`도 exit 0이다. 빌드 배포물에 허용 목록 밖 파일이 없다.
2. **`claude plugin validate --strict`:** marketplace 통과, plugin 통과(Provides `uvx ["upnote-mcp==0.6.1"]`, ICON_MISSING 경고만).
3. **PR 상태:** `gh pr view/checks 28`에서 head `6592f24`, MERGEABLE/CLEAN, CI 7개 SUCCESS(run 48245943693, headSha 일치).
4. **`@latest` 잔존 검색:** 위 결과와 같다.
5. **uvx** (새 uv 캐시)

   | 조건 | 결과 |
   |---|---|
   | 캐시 없음 + 연결 차단 | exit 2 |
   | 네트워크 정상 | exit 0 |
   | 캐시 있음 + 연결 차단 | exit 0 (2.3초) |
   | `==0.6.2` (PyPI에 없는 버전) | exit 1 |

6. **Claude Code** (격리 `CLAUDE_CONFIG_DIR`, 신뢰한 임시 폴더, 합성 DB, `--scope project`)
   - `https://…/upnote-mcp.git#feat/D-06-marketplace`로 add → install. 설치 사본의 `.mcp.json`은 `uvx upnote-mcp==0.6.1`이다.
   - 같은 명령으로 MCP 클라이언트를 연결하면 Tool 8개, `create_note` 없음, `get_source_status` connected·schemaOk다.
   - `claude mcp list` 결과:

     | 구성 | 결과 |
     |---|---|
     | Plugin만 | Connected |
     | Plugin만, 연결 차단(캐시 있음) | Connected |
     | + 수동 `uvx upnote-mcp` | 둘 다 Connected |
     | + 수동 `uvx upnote-mcp==0.6.1` | 수동 서버만 |

   - 이어서 uninstall → marketplace remove까지 성공했다.
7. **원상태:** 사용자 `~/.claude` 파일 3개의 sha256이 전후로 같다. `~/.claude/plugins/cache/ddooby-upnote`는 없다. 임시 폴더와 uv 캐시는 삭제했다. 사용자 `upnote` 등록, 실DB, UpNote 앱은 건드리지 않았다.

### 보고된 증거 대조 (재리뷰 1)

| 보고 내용 | 대조 결과 |
|---|---|
| claude-main 5종 검증 1171/14 | 직접 재현, 일치 |
| validate --strict 2종 통과 | 직접 재현, 일치 |
| 로컬 marketplace → `claude -p`에서 8개, connected | `claude -p`는 재현하지 않음. 대신 GitHub 브랜치(HTTPS) 설치, `mcp list` Connected, MCP 클라이언트로 Tool 8개 확인 |
| 사용자 등록(`@latest`)과 Plugin이 둘 다 뜸 | 같은 구조(수동 `uvx upnote-mcp`)로 재현, 일치. 명령줄이 다르면 둘 다 뜨고 같으면 하나만 남는 것까지 확인. `@latest` 형태 자체는 재현하지 않음 |
| sha256 원복 | 이 세션에서 실행한 부분은 직접 확인 |

### 미검증 (재리뷰 1 기준)
- 이번에 해소된 항목: SSH 없이 HTTPS로 추가하는 셸 경로(문서의 https URL)
- 남은 항목:
  - 세션 안 `/plugin` 동작
  - `claude -p` 실제 호출
  - plugin.json 버전을 올렸을 때 update가 전달되는지(지적 7과 함께 다음 릴리스에서 확인 권장)
  - 병합 뒤 기본 ref(main)로 add하는 경로
  - macOS, uv가 없는 PC, 인증서 검사 프록시 환경, 실DB, TCC

### 보류·해제 조건 (재리뷰 1)
- **사전 게이트: 해제 유지.** 지난 리뷰의 "공개 승인 때 사용자 확인 권고(지적 1·2)"는 사용자 결정(버전 고정)으로 해소됐다.
- **다음 릴리스 전 조건:** 지적 7의 절차를 반영한다.
- **공개 뒤 재검증:** 지난 리뷰의 항목에 더해 다음을 확인한다.
  - 지적 6의 문구 정리
  - 기본 ref로 설치했을 때 설치 사본의 `.mcp.json`이 `uvx upnote-mcp==0.6.1`인지

## 공개 후 재검증

- 대상: main `8b8f72b`. 사용자 승인(2026-12-09)으로 PR #28을 병합한 커밋이다(07:08:06Z). 부모는 `40a28ce`(main)와 `129afa1`(PR head)이다.
- 재리뷰 1 이후 추가된 커밋은 `129afa1`(`[docs(D-06)] release steps for the pinned plugin version`, `docs/TASKS.md` 1줄) 하나다. 병합 뒤에 확인했다.
  - `6592f24`와 `8b8f72b`의 차이는 이 TASKS 1줄뿐이다.
  - 내용은 지적 7의 최소 절차(병합 직후 태그·`pypi` 승인, 게시 뒤 `uvx upnote-mcp==<버전>`과 marketplace 설치 확인, 실패하면 되돌리거나 다음 patch로 정정)와 선택안(게시된 ref 또는 `stable` 브랜치)을 그대로 담고 있다.
- 판정
  - **자체 채널(D-06): 통과.** 공개된 기본 ref로 검색, 설치, 서버 연결, 업데이트 확인, 제거가 모두 정상이다.
  - 파일 첫 두 줄은 그대로 둔다. Low 6(문구 정리 예정)과 지적 7의 다음 릴리스 실행 확인이 남아 있다.
  - 최종 D-08 판정은 D-07(공식 Marketplace) 결과가 나온 뒤에 내린다.

### 확인 결과
1. **main CI:** run 48249415537(push, headSha `8b8f72b`)에서 ubuntu 3.12/3.13/3.14, macOS 3.12/3.14, Windows 3.12/3.14 7개 작업이 모두 success다. macOS 러너 대기 안내는 실행 결과와 관계없다.
2. **기본 ref, GitHub 축약형:** 격리한 `CLAUDE_CONFIG_DIR`, 신뢰한 임시 폴더, 합성 DB, 새 uv 캐시, `--scope project`에서 진행했다.
   - `claude plugin marketplace add Ddoobyddooby/upnote-mcp`: 성공. 이 PC는 GitHub SSH 키가 있어 SSH로 clone했다. 기록된 source는 `github`, `Ddoobyddooby/upnote-mcp`이고 ref는 없다(기본 브랜치).
   - **검색:** `claude plugin list --available --json`에 `upnote-mcp@ddooby-upnote`가 보인다(설명 "…read-only MCP server, unofficial, macOS and Windows", source `./plugins/upnote-mcp`). 대화형 `/plugin` Discover 화면은 미검증이다.
   - `claude plugin install upnote-mcp@ddooby-upnote --scope project`: 성공. 버전 0.6.1, enabled, 서버 명령 `uvx upnote-mcp==0.6.1`.
   - **설치 사본:** `.mcp.json`, `.claude-plugin/plugin.json`, `README.md`가 main `8b8f72b`의 `plugins/upnote-mcp/` 내용과 같다(줄바꿈 정규화 후 비교). 그 밖에는 Claude Code가 만드는 `.in_use` 표시뿐이다.
   - **서버:** 설치 사본의 명령으로 MCP 클라이언트를 연결했다. 새 uv 캐시라 PyPI에서 0.6.1을 내려받았다. Tool 8개, `create_note` 없음, `get_source_status` connected·schemaOk(합성 DB).
   - `claude mcp list`: `plugin:upnote-mcp:upnote: uvx upnote-mcp==0.6.1 - Connected`
   - `claude plugin update`: "already at the latest version (0.6.1)"
   - uninstall → marketplace remove → `marketplace list`가 `[]`: 모두 성공
3. **기본 ref, HTTPS URL:** `claude plugin marketplace add https://github.com/Ddoobyddooby/upnote-mcp.git`가 HTTPS로 clone해 성공했다(기록된 source는 `git`, ref 없음). 이어서 install → `mcp list` Connected → uninstall → remove까지 성공했다. 끝난 뒤 프로젝트 설정의 `enabledPlugins`와 `extraKnownMarketplaces`가 비었다.
4. **공개 시점 채널 일치:**

   | 위치 | 버전 |
   |---|---|
   | PyPI 최신 | 0.6.1 |
   | Registry `io.github.Ddoobyddooby/upnote-mcp` | 0.6.1 (active, isLatest) |
   | main `8b8f72b`: pyproject·server.json·plugin.json | 0.6.1 |
   | main `8b8f72b`: Plugin 고정 버전 | `==0.6.1` |

   저장소는 PUBLIC, 기본 브랜치는 main이다(`gh repo view`).
5. **Low 6 문구:** main의 `docs/INSTALL.md:119`("Available once this change is merged into `main`; until then use a local clone…")와 `plugins/upnote-mcp/README.md:12-14`는 사실과 맞다. 병합이 끝났고 GitHub 기본 ref로 설치되는 것을 확인했다. 다만 "until then / before that" 조건은 이제 의미가 없다. claude-main의 별도 문서 PR로 정리할 예정이다(PR 번호 미정).
6. **지적 7 상황 재현 (로컬 marketplace 사본):** main `8b8f72b`의 marketplace를 임시 폴더로 꺼내고, 그 사본만 고쳐 "버전 PR은 병합됐고 PyPI 게시는 아직"인 상태를 만들었다(격리 설정, 합성 DB, 새 uv 캐시, `--scope project`). 저장소는 건드리지 않았다.

   | 단계 | 결과 |
   |---|---|
   | 0.6.1 그대로 설치 | 서버 Connected |
   | 사본의 plugin.json·`.mcp.json`을 0.6.2(PyPI에 없음)로 올림 → `marketplace update` → `plugin update` | "updated from 0.6.1 to 0.6.2"로 업데이트는 성공. 서버는 `Failed to connect — CONNECTION_CLOSED` |
   | 같은 상태에서 지우고 새로 설치 | 설치는 성공. 서버는 Failed |
   | 사본을 0.6.1로 되돌림 → `marketplace update` → `plugin update` | "updated from 0.6.2 to 0.6.1"(낮은 버전으로도 업데이트됨). 서버 Connected |

   - `claude mcp list`는 바로 앞 실행에서 실패했어도 다음 실행에서 다시 연결했다. 세션 안의 15분 건너뛰기는 미검증이다.
7. **원상태:** 두 시험 모두 사용자 `~/.claude` 파일 3개의 sha256이 전후로 같다. `~/.claude/plugins/cache/ddooby-upnote`는 없다. 임시 폴더와 uv 캐시는 삭제했다. 사용자 `upnote` 등록, 실DB, UpNote 앱은 건드리지 않았다.

### 참고
- `129afa1`의 "Plugin 설치·업데이트가 실패한다"는 실제로는 "설치·업데이트는 성공하고 서버가 시작되지 않는다"이다(위 6). 절차 자체는 맞다.
- 게시를 중단하고 main을 되돌리면, 그 사이에 설치·업데이트한 사용자는 `marketplace update` → `plugin update`를 다시 해야 복구된다. 되돌린 버전으로도 업데이트되는 것은 위 6에서 확인했다. 직접 추가한 marketplace는 자동 업데이트가 기본으로 꺼져 있으므로, 되돌릴 때는 이 안내를 릴리스 노트 등에 남기는 것이 좋다.
  - 게시가 늦어져도 결국 성공하면 고정한 버전이 PyPI에 생기므로 사용자는 따로 할 일이 없을 것으로 본다. 직접 재현하지는 않았다. uv 인덱스 캐시나 세션 안 15분 건너뛰기 때문에 복구가 늦어질 수 있다(확인 필요).
- 지적 7의 수용 기준 가운데 "TASKS에 절차 기록"은 충족됐다. "다음 릴리스 기록에 게시 뒤 Plugin 설치 확인"은 다음 릴리스 때 확인한다.

### 미검증 (공개 후)
- 대화형 `/plugin` 화면: Discover 검색, 세션 안 `--marketplace` 설치, 세션 안 SSH→HTTPS 대체
- `claude -p` 실제 Tool 호출(대신 `mcp list` Connected와 MCP 클라이언트로 확인)
- SSH 키가 없는 PC의 축약형 add(이 PC는 SSH로 clone)
- macOS, uv가 없는 PC, 인증서 검사 프록시 환경, 실DB, TCC
- GitHub source에서 plugin 버전을 바꿨을 때 update 전달(로컬 사본으로는 위 6에서 확인, GitHub 경로는 다음 릴리스)

## 최종 채널 검증 (Windows)

지적 있음

### 범위·환경

- 대상: main `3f5eeb2ea46f747539a36611d1d74c8e8a616159`(v0.6.3). Claude Code 2.1.341, uv/uvx 0.13.13.
- 검증은 별도 `CLAUDE_CONFIG_DIR`, 임시 프로젝트, 분리된 `UV_CACHE_DIR`, Release 합성 DB로 수행했다. 샘플 DB SHA-256은 요청값 `9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553`과 일치했고 검증 뒤에도 동일했다. 임시 설정·프로젝트·캐시는 제거했다. 실제 UpNote 앱·DB는 사용하지 않았다.

### Marketplace·Plugin 흐름

- `claude plugin marketplace add Ddoobyddooby/upnote-mcp --scope project`와 `claude plugin install upnote-mcp@ddooby-upnote --scope project` 성공. clone된 기본 ref는 대상 main `3f5eeb2`와 같다.
- 설치본 버전 `0.6.3`. `icon.png`가 marketplace 원본과 설치본에서 SHA-256 일치(`135a51c4f754aaa47d7424913bb84ebd7802129747c13028a01ee8bc22d6f054`); `network.hosts`에 `pypi.org`, `files.pythonhosted.org`가 남아 있다.
- MCP stdio 직접 초기화는 성공: Tool 9개, `create_note`의 `_meta`에 `anthropic/requiresUserInteraction: true`, 샘플 DB `get_source_status` 오류 없음. 따라서 매니페스트·아이콘·hosts가 서버 설치 및 직접 로드에 문제를 일으키지 않는 것은 확인했다.
- Update는 `already at the latest version (0.6.3)`로 정상 종료(상위 버전으로의 전환 자체는 없음). Disable 후 `enabled=false`, enable 후 `enabled=true`. Uninstall → 0.6.3 재설치 → uninstall → project scope marketplace remove 모두 성공했고 마지막 목록은 비어 있다.
- **Claude Code의 Connected 표시는 확인되지 않았다.** `claude mcp list`는 임시 프로젝트가 신뢰되지 않아 `Not checked (folder not trusted)`를 반환했다. 해당 폴더에서 `claude`를 시작해 신뢰 화면을 확인하려 했지만 `api.anthropic.com: ECONNREFUSED`로 시작이 중단됐다. MCP 프로토콜 직접 연결은 성공했으나 CLI의 Connected 표시는 대체 증거로 간주하지 않는다.

### Windows uv TLS 경로

- 빈 분리 캐시에서, TLS 환경 변수 없이 `uvx upnote-mcp==0.6.3`이 PyPI 패키지를 내려받고 30개 패키지를 설치했다. `invalid peer certificate: UnknownIssuer`는 재현되지 않았다.
- 별도 빈 캐시에서 `UV_SYSTEM_CERTS=1`로 같은 MCP stdio 연결도 성공했다.
- 따뜻한 분리 캐시에서는 `UV_SYSTEM_CERTS` 없이 `UV_OFFLINE=1`을 설정해도 같은 uvx 명령이 초기화되고 Tool 9개를 반환했다. 따라서 이 실행 환경에서는 캐시 유무와 관계없이 TLS 실패가 없었고, 사용자용 TLS 우회 안내가 필요한 증거도 얻지 못했다. 프록시·인증서 번들 환경 변수는 설정돼 있지 않았다. claude-main이 보고한 UnknownIssuer와의 환경 차이는 확인 필요다.

### 지적 사항

1. **높음 · 사용자 Claude 설정 해시가 검증 중 달라짐** (`~/.claude.json`, JSON 설정 파일이라 줄 번호 없음). 시작 SHA-256 `bfa4e8402c9ce1faf88d069cf97b2da0ec2a211ec72582189eb457184dd029c2`, 종료 `1e0d0c24ba9bb5f8bd883aa875288efe4d5bee462b65dcb5b54271e43469a482`. `~/.claude/settings.json`, `~/.claude/plugins/known_marketplaces.json`, `~/.claude/plugins/installed_plugins.json`은 시작·종료 해시가 각각 동일했다. 이 세션에서 `claude plugin marketplace list --json` 한 번을 격리 변수 없이 실행한 사실이 있어 사용자 설정 변경의 후보 원인이지만, 어느 호출이 파일을 바꿨는지는 확정하지 못했다. 시작 해시와 일치하는 백업은 없고 더 오래된 백업만 있어 임의 복원은 하지 않았다. **수정 제안·해제 조건:** 사용자가 본인의 안전한 백업과 현재 `.claude.json`을 대조해 필요한 경우 복원한다. 재검증 때는 첫 Claude 호출부터 `CLAUDE_CONFIG_DIR`를 강제하고, 설정 해시 불일치가 없어야 한다.
2. **중간 · Claude Code의 실제 MCP Connected 표시 미검증** (`plugins/upnote-mcp/.mcp.json:3`은 `uvx` 실행 명령). 재현: `claude mcp list`가 임시 폴더 미신뢰로 `Not checked`를 반환했고, Claude TUI 시작은 Anthropic API 연결 거부로 중단됐다. **제안·수용 기준:** 네트워크가 가능한 신뢰된 격리 프로젝트에서 `claude mcp list`의 `Connected`와 Tool 표시를 다시 확인한다. 현 재현은 플러그인 결함을 입증하지 않으며 직접 MCP 연결·Tool 검증은 통과했다.

### 미검증·종합 판정

- UnknownIssuer 원래 증상은 현재 PC 실행 환경에서 재현되지 않았다. 다른 인증서 검사 프록시 환경에서의 동작은 미검증이다.
- Windows 항목은 사용자 설정 불일치와 Claude CLI Connected 미확인 때문에 **통과로 판정하지 않는다**. 사용자 설정 파일을 임의 복원하지 않았고, macOS 분담(B)과 합친 D-08 전체 판정은 claude-main이 결정해야 한다.

## 최종 채널 검증

지적 있음
최종 게이트: 보류

- 대상은 `main 5a5b59e`, 게시 태그 `v0.6.3 → 76e9aeb`, 공개 `directory 205ab55`다. macOS에서 직접 확인한 결과와 같은 파일의 Windows 분담(A)을 합쳤다. 대상은 PyPI·MCP Registry·자체 Marketplace 세 채널이다.

### macOS 직접 확인

| 범위 | 결과 |
|---|---|
| ① 공개 PyPI | 캐시 없는 `uvx --no-cache upnote-mcp==0.6.3`의 MCP initialize 버전 0.6.3, 기본 Tool 8개, 생성 활성화된 플러그인 명령은 9개다. 여덟/아홉 Tool 모두 title과 annotations가 일치했다. 읽기 6개는 readOnlyHint=true, 열기 2개 및 생성은 false이고 destructiveHint는 모두 false다. 생성 Tool의 `_meta.anthropic/requiresUserInteraction=true`를 확인했다. 6개 읽기 Tool을 호출했고 열기·생성은 호출하지 않았다. [PyPI 0.6.3](https://pypi.org/project/upnote-mcp/0.6.3/) |
| ② MCP Registry·버전 | 공개 검색에서 `io.github.Ddoobyddooby/upnote-mcp` 0.6.3이 active·isLatest이고 `upnote-mcp@0.6.3` PyPI stdio로 등록됐다. `server.json`의 서버·패키지와 pyproject, 공개 Marketplace 및 `directory`의 plugin.json/.mcp.json을 대조했다. [Registry 공개 응답](https://registry.modelcontextprotocol.io/v0.1/servers?search=upnote-mcp) |
| ③ 자체 Marketplace | Claude Code 2.1.341, 별도 `CLAUDE_CONFIG_DIR` 및 임시 project scope. 공개 HTTPS URL의 add→install→marketplace update→plugin update(이미 0.6.3)→disable/enable→uninstall→재설치→uninstall→marketplace remove를 실행했다. disable/enable의 상태 전환과 마지막 카탈로그·플러그인·MCP 등록 소거를 확인했다. 공개 clone은 `5a5b59e`. 설치본 PR #40 아이콘 해시 `135a51c4f754aaa47d7424913bb84ebd7802129747c13028a01ee8bc22d6f054`는 main 및 directory와 동일하고, hosts 두 항목도 유지됐다. 설치본의 MCP 명령을 직접 시작해 Tool 9개 및 읽기 호출을 확인했다. **CLI 자체 Connected는 아래와 같이 미검증이다.** |
| ④ Codex 등록 | Codex CLI 0.174.0, 별도 `CODEX_HOME`에서 INSTALL §3 형태로 0.6.3 pin을 add/list/get/remove 했다. test entry의 command·args·enabled와 제거 후 빈 목록을 확인했다. 모델 호출은 이 범위에 포함하지 않았다. |
| ⑤ 품질·배포물 | `uv sync --locked`, Ruff check/format `.`, pytest **1,221개**, `uv build`, twine strict가 통과했다. main·태그 커밋·PR #40 CI 각각 7/7, Release의 빌드·PyPI·Registry job이 모두 성공했다. 실제 공개 wheel/sdist를 PyPI 메타데이터의 SHA-256과 대조한 뒤, 로컬 빌드와 바이트 단위로 일치하며 양쪽 모두 release.yml의 allow-list를 통과함을 확인했다. 별도 export한 `directory`에서 plugin strict directory와 marketplace strict 검사가 통과했다. [main CI](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/48505610948) · [태그 CI](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/48334845454) · [PR #40 CI](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/48445299636) · [Release](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/48338631034) |
| ⑥ 권한·보안 | 릴리스 샘플의 SHA-256은 공시값과 전후 모두 동일하고, 샘플·정책 합성 DB의 논리 dump가 전후 동일했다. 공개 wheel의 별도 합성 DB 스냅샷은 `query_only=1`, 행 조건이 거짓인 UPDATE도 읽기 전용 오류로 거부했다. 샘플은 공개 메모 12건, 잠금/비허용 스페이스 등을 포함한 정책 fixture는 기대 공개 메모 22건만 반환했다. 보호 ID 30건 대 미존재 조회와 금지 마커 38건의 검색을 대조했고, 실사용 경로·DB 경로·보호 마커가 결과 및 stderr에서 관찰되지 않았다. 실제 UpNote 앱·DB는 사용하지 않았다. [릴리스 샘플](https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.6.3) |

### Windows 지적과 최종 판정

1. **Windows 지적 1, 설정 손상을 근거로 한 High 보류는 해제.** (A)의 사용자 설정·Marketplace·플러그인 파일은 동일했고, 상태 파일 `~/.claude.json`의 해시 변경만 관찰됐다. 다른 세션도 같은 파일을 갱신했다는 claude-main 관찰은 가능한 설명이지만, Windows에서 어느 항목이 왜 변경됐는지는 당시 의미 비교가 없어 미확정이다. Mac에서도 첫 시험 호출부터 격리했다. 제거 직후에는 사용자 파일 전체가 시작과 동일했다. 이후 Claude 명령 없이 보고서를 작성하는 사이 사용자 `~/.claude.json`의 해시가 바뀌는 것을 확인했다. `settings.json`, 두 플러그인 상태 파일, Codex `config.toml` 및 존재 여부는 마지막까지 동일했다. 이 관측은 상태 파일의 해시 변화만으로 플러그인 설정 손상을 판정할 수 없음을 보여주며, 어느 프로세스가 어떤 항목을 갱신했는지는 미확정이다. 기존 사용자 플러그인과 파일은 복원·수정하지 않았다.
2. **Windows 지적 2, Medium 유지.** (A)는 격리 Claude에서 `Connected`를 확인하지 못했고 claude-main의 신뢰된 사용자 세션에서 연결됐다는 보고는 직접 재현과 구분한다. Mac에서도 `claude mcp list`는 격리 폴더에서 `Not checked (folder not trusted)`를 반환했다. 해당 폴더의 표준 TUI는 로그인을 요구했으며 인증 없이 종료했다. 설치본 직접 stdio 및 도구 검사는 통과했지만 Claude CLI 자체의 연결·발견을 대신하지 않는다. 해제 조건은 정상 로그인과 폴더 신뢰 절차를 거친 격리 프로젝트에서 Claude CLI의 `Connected`와 같은 0.6.3 서버 Tool 발견을 확인하고 설정 불변을 다시 대조하는 것이다. Windows의 새 격리 CLI 연결은 현재 증거로는 미검증이다.
3. Windows의 빈 캐시·기본 인증서 TLS, 별도 시스템 인증서, 따뜻한 캐시의 오프라인 실행은 (A) 실측 통과다. 원래 `UnknownIssuer`가 발생했던 환경 조건은 미확정이다. macOS에서 독립 다운로드 보조 도구인 Python urllib만 인증서 확인에 실패했으며, TLS 검증을 유지한 curl과 두 uvx 경로는 정상 동작했다. Marketplace의 상위 버전으로의 업데이트, 실제 앱 동작과 외부 디렉터리 제출은 이번 시험으로 확인하지 않았다.

**D-08·Phase 5 완료 판정은 보류한다.** 채널 버전·패키지·등록·보안 검사는 통과했고, 남은 게이트는 격리 Claude CLI에서 자체 Marketplace의 실제 연결·도구 발견 증거다.

### 지적 2 추가 확인

통과
최종 게이트: 해제

- macOS Claude Code 2.1.341에서 별도 임시 HOME, `CLAUDE_CONFIG_DIR`, project scope, 빈 uv 캐시를 사용했다. 공개 자체 Marketplace에서 0.6.3을 새로 설치했다. `claude mcp list`는 신뢰 설정 전 `Not checked`, 임시 설정 파일에 시험 폴더의 신뢰 상태만 설정한 뒤 `plugin:upnote-mcp:upnote: uvx upnote-mcp==0.6.3 - ✔ Connected`를 표시했다. 사용자 폴더 신뢰나 자격 증명은 변경하지 않았다.
- 로그아웃 상태가 확인된 같은 격리 환경에서 `claude -p --output-format stream-json`의 로컬 `system/init` 이벤트를 검사했다. 기본은 서버 상태 `connected`와 Tool 9개(읽기 6개·열기 2개·생성 1개)가 일치했다. 임시 프로젝트의 deny 설정으로 `create_note`만 제한한 대조는 `connected`와 나머지 8개였다. 두 실행은 이후 로그인 필요로 종료됐고 API 실행 시간·비용은 0이었다. 모델 및 Tool 호출, 생성·열기 동작은 수행하지 않았다.
- 샘플 DB SHA-256은 전후 `9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553`로 같았다. 사용자 `~/.claude.json`, `settings.json`, `known_marketplaces.json`, `installed_plugins.json`, Codex `config.toml`의 전후 해시가 같았다. 격리 설치·카탈로그 제거 후 CLI 목록이 비었고, 임시 영역을 정리했다.
- **지적 2와 D-08 최종 게이트를 해제한다.** 공개 Marketplace 설치본을 같은 버전의 격리 Claude CLI가 연결해 Tool을 발견했다. Windows 분담의 설치본 직접 MCP와 TLS 증거 및 macOS 직접 CLI 증거를 합산했다. Windows 격리 폴더의 CLI `Connected` 표시는 따로 재실행하지 않았고 사용자 환경 관찰은 보고된 증거다. 모델 대화에서의 호출과 실제 UpNote 앱 동작은 이번 추가 확인에서 검증하지 않았다.
