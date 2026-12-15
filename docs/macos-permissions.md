# macOS 권한(TCC)과 Desktop 클라이언트 — 조사 기록 (DC-02/DC-05)

작성 2026-12-15, claude-main. **조사만 한 문서이며 구현 결정이 아니다.** 실기기 확인은 macOS 1대(Claude Desktop)에서만 했고, 그 밖의 내용은 공개 이슈·커뮤니티 자료에 근거한 추정이므로 각 항목에 근거 수준을 표시한다.

## 1. 확인된 사실 (이 Mac 실기기)

- Claude Desktop은 로컬 MCP 서버를 `Claude.app/Contents/Helpers/disclaimer --pgroup -- <command>` 형태로 실행한다(프로세스 목록으로 확인).
- `disclaimer`를 거친 자식 프로세스는 TCC 판단에서 **자기 자신이 책임 주체(responsible process)** 가 된다. 따라서 Claude.app의 권한이 서버에 이어지지 않는다.
- `uvx upnote-mcp`로 등록하면 실제 실행 파일은 uv가 관리하는 Python 인터프리터(번들 ID 없음, ad-hoc 서명)다. 이 상태에서 UpNote 컨테이너 읽기가 **팝업 없이 거부**되어 모든 Tool이 `permission_denied`를 반환했다. `tccutil reset SystemPolicyAppData <Claude 번들 ID>`는 효과가 없었다(책임 주체가 Claude.app이 아니므로).
- 같은 서버를 터미널에서 실행하면 정상이다(책임 주체가 권한을 가진 터미널 앱).
- **현재 해결(사용자 결정 B안)**: upnote-mcp 전용 가상환경을 인터프리터 복사본(`python -m venv --copies`)으로 만들고, 그 환경의 `bin/python`에만 전체 디스크 접근 권한을 부여 → Claude Desktop 일반 채팅에서 검색 정상.
  - 권한 범위가 upnote-mcp 전용 인터프리터로 한정되고 경로가 고정된다.
  - 주의(추정): ad-hoc 서명 바이너리의 TCC 승인은 코드 해시에 묶이는 것으로 알려져 있어, 환경을 다른 Python으로 다시 만들면 권한을 다시 부여해야 할 수 있다. 같은 환경 안에서 패키지만 업그레이드하는 것은 인터프리터 파일을 바꾸지 않는다.

## 2. 외부 자료 요약 (근거: 공개 이슈·PR, Apple 공식 문서 아님)

- `responsibility_spawnattrs_setdisclaim`(비공개 API)로 자식을 띄우면 그 자식이 자기 자신의 책임 주체가 되고, 부모 앱의 TCC 권한을 빌리지 못한다 — 여러 프로젝트가 같은 현상을 보고.
- 번들 없는 CLI 바이너리가 다른 앱 데이터에 접근할 때의 "다른 앱의 데이터에 접근" 프롬프트(`SystemPolicyAppData`)는 반복되거나 영속되지 않는다는 보고가 다수이며 원인 설명은 엇갈린다. 전체 디스크 접근 권한(`SystemPolicyAllFiles`)이 안정적인 우회책으로 보고된다.
- 번들 ID가 있는 서명된 `.app`을 책임 주체로 만들면 승인이 서명 요건(팀 ID·번들 ID)에 묶여 업데이트 후에도 유지되는 것이 일반적인 macOS 동작이지만, `disclaimer` 경유 실행에서 이 동작을 확인한 자료는 찾지 못했다(**미검증**).

## 3. 근본 해결 후보 비교 (작업량은 추정)

| 안 | 내용 | 장점 | 단점·위험 | 작업량(추정) |
|---|---|---|---|---|
| A. 현재 방식 문서화 | 전용 가상환경 + 그 python에 전체 디스크 접근 권한 | 추가 개발 없음, 즉시 사용 가능(실기기 확인) | 사용자가 터미널 작업·권한 부여를 직접 해야 함. 환경 재생성 시 권한 재부여 가능성 | 가이드 0.5일 |
| B. PyInstaller `.app` 헬퍼 | `onedir` 번들 + Developer ID 서명 + 공증, Claude 설정이 번들 안 실행 파일을 가리킴 | 번들 ID로 권한이 식별되어 업데이트 후 유지 기대, 활발한 프로젝트 | Apple Developer Program(유료) 필요, 릴리스 파이프라인에 macOS 서명·공증 단계 추가, 번들 크기 수십 MB, PyPI/`uvx` 배포와 별도 채널. 프롬프트가 실제로 뜨는지 **미검증** | POC 1~2일 + CI·서명·공증 2~3일 |
| C. py2app `.app` 헬퍼 | B와 같되 py2app 사용 | macOS 전용 도구로 번들 구조가 표준적 | 빌드 Python 버전 종속, 서명·공증 시 문제 보고 다수, 커뮤니티 활동 적음 | B와 비슷하거나 더 큼 |
| D. `.mcpb` Desktop Extension | Claude Desktop 확장으로 배포 | 설치 UX 단순 | Python 확장도 결국 외부 인터프리터를 실행하므로 TCC 문제는 그대로일 가능성(**미검증**) | 조사 0.5일 |

## 4. 권장

1. 당분간 **A안을 공식 가이드로 문서화**한다(DC-02 문서 작업에 포함). `upnote-mcp --diagnose`(DC-05)로 권한을 줄 정확한 경로를 사용자가 직접 확인하게 한다.
2. B안은 사용자 요구(터미널 작업 없이 설치)가 확인되고 유료 개발자 계정 사용이 결정될 때 **POC부터** 진행한다. POC 판정 기준: `disclaimer` 경유 실행에서 (a) 프롬프트 표시 여부, (b) 승인이 앱 재시작·버전 업데이트 후에도 유지되는지.
3. ChatGPT Desktop(Work 모드)도 같은 구조일 수 있으므로 DC-03 실기기에서 `permission_denied` 여부를 확인하고 이 문서에 추가한다.

## 참고 자료

- komira-ai/jobscheduler#589, alamops/agetor#227, l0ng-ai/tty7#917 — TCC 책임 분리(disclaim) 사례
- Michael Tsai, "The Curious Case of the Responsible Process" (2025-07)
- anthropics/claude-code#79674, #87453, #92784 — CLI 바이너리의 App Data 프롬프트 반복 보고
- TheRobBrennan/podcast-queue-report#31 — 전체 디스크 접근 권한으로 우회
- Apple Developer Forums 744471(py2app 서명·공증), PyInstaller 그룹 "Hardened Runtime Code Signing"
