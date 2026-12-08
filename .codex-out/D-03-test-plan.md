# D-03 테스트 전략

DA-01의 완료 조건은 공개 PyPI 배포물로 macOS·Windows에서 Claude Code와 Codex CLI 각각의 설치·등록·실제 Tool 호출·해제를 증명하는 것이다. 기준은 `main 8151b92`, 전략 기준은 `docs/D-03-install-verify @ 35d999c`이며 SPEC DA-01, PLAN §6.1, TASKS §4.4, WORKFLOW §8을 따른다. PLAN과 TASKS의 이전 설명에 나오는 0.2.0은 이 실행에 적용하지 않는다. TASKS 착수 결정에 따라 0.5.0을 고정한다. macOS에서 확인한 CLI는 Claude Code 2.1.339, Codex CLI 0.174.0, uv 0.13.7이다. Windows에서는 실행 당일 실제 버전을 기록한다.

2026-12-08에 PyPI 프로젝트 및 버전 JSON 양쪽에서 0.5.0, Python `>=3.12`, yanked가 아닌 wheel·sdist를 확인했다. PyPI의 wheel SHA-256은 `05fe0307d480ce637c11266083eacec467099f1b2ac1305efe2b8de9c645c605`이고 sdist는 `cc775e34209f364643e69b4f36bf37d7f66e44b1f6f880c5bfa263d8d2c22336`이다. 이 문서는 테스트 전략과 사전 확인 결과다. 아래 합격 기준은 실행 증거가 접수된 뒤 판정한다. [PyPI 버전 메타데이터](https://pypi.org/pypi/upnote-mcp/0.5.0/json) · [PyPI 최신 메타데이터](https://pypi.org/pypi/upnote-mcp/json)

## 플랫폼과 CLI 매트릭스

P0은 보안·데이터 무결성과 DA-01 필수 증거다. P1은 문서·배포 운영·복구 확인이다. 공통 시험은 같은 OS의 두 CLI 셀에 증거를 연결한다. 등록·실호출·해제와 사용자 대화형 승인은 CLI별로 증거를 남긴다. 두 Python 버전의 모델 호출을 반복할 필요는 없다. 플랫폼당 두 버전은 직접 stdio로 검증하고 CLI별 모델 경로에서는 사용한 Python 버전을 기록한다.

| 시험 | macOS Claude Code | macOS Codex | Windows Claude Code | Windows Codex | 합격 기준과 보존할 증거 |
|---|---|---|---|---|---|
| P0 고정 버전 설치·기동 | macOS 공통 | macOS 공통 | Windows 공통 | Windows 공통 | 3.12·3.14 각각 깨끗한 uvx 실행. 실제 설치 Python 버전, 패키지·MCP 서버 0.5.0, 출처, initialize, Tool 6개, EOF 정상 종료 |
| P0 정식 등록·발견 | project add/list/get | 임시 CODEX_HOME add/list/get | project add/list/get | 임시 CODEX_HOME add/list/get | 격리 설정에 stdio 명령·인자·합성 DB 설정이 일치하고 올바른 0.5.0이 실제로 기동 |
| P0 비대화형 실호출 | `claude -p` | `codex exec` | `claude -p` | `codex exec` | 아래 읽기 Tool 6개를 각각 실제 호출. Tool 이름, 합성 인자 검사, 구조화 응답의 단언·성공 수를 기록 |
| P0 오류·보호·무결성 | macOS 직접 stdio 공통 | macOS 직접 stdio 공통 | Windows 직접 stdio 공통 | Windows 직접 stdio 공통 | 아래 오류 행렬·생성 거부·보호 대조·DB 논리 불변. 모델 호출의 정상 경로에서도 동일 보호 대조 기준 적용 |
| P0 제거·사용자 설정 | project remove 후 새 세션 | 임시 CODEX_HOME remove 후 새 세션 | project remove 후 새 세션 | 임시 CODEX_HOME remove 후 새 세션 | 목록·get·새 세션에서 시험 서버가 사라지고 시험용 프로세스가 종료됨. 사용자 설정 전후 동일 |
| P1 최신 해석·문서·PATH | macOS 공통 및 해당 CLI 예시 | macOS 공통 및 해당 CLI 예시 | Windows 공통 및 해당 CLI 예시 | Windows 공통 및 해당 CLI 예시 | `@latest`가 그 시점의 공식 최신 버전과 일치. 설치 안내·명령·증거 수준이 실제 실행과 일치 |
| 사용자 대화형 승인·앱 대조 | macOS 사용자 | macOS 사용자 | Windows 사용자 | Windows 사용자 | 시험 서버 승인 화면·승인 후 읽기 호출 여부, 앱 대조 여부를 구분해 체크. TCC는 프롬프트 발생/기허용/미관찰을 기록 |

## 실행 절차

1. **격리와 증거 기준.** 플랫폼별 빈 임시 루트에 합성 DB, 임시 설정 디렉터리, 임시 로그 영역을 만든다. 실제 UpNote DB 경로와 동일하거나 그 파일을 가리키는 심볼릭 링크·Windows 재분석 지점이면 시작하지 않는다. 각 서버에 합성 `UPNOTE_MCP_DB_PATH`를 명시하고 `UPNOTE_MCP_ENABLE_CREATE=0`으로 시작한다. `UPNOTE_MCP_SPACES`는 예상 결과를 선언한 값으로 고정한다. 빈 시험 폴더로 이동해 기존 프로젝트 지침·플러그인·서버 유입을 피하고, 서버 목록에서 시험 서버만 사용되는지 확인한다. 사용자 `~/.claude.json`, `~/.codex/config.toml` 및 현재 적용 중인 대체 설정 위치의 존재 여부와 파일 해시를 로컬에서 전후 비교한다. 산출물에는 비교 결과만 남긴다. 실행 중 사용자가 별도로 설정을 바꿨다면 임의 복원하지 말고 변경 원인을 확인해 다시 측정한다.
2. **공개 인덱스 설치.** 작업 트리 밖에서 `uvx --no-cache --python 3.12 --from 'upnote-mcp==0.5.0' upnote-mcp`를 stdio 하네스의 명령으로 지정한다. 3.14에서도 반복한다. 3.12·3.14 각각 `uv python find <버전>`으로 실행 파일을 찾고 그 실행 파일의 `--version`을 확인한다. uvx에 같은 절대 경로를 `--python`으로 넘겨 선택을 고정하고, 증거에는 경로 대신 버전만 남긴다. 설치 시 인덱스 설정과 환경변수의 사용자 오버라이드를 점검해 시험 실행에 공식 PyPI를 사용한다. 로그에서 공개 인덱스 출처를 확인하고 설치 환경의 `importlib.metadata` 버전과 initialize의 `serverInfo.version`이 모두 0.5.0인지 확인한다. 같은 방식으로 `uvx --no-cache upnote-mcp@latest`와 README의 비고정 실행을 분리 시험하고, latest가 이동했으면 관측 버전과 시각을 명시한다. ASGI/HTTP나 소스 체크아웃 실행은 이 증거를 대신하지 않는다. stdio는 initialize → initialized → tools/list → 응답을 받으며 호출 → stdin EOF/종료 코드 확인 순서다. 기존 `tests/integration/conftest.py`의 StdioSession처럼 응답 전에 stdin을 닫지 않는다. [uv 도구 실행과 버전 지정](https://docs.astral.sh/uv/guides/tools/)
3. **Claude Code 정식 등록.** 임시 프로젝트를 사용하고 시험 프로세스에서만 `CLAUDE_CONFIG_DIR`을 별도 임시 절대 경로로 지정한다. 해당 버전의 `claude auth status`에서 configDirectory가 격리된 위치인지 로컬에서 확인하고 경로·계정은 산출물에서 가린다. `claude mcp add --scope project --transport stdio upnote-d03 -e "UPNOTE_MCP_DB_PATH=<합성 DB 절대 경로>" -e UPNOTE_MCP_ENABLE_CREATE=0 -- uvx --from upnote-mcp==0.5.0 upnote-mcp`로 등록한다. `claude mcp list`와 `claude mcp get upnote-d03` 및 임시 `.mcp.json`을 대조한다. print 확인에서 다른 설정을 제외해야 할 경우 **등록으로 생성된 같은** 파일을 `--mcp-config .mcp.json --strict-mcp-config`에 넘기고, 파일 주입 경로와 프로젝트 자동 로드 경로를 구분해 기록한다. 해제는 `claude mcp remove --scope project upnote-d03` 후 동일 범위와 새 세션에서 확인한다. 작업 이후 개인 설정·Keychain·등록된 다른 서버에 변동을 만들지 않는다. [Claude Code MCP 설치와 승인 범위](https://code.claude.com/docs/en/mcp) · [Claude Code 설정 우선순위](https://code.claude.com/docs/en/settings) · [Claude Code 환경변수](https://code.claude.com/docs/en/env-vars)
4. **Codex 정식 등록.** 별도의 빈 `CODEX_HOME`을 해당 시험 셸·하위 프로세스에서만 설정한다. `codex mcp add upnote-d03 --env "UPNOTE_MCP_DB_PATH=<합성 DB 절대 경로>" --env UPNOTE_MCP_ENABLE_CREATE=0 -- uvx --from upnote-mcp==0.5.0 upnote-mcp` 뒤 `codex mcp list`, `codex mcp get upnote-d03`으로 이름·명령·가동 설정을 확인한다. `codex mcp remove upnote-d03` 뒤 list/get과 새 세션을 확인한다. `get`은 설정 증거이고 실제 호출 증거는 Tool 이벤트에서 수집한다. Windows는 새 PowerShell 세션에서 `$env:CODEX_HOME`로 같은 절차를 적용하고, 공백·한글이 포함된 합성 DB 절대 경로 1건을 따로 확인한다. 실행 파일 탐색에 실패하면 PATH 원인을 먼저 기록하고 설치 안내를 검증한다. 절대 실행 파일 경로로 한 대조는 복구 증거로 기록한다. [Codex MCP CLI 설정](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
5. **비대화형 호출.** 연결이 확인된 뒤 모델 세션을 CLI·플랫폼별 1회로 묶는다. 예시는 `claude -p --output-format stream-json --verbose --no-session-persistence --mcp-config .mcp.json --strict-mcp-config`와 `codex exec --json --ephemeral --sandbox read-only --skip-git-repo-check -`다. 시험 프롬프트는 stdin으로 보내고, 승인 정책과 기본 격리를 유지한다. 지정된 합성 읽기 Tool만 호출하도록 지시하고 셸·파일·다른 MCP 도구 호출을 성공 증거로 인정하지 않는다. 각 CLI의 실제 Tool 이벤트에서 이름·인자·성공 응답을 대조한다. 최종 자연어 답변에만 결과가 있으면 해당 항목은 미검증이다. 로그인이 막힌 경우 CLI, 로그인 필요 여부와 정제한 오류 코드를 기록하고, 사용자 명시적 승인과 정상 로그인에 따라 재개한다. 인증 파일 복사·토큰 추출·권한 우회는 금지한다. Claude의 `--max-budget-usd`는 실행자가 승인한 예산 안에서만 사용한다. Codex에 동일한 금액 상한이 있다고 가정하지 않고 승인된 계정·모델, 짧은 프롬프트, 시간 제한으로 호출을 제어한다. 인증·정책·비용·레이트 리밋 실패 시 모델 호출을 반복하지 않는다. 남은 직접 stdio와 설정 시험은 계속하며, 어떤 단계가 막혔는지 기록한다. [Claude Code CLI 레퍼런스](https://code.claude.com/docs/en/cli-reference) · [Codex MCP 설정](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

## Tool별 합격 기준

합성 fixture는 모든 기대 ID·개수·본문 해시를 호출 전에 기록한다. 날짜가 여러 개 들어 있는 월간 노트, 다른 날에 갱신한 본문과 생성·수정 필터 대조군, 내용이 같은 보호 메모, 순서가 정해진 장문, 노트북 및 태그를 준비한다. 합성 ID가 호출에 필요하면 시험 프로토콜 기록에서만 사용하고 저장소 요약에는 별칭과 개수만 남긴다.

| Tool | 호출과 기대 결과 |
|---|---|
| `list_notes` | 기본과 노트북 지정. 미분류 포함, 노트북 조건과 정렬·`total`·`hasMore`·`nextOffset` 일치. `limit=1` 연속 조회에서 중복·누락 없음 |
| `search_notes` | 날짜 표기를 키워드로 **날짜 필터 없이** 검색해 다른 날에 갱신된 월간 노트의 해당 일 발췌를 확인. 별도 날짜 범위 호출에서 생성·수정 필터 양 끝과 AND를 검증. `matchCount`·최대 3개 발췌·제목 전용 0/[] 확인 |
| `get_note` | 장문을 두 번 이상 분할 호출. 다음 offset과 동일 version token을 그대로 사용해 평문이 합성 원문과 동일하고 마지막 `hasMore=false`; 누락 버전의 후속 요청은 `invalid_argument` |
| `list_notebooks`, `list_tags` | 각각 1회 이상 실제 호출. 공개 계층과 예상 태그 집계가 일치하고 잠금·비가시 마커 없음 |
| `get_source_status` | 정상 연결과 스키마 상태, 날짜 형식 확인. 원본 경로·계정·개인 식별자가 없음. 오류 시 도구별 실제 반환 계약에 맞는 상태 또는 표준 오류 확인 |

## 오류 및 복구 확인

| 우선순위·경계 | 절차와 합격 기준 | 정제 증거 |
|---|---|---|
| P0 생성 기본 비활성·거부 | 기본 환경의 `tools/list`에 `create_note`가 없고 호출 불가. 직접 stdio의 별도 활성 세션에서 Tool 노출을 확인하고 평가 하네스가 **고정된 거부 요청만** 전송한다. `notebook`+ `notebook_id` 동시 사용은 `invalid_argument`. 다른 스페이스가 있는 합성 DB에서 지정 시 `space_uncertain`, 기본 스페이스만 있는 비기본 경로의 합성 DB에서 `notebook_unaddressable`이다. Windows/macOS의 URL 처리기를 실제로 실행할 수 없게 한 격리 환경에서 실행 시도도 0건임을 확인한다. 그런 환경이 없으면 활성 Tool 발견까지 확인하고 거부 호출은 미검증으로 둔다. 활성 상태를 모델 세션에 노출하지 않는다. | Tool 개수, 오류 코드, URL 실행 시도 수, DB 논리 불변 |
| P0 소스 실패 | 존재하지 않는 모의 경로는 `source_missing`과 파일 미생성. 읽기 자체를 금지한 합성 파일은 비특권 실행에서 `permission_denied`; macOS 파일 모드나 Windows 테스트 파일 ACL을 사용하고 실제로 읽기 실패하는지 사전 확인한다. 필수 테이블 또는 컬럼이 없는 유효한 SQLite는 `schema_unsupported`; 손상 파일을 별도 대조하면 `source_corrupt`. 원본 경로·원시 SQLite 예외·합성 금지 마커가 응답·stderr에 없어야 한다. | 케이스별 코드, 파일 미생성/비노출 결과, 로컬 읽기 거부 확인 |
| P0 접근·무결성 | 같은 검색어의 잠금 노트·잠금 상위·비허용 스페이스·삭제/휴지통을 포함한다. 보호 후보 유무를 바꾼 별도 합성 복제본에서 목록·검색·집계·발췌가 같고, 보호 ID와 미존재 ID에 동일한 `not_found`. 쓰기 시도가 없음을 확인하고 고정 fixture의 논리 dump·스키마를 읽기 전용으로 전후 비교한다. WAL/SHM 파일 생성 여부만으로 논리 데이터 변경을 판정하지 않는다. | 금지 마커 0건, 대조 결과 수, 논리 dump·스키마 일치 여부 |
| P1 uv 부재·PATH·문서 | 사용자 PATH나 설치를 바꾸지 않고 시험 하위 프로세스에서만 uvx를 찾지 못하게 해 진단과 복구 안내를 확인한다. 복구 후 같은 등록으로 기동한다. README/INSTALL에서 PyPI·소스 예시, OS별 인용·경로, 버전, 등록 범위·해제, 데이터 전달 고지를 실측에 맞게 대조한다. 0.1.0/0.2.0의 과거 실행 기록은 현재 0.5.0 증거와 구분한다. | 실패 진단 분류, 복구 성공, 문서별 ran/help/미검증 매핑 |

## 사용자 확인과 판정

- **대화형** 각 CLI에서 새 임시 세션을 열어 등록한 합성 서버를 UI에서 확인하고 정상 승인 흐름을 거쳐 읽기 Tool 한 번 이상을 호출한다. 기존 승인으로 프롬프트가 생략됐으면 그 사실을 기록한다. 전역 승인 초기화나 TCC 리셋은 하지 않는다.
- **실데이터 로컬 대조** 사용자가 앱에서 지정한 메모를 기준으로 키워드, 날짜 문자열, 생성·수정일 범위, 노트북별 목록과 잠금 노트북 비노출을 확인한다. 날짜 문자열 검색과 날짜 필터를 분리한다. 로컬 비교는 모델 미연결 stdio와 UpNote UI로 진행하고, 실데이터를 모델에 전달하는 확인은 범위·공급자를 이해한 사용자가 별도로 승인한 경우에만 한다. macOS TCC는 발생/기허용/미관찰로 기록한다. Windows에서는 기본 경로와 사용자 권한으로 읽는 경로를 확인한다. 회신에는 OS·CLI별 체크 여부와 오류 코드만 포함한다.
- **증거 제출** 실행 시각·시간대, OS/아키텍처, 도구 버전·Python 버전, 시험 ID, 합격/실패/미검증과 간단한 근거, 승인·비용 상태, 제거·설정 불변 여부를 기록한다. 명령 예시의 절대 경로는 자리표시자로 치환한다. 인증 정보, 실제 제목·본문·이름·ID·경로·로그 원문은 저장소와 Orca 회신에서 제외한다.
- **반영 보류** 보호 데이터 노출, 쓰기·앱 실행 시도, 사용자 설정 예상 밖 변경, 0.5.0 출처·버전 불일치, 필수 플랫폼/CLI의 설치·실호출·해제 실패나 증거 누락, 기본 읽기 실패의 오분류는 DA-01 완료 및 후속 게시를 보류한다. 원인과 직접 확인 결과를 남기고 해당 셀을 재검증한다. Windows 결과가 없거나 로그인·비용으로 호출하지 못한 셀은 미검증이다. 프로젝트 기준에서 대화형 승인과 실제 macOS 앱 대조 역시 사용자 확인이 남으면 별도로 표시하고 완료 판정은 수용 기준에 맞춰 결정한다.
- **미검증 허용** 표준 승인 UI를 이용한 장치가 이미 승인 상태여서 새 TCC 프롬프트를 관찰하지 못한 경우, 명시적 범위 밖인 실제 메모 생성, 비대화형에서 승인 프롬프트 재현, 고정 대상 외의 미래 latest 버전 명령 동작은 미검증으로 남길 수 있다. 공개 게시·Registry 제출 승인과 실데이터 제공 승인은 이 계획에서 부여되지 않는다.
