지적 있음

# W-01 Windows 지원 독립 리뷰

- 검토 대상 `feat/W-01-windows-support`의 `e0a58d3`, 요청 기준 `4d09563`. 당시 `main`의 `a9adce7`과의 비교도 같은 17개 변경 파일을 가리켰다. 기준 문서는 `SPEC.md`의 지원 OS·F-09·AC-09와 `docs/TASKS.md` 4.4다.
- **품질 게이트는 반영 보류.** Windows의 경로 설정 테스트를 환경에 독립적으로 만들고, 지원 범위 안의 로컬 시각 변환 문제를 수정하거나 사용자에게 범위 조정 승인을 받은 뒤 재검증한다. Windows 3.12·3.14 CI 결과도 확인한다.

## 지적 사항

1. **높음 — `APPDATA`가 리디렉션된 Windows에서 필수 테스트 2건 실패** (`tests/test_config.py:10`, `tests/test_config.py:46`). `load_settings({})`와 빈 DB 경로를 넣은 매핑에는 `APPDATA`가 없으므로 사용자 홈의 Roaming을 선택한다. 비교 대상인 인자 없는 `default_db_path()`는 프로세스의 `APPDATA`를 읽는다. 프로세스의 `APPDATA`를 별도의 존재하지 않는 합성 경로로 주고 두 테스트를 실행해 실패를 재현했다. 환경에 따라 검증 완료 기준을 충족하지 못한다. 각 검증에서 같은 매핑의 기대값을 사용하고, Windows에서는 주입한 `APPDATA`가 실제로 선택됐는지 직접 단언한다.
2. **중간 — Windows 시스템 시간대에서 허용 연도의 로컬 시각이 거부됨** (`src/upnote_mcp/timefilter.py:48`, `src/upnote_mcp/timefilter.py:99`, `src/upnote_mcp/timefilter.py:125`). Windows 11, Python 3.14.10, UTC+09:00에서 `parse_bound('1970-01-02T00:00', is_to=False, tz=None)`가 `BadTime`을 발생시킨다. `list_notes`·`search_notes`에서 이 입력은 `invalid_argument`가 된다. `1970-01-01T00:00`도 같은 결과였다. 시스템 로컬 변환을 거치는 경로에 합성 회귀를 추가하고, 명시한 입력 범위와 실제 지원 범위를 일치시킨다.
3. **중간 — Windows stdio에서 시간대 독립 검증까지 제외됨** (`tests/integration/test_date_e2e.py:26`, `tests/integration/test_date_e2e.py:140`). Windows에서는 고정 IANA 시간대에 의존하는 DST 사례와 함께 잘못된 날짜의 `invalid_argument` 및 원문 비노출도 실행하지 않는다. 이러한 검증은 OS 시간대를 바꾸지 않고 수행할 수 있다. 시간대에 무관한 오류·비노출 검증을 Windows에서도 실행하고, 호스트 로컬 시각 경계를 기준으로 계산한 정상 범위 1건을 stdio에서 확인한다. 서울·뉴욕·세인트존스의 고정 시간대 검증은 macOS/Linux에서 유지한다.
4. **낮음 — 3000년 상한에 대한 문서 설명이 실행 결과와 다름** (`docs/INSTALL.md:130`, `tests/test_timefilter.py:280`). Windows Python 3.14.10에서 `3001-01-01T00:00:00Z`는 UTC와 시스템 로컬 형식 모두 시간 값이 반환됐고, 3002년 및 9999년 사례는 둘 다 `None`이 반환됐다. 극단값에서 `null`로 처리하는 동작은 유지할 수 있다. 안내와 테스트 주석은 OS 변환 범위 밖의 값이 `null`이 된다고 적는다.

## 검토 근거

