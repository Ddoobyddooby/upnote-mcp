# (임시) AC-17 Windows 실기기 확인 지시서 — DC-04

> Windows 실행 완료(2026-12-16): 결과는 TASKS DC-04 `AC-17 Windows` 줄.
> 임시 파일. 결과를 `docs/TASKS.md` DC-04에 기록하고 macOS 확인까지 끝나면 삭제한다.
> 대상: **Windows의 Claude Desktop**. ChatGPT Desktop은 Windows에서 미지원으로 판정했으므로 이 지시서에서는 하지 않는다(SPEC 4절).
> 이 PC의 Claude Code 세션이 사용자와 함께 진행한다. Claude Code가 하는 일은 파일 읽기, 백업, 로그 검사, 결과 기록이다. 앱 화면 조작과 승인 클릭은 사용자가 한다.

## 0. 규칙
- 저장소, 커밋, 로그, 결과 기록에 **실제 메모 제목·본문, 개인 절대 경로, 사용자명, 노트 ID를 넣지 않는다.** 결과는 "있음/없음/개수/통과/실패"로만 적는다.
- UpNote DB를 직접 열거나 수정하지 않는다. 확인은 Claude Desktop 채팅의 도구 호출로만 한다.
- `create_note`는 아래 4단계에서 **사용자가 명시적으로 요청할 때만** 쓴다. 합성 메모 1건만 만들고, 확인 후 사용자가 UpNote에서 직접 지운다.
- `%APPDATA%\Claude\claude_desktop_config.json`은 고치기 전에 반드시 백업하고, `mcpServers.upnote` 외의 키는 건드리지 않는다. 끝나면 원래 설정(생성 꺼짐)으로 되돌린다.
- 작업 브랜치는 `docs/DC-04-ac17-windows`다. 커밋 형식은 `[docs(DC-04)] ...`이고, push 전 5종을 실행한다. 병합하지 않는다. `Co-Authored-By`나 Generated 표기는 넣지 않는다.

## 1. 현재 설정 확인 (Claude Code)
- `claude_desktop_config.json`의 `mcpServers.upnote`가 다음과 같은지 확인한다.
  - `command`: uvx 절대 경로
  - `args`: `["upnote-mcp==0.7.1"]`
  - `env`: `UV_SYSTEM_CERTS`만 있다.
  - `UPNOTE_MCP_ENABLE_CREATE`와 `UPNOTE_MCP_SPACES`는 없다.
- 기록할 값은 키 이름과 버전뿐이다. 경로는 적지 않는다.

## 2. Tool 목록 (사용자)
- Claude Desktop 입력창의 "+" > Connectors(또는 도구 목록 화면)에서 upnote의 도구 수를 센다.
- 기대값: 8개이고 `create_note`가 없다. 화면 위치가 다르면 실제 위치를 기록한다.

## 3. 조회·열기 호출 (사용자, 일반 채팅)
아래를 차례로 요청하고, 각각 도구 호출로 실행됐는지(실행 과정에 도구 이름이 보이는지)와 성공 여부를 기록한다.
1. "upnote로 노트북 목록 보여줘" → `list_notebooks`
2. "upnote로 '<평소 쓰는 단어>' 검색해서 첫 번째 노트 내용 읽어줘" → `search_notes`, 이어서 `get_note`
3. "그 노트를 UpNote 앱에서 열어줘" → `open_note`. UpNote 앱에서 해당 노트가 열리면 통과다.
4. "그 노트가 속한 노트북을 UpNote 앱에서 열어줘" → `open_notebook`. 앱에서 노트북이 열리면 통과다.

## 4. 잠금·비허용 스페이스 비노출 (사용자)
- 이 PC 설정에는 `UPNOTE_MCP_SPACES`가 없으므로 **기본 스페이스만** 노출돼야 한다.
- **잠긴 노트북**(UpNote 잠금은 노트북·스페이스 단위)이 있다면: 그 안의 노트에만 있는 단어(제목 일부)로 검색한다. 기대값은 결과에 나오지 않는 것이다.
- **기본이 아닌 스페이스**에 노트가 있다면: 그 노트에만 있는 단어로 검색한다. 기대값은 결과에 나오지 않는 것이다.
- 해당하는 노트가 없으면 "해당 없음(미확인)"으로 기록한다. 이 확인을 위해 새로 만들지는 않는다.
- 기록에는 검색어를 적지 않고 "잠긴 노트북의 노트 1건 비노출 확인" 형식으로만 적는다.

## 5. 생성 opt-in (사용자 승인 후)
1. (Claude Code) 설정을 백업한다(`claude_desktop_config.json.bak-ac17`).
2. (Claude Code) `mcpServers.upnote.env`에 `"UPNOTE_MCP_ENABLE_CREATE": "1"`만 추가하고 JSON이 유효한지 확인한다.
3. (사용자) Claude Desktop을 완전히 종료했다가 다시 연다. Tool 목록이 **9개**이고 `create_note`가 있는지 확인한다.
4. (사용자) **거절 확인:** "upnote로 제목 'AC17 합성 테스트 거절', 본문 '합성 테스트' 메모를 만들어줘"라고 요청한다.
   - 도구 승인 창이 뜨면 **거부(Deny)**를 누른다.
   - 기대값: UpNote에 메모가 생기지 않는다.
   - 승인 창 없이 바로 실행되면 그 사실을 기록한다. 승인 정책은 앱이 정한다(SPEC).
5. (사용자) **승인 확인:** "upnote로 제목 'AC17 합성 테스트', 본문 '합성 테스트' 메모를 만들어줘"라고 요청하고 **허용(Allow once)**을 누른다.
   - 응답의 결과 값(`created` 또는 `unconfirmed`)을 기록한다.
   - UpNote 앱에 메모가 **1건만** 생겼는지(중복 없음), 기본 스페이스와 기본 노트북에 들어갔는지 확인한다.
6. (사용자) 확인한 합성 메모를 UpNote에서 직접 삭제한다.
7. (Claude Code) 설정을 백업본으로 되돌린다. 사용자가 재시작한 뒤 Tool이 다시 8개인지 확인한다.

## 6. 로그 민감 정보 검사 (Claude Code)
- 대상: `%LOCALAPPDATA%\Claude\Logs\mcp-server-upnote.log`, `mcp.log`
- PowerShell로 다음 항목이 나오는지 **개수만** 센다. 내용은 출력하지 말고 개수만 기록한다.
  - `Select-String -Pattern 'AC17'` (생성 메모 제목)
  - 3단계에서 읽은 노트의 제목 일부(사용자에게 받아 쓰고, 기록하지 않는다)
  - `'upnote://'`
  - `'\\Users\\'` (사용자 경로)
- 기대값: tools/call은 이 로그에 남지 않으므로(DC-02 기록) 모두 0이다. 0이 아니면 어떤 종류가 몇 건인지만 적는다.

## 7. 기존 등록 영향 (Claude Code)
- `claude mcp list`와 `codex mcp list`에서 기존 upnote 항목이 그대로 있고 연결되는지 확인한다.
- 기록은 상태만 적는다(connected 등).

## 8. 기록
- `docs/TASKS.md` DC-04의 "남은 것 = AC-17 실기기" 줄 아래에 `- AC-17 Windows(날짜): ...` 한 줄을 추가한다. 2~7단계의 결과를 통과/실패/해당 없음으로 적는다.
- push 전 5종을 실행한 뒤 커밋하고 push한다. 병합하지 않는다.
- 실패하거나 예상과 다른 항목은 사용자에게 바로 알린다. 이 지시서 범위를 벗어나는 코드 수정은 하지 않는다.
