# D-03 리뷰 (claude-main 대행)

codex-main 사용량 한도 소진(2026-12-10 16:51 해제)으로 사용자 지시(2026-12-08)에 따라 claude-main이 독립 리뷰를 대행한다. 대상: docs/D-03-install-verify @ 05170d6(claude-2 문서·Windows 지시서), claude-1 macOS 실행 요약(저장소 밖 임시 요약, 정제본은 TASKS에 기록). 기준: .codex-out/D-03-test-plan.md.

## macOS 실행 판정
- 직접 stdio(3.12·3.14): smoke 6/6, 읽기 Tool 29/29, 오류 6/6, 생성 거부 6/6(가짜 open 양성 대조 포함, 실행 시도 0) — 합격.
- Claude Code: 설치·등록(project scope, 격리 config dir)·실호출(`--mcp-config --strict-mcp-config`, 6 Tool 8회 성공, 보호 마커 0, $0.265)·해제 — 합격. project scope 자동 로드 기동은 승인 대기(Pending approval)로 미검증.
- Codex CLI: 설치·등록·해제 합격, 실호출 미검증(빈 CODEX_HOME 로그인 없음, 사용자 계정 주간 한도 소진).
- 사용자 설정: settings·config.toml 해시 동일, ~/.claude.json mcpServers·projects 항목 동일 — 합격.
- 반영 보류 사유 없음(보호 데이터 노출·쓰기·앱 실행 시도·설정 변경·버전 불일치 없음).

## 문서 지적 (05170d6)
1. 중간 — Windows 하네스(docs/verification/D-03-windows.md 11절)의 생성 가드에 양성 대조가 없다. sitecustomize가 uvx 서버 프로세스에 실제로 로드되지 않아도 `create-app-launch-attempts-0`이 통과하므로, 거부 판정에 결함이 있을 때 실제 UpNote에 메모가 생길 수 있다. 해제 조건: 같은 env·같은 uvx 명령으로 `os.startfile('upnote://...')`를 시도하는 양성 대조를 먼저 실행해 로그 1건·PermissionError를 확인하고, 실패하면 생성 거부 단계 전체를 건너뛰고 UNVERIFIED.
2. 낮음 — Windows 지시서 6~7절은 격리 CLAUDE_CONFIG_DIR/CODEX_HOME에서 사용자에게 새 로그인을 요구한다. macOS 실측상 격리 폴더는 로그인을 공유하지 않으며, `.mcp.json`을 실제 설정 폴더에서 `--mcp-config <file> --strict-mcp-config`로 넘기는 경로가 설정 쓰기 없이 동작했다. 등록·list·get·remove는 격리 폴더에서, `claude -p`는 해제 전에 `.mcp.json`을 시험 루트로 복사해 실제 설정 폴더(CLAUDE_CONFIG_DIR 해제)에서 실행하도록 고친다. Codex 실호출은 사용자 승인 필요 항목으로 표시(기본 CODEX_HOME + `-c` 오버라이드는 사용자의 다른 MCP 설정도 함께 로드될 수 있음).
3. 낮음 — INSTALL 3절: PyPI 등록 예시가 `[help], not executed`인데 D-03에서 macOS 등록·호출이 실행됐다. 실행 범위(macOS, 합성 DB, project scope + `--mcp-config`)로 표기를 갱신하고, `-s project` 등록은 `claude mcp list`에 "Pending approval"로 보이며 대화형 세션에서 승인해야 로드된다는 안내를 추가한다.
4. 확인 — README/INSTALL의 `pip install upnote-mcp` 문구: claude-main이 venv(Python 3.12)에 `upnote-mcp==0.5.0` 설치, `upnote-mcp` 진입점 initialize → serverInfo 0.5.0, EOF 종료 0 확인. 수정 불필요(표기만 [ran] 가능).

## 수정 확인과 종료
- c91b45a(claude-2): 지적 1~4 반영 확인. 양성 대조 대상은 claude-main이 `upnote://` 대신 없는 파일로 바꿔 가드 미적용 시에도 앱이 열리지 않게 함. 하네스 macOS 3.12·3.14 각각 25 PASS.
- 결론: 반영 보류 사유 없음. 사용자 결정(2026-12-08)으로 남은 사용자·Windows·Codex 실호출 항목은 미검증 수용 후 D-03 종료.