- 경로 계산은 Windows에서 `APPDATA`의 미설정·빈 문자열·공백을 홈 기준 경로로 처리한다. Windows 이외에서는 `APPDATA`를 읽지 않으며, 비어 있지 않은 `UPNOTE_MCP_DB_PATH`를 우선하고 `~`를 확장한다. 사용자명을 고정하지 않는다.
- `server.py:76` → `repository.py:215` → `config.py:56`의 기본 소스 흐름을 확인했다. 현재 테스트는 `tests/conftest.py:34`에서 매 테스트에 없는 DB 경로를 주고, 기본 경로를 의도적으로 사용하는 `tests/test_repository.py:297`은 `APPDATA`와 `Path.home()`을 모두 임시 위치로 바꾼다. stdio 테스트는 `tests/integration/conftest.py:129`에서 합성 DB나 지정한 미존재 경로를 넘긴다. 설정 단위 테스트의 `Path` 비교는 DB를 열지 않는다.
- `time.tzset()`과 chmod 기반 권한 테스트의 Windows 제외 및 금지 파일명 문자 조정은 적절하다. 기존 POSIX 시간대·권한 검증은 유지된다. 심볼릭 링크 생성이 실패하면 OS 공통으로 건너뛰므로 POSIX에서 링크 생성 오류를 탐지하는 강도는 낮아졌다. 현재 로컬 OS 시간대의 저장소 필터 테스트는 Windows에서도 통과했다.
- `0.2.1`은 `0.y.z` 초기 개발 단계로 허용된다. 지원 OS 추가를 일반적인 기능 추가 버전으로 표시하려면 `0.3.0`이 더 직관적이다. 사용자 선택이 `0.2.1`이면 Windows 지원을 릴리스 노트 `Added`에 표시하고 배포 직전 태그와 `pyproject.toml` 버전을 맞춘다. [SemVer 2.0.0 §4–7](https://semver.org/)

## 실행 확인

- `uv sync --locked`, `uv build`, `git diff --check 4d09563..e0a58d3` 통과. 기존 가상환경의 Ruff 검사 및 포맷 검사 통과를 확인했다.
- Windows 11 Python 3.14.10에서 합성 `APPDATA`로 전체 pytest 결과 **2 실패·860 통과·12 건너뜀**. 별도로 실행한 설정 및 저장소 격리·시스템 로컬 시간대 테스트는 **2 실패·10 통과**였다. 실제 UpNote DB는 접근하지 않았다. 실DB의 `connected=True`, `schemaOk=True`는 claude-main이 전달한 결과다.
- GitHub Actions API에서 `e0a58d3` 직접 실행 0건, 열린 PR의 체크 결과 0건을 확인했다. CI는 `main` push와 `main` 대상 PR에서 실행된다. PR 병합 후보의 Windows·macOS·Linux CI는 확인 필요. [PR #3](https://github.com/Ddoobyddooby/upnote-mcp/pull/3)

## 재리뷰 1

**지적 있음 · 반영 보류 유지.** 검토 대상은 `a5f7d7d`다. 합성 `APPDATA`와 DB 격리, Windows 호스트 시간대 stdio 검증, 상한 문구에 관한 지적 #1·#3·#4를 해제한다. 지적 #2는 파싱 부분이 해결됐고, 같은 입력 범위를 사용하는 날짜 필터와 응답 변환에서 문제가 남았다.

1. **중간 · F-09 수용 기준 미충족 — 1970년 초 시각의 조회 결과가 입력 형식에 따라 달라짐** (`src/upnote_mcp/timefilter.py:73`, `src/upnote_mcp/records.py:102`). Windows 11, Python 3.14.10, UTC+09:00에서 1월 1일 00:00과 11:00을 합성 노트에 설정했다. `list_notes`의 `created_from/to=1970-01-01`은 1건을 반환하고, 같은 날의 `00:00:00`~`23:59:59`는 2건을 반환한다. 날짜 경로는 로컬 00:00에 해당하는 음수 Unix 시각 변환에 실패해 누락한다. 응답은 두 시각을 모두 `null`로 표시한다. 양수 Unix 시각에서도 로컬 오프셋을 붙이는 단계에서 실패하므로 파싱만 고쳐서는 응답 계약이 복구되지 않는다. 지원 범위 안의 로컬 시각을 날짜 매칭·응답에서도 같은 기준으로 변환하고 날짜·시각 쿼리 및 오프셋 표기를 합성 stdio로 재검증한다.
2. **중간 — 역순 혼합 범위를 Windows에서 성공 응답으로 처리** (`src/upnote_mcp/service.py:249`, `src/upnote_mcp/service.py:270`). 같은 환경에서 `created_from=1970-01-02`, `created_to=1970-01-01T23:59:59`는 `invalid_argument` 대신 빈 성공 응답을 반환한다. `_midnight_ms`가 Windows에서 1월 2일 00:00을 변환하지 못해 유효성 검사를 건너뛴다. 1970년 초에도 자정 경계를 얻도록 보완하고, 두 `fold`의 관대한 판정은 유지한다. 기존 DST 혼합 범위와 위 역순 입력을 함께 검증한다.

- 합성 `APPDATA` Windows 재실행은 **233 통과·9 건너뜀**. `ruff check src tests`, `ruff format --check src tests`, `git diff --check a9adce7...a5f7d7d` 통과. 합성 DB로 stdio 증상을 별도 재현했다. 실제 DB에는 접근하지 않았다.
- PR #3의 head가 `a5f7d7d`임을 확인했고 Linux 3건, macOS 2건, Windows 3.12·3.14 2건이 모두 성공했다. 기존 배포 로드맵은 TASKS 4.4에 유지됐고 W-01은 4.5에 추가됐다. [CI 실행](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/47753636569)
- 해제 조건은 두 증상의 수정 및 합성 회귀 검증이다. 지원 범위를 조정하는 경우 사용자 승인 후 입력·응답·문서의 범위를 일치시킨다.

## 재리뷰 2

**통과 · 반영 보류 해제.** 검토 대상은 `24b75fa`다. Windows의 `NoteService` 기본 시간대를 공유해 시각 파싱, 날짜 매칭, 응답 표기와 역순 판정이 같은 변환을 사용한다. 명시적으로 주입한 시간대가 여전히 우선한다.

- Windows 11, Python 3.14.10, UTC+09:00에서 합성 `APPDATA`와 DB로 설정·저장소·시간·서비스·날짜 stdio 테스트를 재실행해 **400 통과·11 건너뜀**을 확인했다. 1970년 초의 날짜/시각 조회가 양쪽 모두 2건을 반환하고, 응답에 로컬 오프셋이 붙으며, 역순 혼합 범위는 `invalid_argument`가 된다. 재리뷰 1의 두 지적을 해제한다.
- `SystemLocalZone`에 Windows의 음수 시각 제한과 IANA 로컬 변환을 주입해 뉴욕·로드하우·세인트존스·아피아 전환을 별도 대조했다. UTC→로컬의 오프셋과 `fold` 288개, 로컬 gap/overlap 표본 12개가 `ZoneInfo`와 일치했다. Windows 호스트의 실제 DST 설정으로 검증한 결과는 확인 필요다.
- 설치된 IANA 데이터에서 UTC 기준 1969-12-31 10:00과 1970-01-01 00:00 사이의 끝점 오프셋을 대조해 차이가 없는 것을 확인했다. 필터의 1970년 하한을 넘기기 위한 epoch 오프셋 사용은 W-01에서 수용한다. 이보다 오래된 Windows 데이터는 CHANGELOG에 적힌 대로 epoch 오프셋으로 표시되며 역사적 오프셋 정확도는 보장 범위에 포함되지 않는다.
- macOS/Linux는 `system_zone()`이 `None`을 반환해 기존 경로를 사용한다. PR #3의 `24b75fa` CI에서 Linux 3개, macOS 2개, Windows 3.12·3.14 2개 작업이 모두 성공했다. `ruff check src tests`, `ruff format --check src tests`, `git diff --check a5f7d7d..24b75fa`도 통과했다. [CI 실행](https://github.com/Ddoobyddooby/upnote-mcp/actions/runs/47754938396)
- 이번 재리뷰는 합성 데이터로 수행했다. 실제 UpNote 연결·스키마 확인은 기존 claude-main 보고 범위이며, 사용자의 직접 테스트와 0.2.1 배포는 별도 절차다.
