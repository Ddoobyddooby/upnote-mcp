# [임시] DC Windows 실기기 테스트 지시서

> 임시 파일(2026-12-15, claude-main 작성). Windows PC의 Claude Code에 "docs/verification/DC-windows-checklist.md를 읽고 진행해줘"라고 요청한다. 결과를 TASKS에 기록한 뒤 이 파일은 삭제하거나 결과 기록용으로 바꾼다.

> 실행 완료(2026-12-15, Windows): 결과는 TASKS DC-02·DC-03·DC-05 진행 줄. 보정: Claude Desktop 로그는 `%LOCALAPPDATA%\Claude\Logs`, 이 PC는 uvx에 env `UV_SYSTEM_CERTS=1` 필요, 개인 마켓플레이스는 앱 마켓플레이스 탭에 안 보이고 Plugins 목록에서 설치, Work 판별은 실행 과정 펼쳐 셸 명령인지 도구 호출인지로 한다. macOS 확인 후 삭제.

대상: upnote-mcp, PR #61(`docs/desktop-mcp-client-backlog`).

## 0. 준비와 규칙

- `git fetch` 후 PR #61 브랜치의 `docs/TASKS.md`(4.15 DC-02·DC-03·DC-05)와 `docs/PLAN.md` 3절 17을 읽는다.
- 실제 메모 내용·개인 경로·식별자는 문서에 기록하지 않는다.
- 설정 파일은 바꾸기 전에 반드시 백업한다. 테스트 후에도 변경을 유지한다(사용자 결정 2026-12-14).
- 메모 생성은 켜지 않는다(`UPNOTE_MCP_ENABLE_CREATE` 미설정).
- 앱 화면 조작(재시작·설치·채팅 입력)은 사용자가 한다. 에이전트는 파일 준비·로그 확인·기록을 맡는다.

## 1. Claude Desktop (DC-02)

1. `where uvx`로 uvx 절대 경로를 확인한다.
2. `%APPDATA%\Claude\claude_desktop_config.json`을 백업하고, `mcpServers`에 다음을 추가한다(기존 키는 유지).
   ```json
   "upnote": {"command": "<uvx 절대 경로>", "args": ["upnote-mcp==0.7.1"]}
   ```
   - Microsoft Store(MSIX) 설치판이면 설정 파일이 `%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\Claude\` 아래에 있을 수 있다. 앱의 설정 > 개발자 > 설정 편집으로 실제 위치를 확인한다.
3. 사용자가 앱을 완전히 종료(트레이 아이콘 포함)했다가 다시 열고, 일반 채팅에서 "UpNote에서 '독서' 검색해줘"를 시험한다.
4. 실패하면 `%APPDATA%\Claude\logs\mcp-server-upnote.log`와 오류 코드(`permission_denied`/`source_missing` 등)를 확인한다.
   - `source_missing`이면 MSIX 경로 가상화 때문에 서버가 보는 `%APPDATA%`가 실제 위치와 다를 가능성을 먼저 의심한다.

## 2. ChatGPT Desktop (DC-03)

1. 개인 마켓플레이스 `%USERPROFILE%\.agents\plugins\marketplace.json`을 만든다(이미 있으면 백업 후 항목만 추가).
   ```json
   {"name": "ddooby-local", "plugins": [{"name": "upnote-mcp",
     "source": {"source": "local", "path": "./.codex/plugins/upnote-mcp"},
     "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
     "category": "Productivity"}]}
   ```
2. 플러그인 폴더 `%USERPROFILE%\.codex\plugins\upnote-mcp\`에 두 파일을 만든다.
   - `plugin.json`
     ```json
     {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
      "name": "upnote-mcp", "version": "0.7.1+dc03.2",
      "description": "Search, read and open your local UpNote notes (read-only).",
      "license": "MIT",
      "extensions": {"com.openai": {"interface": {"displayName": "UpNote",
        "shortDescription": "Search and read local UpNote notes"}}}}
     ```
   - `mcp.json`
     ```json
     {"$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
      "mcpServers": {"upnote-desktop": {"type": "stdio", "command": "uvx",
        "args": ["upnote-mcp==0.7.1"]}}}
     ```
   - **주의**: `command`는 이름만 쓴다. 절대 경로는 플러그인 로더가 거부한다(macOS 실기기 확인). 서버 이름 `upnote-desktop`은 같은 이름의 다른 `upnote` 서버에 가려지지 않게 하려는 것이다.
3. `%USERPROFILE%\.codex\config.toml`에 `[mcp_servers.upnote]`나 `upnote-mcp@ddooby-upnote` 플러그인이 있으면 **기록만 하고 고치지 않는다**(Codex CLI와 공유하는 파일). 생성이 켜진 `ddooby-upnote` 플러그인은 사용자가 앱 Plugins 화면에서 끈다.
4. 사용자가 앱 재시작 → Plugins에서 `ddooby-local`의 UpNote 설치 → **일반 Chat**과 **Work 모드 새 작업**에서 각각 "upnote-desktop 도구로 '독서' 검색해줘"를 시험한다.
5. 판정: 검색이 성공해도 응답한 서버가 `upnote-desktop`인지 로그로 확인한다.
   - `%USERPROFILE%\.codex\logs_2.sqlite`를 **읽기 전용**(`?mode=ro`)으로 열어 `feedback_log_body`에서 `upnote-desktop` 기동 기록과 `codex_core_plugins::loader` 경고를 조회한다.
   - 설치된 사본(`%USERPROFILE%\.codex\plugins\cache\ddooby-local\upnote-mcp\<버전>\`)의 버전과 `mcp.json`도 확인한다.

## 3. DC-05 (PR #62) Windows 확인

```
uvx --from git+https://github.com/Ddoobyddooby/upnote-mcp@fix/DC-05-permission-hint upnote-mcp --diagnose
```
- 출력과 종료 코드 0을 확인한다.
- macOS 안내가 Windows에서도 그대로 출력되는지 기록한다(DC-04 QA 판단 자료).

## 4. 결과 기록

- PR #61 브랜치 `docs/TASKS.md`의 DC-02·DC-03 진행 줄에 "Windows 실기기(날짜)" 결과를 추가한다: 성공/실패, 지원 표면(Chat/Work), 오류 코드, 미확인 항목.
- push 전 5종 검사:
  `uv sync --locked && uv run ruff check src tests && uv run ruff format --check src tests && uv run pytest && uv build`
- 커밋 `[docs(DC-02)] ...` / `[docs(DC-03)] ...` 후 push한다. 병합·릴리스는 하지 않는다.
