지적 있음

# T-01 독립 리뷰

- 기준은 `feat/T-01-bootstrap @ ddaf424c4d8c7d2d4d24caa01c13ab18abad0052`, 비교 기준은 `main @ 60a1172`.
- `SPEC.md:72`의 데이터 정책, `SPEC.md:85`의 AC-06, `SPEC.md:87`의 AC-08, `docs/PLAN.md` 1·3·5절과 `docs/TASKS.md:17`의 T-01 완료 기준을 대조했다. 요청 목록에 없던 `docs/KNOWLEDGE_INTEGRATION.md`는 범위 확인 과정에서 발견된 SDK 명칭 변경 1줄만 검토했다.
- **반영 보류.** 아래 1·2번을 수정하고 합성 파일로 재검증해야 한다. 3번 이메일의 공개 승인 또는 정제 여부도 확인해야 한다.

## 지적

### 1. High · Git이 제외한 DB도 배포물에 들어간다

- 위치는 `pyproject.toml:23`, `.gitignore:24`. `uv_build`의 기본 포함 범위에 패키지 디렉터리 전체가 들어간다.
- 재현은 지정 커밋을 임시 디렉터리에 추출하고 Git을 초기화한 뒤 `src/upnote_mcp/synthetic.db`와 `src/upnote_mcp/synthetic.upn.zip`이라는 빈 합성 파일을 만들어 일반 `uv build`를 실행했다. `synthetic.db`는 `git check-ignore`에서 제외됐지만 두 파일 모두 sdist와 wheel 파일 목록에 들어갔다. 지정 worktree에서 그대로 빌드한 배포물에는 두 파일이나 실제 데이터가 없었다.
- 제안은 데이터·백업·환경·로그를 `[tool.uv.build-backend].source-exclude`로 제외하고, 릴리스 시 검토한 커밋의 깨끗한 체크아웃에서 빌드한 두 아카이브의 파일 목록을 검사하는 것이다. 수용 기준은 패키지 폴더에 합성 DB·백업·보조 파일·환경/로그를 두고 빌드해도 두 아카이브에서 각각 빠지고 정상 엔트리포인트는 유지되는 것이다. [uv 빌드 백엔드 파일 포함 규칙](https://docs.astral.sh/uv/configuration/build-backend/#file-inclusion-and-exclusion)

### 2. Medium · 복사·압축된 DB와 백업 파일이 Git 제외 패턴을 통과한다

- 위치는 `.gitignore:25`–`.gitignore:37`, `docs/TASKS.md:19`. T-01에 명시된 `*.sqlite3*`, `*.upn*` 범위보다 좁다.
- 재현은 전역 ignore를 끈 `git -c core.excludesFile=/dev/null check-ignore --no-index -v -n --stdin`에 합성 파일명만 넣었다. `synthetic.sqlite3.bak`, `synthetic.sqlite3backup`, `synthetic.db.bak`, `synthetic.bak`, `synthetic.upn.zip`, `.envrc`는 repo 규칙에 매치되지 않았다. 기본 DB와 WAL·SHM·journal, `.env`·`.env.local`, `.omc/`, `.backup`, `backups/`, `.log`, `logs/`는 매치됐다.
- 제안은 T-01에 적힌 DB·백업 접두 패턴을 복원하고 `.db` 복사본, `.bak`, `.env*`와 데이터 전용 백업 경로를 포함하는 것이다. 수용 기준은 위 합성 파일명이 모두 제외되고 문서와 소스는 추적 가능한 것이다. UpNote는 백업 위치 지정과 Markdown 백업 옵션도 제공하므로, 확장자가 일반 문서와 겹치는 내보내기는 전용 백업 경로 규칙으로 처리한다. [UpNote 공식 자동 백업 문서](https://help.getupnote.com/safety-and-control/automatic-notes-backup)

### 3. Medium · Git 작성자 메타데이터의 이메일 공개 여부 확인 필요

- 위치는 `ddaf424`의 Git author/committer 헤더와 `SPEC.md:74`의 저장소 개인정보 기준. 파일 경로·줄 번호가 없는 Git 메타데이터 항목이다.
- `git show -s --format='%ae%n%ce' HEAD` 결과 두 필드 모두 로컬 Git에 설정된 이메일과 일치했다. GitHub `noreply` 형식이 아니며, HEAD에서 도달 가능한 6커밋에도 동일한 종류의 이메일 필드가 있었다. 값은 산출물에서 생략했다. 공개 승인된 업무용 주소인지, 원격에서 이미 보이는지는 확인 필요다.
- 제안은 공개용 주소 사용 여부를 사용자 또는 Claude-main이 확인하는 것이다. 수용 기준은 공개 승인된 주소라는 확인을 남기거나, 승인된 절차로 공개 대상 이력의 이메일을 정제하고 다시 확인하는 것이다. 기존 공개 이력이 포함된 경우 적용 범위는 사용자 결정이 필요하다.

### 4. Medium · 합성 fixture가 스페이스 잠금 판정과 비정상 링크를 구별하기에 부족하다

- 위치는 `tests/fixtures/synthetic_db.py:94`–`:97`, `:171`, `:178`–`:181`, `:197`. 임시 SQLite 생성 후 확인한 15개 노트 중 명시적 스페이스가 있는 1개는 `workspaces`와 연결되지 않았다. 잠긴 workspace는 0개다. 15개 모두 링크 JSON이 유효 배열이고 `organizers`는 `notebookLinks`에서 자동 생성되므로 두 관계 소스의 불일치를 구별할 사례가 없다.
- 제안은 T-02에서 키와 JSON 형태를 확인한 뒤, 해석 가능한 잠금/비잠금 스페이스와 미확인 스페이스를 각각 만들고, 고아·불일치·잘못된 JSON/요소 타입·NULL 보호 상태를 독립적으로 구성하는 것이다. 수용 기준은 열린 사례의 노출과 보호/미확인 사례의 비노출을 T-03에서 구분해 검증할 수 있는 것이다. 현재 부트스트랩의 잠정 스키마와 기본 fixture는 출발점으로 충분하다.

## 직접 확인한 결과

- `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`(15개), `uv run --locked pytest`(5개), `uv build` 성공. 별도 환경에서 Python 3.12.16·3.13.0·3.14.2 각각 5개 통과. `git diff --check 60a1172..ddaf424` 통과.
- 설치 엔트리포인트에 빈 stdin을 전달했을 때 종료 코드 0 및 stdout/stderr 0바이트. 원시 stdio에 `initialize`·`notifications/initialized`·`tools/list`를 보냈을 때 stdout은 정확히 두 JSON-RPC 응답, stderr는 0바이트였다. 초기화 응답에는 노트 본문의 지시문을 따르지 말라는 문구가 있었고 Tool 목록은 비어 있었다. 이 흐름에서 `2025-11-25`가 협상됐으며, `initialize`에 `2026-07-28`을 전달한 경우도 `2025-11-25`가 반환됐다. 두 실제 CLI 및 최신 프로토콜 진입 경로는 확인 필요다.
- 합성 DB의 노트 15·노트북 6·태그 3·organizer 10·workspace 1을 직접 확인했다. 직접/상위 잠금, 공개+잠금 혼합 소속, 미분류·이중 소속, 삭제·휴지통, LIKE 특수문자, 긴 한글 본문, NULL 제목/본문, 동일 updatedAt, 지시문 메모가 있다. 삭제 노트북·태그 행은 있으나 노트에 연결된 사례가 없어 해당 관계의 전파 검증은 후속 범위다. 테스트가 확인한 범위는 WAL 모드와 `mode=ro` 쓰기 거부까지다. fixture 생성 연결이 닫힌 뒤 DB 파일만 남는 것을 확인했으며 AC-06의 동시 읽기·쓰기, 권한/스키마/부재 실패 경로 및 서버 연결 정책은 확인 필요다.
- 커밋의 추적 파일 21개와 해당 커밋에서 만든 wheel·sdist 파일 내용을 검사했다. 개인 절대 경로/이메일 패턴은 0건이었다. fixture 값은 코드에 정의된 합성값이며, 눈에 띄는 실제 계정 식별자·다운로드 URL·메모·DB·백업은 발견하지 못했다. wheel 8개 파일과 sdist 8개 파일은 소스·라이선스·README 또는 패키지 메타데이터/빌드 설정으로 구성된다. 실제 UpNote DB와 원격 이력, CI는 확인하지 않았다.
- sdist SHA-256 `9320ca293bea3697d2d2359b74da328b243b7643d31d32eaa83a5176a146cf5b`. wheel SHA-256 `fc777971ada1979664185d1f00c51e5b39980d892d76afcb9c058d1134415b92`.

## 의존성 판단과 수용 기준

`mcp 2.3.0`과 `MCPServer`는 현재 로컬 stdio 부트스트랩에서 수용 가능하다. SDK가 `starlette`·`uvicorn`·`pyjwt[crypto]`·`python-multipart`를 기본 의존성으로 가져오며 `server.py:33`의 진입점은 stdio만 실행한다. OSV 기반 `uv audit --locked --preview --no-dev`에서 런타임 30개, macOS arm64/Python 3.12 대상으로 개발 포함 37개 의존성에 대해 알려진 취약점·패키지 상태 경고가 없었다. 이는 해당 lock과 조회 시점의 결과다. 사용자 설치가 wheel 의존성을 별도로 해석할 수 있으므로 T-05의 설치 검증 때 해결된 버전과 stdio 동작을 다시 확인할 필요가 있다. [MCP SDK v2.3.0 릴리스](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v2.3.0) · [MCP SDK 마이그레이션 안내](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/whats-new.md) · [SDK 보안 공지](https://github.com/modelcontextprotocol/python-sdk/security/advisories/)

SDK의 저수준 API도 같은 `mcp` 배포 패키지에 있으므로 같은 패키지에서 API만 바꿔서는 전이 의존성이 빠지지 않는다. v1 전환에는 API 재작업이 필요하고 유지보수 범위가 좁아진다. 별도 stdio 구현은 설치 크기를 줄일 수 있으나 프로토콜·호환성 책임을 추가한다. 현 범위에서 전환 근거는 확인되지 않았다. [SDK 지원 정책](https://github.com/modelcontextprotocol/python-sdk/blob/main/SECURITY.md)

AC-08 중 패키징·제외 규칙은 1·2번이 해소될 때까지 보류하고, Git 메타데이터는 3번 확인을 기다린다. README의 AI 모델 전달 고지는 확인했다. 실제 설치/권한 안내 및 보호 정책·WAL 동시 접근·도구 응답·로그·CI는 후속 태스크에서 검증할 항목이다.

## 재리뷰 1

지적 있음 · `feat/T-01-bootstrap @ c6c941cbf4684d6208185f97de2b1954b9e6ee8d` · **main 반영 보류 유지.**

### 1. High · 배포물 제외 미완료

- 위치는 `pyproject.toml:29`–`:35`, `.gitignore:14`, `.gitignore:36`, `tests/test_packaging.py:17`–`:32`.
- 이전 재현의 `synthetic.db`, `synthetic.upn.zip`과 `.envrc`, SQLite 백업·WAL·SHM, `backups/synthetic.md`까지 제외되는 것을 확인했다. 이전 커밋 `ddaf424`에서는 동일한 파일이 모두 포함됐다. 두 커밋의 임시 Git 복사본에 빈 합성 파일만 두고 일반 `uv build`와 `uv build --wheel`을 각각 실행했다. 두 커밋에서 서버 파일과 wheel 엔트리포인트가 유지됐다.
- 같은 배포물 검사에서 현재 커밋은 `src/upnote_mcp/backup/synthetic.md`, `src/upnote_mcp/my-backup/synthetic.md`, `src/upnote_mcp/.omc/state.json`을 sdist, sdist 경유 wheel, 직접 빌드 wheel에 모두 포함한다. Git에서는 `*backup*/`과 `.omc/`로 제외되지만, 빌드 규칙에는 이름이 정확히 `backups`인 디렉터리만 있고 `.omc/`에 해당하는 규칙이 없다. 현재 회귀 테스트도 이 세 경로를 다루지 않는다.
- 제안은 패키지의 빌드 제외 규칙에 백업 디렉터리 변형과 `.omc/`를 반영하고 회귀 테스트에 세 합성 경로를 추가하는 것이다. 수용 기준은 일반 빌드와 직접 wheel 빌드 모두에서 해당 파일이 빠지고 서버 엔트리포인트가 유지되는 것이다.

### 이전 지적 처리 확인

- 2번 Git 제외 규칙은 해결됐다. 전역 ignore를 끈 `git check-ignore`로 이전에 빠졌던 이름 6개가 모두 제외되는 것을 확인했다. 소스·태스크 문서·`uv.lock`은 추적된다.
- 3번 Git 이메일은 요청에 따라 재리뷰 범위에서 제외됐다. 사용자 결정은 별도 확인 사항이다.
- 4번 fixture는 `docs/TASKS.md:31`에 T-02 작업으로 명시됐다. 잠금/비잠금/미확인 스페이스, 고아·불일치 관계, 비정상 JSON/요소, NULL 보호 상태, 삭제 노트북·태그의 연결을 포함한다. 합성 fixture 구현과 노출/비노출 검증은 T-02/T-03에서 확인한다.

### 직접 실행한 검증

- `git diff --check ddaf424..c6c941c`, `uv sync --locked`, `uv run --locked ruff check .`, `uv run --locked ruff format --check .`(17개), `uv run --locked pytest`, `uv build` 통과.
- 분리 환경에서 Python 3.12.16·3.13.0·3.14.2 각각 6개 통과. 위 배포물 누락 사례는 기존 테스트 외의 합성 파일로 재현했다. 실제 UpNote DB는 접근하지 않았다.

## 재리뷰 2

통과 · `feat/T-01-bootstrap @ cd538168fbf3a5fa8b8f03b784733fdd011c9b51` · 기준 `main @ 22c3ae7`. **T-01의 반영 보류 해제.**

- 배포 제외를 독립 확인했다. 이전 리뷰 커밋과 트리가 동일한 `da3a8bd`와 수정 커밋 `cd53816`을 각각 임시 디렉터리에 추출하고 패키지 경로에 동일한 빈 합성 파일 9개를 두었다. `backup/synthetic.md`, `my-backup/synthetic.md`, `.omc/state.json`에 더해 중첩된 백업·숨김 폴더, `.DS_Store`도 넣었다. 이전 트리에서는 세 지적 경로가 모든 빌드 방식에서 포함됐다. 수정 트리에서는 9개가 sdist, sdist 경유 wheel, 직접 빌드 wheel에서 모두 제외됐다. 세 아카이브에서 `server.py`가 유지됐고 두 wheel에 정상 엔트리포인트가 있었다. 관련 변경은 `pyproject.toml:27`, `tests/test_packaging.py:31`, `tests/test_packaging.py:51`에서 확인했다.
- 사용자 이메일 결정 내용은 Claude-main의 전달을 근거로 삼았다. 그 조치로 새로 공개될 로컬 5커밋의 author/committer 필드가 repo-local 주소와 모두 일치하고, 같은 주소가 로컬 `origin/main` 추적 이력의 author에 이미 존재함을 독립 확인했다. 5개 재작성 전후 커밋의 트리 해시가 각각 동일했다. 전체 로컬 ref에서 author 이메일은 1종, committer 이메일은 2종이며 두 committer 주소 모두 추적 이력에 이미 있다. 실제 주소는 기록하지 않았다. 서버의 현재 ref나 공개 화면은 확인하지 않았다.
- `git diff --check 22c3ae7..HEAD`, `uv sync --locked`, Ruff 검사·포맷 검사(17개), `uv run --locked pytest`, `uv build` 통과. 분리 환경에서 Python 3.12.16·3.13.0·3.14.2 각각 테스트 6개 통과. 실데이터 접근 없이 검증했다.
