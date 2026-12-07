지적 있음

# C-01 create_note 독립 리뷰

**반영 보류.** PR #5 `d1ee6b0`을 `688cfbb` 기준으로 검토했다. F-10·AC-10, PLAN 3절 10항, TASKS 4.6을 기준으로, 노트북 자동 생성 차단과 생성 결과 확인이 충족되지 않았다. 검색·조회에 쓰는 SQLite 연결은 읽기 전용을 유지한다.

## 지적 사항

1. **높음 · 앱에서 확인되지 않은 노트북 제목을 넘겨 자동 생성 차단을 보장할 수 있음이 입증되지 않음** (`src/upnote_mcp/config.py:63`, `src/upnote_mcp/service.py:565`, `src/upnote_mcp/service.py:574`). 서버는 `UPNOTE_MCP_DB_PATH`로 선택한 DB에서 존재를 확인하고, OS는 그 DB 경로나 노트북 ID 없이 URL의 제목만 앱에 전달한다. 별도 합성 SQLite 파일 두 개로 확인한 결과, 조회 DB에만 존재하는 제목도 가짜 앱 실행기까지 전달됐다. C-01 Windows POC에 따르면 앱 대상에 제목이 없을 때 UpNote가 해당 노트북을 자동 생성한다. 앱의 생성 대상 스페이스 판정은 추가로 확인이 필요하다. **해제 조건**은 앱이 실제로 쓰는 데이터와 노트북 대상에 연결해 자동 생성을 차단하는 근거와 테스트다. 대상을 확인할 수 없는 경우 실행 전 요청을 거부한다. 제목만으로 이 조건을 만족할 수 없다면 노트북 지정의 출시 범위를 사용자와 다시 결정한다. [UpNote URL Scheme](https://help.getupnote.com/resources/x-callback-url-endpoints)
2. **높음 · 기존 메모나 다른 노트북의 메모를 생성 결과로 반환** (`src/upnote_mcp/service.py:572`, `src/upnote_mcp/service.py:605`, `src/upnote_mcp/service.py:633`). 60초 내 생성된 기존 `Target`을 업데이트 순서상 101번째에 두고, 제목·본문 검색에 걸리는 다른 메모 100건을 앞에 배치했다. 가짜 실행기가 새 메모를 만들지 않고 기존 메모의 수정 시각만 올리자 그 기존 ID가 `created`로 반환됐다. 또 `Notebook`을 요청한 뒤 가짜 실행기로 다른 노트북에 같은 제목의 메모 1건을 넣어도 `created`가 반환됐다. **해제 조건**은 실행 전 같은 제목의 ID를 페이지 제한 없이 대조하고, 지정한 노트북의 ID와 후보 소속을 확인하는 것이다. 후보의 신규성이나 요청과의 관계를 확인할 수 없으면 `unconfirmed`로 반환하고, 두 재현과 동시 동명 생성 사례를 합성 테스트에 포함한다.
3. **중간 · 앱에 실행을 맡긴 뒤에도 오류로 끝나 중복 요청을 유도할 수 있음** (`src/upnote_mcp/create.py:39`, `src/upnote_mcp/service.py:574`, `src/upnote_mcp/service.py:606`, `src/upnote_mcp/service.py:672`). macOS 실행을 호출한 뒤 `TimeoutExpired`를 발생시키는 가짜 실행기가 `app_unavailable`을 반환했다. 제한 시간 초과만으로 UpNote가 요청을 받지 않았다고 확정할 수 없다. 실행 후 조회에서 예기치 않은 예외를 주입하면 `internal`을 반환하는 경로도 확인했다. **해제 조건**은 확정적인 실행 전 오류와 실행 여부가 불확실한 오류를 구별하는 것이다. 요청이 전달됐을 수 있는 경우 `unconfirmed`와 중복 방지 안내를 반환하며 URL·본문은 노출하지 않는다.
4. **중간 · stdio 테스트 하위 프로세스에는 UpNote 실행 방지가 없음** (`tests/conftest.py:45`, `tests/integration/test_create_e2e.py:31`, `tests/integration/test_create_e2e.py:53`). 부모 프로세스의 차단은 stdio 자식에 전파되지 않는다. 현재 정상 구현에서는 입력 오류와 DB 부재로 실행 전에 끝난다. 검증과 부작용 순서가 회귀하면 실제 앱이 설치된 개발 환경의 테스트에서도 실행기에 도달한다. **해제 조건**은 자식 테스트 프로세스에서도 실행기를 대체하거나 OS 핸들러를 직접 차단하고, 실패 경로에서 호출 0회를 단언하는 것이다.
5. **낮음 · 줄 구분자가 한 줄 입력 검사를 통과** (`src/upnote_mcp/service.py:621`). 제목 `One`과 `Two` 사이의 U+2028 또는 U+2029는 `Cc` 검사에서 걸러지지 않아 가짜 실행기가 호출됐다. 한 줄 계약에 맞춰 해당 줄·문단 구분자를 실행 전에 거부한다.

## 확인 결과

- 비활성 상태의 Tool 미등록·호출 실패, 활성 시에만 표시되는 서버 지시문, 실제 저장소 정책의 보호 노트북과 없는 제목의 동일 오류·실행기 미호출을 확인했다. `invalid_argument`에 보호 제목은 포함되지 않았다.
- UTF-8 URL 인코딩, lone surrogate 거부, 32,000자 허용 및 32,001자 실행 전 차단을 확인했다. 제목의 양쪽 공백은 입력 단계에서 제거된다. 앱이 저장 제목을 추가로 바꿨다면 정확 일치 확인에서 빠져 `unconfirmed`가 될 수 있다. 실제 앱의 추가 정규화는 확인 필요다.
- 생성 응답은 본문 필드를 포함하지 않는다. 가짜 실행기 오류와 실행 후 예외에서 URL·본문을 출력하지 않았다. 일반적인 `busy` 폴링과 비가시 메모 ID 비노출은 기존 합성 테스트로 확인했다.
- Windows에서 앱 실행기를 자식까지 차단한 후 `test_create.py`, `test_create_e2e.py`, `test_config.py`, `test_tools.py` **93건 통과**. `ruff check src tests`, `ruff format --check src tests`, `git diff --check 688cfbb..d1ee6b0` 통과. PR #5의 동일 head에서 Linux 3개, macOS 2개, Windows 2개 CI가 모두 통과했다. [CI 결과](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/47777043122)
- INSTALL과 SECURITY의 노트북 미생성 설명은 지적 1의 해제 조건과 맞춰야 한다. INSTALL의 생성·문제 해결 절 번호 `7`이 중복된다. 설정은 `1` 앞뒤 공백을 허용하므로 문서의 `Exactly 1`과 비교 기준을 명시한다.
- 실제 UpNote 앱과 실제 DB는 접근하지 않았다. Windows 실제 앱의 생성·노트북·Markdown 결과는 claude-main의 TASKS 기록이며, macOS 실제 앱·길이 한도·다중 스페이스 동작은 확인 필요다.

## 재리뷰 1

**지적 있음 · 반영 보류 유지.** 대상은 PR #5 `02a83a4`다. 사용자 결정에 따라 노트북 지정이 스키마와 URL에서 제거됐고 SPEC·README·INSTALL·SECURITY·CHANGELOG는 미분류 생성 범위를 반영한다. 이전 지적 #1의 노트북 자동 생성 경로와 #3~#5의 재현 조건은 해소됐다. #2의 첫 페이지 문제는 해소됐고 동시 생성 시 확인 문제가 남았다.

1. **높음 · 먼저 보인 동명 메모를 현재 요청의 생성 결과로 확정** (`src/upnote_mcp/service.py:577`, `src/upnote_mcp/service.py:623`, `SPEC.md:84`). 가짜 앱 실행 후 첫 스냅샷에 다른 본문의 동명 메모 1건, 두 번째에 요청한 본문의 메모 1건을 준비했다. 서버는 첫 스냅샷만 읽고 다른 메모의 ID를 `created`로 반환했다. 같은 스냅샷에서 두 후보가 발견되는 테스트는 통과하지만, 각각 다른 시점에 나타나는 동시 생성은 AC-10을 충족하지 않는다. **해제 조건**은 요청과 후보를 연결할 근거를 확보하고, 연결이 불확실하면 `unconfirmed`로 반환하는 것이다. 서로 다른 폴링 시점의 동명 메모와 요청한 메모가 비가시·지연된 상황을 회귀로 검증한다. 확인 방식을 다르게 정의하는 경우에는 사용자가 결과 계약을 승인해야 한다.
2. **높음 · 미지원 목적지를 보낸 요청도 실제 쓰기 경로로 진행** (`src/upnote_mcp/server.py:40`, `src/upnote_mcp/tools.py:152`, `docs/PLAN.md:68`). 인프로세스 MCP 클라이언트에서 유효한 `title`에 `notebook`을 함께 보내자 SDK가 대상 인자를 무시했다. 가짜 실행기가 1회 호출됐고 결과는 `created`, `notebookIds=[]`였다. 노트북 지정 제외 결정은 유효하다. 대상 노트북을 조건으로 한 요청을 미분류 생성으로 바꾸는 것은 별개 동작이며 쓰기 범위를 달리한다. **해제 조건**은 `create_note`의 미지원 키를 앱 실행 전에 정제된 `invalid_argument`로 거부하는 것이다. `notebook`, `space` 및 키 오타에서 실행기 0회를 확인하고 PLAN의 무시 규칙을 갱신한다.

- 가짜 실행 후 타임아웃·예기치 않은 조회 실패가 `unconfirmed`로 끝나는 테스트, stdio 자식의 양 OS 실행 차단 및 실패 경로 호출 0회, U+2028/U+2029의 실행 전 거부를 확인했다. Windows에서 관련 테스트 **100건 통과**. Ruff 검사와 포맷 검사, `git diff --check d1ee6b0..02a83a4`도 통과했다.
- 첫 페이지 회귀 테스트의 잡음 100건은 최근 60초 조건으로 먼저 제거되어 이름과 달리 두 번째 페이지를 검증하지 않는다. 별도로 최근 조건을 충족한 101건과 2초 이내 기존 메모로 확인한 결과, 두 번째 페이지까지 읽었고 기존 메모 편집을 새 생성으로 처리하지 않았다. 테스트 fixture에도 이 조건을 반영하면 페이지 회귀를 직접 잡을 수 있다.
- 실제 앱과 DB는 접근하지 않았다. Windows 앱의 미분류 생성 확인은 claude-main이 보고했다. macOS 실제 앱은 확인 필요다.
- PR #5의 동일 head `02a83a4`에서 Linux 3개, macOS 2개, Windows 3.12·3.14 2개가 모두 통과했다. [CI 결과](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/47782982015)

## 재리뷰 2

**지적 있음 · 반영 보류 유지.** 최종 재리뷰 대상은 PR #5 `12b5955`다. 미지원 인자에 관한 재리뷰 1의 지적 #2를 해제한다. 동명 메모의 결과 오인에 관한 지적 #1은 본문 비교값이 같은 경우에 남아 있다.

1. **높음 · 다른 본문이 같은 비교값으로 변환되어 잘못된 ID가 반환됨** (`src/upnote_mcp/create.py:41`, `src/upnote_mcp/create.py:61`, `src/upnote_mcp/create.py:66`, `src/upnote_mcp/service.py:628`, `src/upnote_mcp/service.py:632`). 일반 텍스트 `A B`를 생성 요청하고, 합성 실행기 호출 후 첫 조회에는 동명 `AB`만, 두 번째 조회에는 요청한 `A B`가 보이도록 했다. 비교 과정에서 두 본문이 모두 `AB`가 되어 첫 조회에서 다른 메모 ID를 `created`로 반환했다. Markdown 링크도 목적지를 제거하기 때문에 읽을 수 있는 링크 표시문만 같으면 같은 문제가 발생했다. 비교값이 확실히 다른 메모는 건너뛰고 두 번째 조회에서 요청한 ID를 찾는 동작을 확인했다. **해제 조건**은 일반 텍스트의 의미 있는 공백과 기호를 보존하고, Markdown에서 링크 목적지처럼 식별에 필요한 내용은 보존된 데이터로 대조하는 것이다. 요청과 결과를 연결할 수 없는 경우 `unconfirmed`로 응답한다. 서로 다른 본문의 비교값이 충돌하고 생성 시점이 엇갈리는 사례를 합성 테스트에 포함한다. 현재 비교를 유지하려면 `created`가 다른 메모 ID를 반환할 수 있다는 위험과 결과 계약을 사용자가 명시적으로 판단해야 한다.

- MCP 호출에 `notebook`, `space`, 오타 키를 각각 넣어 `invalid_argument`를 확인했다. DB 조회와 앱 실행에 실패하도록 설정한 대역은 호출되지 않았다. 결과와 SDK의 오류 로그에 합성 본문·미지원 인자 값이 표시되지 않았고, 성공 DTO에도 본문 필드가 없었다. 읽기 Tool의 기존 인자 처리는 관련 회귀 테스트가 통과했다.
- Windows에서 실제 앱 실행을 차단한 상태로 생성·stdio·설정·Tool 테스트 **120건 통과**. 두 번째 페이지를 사용하는 기존 메모 회귀와, 일반적인 plain/Markdown·링크·표·미확인 변환 테스트가 통과했다. Ruff 검사와 포맷 검사, `git diff --check 02a83a4..12b5955`도 통과했다.
- `12b5955` CI는 확인 시점에 Linux 3개와 Windows 3.12·3.14가 성공했고 macOS 2개는 대기 중이었다. 실제 Windows 앱의 본문 7종 확인은 claude-main 보고다. 이번 재리뷰에서는 실제 앱과 DB에 접근하지 않았다. [CI 결과](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/47786364241)
- WORKFLOW 8절의 재리뷰 2회 한도에 도달했다. 현재 품질 게이트는 보류이며, 추가 수정·검증 범위 또는 명시적 예외 승인은 사용자 결정으로 넘긴다.

## 예외 확인

**통과 · 반영 보류 해제.** 사용자 승인 범위에 따라 `f5e03b7`의 공백 수정과 PR #5 head `372a6ec`의 위험 수용 기록을 확인했다.

- `A B` 요청보다 먼저 동명 `AB`가 나타나도 그 ID는 채택되지 않는다. 다음 조회에서 `A B`가 나타나면 그 ID를 반환하고, `AB`만 보이면 `unconfirmed`가 된다. 여러 공백·탭·개행·NBSP는 공백 하나로 비교한다. Windows 합성 생성·stdio 테스트 **76건 통과**. Ruff 검사·포맷 검사와 `git diff --check 12b5955..372a6ec`도 통과했다.
- 같은 제목과 링크 표시문을 가진 메모는 URL이 달라도 후보가 될 수 있다. SPEC 8절에 사용자 위험 수용, INSTALL 7절에 오인 가능한 상황이 명시돼 있다. 해당 위험은 승인에 따라 보류 사유에서 해제한다.
- 셀 주변에 공백이 없는 Markdown 표를 합성으로 비교했다. `|A|B|`가 앱에 `A\tB`로 저장되는 경우에는 새 비교가 일치하지 않아 `unconfirmed`가 된다. 실제 앱에서 이 입력 형식이 어떻게 저장되는지는 확인 필요다. 예상 밖 본문 변환을 `unconfirmed`로 처리하고 재시도 전에 앱에서 확인하도록 안내하는 기존 계약 범위다.
- 실제 UpNote 앱과 DB는 접근하지 않았다. Windows 실제 앱 본문 7종은 claude-main 보고 범위다. PR의 CI 상태는 실행 페이지에서 확인할 수 있다. [CI 실행](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/47788200936)
