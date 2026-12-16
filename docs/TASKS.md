# upnote-mcp TASKS (v0.1 초안)

> 기준: ../SPEC.md, PLAN.md · 관리: claude-main. 모든 작업은 미완료 상태에서 시작한다. 검증 없이 완료 표시하지 않는다.

## 범례
- [ ] 미완료, [x] 완료 기준 검증 완료. 미실행 검증은 미완료.
- claude-main: 제품·기술·조정, codex-main: QA, claude-1/2: 구현. 담당 파일은 후보이며 claude-main이 착수 전 실제 범위 확정.
- 전문 QA는 위험에 따라 지정한다. 생략 사유 기록. WORKFLOW 8절 품질 게이트 준수.

## 1. 제품 범위
- [x] **P-01** claude-main — 초안 6종 검토 및 제품 범위 확정.
  - 산출물: SPEC/PLAN/TASKS 갱신, 실제 탭 확인.
  - 결정(2026-12-04): Python/MCP SDK/uv, MIT, 응답 한도 초기값, plain text + contentFormat(A안: Markdown 대비), T-02 실제 DB 읽기 전용 조회 허용, 잠금·스페이스 테스트 데이터 사용자 준비, 탭 이름 claude-main/claude-1/claude-2/codex-main/codex-design.
  - 완료: SQLite/macOS/MVP 기능·금지 범위·지원 대상·라이선스·배포 단계의 확정/제안/보류 구분. 사용자 승인 및 기술 선택 근거 기록. 미결정 사항은 승인된 POC 범위에 한정.

## 2. 기술 기반
- [x] **T-01** claude-main (구현 배정 가능) — 프로젝트 부트스트랩.
  - 선행: P-01. 후보 파일: pyproject.toml, uv.lock, .gitignore, LICENSE(MIT), src/upnote_mcp/__init__.py, tests/conftest.py, README.md 초안.
  - .gitignore는 첫 커밋에 포함: .omc/, .env*, *.sqlite3*, *-wal, *-shm, *.upn*, 백업/로그, .venv/.
  - 완료: 지원 Python/SDK 버전·entrypoint·uv/lint/test/build 명령 확정, 합성 DB fixture 구축, 개인 데이터/DB/백업/WAL/로그/환경변수 제외 정책 확인. 라이선스는 사용자 결정 후 추가.
  - 확인: uv sync --locked, uv run ruff check ., uv run ruff format --check ., uv run pytest, uv build(실제 설정 기준).
  - codex-main: 보안·fixture·의존성 위험 확인.
  - 진행(2026-12-04, feat/T-01-bootstrap): 위 확인 명령 전부 통과(3.12/3.13/3.14 pytest), server.py는 Tool 없는 스켈레톤(T-04에서 claude-2 소유로 이관), 합성 fixture 스키마는 잠정이며 T-02에서 실제 스키마(DDL만)와 정렬. codex-main 독립 리뷰(재리뷰 2) 통과로 완료(.codex-out/T-01-review.md).

- [x] **T-02** claude-main 조정, claude-1/2 POC, codex-main 테스트 전략 — 데이터 구조와 접근 정책 검증.
  - 선행: T-01. 산출물: PLAN 검증 메모, 합성 fixture 및 테스트 설계, .codex-out/T-02-test-plan.md.
  - 사용자 준비: 앱에서 테스트용 잠금 노트북(하위 노트북 포함)·스페이스·다중 노트북 메모를 생성(T-02 착수 시 요청).
  - 확인: notes.html 구조(제목·목록·체크박스·표·이미지·내부 링크)와 notes.text의 줄바꿈/목록 보존 여부(Markdown 변환 가능성), JSON 요소 타입/매핑, organizers·notebookLinks·parent 관계, 미분류·다중 연결·고아 레코드, 잠금 노트북 및 상위 계층, 스페이스/locked·혼합 소속, NULL 상태, SQLite mode=ro/WAL/TCC, UI 대조 및 최신성.
  - 완료: 확인된 관계와 미확인 범위 명시, fail-closed 정책 및 쿼리 계약 확정. 보호 데이터에 대한 실제 의미가 불확실하면 실제 DB 콘텐츠 출시 보류. 사용자 실제 DB는 승인된 로컬 조회만, 합성 fixture로 자동 테스트.
  - QA 이유: 접근 정책 오류가 모든 Tool에서 정보 유출이나 누락을 일으킬 수 있음.
  - 진행(2026-12-05): 사용자 T02 더미 데이터로 앱 대조 완료. 현행 소속 근거 lists('notebooks_' 행) 발견, 소속 = lists ∪ organizers ∪ notebooks.notes(사용자 합집합 결정), 잠금 하위 전파·해제·휴지통·제거 관측을 PLAN 3절에 기록. claude-1 fixture(feat/T-02-fixture), claude-2 html/text 조사·샘플(feat/T-02-html-survey), codex-main 테스트 전략(.codex-out/T-02-test-plan.md, 갱신 1). 미확인: lists.deleted=1 의미, 접힌 섹션 text 포함, 앱 실행 중 WAL 경쟁·TCC 실측.
  - 완료(2026-12-05): codex-main 독립 리뷰 지적 4건 수정 후 재리뷰 1 통과(.codex-out/T-02-review.md). 계약은 PLAN 3절·SPEC F-07/결정 표. T-03/T-04 이월 미확인: lists.deleted=1 실제 의미, 접힌 섹션 본문의 text 포함, 앱 실행 중 WAL 경쟁·macOS TCC 실측, 본문 분할 단위(코드포인트/grapheme), text 첫 줄 제목 중복 처리, UPNOTE_MCP_SPACES 형식.
  - fixture 보강(T-01 리뷰 #4): 실제 키·JSON 형태 확인 후 workspaces와 연결된 잠금/비잠금/미확인 스페이스, organizers↔notebookLinks 불일치·고아, 잘못된 JSON/요소 타입, NULL 보호 상태, 삭제 노트북·태그에 연결된 메모를 독립 사례로 구성. T-03에서 노출/비노출을 구분 검증 가능해야 함.

## 3. 구현
- 인터페이스 계약(2026-12-05, claude-main): src/upnote_mcp/records.py — T-03이 NoteSource/Snapshot 구현, T-04가 소비. 변경은 claude-main 경유.
- [x] **T-03** claude-1 — config/DB/repository/access policy.
  - 선행: T-02. 담당 후보: src/upnote_mcp/{config,db,repository,policy}.py, tests/test_config.py, tests/test_db.py, tests/test_repository.py, tests/test_policy.py.
  - 완료: F-07/08 및 조회 기반, 안전 URI·스키마 검사·파라미터 SQL·읽기 전용·WAL/권한 오류·보호 관계 처리, 미분류 포함 및 중복 제거.
  - 확인: 합성 fixture 단위/통합, 실패·경계·원본 논리 데이터 불변.
  - codex-main 독립 리뷰 필수: 데이터 무결성/보안.
  - 완료(2026-12-05): feat/T-03-data @ 8813375, codex-main 재리뷰 2 통과(.codex-out/T-03-review.md). 실DB 읽기 전용 집계 확인(노출 571, T02 더미 기대대로). 테스트 실DB 접근 방지(conftest autouse). 미확인: 대규모 DB 성능, 앱 쓰기 순간 busy 경합, 앱 업데이트 시 스키마 변화(→ schema_unsupported).

- [x] **T-04** claude-2 — DTO·서비스·MCP Tools.
  - 선행: T-02 및 T-03의 검증된 인터페이스 계약. 실제 DB/정책 의존 통합은 T-03 완료 후.
  - 담당 후보: src/upnote_mcp/{models,service,tools,server}.py, tests/test_service.py, tests/test_tools.py, tests/test_mcp.py.
  - 완료: F-01~06, 검색/목록/상세/상태, Unicode 및 빈 값, 페이지·본문 제한·변경 감지, 프로토콜/오류 안전성. 공통 policy 우회 금지.
  - 확인: MCP init/list/call, 입력 경계, prompt injection 데이터 처리, 응답 크기와 로그 유출 방지.
  - codex-main 독립 리뷰 필수: 정책 일관성 및 핵심 기능.
  - 완료(2026-12-05): feat/T-04-tools @ 10afaf3, codex-main 재리뷰 2 통과(.codex-out/T-04-review.md). 결정: StrictInt/StrictStr 입력, DTO ≤64KiB, preview 300·title 500·tag 100 하드 상한, 청크 ≤limit(경계 없으면 forcedSplit), offset>0은 version 필수, id 1~128자 제어문자 없음. 미확인: 동기 Tool의 부하·취소 특성, SDK가 text+structuredContent 중복 전송(와이어 약 2배), 실제 CLI 연결(T-05).

- [x] **T-05** claude-main 통합 조정, 구현 탭 배정 — CLI 연동/CI/문서.
  - 선행: T-03/04. 담당 후보: README.md, .github/workflows/ci.yml, tests/integration/ (기존 작업과 중복 금지).
  - 완료: 두 CLI 실제 stdio 연결 및 호출 증거, macOS 권한 최소화 가이드, 외부 모델 데이터 전달 고지, 실제 설치/제거 절차, CI lint/test/build 및 합성 fixture만 사용. 실사용 데이터 비공개.
  - codex-main: 독립 리뷰/설치 재현성·회귀 검증.
  - 완료(2026-12-05): feat/T-05 @ 981243d. codex-main 리뷰 → 재리뷰 2회 → 사용자 예외 승인(재리뷰 한도 1회 초과, 재리뷰 2 High 단일 항목) 추가 확인 통과(.codex-out/T-05-review.md). CI(ubuntu 3.12-3.14, macOS 3.12·3.14), stdio e2e(AC-02~07 합성), README/INSTALL/SECURITY. 두 CLI 연결은 합성 DB·임시 설정으로 확인(Claude Code 2.1.337, Codex CLI 0.174.0 — 비대화형 exec는 승인 오버라이드 필요). 미확인: 정식 mcp add 등록(--help 구문만), macOS TCC 실제 프롬프트, 실DB CLI 사용(AC-01/07 사용자 로컬 확인), uvx 설치.

## 4. QA·반영
- [x] **Q-01** codex-main — 통합 독립 리뷰 및 수용 기준.
  - 선행: T-03~05 구현 커밋.
  - 산출물: .codex-out/Q-01-review.md(민감 정보 제거), SPEC AC-01~08 대응 증거.
  - 완료: 보안/무결성/기능/경계/회귀 및 성능 결과 확인, 남은 위험·미확인 사항 기록, 지적 해소 및 재검증. 핵심 기준 미충족 시 반영 보류.
  - 재리뷰 최대 2회, 해결되지 않으면 보류 유지 및 사용자 결정 요청.
  - 완료(2026-12-05): main @ 9b1338c 기준 AC-01~08 전부 통과, 출시 게이트 반영 보류 해제(.codex-out/Q-01-review.md 재리뷰 2). Medium(비유한 시각) 수정 83931f5. AC-01/07은 사용자 로컬 확인(Claude Code·Codex CLI 실제 UpNote, UI 대조, TCC 프롬프트 없음). 합성 성능 1만 건 p95 ≤82ms, RSS 90MiB. 확인 범위 한계: 다른 터미널·권한 상태의 TCC, 앱 동시 쓰기 경합, 1만 건 초과, 지원 범위 밖 UpNote 버전, 승인 확인이 켜진 Codex 대화형 경로.

- [x] **R-01** claude-main — 검증 후 승인된 반영.
  - 선행: Q-01 품질 게이트 해제 또는 사용자 명시적 예외 승인.
  - 완료: 최신 main 충돌/검증 확인, 승인된 통합·커밋 보고, 사용자 확인 방법 및 미검증 항목 보고.
  - GitHub Release/PyPI/MCP Registry 공개는 별도 사용자 승인과 배포 검증 전 수행하지 않는다.
  - 완료(2026-12-05): 사용자 위험 수용 및 R-01 승인. main에 T-01~T-05·Q-01 반영, CI 통과. 사용자 확인 방법: docs/INSTALL.md 등록 후 검색·상세·노트북 목록 대조. 미검증 항목은 Q-01 완료 메모 참조. 공개 배포는 사용자가 다음 단계로 요청(별도 계획·승인).

## 4.1 공개 배포 (사용자 승인 2026-12-05)
- [x] **D-01** claude-main 조정, claude-1/2 구현, codex-main 독립 리뷰 — v0.1.0 GitHub Release + PyPI(Trusted Publishing).
  - 범위: 사용자 결정 = GitHub Release + PyPI, PyPI 인증은 GitHub Actions OIDC Trusted Publishing(토큰 미보관). MCP Registry는 후속.
  - claude-1: .github/workflows/release.yml(태그 v* → 검증 → 빌드 → PyPI 게시, id-token: write는 publish job에만, environment pypi, action SHA 고정), tests/test_packaging.py 메타데이터·배포물 검사 보강.
  - claude-2: pyproject.toml 메타데이터(readme, urls, classifiers, keywords, 저자 이름만), README 설치를 uvx/pip 기준으로 갱신(게시 전에는 '게시 후' 표기), CHANGELOG.md.
  - 사용자: PyPI에서 pending publisher 등록(프로젝트 upnote-mcp, 저장소 Ddoobyddooby/upnote-mcp, workflow release.yml, environment pypi). claude-main이 안내.
  - claude-main: GitHub environment pypi 생성, 태그 v0.1.0 push·Release 생성은 직전 사용자 확인 후. 게시 후 깨끗한 환경에서 uvx 설치·stdio 동작 확인.
  - 완료: codex-main 리뷰 통과, PyPI 게시·설치 검증, Release 노트(미확인 범위·데이터 전달 고지 포함).
  - 완료(2026-12-06): 태그 v0.1.0 → release.yml 검증·빌드 성공, 사용자 승인 후 PyPI 게시(wheel·sdist). GitHub Release v0.1.0(pre-release, CHANGELOG 기반 미확인 범위·데이터 전달 고지). PyPI에서 캐시 없이 `uvx upnote-mcp==0.1.0` 설치 후 합성 DB로 stdio 확인(Tool 6개, get_source_status·list_notes 정상). 미검증: uvx 등록 상태의 실제 CLI 호출, MCP Registry(후속).

## 4.2 v0.2 개선 (사용자 승인 2026-12-06)
- [x] **I-01** claude-main 계약, claude-1/2 구현, codex-main 독립 리뷰 — 날짜 필터(SPEC F-09, AC-09, PLAN 3절 9).
  - claude-main: records.py NoteFilter/TimeRange 계약, SPEC/PLAN/TASKS.
  - claude-1: repository.py 필터 적용, tests/test_repository.py, tests/fixtures/synthetic_db.py 시각 케이스(NULL·비유한·문자열·경계값).
  - claude-2: service/tools/models(입력 해석·검증, 로컬 시간대, createdAt 항목, 오프셋 표기, Tool 설명), tests/test_service.py·test_tools.py·test_mcp.py, tests/integration 날짜 e2e(TZ 고정), README/INSTALL/CHANGELOG(Unreleased).
  - 완료: 검증 5종, codex-main 리뷰 통과, AC-09. 배포(0.2.0)는 별도 사용자 승인.
  - 완료(2026-12-06): 리뷰(High 자정 DST 되돌림 날짜 판정·Medium 초 단위 오프셋·Low 정렬 단언) → 재리뷰 1(Medium 혼합 역순 오류 복원) → 재리뷰 2(Medium 혼합 역순 관대 판정) → 사용자 예외 승인 추가 확인 1회 통과, 반영 보류 해제(.codex-out/I-01-review.md). 날짜 단독 조건은 LocalDates(현지 달력 날짜)로 판정. pytest 871, TZ=America/St_Johns·New_York 통합 통과. 미확인: 실제 UpNote 데이터·CLI 실호출, Windows. 배포(0.2.0)는 별도 승인.

## 4.3 v0.2.0 배포 (사용자 승인 2026-12-06)
- [x] **D-02** claude-main — v0.2.0(I-01 날짜 필터) GitHub Release + PyPI. D-01 release.yml 절차 재사용(태그 v0.2.0 → 검증·빌드 → 사용자 승인 후 PyPI 게시). 버전·CHANGELOG만 변경하는 좁은 변경이라 codex-main 리뷰 생략(release.yml의 main 조상·CI 성공·허용 목록 검사가 게이트).
  - 완료: PyPI 게시, Release 노트(시각 표기 변경·미확인 범위·데이터 전달 고지), `uvx upnote-mcp==0.2.0` 합성 DB stdio 확인.
  - 완료(2026-12-06): 태그 v0.2.0(a7c7eac) → 검증·빌드 성공, 사용자 승인 후 PyPI 게시(wheel·sdist). GitHub Release v0.2.0(pre-release). PyPI에서 캐시 없이 `uvx upnote-mcp==0.2.0` 설치, 합성 DB·TZ=Asia/Seoul stdio 확인(server 0.2.0, 날짜 인수 4개, +09:00 표기, 날짜 필터 성공, 잘못된 형식 오류). 미검증: 실제 UpNote 데이터·Claude Code 실호출.

## 4.4 공개 배포 Phase 4~5 확장 (제품 목표 승인 2026-12-07)
Phase 1 GitHub, Phase 2 Releases, Phase 3 PyPI는 D-01/D-02 기록을 유지한다. 아래는 승인된 배포 목표에 대한 신규 실행 계획이며 claude-main이 착수 시 세부 계약/담당 파일과 검증 명령을 확정한다. 실제 외부 게시·새 릴리스·제출은 별도 사용자 승인. Core 및 KI 범위 변경 금지. SPEC DA-01~05, PLAN 6.1절 참조.

- [x] **D-03** claude-main 조정, 구현 탭 배정, codex-main 테스트 전략/독립 리뷰 — v0.2.0 실제 설치 및 CLI 호환성 최종 검증 (Phase 3 보강).
  - 선행: D-02. 대상 후보: docs/INSTALL.md, README.md, tests/integration/ 설치 검증, 정제된 QA 증거.
  - 검증: 깨끗한 uvx 환경에서 0.2.0 설치, 양 CLI의 정식 MCP 등록·대화형 호출·해제, 날짜 필터, 합성 DB 및 사용자 승인 실제 macOS 데이터 UI 대조, TCC·권한·보호 데이터·경로 오류 및 원본 논리 데이터 불변.
  - 완료(DA-01): 지원 버전/환경별 실제 호출 증거와 미검증 범위 기록, 문서 예시 검증. 핵심 실패는 해결 및 재검증 전 후속 게시 보류.
  - 착수(사용자 지시 2026-12-08): 대상 버전을 배포 최신 **0.5.0**으로 변경(0.2.0 → 0.5.0, 이후 create_note·발췌·노트북 지정 포함). 브랜치 docs/D-03-install-verify(worktree ../upnote-mcp-wt/D-03).
    - codex-main: 테스트 전략 .codex-out/D-03-test-plan.md → 결과 독립 리뷰 .codex-out/D-03-review.md.
    - claude-1: macOS 자동 증거 — 캐시 없는 uvx 0.5.0, Claude Code·Codex CLI의 격리 등록(임시 디렉터리 project scope / 임시 CODEX_HOME)·호출·해제, 합성 DB 기반 기능·오류 경로·원본 불변. 사용자 전역 CLI 설정 변경 금지, create_note는 앱을 열지 않는 거부 경로만.
    - claude-2: README/INSTALL 명령·버전 표기를 실제 확인 결과에 맞춤, Windows PC용 자기완결 검증 지시서(사용자 Windows 세션 수행).
    - 사용자: 실데이터 앱 대조(체크리스트 제공), Windows 결과 회신.
  - 진행(2026-12-08): codex-main 전략(a3f7a9b) 후 사용량 한도 소진(12-10 해제) → 사용자 지시로 claude-main이 리뷰 대행(.codex-out/D-03-review.md).
    - macOS(claude-1, PyPI 0.5.0·합성 DB, Python 3.12.16/3.14.2, uv 0.13.7, Claude Code 2.1.339, Codex 0.174.0): 직접 stdio smoke 6·읽기 29·오류 6·생성 거부 6(가드 양성 대조, 앱 실행 0) 3.12/3.14 합격. Claude Code 등록(project scope, 격리 config dir)·실호출(`--mcp-config --strict-mcp-config`, 6 Tool 8회 성공, 보호 마커 0, $0.265)·해제 합격, project scope 자동 로드는 승인 대기로 미검증. Codex 등록·해제 합격, 실호출 미검증(빈 CODEX_HOME 로그인 없음·계정 한도). 사용자 설정 불변. pip 설치(venv 3.12) 0.5.0 진입점 확인(claude-main).
    - 문서(claude-2 05170d6·c91b45a, claude-main 가드 대조 대상 수정): README/INSTALL 0.5.0 정합·[ran] 표기·project scope 승인 안내·오류 코드 표, Windows 지시서 docs/verification/D-03-windows.md(하네스 macOS 3.12·3.14 25 PASS).
    - 남은 것: Windows 실행·회신, 대화형 승인 화면(양 CLI), macOS TCC·실데이터 앱 대조(사용자), Codex 실호출(사용자 승인·한도 해제 후 또는 미검증 수용).
  - 완료(사용자 결정 2026-12-08): claude-main 대행 리뷰 기준으로 마무리. 미검증 수용: Windows 실행(지시서만 제공), 양 CLI 대화형 승인 화면·project scope 자동 로드, Codex 실호출, macOS TCC·실데이터 앱 대조. 이후 사용자가 수행하면 결과를 추가 기록. PR #17.

- [x] **D-04** claude-main 등록 조정, claude-1/2 메타데이터/검증 배정, codex-main 독립 리뷰 — Official MCP Registry (Phase 4).
  - 선행: D-03. 공식 quickstart/package-types 재확인, 이름·namespace 소유권/충돌 및 현재 PyPI 설명 검사.
  - 후보: server.json, README.md의 정확한 mcp-name 증명 마커, 스키마·버전 테스트. 필요한 새 버전은 D-01/D-02 OIDC 절차로 별도 승인 후 게시한다. 기존 버전 덮어쓰기 금지.
  - 완료(DA-02): 실제 배포된 PyPI 패키지와 Registry schema/name/version/identifier/stdio 일치, 인증·게시·공개 조회 확인, 업데이트/오류/정정 절차 기록. 게시 전 사용자 승인과 독립 리뷰. 실제 승인·자격·등록 이름은 미확인.
  - 진행(2026-12-09, 사용자 결정: 0.6.1 게시 승인, Registry 인증 GitHub Actions OIDC, 리뷰 claude-main 대행 — codex-main 사용량 한도): claude-1 구현 PR #25(server.json `io.github.Ddoobyddooby/upnote-mcp`, README mcp-name 표식, release.yml registry job, tests/test_registry.py). claude-main 리뷰 지적 없음, 5종 통과, mcp-publisher v1.8.1(공식 checksum 일치) `validate` 통과. 0.6.1 버전 PR → 태그 v0.6.1에서 PyPI 게시 후 Registry 첫 게시.
  - 완료(2026-12-09): PR #26 병합(452a985, PR·main CI 성공) → 태그 v0.6.1 → release run 48230308667(사용자 pypi 승인): PyPI 0.6.1 게시(설명에 mcp-name 표식 확인), registry job OIDC 게시 성공. 공개 조회 `v0.1/servers?search=upnote-mcp`: `io.github.Ddoobyddooby/upnote-mcp` 0.6.1, pypi:upnote-mcp@0.6.1, status active, isLatest. 이름 대소문자(GitHub login 표기) 그대로 통과. GitHub pre-release v0.6.1. 업데이트 절차: 버전 올림 시 pyproject·server.json(2곳)·plugin.json·plugins/upnote-mcp/.mcp.json을 함께 올리고 태그 push(registry job이 버전 불일치 시 실패). 정정: 같은 버전 재게시 대신 새 patch 버전. Plugin 버전 고정 이후(D-08 재리뷰 1 Medium 7): marketplace는 main HEAD를 따르므로, 버전 PR을 병합한 뒤 PyPI에 게시되기 전까지는 Plugin 설치·업데이트는 성공하지만 서버가 시작되지 않는다(`uvx upnote-mcp==<새 버전>`이 아직 없음, 실패하면 15분 동안 재연결 안 함, 공개 후 재검증에서 재현). 그러니 버전 PR을 병합하면 바로 태그 push → `pypi` 승인까지 진행하고, 게시 뒤에는 `uvx upnote-mcp==<버전>`과 marketplace 설치를 확인한다. 게시가 실패하면 main의 고정 버전을 즉시 되돌리거나 다음 patch로 정정한다. **create를 켜는 env(`UPNOTE_MCP_ENABLE_CREATE=1`)는 그 서버 버전의 승인 표식과 짝이다**: 표식 없는 서버 버전(0.6.1 이하)에 env만 남기면 승인 표식 없는 `create_note`가 켜지므로, 되돌릴 때 env를 함께 빼거나 표식이 있는 버전만 고정한다. 되돌린 경우 그 사이 설치·업데이트한 사용자는 `marketplace update` → `plugin update`를 다시 해야 복구되므로(자동 업데이트 기본 꺼짐) 릴리스 노트에 안내한다. 선택안: marketplace source를 게시된 ref나 `stable` 브랜치로 둔다. 독립 리뷰는 사용자 결정으로 claude-main 대행(codex-main 확인은 한도 해제 후 가능하면).

- [x] **D-05** claude-main 계약, claude-1/2 구현, codex-main 독립 리뷰 — Claude Code Plugin 패키징 (Phase 5).
  - 선행: D-04의 등록 준비/버전 계약 및 D-03 통과. 외부 Registry 등록 지연 시 독립 작업 가능 여부는 claude-main 조정, 사용자가 순서 변경 승인.
  - 후보: plugins/upnote-mcp/.claude-plugin/plugin.json, .mcp.json, README.md 및 검증 테스트. 동일 PyPI 패키지를 검증된 버전으로 실행; 원본 서버 분기·추가 Skill/Hook/Agent·자동 권한 승인 금지.
  - 완료(DA-03 일부): 공식 manifest 스키마/이름/버전 검증, 로컬 plugin-dir 설치·Tool 호출·권한/환경 오류, 기존 직접 등록과 충돌 대책, 민감 파일 미포함. 독립 리뷰 통과.
  - 진행(2026-12-09, 사용자 결정: `uvx upnote-mcp@latest` 항상 최신 → 2026-12-09 버전 고정으로 변경(D-06), 리뷰 claude-main 대행): claude-2 구현 PR #24(plugins/upnote-mcp plugin.json·.mcp.json·README, INSTALL 3절, tests/test_plugin.py). claude-main 리뷰 지적 없음, 5종 통과, `claude plugin validate --strict` 통과(ICON_MISSING 경고). --plugin-dir 실행: 인자만 바꾼 사본으로 Tool 8개·get_source_status 정상(합성 DB), 같은 명령의 사용자 등록이 있으면 Plugin 서버 중복 제거 확인. 미확인: 격리 설정 실행, macOS, uvx 미설치 오류 경로, network.hosts 선언(D-06/D-07 판단).
  - 완료(2026-12-09): 0.6.1 배포에 포함(plugin.json 0.6.1). 리뷰는 사용자 결정으로 claude-main 대행. 설치 경로는 현재 `--plugin-dir`뿐, marketplace는 D-06.

- [x] **D-06** claude-main 조정, 구현 탭 배정, codex-main 독립 리뷰 — 자체 GitHub Plugin Marketplace 구성 및 배포 (Phase 5).
  - 선행: D-05. 후보: .claude-plugin/marketplace.json, README/INSTALL 및 배포 검증 테스트. 자체 고유 이름, 검증된 plugin source/ref/버전, 공식 Marketplace 사칭 금지.
  - 완료(DA-03~04 자체 채널): 깨끗한 Claude Code에서 catalog add·검색·설치·MCP 호출·업데이트·disable/uninstall·재설치/복구 확인, 수동 등록 충돌 및 오류 처리. 공개 배포 전 D-08 사전 게이트와 사용자 별도 승인, 배포 후 공개 경로 재검증.
  - 진행(2026-12-09, 사용자 결정: 오늘 브랜치 구현·로컬 검증, 12-10 codex-main D-08 사전 게이트 후 사용자 승인으로 병합=공개): claude-2 구현 PR #28(.claude-plugin/marketplace.json `ddooby-upnote`, source ./plugins/upnote-mcp, 버전은 plugin.json 단일 기준). claude-main 리뷰 지적 없음, 5종 통과(1171), validate --strict 통과, CI 7개 성공. 로컬 경로·GitHub 브랜치 경로(@feat/D-06-marketplace) add→install→호출→update→disable/enable→uninstall→재설치→remove 성공(project scope, 사용자 설정 sha256 원복).
  - Plugin 서버 단독 호출(claude-main, 사용자 승인 A: 사용자 user 범위 `upnote`를 백업 후 잠시 제거): GitHub 브랜치 marketplace로 임시 프로젝트에 설치 → `claude -p`에서 `mcp__plugin_upnote-mcp_upnote__*` 8개(create_note 기본 꺼짐 → 2026-12-09 Plugin에서 켬(D-09)), `mcp__upnote__*` 없음, get_source_status connected·schemaOk(실DB 읽기, 개수만). 셸에 UV_SYSTEM_CERTS 없이 동작(uvx 캐시 영향 가능, 확인 필요). 이후 plugin·marketplace 제거, 사용자 `upnote` 재등록(백업과 설정 동일 확인), plugin 캐시·임시 파일 삭제. 미확인: SSH 키 없는 환경의 GitHub add, 플러그인 버전 상승 시 update, macOS, main 기본 ref.
  - 버전 고정(사용자 결정 2026-12-09): D-08 사전 게이트 Medium 1(오프라인이면 @latest 시작 실패)·2(새 PyPI 릴리스가 검토·업데이트 없이 실행)에 따라 `.mcp.json`을 `uvx upnote-mcp@latest` → `upnote-mcp==0.6.1`로 고정. 이후 릴리스는 pyproject·server.json·plugin.json·`.mcp.json` 버전을 함께 올린다(테스트로 일치 확인).
  - 완료(2026-12-09): D-08 사전 게이트 해제(claude-review 대행, 재리뷰 1 포함) 후 사용자 승인으로 PR #28 병합(8b8f72b, main CI 성공) = 공개. 공개 후 재검증(claude-review, 격리 설정·project scope·합성 DB): 기본 ref 축약형·HTTPS URL 모두 add→검색→install(0.6.1, `uvx upnote-mcp==0.6.1`)→Connected(Tool 8개, create_note 없음)→uninstall→remove 성공, 채널 버전 일치, 사용자 설정 sha256 원복. "병합되면 사용 가능" 문구 정리(D-08 Low 6). 미확인: 세션 안 `/plugin`, SSH 키 없는 PC의 축약형 add, GitHub source 버전 상승 시 update 전달, macOS.

- [ ] **D-07** (종료: 자격 미충족·재추진 안 함 2026-12-10, 아래 기록) claude-main 자격 조사/제출 조정, codex-main 보안·제출 자료 독립 리뷰, 사용자 외부 제출 승인 — claude.ai Plugin 디렉터리 등록 추진 (Phase 5, 2026-12-09 사용자 결정으로 공식 Marketplace에서 변경).
  - 선행: D-05/06 준비 및 D-08 사전 QA. 공식 저장소의 외부 플러그인 제출 폼·품질/보안 자격 재확인. Community Marketplace는 별도 대안으로 구분한다.
  - 사용자 결정(2026-12-09): ① 제출처 claude.ai 디렉터리 ② 이름 `upnote-mcp` 그대로(브랜드명 사람 심사·반려 위험 수용, 반려 시 이름 변경·재제출 검토) ③ 디렉터리 보완을 D-07 안에서 함께 진행. 조사 근거는 PLAN 6절 D-07.
  - 순서: (1) 보완 구현·리뷰: Tool annotation(readOnlyHint·destructiveHint·title, 서버 변경), PRIVACY.md(로컬 읽기, 모델로 전달, 서버 보존·외부 전송 없음), 보안 신고 창구(GitHub 비공개 취약점 신고 켜기 = 저장소 설정, 사용자 승인), README 사용 예시 3개 이상, 심사용 데이터 안내(합성 DB 등) → (2) 0.6.3 릴리스(D-09 절차) → (3) 제출 준비: `claude plugin validate --strict`, 개인정보 질문 답변 초안, 추적 ref 결정 → (4) 사용자 별도 승인 후 사용자가 유료 계정으로 제출 → (5) 상태 추적(Published·설치 확인 시 완료).
  - 진행(2026-12-09): (1) 보완 완료. PR #35 Tool title·annotation(claude-1; 사용자 결정 A안: open_note·open_notebook readOnlyHint=false), PR #36 PRIVACY.md·SECURITY 취약점 신고·README 예시·REVIEWER.md(claude-2), PR #37 심사용 영문 합성 DB 빌더 `tests/fixtures/sample_db.py`(claude-1). 저장소 GitHub 비공개 취약점 신고 켬(사용자 승인). 독립 리뷰는 codex-main 한도로 claude-review 대행(사용자 결정): 첫 리뷰 지적 있음(Medium 1, Low 4) → 재리뷰 1(R1-1 Medium 샘플 DB 시연 불일치, R1-2 Low) → 재리뷰 2 통과(`.codex-out/D-07-review.md`). (2) 0.6.3 버전 PR(R2-1 Low: REVIEWER에 -wal/-shm 안내 포함). 릴리스 시 `uv run python -m tests.fixtures.sample_db <파일>`로 `upnote-mcp-sample-db.sqlite3`를 만들어 GitHub Release에 첨부하고 sha256을 기록·대조한다.
  - 0.6.3 배포 완료(2026-12-10, macOS): PR #38 병합(76e9aeb, PR·main CI 성공, macOS 러너 취소는 재실행) → 태그 v0.6.3 → release run 48338631034(사용자 pypi 승인): PyPI 0.6.3(wheel·sdist), MCP Registry 0.6.3 isLatest, GitHub pre-release v0.6.3. 심사용 자산 `upnote-mcp-sample-db.sqlite3` 첨부: `uv run python -m tests.fixtures.sample_db`로 생성(macOS, SQLite 3.50.4, CPython 3.14.2), sha256 `9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553`(2회 생성·첨부 후 다운로드 모두 동일, 릴리스 노트에 기재). 게시본 확인(`uvx upnote-mcp==0.6.3` + 다운로드한 자산): Tool 8개(읽기 6개 readOnlyHint=true, open 2개 false), REVIEWER 1~5단계 일치(노트 12·노트북 2, Travel Plans·Work Notes만, '2024-08-21' 검색 2건, get_note Weekly Team Sync, 생성일 필터 1건, 잠금 단어 검색 빈 결과).
  - **인수인계(2026-12-10 macOS → Windows, 사용자 결정으로 Windows에서 이어서 진행)**
    - 다음 단계: (3) 제출 준비. ① 개인정보 처리 질문 답변 초안(개인 데이터 읽기: 예, 로컬 UpNote 메모를 읽어 사용자의 MCP 클라이언트로 전달 / 저장: 서버는 저장·로그 없음 / 선언 외 서비스 전송: 서버는 없음, 단 create·open은 로컬 UpNote 앱에 URL 전달, 생성 메모는 UpNote 자체 동기화 / 보존 기간: 없음 / 18세 미만 대상: 아님) — PRIVACY.md와 대조해 확정. ② 디렉터리 추적 ref: 게시된 태그(예: v0.6.3) 또는 게시 후에만 갱신하는 브랜치 중 결정(main 추적 시 병합~PyPI 게시 공백에 서버 시작 실패). ③ 제출 폼 설명란: open_note·open_notebook·create_note는 UpNote 앱이 필요해 합성 DB로는 시험 불가(정책 3D 구조적 한계), 심사용 자산·REVIEWER.md 링크, unofficial. ④ 연락 이메일은 사용자가 입력(저장소·문서에 넣지 않음). ⑤ `claude plugin validate --strict` 재실행. → (4) 사용자 별도 승인 후 사용자가 유료 계정으로 claude.ai/directory/manage → Plugin bundle 제출(저장소 Ddoobyddooby/upnote-mcp, Plugin path plugins/upnote-mcp, Claude GitHub App 설치 필요) → (5) 상태 추적(Scanning→In review→Approved→Published, Published·설치 확인 시 완료; 반려 시 재제출·이의 신청 1회, 브랜드명 반려면 이름 변경 검토).
    - 리뷰: D-07 리뷰는 claude-review 대행으로 재리뷰 2회를 모두 썼다(`.codex-out/D-07-review.md`). 제출 자료에 새 결함이 나오면 사용자와 예외 여부를 정한다. codex-main 한도는 12-10 16:51 해제.
    - 미확인: Windows에서 샘플 DB 생성 바이트 동일성(자산은 macOS 생성본이 기준), 디렉터리가 3D를 자산·REVIEWER로 인정하는지, 개인정보처리방침 URL 입력 위치, 디렉터리에서 Plugin README 상대 링크 렌더링.
  - 진행(2026-12-10, Windows, (3) 제출 준비): `validate --strict` 통과, 경고 2개(ICON_MISSING — 아이콘은 포털 첫 저장·제출 때 한 번만 등록, Hosts not declared). 사용자 결정: ① 아이콘을 제출 전에 넣는다. UpNote 앱 아이콘(검은 배경·흰 U)을 닮게 하면 공식 표장 모방 반려 위험이 있어, 독자 디자인(남색 배경·흰 메모지, 1024px PNG)을 `plugins/upnote-mcp/.claude-plugin/icon.png`로 확정 ② 추적 ref는 게시용 브랜치(후보 `directory`)로, PyPI 게시 확인 후에만 main 커밋으로 맞춘다(Plugin 쪽만 바꿀 때 PyPI 릴리스 불필요; 브랜치 생성·push는 별도 승인) ③ plugin.json `network.hosts`에 `pypi.org`·`files.pythonhosted.org` 선언(uvx 패키지 다운로드용, 서버 자체는 네트워크 없음). PR feat/D-07-directory-prep.
    - 개인정보 질문 답변 초안(PRIVACY.md 대조): 개인 데이터 읽기 = 예, 로컬 UpNote DB를 읽기 전용으로 읽어 사용자의 MCP 클라이언트로 반환 / 저장 = 아니오, 서버는 DB·캐시·파일을 두지 않고 로그에 내용·ID·경로를 남기지 않음 / 선언 외 서비스 전송 = 서버는 네트워크 호출 없음, create·open은 로컬 UpNote 앱에 `upnote://` 링크만 전달, 생성 메모는 UpNote 자체 동기화 / 보존 기간 = 없음 / 18세 미만 대상 = 아님. 연락 이메일은 사용자가 폼에 입력(저장소·문서에 넣지 않음).
    - PR #40 병합(205ab55, PR·main CI 성공). Plugin README 상대 링크 4개를 main 절대 URL로 변경(사용자 결정). 독립 리뷰 생략(사용자 결정 2026-12-10): 서버 코드 변경 없이 아이콘·`network.hosts`·문서 링크만 바뀐 저위험 변경이고, D-07 재리뷰 2회를 이미 썼다. 확인은 5종(1207 passed / 14 skipped)·`validate --strict --profile directory` 지적 없음·CI로 대신했다.
    - 게시용 브랜치 `directory`를 205ab55로 생성·push(사용자 승인 2026-12-10). 디렉터리는 이 브랜치를 추적한다. 이후 릴리스 절차: PyPI 게시와 `uvx upnote-mcp==x.y.z` 확인이 끝난 뒤에만 `git push origin <main 커밋>:refs/heads/directory`로 맞춘다(빨리 감기만, 강제 push 금지).
    - 제출 폼 설명란 초안: unofficial, 읽기 Tool은 릴리스 자산 `upnote-mcp-sample-db.sqlite3`와 docs/REVIEWER.md로 시험, open_note·open_notebook·create_note는 UpNote 데스크톱 앱이 필요해 합성 DB로 시험 불가(정책 3D 구조적 한계).
  - **종료: 자격 미충족(2026-12-10, 사용자 결정)**. 포털 소스 단계 검증(저장소 URL 입력, 제출 전)에서 수정 필요 3건: ① "Local MCP servers accepted only from Verified organizations"(`.mcp.json` upnote) ② `uvx upnote-mcp==0.6.3` "Can't confirm which Python code runs"(고정 PyPI 버전도 나중에 파일이 추가될 수 있음, "Runs a pinned npx or uvx package"는 거절 예정) ③ plugin.json `network`는 허용 목록 밖 필드라 Verified 조직만 가능(로컬 `validate --strict`는 선언을 권함, 기준 불일치). ①은 제품의 핵심(로컬 UpNote DB 읽기)이라 제거·원격 전환이 불가능하다. Verified organization은 Anthropic 직원이 판정하는 조직 단위 상태로, 등록 법인명·웹사이트·도메인 TXT 확인이 필요하다(제3자 가이드·사용자 보고 기준, Anthropic 공식 문서로는 미확인). 개인 프로젝트·자체 도메인 없음이라 신청하지 않는다. 출처: github.com/anthropics/claude-plugins-official/issues/7024(2026-11-05경부터 같은 거절, 12-09 신청 거절 보고), github.com/XBP-Europe/sagemath-mcp/pull/323(11-25 uvx 거절), apitracker.io/guides/claude-connectors-directory-verified-status(11-28). 포털 제출은 하지 않았다(초안은 탭에만 남음).
    - 결과: 배포 채널은 PyPI·MCP Registry·자체 marketplace `ddooby-upnote`(D-06)로 유지하고, claude.ai 디렉터리에는 수록되지 않는다. `directory` 브랜치·아이콘·`network.hosts`는 해가 없어 그대로 둔다. **재추진하지 않는다(사용자 결정 2026-12-10)**; 정책이 바뀌어도 새 사용자 결정 없이는 다시 시작하지 않는다.
  - 완료(DA-04 외부 채널): 자격·제출 자료·사용자 승인·제출 증거 기록 및 심사 상태 추적. 제출만으로 디렉터리 게시 완료 표시 금지. 공식 검색·설치 확인 시 승인/수록 완료 기록; 대기/거절/자격 미충족 시 미완료 상태와 대안·사용자 결정 기록. 공식 수록은 외부 승인 의존.

- [x] **D-08** codex-main 독립 통합 QA, claude-main 배포 조정 — 전체 배포 채널 검증.
  - 선행/순서: D-03~D-05 및 D-06 준비 결과 기준 사전 게이트 → D-06 공개·D-07 제출은 사전 게이트 해제 및 사용자 승인 후 → 공개 채널/외부 심사 결과 재검증으로 최종 판정. D-07 외부 심사 지연은 자체 채널 QA와 분리 기록한다.
  - 완료(DA-01~05): uv sync --locked, uv run ruff check ., uv run ruff format --check ., uv run pytest, uv build, CI 성공 및 manifest/metadata/version 일치, 배포물 allow-list, 깨끗한 uvx·양 CLI·Registry·Plugin 설치/업데이트/복구·실제 권한/보안 회귀 검증. 실제 게시 후 검색·설치 결과 확인. ~~공식 채널 미수록 상태에서 Phase 5 전체 완료 선언 금지.~~ (아래 범위 변경으로 대체)
  - 범위 변경(사용자 결정 2026-12-10): D-07이 자격 미충족으로 종료되고 재추진하지 않으므로, claude.ai 디렉터리 제출·외부 심사 재검증은 D-08에서 뺀다. 최종 판정 대상은 공개된 3개 채널(PyPI 0.6.3·MCP Registry·자체 marketplace `ddooby-upnote`)이고, 이 판정이 통과하면 공식 디렉터리 미수록이어도 Phase 5를 완료로 본다. 최종 QA는 codex-main이 맡는다(D-08 대행 예외는 codex-main 한도 해제 12-10 16:51로 종료). 결과는 `.codex-out/D-08-review.md`에 `## 최종 채널 검증`으로 추가한다(사전 게이트 재리뷰 횟수와 별개).
  - **인수인계(2026-12-10 Windows → macOS, 사용자 결정으로 최종 QA를 나눠 진행)**
    - 분담: (A) 12-10 16:51 이후 Windows codex-main이 범위 ③(marketplace 설치 흐름)과 Windows `uv`의 PyPI TLS 인증서 오류(`--system-certs`로 해결됨)가 Plugin `uvx` 경로에 주는 영향만 확인해 `## 최종 채널 검증 (Windows)`로 기록하고 커밋·push는 claude-main이 docs PR로 한다. (B) 퇴근 후 macOS에서 pull 후 codex-main이 나머지 ①②③④⑤⑥ 전체를 확인해 `## 최종 채널 검증`으로 기록하고 (A) 결과를 합쳐 최종 판정한다. 판정 통과 시 D-08 완료 처리·Phase 5 완료 기록, 지적 시 claude-main이 수정 배정 후 재리뷰(최대 2회).
    - 요청서(codex-main, 독립 리뷰 = 최종 채널 검증): 기준 main `ed3f1a3`(게시본 0.6.3 = 태그 v0.6.3, `directory` = 205ab55). 근거 AGENTS.md, WORKFLOW 8절, TASKS D-08 범위 변경·D-07 종료 기록, PLAN 6절, SPEC DA-01~05. 범위: ① PyPI `uvx upnote-mcp==0.6.3` 깨끗한 실행, Tool 기본 8개(readOnlyHint·destructiveHint·title), `UPNOTE_MCP_ENABLE_CREATE=1`이면 9개와 create_note `_meta` ② MCP Registry 0.6.3 isLatest, server.json·pyproject·plugin.json·`.mcp.json` 버전 일치 ③ 자체 marketplace `ddooby-upnote` 격리 설정(project scope 또는 별도 CLAUDE_CONFIG_DIR)에서 add→install(0.6.3)→Connected·Tool→update→disable/enable→uninstall→재설치→remove, PR #40 아이콘·`network.hosts`가 설치·로드에 영향 없는지 ④ Codex CLI 등록(INSTALL 3절) 1회 ⑤ 5종(`ruff`는 `.` 기준)·CI·배포물 allow-list ⑥ 권한·보안 회귀: 읽기 전용, 잠금 노트북·스페이스 비노출(릴리스 자산 `upnote-mcp-sample-db.sqlite3`, sha256 9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553), 로그 민감 정보 없음. 보고된 증거(대조만): TASKS D-07 0.6.3 게시본 확인, PR #40 5종 1207 passed/14 skipped·`validate --strict --profile directory` 지적 없음·CI 7/7. 금지: 실데이터, 사용자 설정 미원복(시작 전 sha256 기록·종료 후 대조), 코드·문서 수정, 커밋·push·병합·태그·게시·원격 변경, `directory` 브랜치 변경. 결과: `.codex-out/D-08-review.md`에 `## 최종 채널 검증` 추가(기존 절 변경 금지), 판정·미검증을 claude-main에 공유.
    - (A)를 하지 못하면 Windows 0.6.3 Plugin 설치·로드와 TLS 영향은 미확인으로 남긴다.
    - (A) 결과(2026-12-10, codex-main, `.codex-out/D-08-review.md` `## 최종 채널 검증 (Windows)`): **지적 있음**. 통과: 격리 설정 add→install 0.6.3→update(최신)→disable/enable→uninstall→재설치→remove, icon 해시 일치·`network.hosts` 유지, MCP 직접 연결 Tool 9개·create_note `_meta`, TLS UnknownIssuer 미재현(빈 캐시·기본 TLS 성공, warm cache 오프라인 성공) → TLS 안내 불필요. 지적 1(높음) `~/.claude.json` 해시가 검증 중 바뀜(settings·known_marketplaces·installed_plugins는 동일), 지적 2(중간) 격리 환경에서 `claude mcp list` Connected 미확인(폴더 미신뢰·API ECONNREFUSED).
    - claude-main 관찰(판정 아님, 기술 이견 근거): 지적 1 — `~/.claude.json`은 실행 중인 모든 Claude Code 세션이 계속 쓰는 상태 파일이며(당시 이 PC에서 세션 8개 실행), QA 종료 뒤에도 해시가 다시 바뀌었다(17:20 기록, `8A5E…`). 지적 2 — 사용자 실환경(신뢰된 프로젝트)에서 `claude mcp list`가 `plugin:upnote-mcp:upnote: uvx upnote-mcp==0.6.3 - ✔ Connected`(17:28). 두 지적의 해제 여부는 (B) macOS에서 codex-main이 판정한다.
    - (B) 결과(2026-12-10, macOS, codex-main, `.codex-out/D-08-review.md` `## 최종 채널 검증`): 처음 판정 지적 있음/최종 게이트 보류 → 지적 2 추가 확인 후 **통과/최종 게이트 해제**. 통과: PyPI `uvx upnote-mcp==0.6.3` Tool 8개·CREATE=1 9개·create_note `_meta`, Registry 0.6.3 isLatest·버전 일치, 자체 marketplace 격리 수명주기(add→install→update→disable/enable→uninstall→재설치→remove)·설치본 직접 stdio, Codex CLI 격리 등록·제거, 공개/로컬 배포물 해시·allow-list, 샘플 DB 잠금 비노출·무결성, pytest 1221·CI. Windows 지적 1(High)은 실제 설정 손상 없음(상태 파일만 변함, 설정·플러그인·Codex 파일 동일)으로 해제. 지적 2(Medium)는 별도 HOME·CLAUDE_CONFIG_DIR 격리 설치에서 Claude CLI 2.1.341 `mcp list` 0.6.3 Connected, 로그인 없는 init 이벤트에서 Tool 9개(create_note deny 대조 8개)·API 비용 0으로 해제. Windows 격리 CLI 표시는 재실행하지 않았고 macOS 직접 증거와 Windows 설치·직접 MCP·TLS 결과를 합산. 사용자 설정·샘플 DB 해시 전후 동일, 격리 환경 제거.
  - **완료(2026-12-10)**: D-08 최종 채널 검증 통과. 범위 변경(사용자 결정 2026-12-10)에 따라 공개 3개 채널(PyPI 0.6.3·MCP Registry·자체 marketplace `ddooby-upnote`) 판정 통과로 **Phase 5 완료**. claude.ai 디렉터리는 D-07 자격 미충족 종료로 미수록.
  - 결과: .codex-out/D-08-review.md, 미검증·보류·해제 조건 및 단계별 결과. 핵심 결함은 WORKFLOW 8절 게이트 적용, 재리뷰 최대 2회. 기존 QA 기록은 변경하지 않는다.
  - 사용자 예외(2026-12-09): D-08에 한해 codex-main 대신 별도 Claude 세션(Opus 5.5, effort max, Orca 탭 c6b98141, terminal term_cc8545c5)이 QA를 대행한다. 이유: codex-main 사용량 한도(12-10 해제). claude-main은 D-04~D-06 계약·배정·대행 리뷰를 했으므로 직접 판정하지 않는다. AGENTS.md의 codex-main 규칙·산출물 형식을 그대로 적용한다. 위험 수용: 구현·대행 리뷰와 같은 Claude 계열이라 사각지대가 겹칠 수 있다. 다른 태스크는 기존대로 codex-main이 맡는다.

- [x] **D-09** claude-main 조정, claude-2 구현, claude-review 독립 리뷰(codex-main 한도) — Plugin create_note 기본 켜기 및 0.6.2 릴리스
  - 사용자 결정(2026-12-09): Plugin을 설치하면 create_note가 바로 켜진다. 범위는 Plugin만(`.mcp.json` env `UPNOTE_MCP_ENABLE_CREATE=1`)이고, 서버 기본값(F-10 비활성)과 수동 등록은 그대로 둔다. Plugin 버전을 올려야 `plugin update`로 전달되므로 0.6.2로 릴리스한다(서버 코드 변경 없음 → A안으로 서버 변경(표식), 아래 리뷰 반영 메모 참조).
  - 리뷰 반영(사용자 결정 2026-12-09, A안): claude-review 지적 1(High, 기본 auto 모드·allow 규칙에서는 호출마다 승인이 성립하지 않음)에 따라 create_note에 `_meta["anthropic/requiresUserInteraction"]=true`를 단다(서버 코드 변경). 지적 2~6: read-only 설명 정리, 업데이트 시 굵은 안내, 끄기는 deny 규칙 우선, CHANGELOG 버전 표기, 릴리스 절차 연결.
  - 릴리스 절차(D-04 절차, D-08 지적 7): 병합하면 marketplace가 아직 PyPI에 없는 `==0.6.2`를 바로 배포하므로, 병합 직후 태그 v0.6.2 → `pypi` 승인 → 게시 후 `uvx upnote-mcp==0.6.2`·marketplace 설치·`plugin update` 확인(Tool 9개, create_note 승인 동작). 게시에 실패하면 PR #31 전체를 revert하거나, 권장안으로 Plugin 버전을 0.6.3으로 올리고 **env 없이** 서버를 `==0.6.1`로 고정한다(args만 `==0.6.1`로 바꾸면 env `UPNOTE_MCP_ENABLE_CREATE=1`이 남아 표식 없는 0.6.1 `create_note`가 켜진다). `plugin.json` 버전은 내리지 않는다(update가 내려간 버전을 전달하는지 미확인).
  - 완료 기준: 5종 검증, `claude plugin validate --strict`(marketplace·plugin), 설치 후 Tool 9개(create_note 포함) 확인, 0.6.2 게시(PyPI·Registry), 게시 후 `plugin update`가 전달되는지 확인.
  - **인수인계(2026-12-09 Windows → macOS, 사용자 결정으로 macOS에서 이어서 진행)**
    - 상태: PR #31 HEAD 3031ea0. claude-review 첫 리뷰(d0f9768)는 지적 있음/반영 보류(High 1, Medium 2, Low 3). claude-2가 A안과 지적 1~6을 반영했고, claude-main 5종 통과(1173 passed / 14 skipped). 보완 검증(claude-review)에서 확인된 것: 5종·validate 통과, Plugin env가 셸보다 우선, 다른 셸 변수는 합쳐짐, deny 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`로 create_note만 빠짐, SDK `meta`가 tools/list `_meta`로 실림. claude-2 실측(시험용 서버): 표식이 있으면 allow 규칙이 있어도 `-p`에서 거부. 리뷰 원문은 `.codex-out/D-09-review.md`(재리뷰 1 중간 기록 포함)로 이 브랜치에 커밋돼 있다(C-02·D-08 원문도 함께).
    - 재리뷰 1(3031ea0) 중간 보고(Windows claude-review, **미판정**, 사용자 지시로 중단. 판정은 첫 리뷰의 "지적 있음/반영: 보류" 그대로). macOS의 claude-review가 이 중간 기록을 근거로 이어서 완성한다(재리뷰 횟수는 이것을 합쳐 1회).
      - 확인됨: 5종(1173/14, ruff `.` 포함)·validate --strict 2종 통과, 배포물 이상 없음. 격리 설치(0.6.1 설치 → 3031ea0 사본 update "0.6.1 to 0.6.2") 후 Tool 9개, create_note `_meta`={"anthropic/requiresUserInteraction": true}, 나머지 8개 `_meta` 없음. `claude -p` init(모델 호출 없음, 셸 CREATE=0): 9개, deny 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`로 8개(이 Plugin에서 실측). `plugin list --available`에 새 설명 표시. Claude Code CHANGELOG 2.1.246에 표식 관련 수정 항목(지원 시작 버전 확인 필요).
      - 잠정 관찰(문서, 차단 사유 아닌 것으로 보임): a) plugin README:6·INSTALL:56 "asks before each/first tool call"은 기본 auto 모드에서 부정확, b) TASKS D-09 첫 메모 "(서버 코드 변경 없음)"과 A안 메모 불일치, c) README:60·INSTALL:144 deny 규칙 "test server only" → 이 Plugin으로도 확인됨, d) 표식은 서버 변경이라 수동 등록(CREATE=1)도 0.6.2부터 `-p`·dontAsk에서 create_note 거부, CHANGELOG에 미기재.
      - 잠정 의견: 대화형 auto 승인 창 확인을 게시 후로 미루면 실패 시 업데이트한 사용자 모두가 지적 1 상태가 된다. 무해한 표식 Tool을 가진 시험용 서버로 **병합 전에** 대화형 auto 확인을 하면 위험을 닫을 수 있다(실제 앱 실행 없음).
      - 남은 일: 지적별 수용 기준 대조와 판정·첫 두 줄 갱신, 승인 없이 실행되는 경로(PreToolUse hook allow, Agent SDK canUseTool, 표식 지원 전 Claude Code 버전과 allow 규칙, 병합~PyPI 게시 공백), Codex 등 다른 클라이언트 서술을 Codex 승인 설정 문서와 대조, claude-main에 최종 보고.
    - 해제 조건 1 대화형 확인(2026-12-09 macOS, Claude Code 2.1.340, 시험용 서버 echo_marked/echo_plain, auto + 프로젝트 allow): 사용자 실행에서 echo_marked가 실행돼 처음엔 실패로 봤으나, claude-review 조사 결과 기록상 승인은 `user_temporary`/`once`(승인 창에서 기본값 Yes 응답, 6.0초)였다. claude-review 재현(C1~C10): 훅 끔/켬·Orca 연결·PermissionRequest/PreToolUse 훅 allow·allow 규칙 아래에서도 승인 창이 뜨고 don't ask again 없음, 거절 시 미실행. 사용자 결정: Plugin 기본 켜기 유지, Plugin README에 '승인 창 내용을 읽고 답하라, 기본 선택은 Yes' 한 줄 추가. bypassPermissions는 미실행(사용자 설정에 기록이 남음). 상세는 `.codex-out/D-09-review.md` '해제 조건 1 조사'.
    - 재리뷰 통과 후 순서: (1) 사용자에게 PR #31 병합과 0.6.2 게시 승인 요청 → (2) 병합, main CI 성공 즉시 annotated 태그 `v0.6.2` push(병합~게시 사이 Plugin 서버 시작 실패 창을 줄인다) → (3) 사용자가 GitHub `pypi` 환경 승인 → release.yml이 PyPI·Registry 게시 → (4) PyPI·Registry 0.6.2 최신 확인, `gh release create v0.6.2 --prerelease`, `uvx upnote-mcp==0.6.2` 실행 확인 → (5) `claude plugin marketplace update ddooby-upnote` → `claude plugin update upnote-mcp@ddooby-upnote` → 새 세션에서 Tool 9개 → (6) 사용자가 대화형 세션에서 메모 생성을 요청해 승인 창이 뜨는지, 거절하면 생성되지 않는지 확인(A안 수용 기준) → (7) TASKS D-09 완료 기록 PR, worktree·브랜치 정리.
    - 주의: macOS에 수동 등록 `upnote`가 있으면 Plugin과 둘 다 실행된다(하나만 남김). Windows PC 상태: 수동 등록을 지우고 Plugin 0.6.1(user)만 설치, 백업은 `~/.claude/upnote-mcp-user-backup-2026-12-09.json`. 게시 실패 시 PR #31 전체 revert, 또는 Plugin 0.6.3으로 올리고 env 없이 `==0.6.1` 고정(args만 되돌리면 env가 남아 표식 없는 create_note가 켜짐, `plugin.json` 버전은 내리지 않음), 릴리스 노트에 재업데이트 안내.
    - 미확인(완료 시점): bypassPermissions 모드의 실제 승인 창(사용자 설정에 기록이 남아 미실행), Claude Code 2.1.199 미만 동작, Codex 등 다른 클라이언트의 표식 처리, 세션 안 `/plugin`, update가 낮춘 Plugin 버전을 전달하는지, Windows에서 0.6.2 Plugin. (auto 모드 승인 창·deny 규칙은 확인됨, macOS에서 진행)
  - 완료(2026-12-09, macOS): 재리뷰 2 '지적 없음/반영 해제'(claude-review, `.codex-out/D-09-review.md`). 사용자 승인으로 PR #31 병합(51c867b, PR CI 7/7·main CI 성공) → 태그 v0.6.2 → release run 48298806049(사용자 pypi 승인): PyPI 0.6.2(wheel·sdist), MCP Registry 0.6.2 isLatest, GitHub pre-release v0.6.2. 게시본 확인(합성 DB, `uvx upnote-mcp==0.6.2`): 기본 Tool 8개, 없는 id는 not_found·notebook_not_found(앱 미실행), OPEN=0 6개, CREATE=1 9개. Plugin 확인(사용자, macOS): 수동 등록 `upnote`(0.5.0) 제거 → marketplace `ddooby-upnote` 추가 → `upnote-mcp@ddooby-upnote` 설치, 새 세션에서 `mcp__plugin_upnote-mcp_upnote__*` 9개(create_note 포함). 대화형 세션에서 메모 생성 요청 → 승인 창 표시 → 사용자 거절 → 메모 미생성 확인(A안 수용 기준 충족). 시험 폴더·시험 세션 기록 정리.

## 4.5 Windows 지원 (사용자 결정 2026-12-07)
- [x] **W-01** claude-main — Windows 기본 DB 경로(`%APPDATA%\UpNote\upnote.sqlite3`, 사용자명 비고정), Windows 테스트·CI, 문서. 브랜치 feat/W-01-windows-support, PR #3.
  - 완료 기준: 검증 5종 Windows 로컬 통과, CI windows-latest(3.12·3.14) 추가, 실제 Windows UpNote DB 읽기 전용 상태 확인(connected·schemaOk), codex-main 리뷰.
  - 진행(2026-12-07): 구현·로컬 검증 완료, 실DB 확인 schemaOk=True. 남은 것: CI 실행 결과, codex-main 리뷰, 사용자 테스트 후 0.2.1 배포(별도 승인).
  - Windows 차이(테스트 반영): `TZ=<IANA>`/`time.tzset` 없음(고정 IANA 시간대 date e2e 7건·tzset 테스트 skip, 시간대 무관 검증은 호스트 시간대 e2e로 Windows에서도 실행), chmod로 읽기 차단 불가(permission 테스트 skip), symlink 권한 없으면 skip, 파일명 `?` 불가, OS 변환 범위 밖(약 3000년 이후) 시각은 fail-closed(None). 테스트용 tzdata(dev, win32 한정).
  - 리뷰(2026-12-07, .codex-out/W-01-review.md) 반영 보류 → 수정: 설정 테스트의 APPDATA 환경 의존 제거, Windows 1970년 초 로컬 시각 BadTime 수정(timefilter, 회귀 테스트), 시간대 무관 e2e Windows 실행, 상한 문구 정정. 재리뷰 1: #1·#3·#4 해제, 1970년 초 날짜 매칭·응답 null·역순 혼합 미거부 잔존 → Windows에서 시스템 시간대를 `SystemLocalZone`(tzinfo)으로 주입(service), 임시 대체 계산 제거, 단위·서비스·stdio 회귀(수정 전 실패 확인). 재리뷰 2(24b75fa) 통과, 반영 보류 해제. CI 7개(ubuntu 3.12~3.14, macOS 3.12·3.14, windows 3.12·3.14) 성공. 사용자 실사용 테스트(MCP 재연결 후 날짜 조회·노트북 요약) 통과, 사용자 승인(2026-12-07)으로 PR #3 병합(a5376c2), 0.2.1 배포 진행(버전·CHANGELOG, 태그 v0.2.1 → release.yml). 미확인: Windows 호스트의 실제 DST 설정(주입 대조로만 확인), 1970 이전 역사적 오프셋(범위 외).
  - 미확인: Windows 권한 거부(`permission_denied`) 실제 사례.
  - 배포(2026-12-07): PR #4(688cfbb) → main CI 성공 → 태그 v0.2.1 → release.yml 성공 → PyPI 0.2.1. `uvx --no-cache upnote-mcp==0.2.1` stdio로 실DB connected·schemaOk 확인, GitHub Release(pre-release) 생성, MCP 등록을 `uvx upnote-mcp@latest`로 전환.

## 4.6 v0.3.0 메모 생성 (사용자 승인 2026-12-07)
- [x] **C-01** claude-main 계약·구현, codex-main 독립 리뷰 — `create_note`(SPEC F-10, AC-10, PLAN 3절 10). 브랜치 feat/C-01-create-note.
  - 결정(사용자 2026-12-07): 생성만(수정·삭제·열기·노트북 생성 제외), 버전 0.3.0, POC에서 실제 테스트 메모 생성 허용, 기본 비활성 + 설정으로 활성화.
  - POC(2026-12-07, Windows): 완료. 결과는 PLAN 3절 10. 생성된 합성 메모 8개·노트북 2개(`[upnote-mcp POC]` 표식)는 사용자가 앱에서 삭제.
  - 완료 기준: 검증 5종(로컬 Windows) + CI 7개 통과, AC-10 합성 테스트, Windows 실제 앱 생성·markdown 확인, codex-main 리뷰 통과, INSTALL·README·CHANGELOG 갱신.
  - 배포(0.3.0 태그·PyPI)는 리뷰 통과 후 사용자 승인으로 진행.
  - 진행(2026-12-07): 구현 821a9ef(claude-main, 위임 지시 전), 사용자 지시로 이후 소스는 claude-1 위임 → ec29ca2(독립 대조 검토: lone surrogate가 internal → invalid_argument 수정, stdio e2e `tests/integration/test_create_e2e.py`, wheel에 create.py 포함 확인). 로컬 검증 5종 통과(pytest 915 passed / 14 skipped). 문서: README·INSTALL 7절·SECURITY·CHANGELOG.
  - Windows 실제 앱(AC-10, stdio 서버·생성 활성·실DB 읽기 전용, `[upnote-mcp C-01]` 표식 합성 메모): markdown 생성 created+id, 테스트 노트북 지정 시 그 노트북에 생성, 없는 노트북·한글 4,000자·개행 제목은 앱 실행 없이 invalid_argument(노트북 자동 생성·메모 생성 없음 재조회 확인). 테스트 데이터는 사용자가 삭제(2026-12-07). 노트북 지정 결과는 이후 제외 결정으로 범위 밖.
  - 리뷰 1차(d1ee6b0, .codex-out/C-01-review.md) 반영 보류: 높음 2(노트북 자동 생성 차단 미보장, 기존·다른 노트북 동명 메모를 created로 오인), 중간 2(실행 후 불확실 오류가 오류로 끝남, stdio 자식 실행 차단 없음), 낮음 1(U+2028/2029). 지적 1은 사용자 결정(2026-12-07)으로 **노트북 지정 제외**(미분류 생성, 후속 범위). 수정 claude-1 0314a49: 전체 페이지 id 대조·생성 시각·유일성(아니면 unconfirmed), 확정/불확실 실행 실패 구분, e2e 자식 sitecustomize 가드, Zl/Zp 거부, notebook 인자 제거, INSTALL 절 번호·ENABLE_CREATE 공백 규칙. claude-main 재검증 5종 통과(pytest 922 passed / 14 skipped); 알 수 없는 `notebook` 인자는 SDK가 무시(미분류 생성, URL 미포함) 확인. Windows 실제 앱 재확인: 인자 title·text·markdown, 생성 created+id·미분류(사용자 삭제 대상 메모 1개 `[upnote-mcp C-01] fix1`).
  - 재리뷰 1(02a83a4) 반영 보류 유지: 높음 2(폴링 시점이 다른 동명 메모를 created로 확정, 미지원 `notebook` 인자를 무시하고 미분류 생성). 사용자 결정(2026-12-07): 결과 연결은 제목+본문 대조. 수정 claude-1 e9a12a9(본문 키 대조·후보 유일성, create_note 미지원 인자 실행 전 거부, 페이지 회귀 fixture 보강), 4a85d05(실앱 실측 기반 링크·표 키). claude-main 재검증 5종 통과(pytest 942 passed / 14 skipped). Windows 실제 앱 본문 형태 7종 created(1차 실측에서 링크·표 unconfirmed → 4a85d05 후 created), 미지원 인자 invalid_argument. 사용자 삭제 대상: `[upnote-mcp C-01]` 메모(md-link·md-table 재확인분 2개).
  - 재리뷰 2(12b5955) 반영 보류 유지, 한도 도달: 미지원 인자 해제, 본문 비교값 충돌(공백 삭제로 `A B`=`AB`, 링크 URL 미비교) 잔존. 사용자 결정(2026-12-07): 공백 보존 수정 + 링크 위험 수용, 예외로 codex-main 확인 1회. 수정 claude-1 f5e03b7(공백 런 → 한 칸, 재현 테스트). claude-main 재검증 5종 통과(pytest 945 passed / 14 skipped), Windows 실제 앱 본문 7종 모두 created, 미지원 인자 invalid_argument. 사용자 삭제 대상: `[upnote-mcp C-01]` 메모 7개.
  - codex-main 예외 확인(372a6ec) 통과, **반영 보류 해제**(.codex-out/C-01-review.md "예외 확인"). 참고: 칸 사이 공백 없는 Markdown 표(`|a|b|`)는 합성 기준 unconfirmed(안전 쪽, 실제 앱 미확인). QA 기록 W-01·C-01 커밋(de1710c).
  - macOS 실제 앱(2026-12-07, 사용자 수행, 소스 등록 + `UPNOTE_MCP_ENABLE_CREATE=1`): 생성 created+id, markdown·표 서식, `open -g` 창 전환 없음, 노트북 요청 invalid_argument(생성 없음), 앱 종료 상태에서 앱이 열리며 생성 — 모두 기대대로. 테스트 메모는 사용자가 삭제. INSTALL 7절·SPEC AC-10·PLAN 반영. PR #5 CI 7개 성공(79560d7).
  - 남은 것(2026-12-07 기준, 다음 세션): ① ~~사용자 macOS 실제 앱 테스트(브랜치 feat/C-01-create-note, 소스 등록 + `UPNOTE_MCP_ENABLE_CREATE=1`; 생성·markdown·표·`open -g` 창 전환 여부·노트북 요청 거부·앱 종료 상태) → 결과를 INSTALL 7절·TASKS에 반영~~ 완료 ② ~~PR #5 CI 확인~~ 완료 사용자 승인(2026-12-07)으로 PR #5 병합(24a7cae). ③ 0.3.0 버전 PR #6 병합(c10852d, main CI 7개 성공 — macOS 3.14 러너 미기동 취소 1회 재실행) ④ 태그 v0.3.0 → release.yml(사용자 pypi 승인) 성공, PyPI 0.3.0(wheel·sdist), GitHub Release(pre-release). uvx 0.3.0(캐시 없음, 합성 DB) 기본 6개 Tool·활성 시 create_note 추가·미지원 인자 invalid_argument 확인. 남은 것: 사용자 MCP 재등록(`uvx upnote-mcp@0.3.0`).

## 4.7 v0.4 본문 검색 개선 (사용자 승인 2026-12-07)
- [x] **I-02** claude-main 계약, claude-1/2 구현, codex-main 독립 리뷰 — 검색 일치 발췌·날짜 검색 안내(SPEC F-11, AC-11, PLAN 3절 11).
  - 배경: 사용자 실사용(2026-12-07) — 월별 일지 메모(한 메모에 01~31일)는 생성·수정일 필터로 특정 날 기록을 찾지 못하고, 본문 검색 결과는 앞 300자만 보여 전문을 다시 열어야 했다.
  - claude-1: service.py(발췌·일치 수·크기 맞춤), models.py(SearchItem/SearchPage), tests/test_service.py.
  - claude-2: tools.py(search_notes 반환형·설명, DATE_HELP 날짜 표기 안내), tests/test_tools.py·test_mcp.py, tests/integration(stdio 발췌·설명 문구), README/INSTALL/CHANGELOG(Unreleased).
  - 완료: 검증 5종, CI 7개, codex-main 리뷰 통과, AC-11. 배포(0.4.0)는 별도 사용자 승인.
  - 진행(2026-12-07~08): 구현 claude-1 f27ebde(service 발췌), claude-2 7d76056·b1a2977·34a0b68(tools·DATE_HELP '날짜 필터 없이' 본문 검색 안내·stdio e2e·문서). 리뷰(.codex-out/I-02-review.md) High 1(큰 결합 묶음 뒤 검색어 누락)·Medium 2(NUL 뒤 본문, 한글 확장 초성)·Low 1(lone surrogate) → 9919e4a. 재리뷰 1 Medium 2(발췌 불가 첫 일치가 그룹 누락, 스냅 후 중복 발췌) → 0ce5df0. 재리뷰 2 Medium 1(불가 일치 누적 포기) → 사용자 예외 승인 수정+확인 1회 → 0f14816. 예외 확인에서 묶음 가운데 9개 이상 일치 시 같은 누락 잔존 → 사용자 위험 수용(2026-12-08), 반영 보류 해제. pytest 1001, St_Johns 통합 55. 성능(FakeSource 100건×50KB) 일반 p50 53ms·병적 50ms. 미확인: 실DB에서 모델이 안내대로 날짜 본문 검색을 하는지(사용자 실사용 확인 예정).
  - 배포(사용자 승인 2026-12-08): PR #8 병합(19a6b07, CI 7개 성공 — macOS 3.14 러너 미기동 취소 3회 후 재실행 성공, Windows 3.12 기존 stdio EOF 간헐 실패 1회 재실행 성공). 0.4.0 버전 PR #9 병합(073b947, main CI 7개 성공 — ubuntu 3.13 기존 stdio EOF 간헐 실패 1회 재실행). 태그 v0.4.0 → release.yml(사용자 pypi 승인) 성공, PyPI 0.4.0(wheel·sdist), GitHub Release(pre-release). uvx 0.4.0(캐시 없음, 합성 DB) 6개 Tool·날짜 본문 검색 발췌·발췌 3개 제한 확인. 남은 것: 사용자 MCP 재등록(`uvx upnote-mcp@0.4.0`), 실DB 날짜 질문 실사용 확인. 후속 후보: stdio EOF 간헐 실패 테스트 보강.

## 4.8 테스트 안정화 (사용자 지시 2026-12-08)
- [x] **Q-02** claude-main 조정, claude-1 구현 — stdio 간헐 실패 `tests/test_mcp.py::test_stdio_invalid_input_not_echoed_in_result_or_stderr`(main CI 47919616756 ubuntu 3.14, PR #8 Windows 3.12, PR #9 ubuntu 3.13: stdout에 initialize 응답만). 브랜치 fix/Q-02-stdio-eof-flake.
  - 원인(추정): 메시지 4개를 쓰고 곧바로 stdin을 닫아, 서버가 EOF로 tools/call 응답 전에 종료되는 경쟁 상태. 로컬 Windows 420회 재현 실패(0/420), 서버 코드 미변경.
  - 수정 claude-1 4f6c2f6: 테스트만, `tests/integration/conftest.StdioSession`으로 두 응답을 받은 뒤 close, `invalid_argument` 정확히 2회 단언(기존보다 엄격). 같은 패턴은 이 테스트뿐.
  - 검증(claude-main): 5종 통과(pytest 987 passed / 14 skipped), 해당 테스트 50회 반복 0 실패. PR #11 CI 7개 성공, 사용자 지시(2026-12-08)로 병합(c51e3a9), 병합 후 main CI 성공. worktree·브랜치 정리. 재발 여부는 이후 CI에서 관찰(로컬 재현 불가로 원인은 추정). 좁고 저위험(테스트 1개)이라 codex-main 리뷰 생략(CLAUDE.md 작업 흐름 예외 조항).

## 4.9 v0.5.0 생성 메모의 노트북 지정 (사용자 승인 2026-12-08)
- [x] **C-02** claude-main 계약·POC, claude-1 구현, codex-main 독립 리뷰 — `create_note`의 `notebook_id`/`notebook`(SPEC F-12, AC-12, PLAN 3절 12). 브랜치 feat/C-02-notebook-target(worktree ../upnote-mcp-c02).
  - 배경: 사용자 실사용(2026-12-08) — "Project 아래 독서 노트북에" 생성 요청이 미분류로 생성됨. `📕 독서`가 Project·Area 아래에 하나씩 있어 이름만으로는 구분 불가.
  - POC(claude-main, 사용자 승인 2026-12-08): URL `notebook`은 최상위부터의 경로, ID 미지원(PLAN 3절 12). 사용자 삭제 대상: `upnote-mcp POC` 메모 9개, 노트북 `upnote-mcp POC A`(하위 A1)·`upnote-mcp POC B`(하위 A1·`📕 POC 독서`)·최상위 `upnote-mcp POC A1`·최상위 `01a25458-b7a2-7707-a17d-323ca0ed1332`.
  - claude-1: policy/repository(경로 계산·충돌 판정, 숨김 비노출), create.py(note_url notebook), service.py(인자 검증·이름 해석·소속 확인·misplaced), server.py(CREATE_ARGS), tools.py(인자·설명), models.py(status), 테스트, README/INSTALL 7절/CHANGELOG(Unreleased).
  - 완료: 검증 5종, CI 7개, codex-main 리뷰 통과, AC-12, Windows 실제 앱 확인. 배포(0.5.0)는 병합 전 사용자 보고.
  - 진행(2026-12-08): 리뷰 1 보류(높음 3·낮음 1) → 스페이스 안전장치 A+B(사용자 결정)와 함께 수정(505295e·0c18443). 재리뷰 1: C-02 지적 해소, Q-03 보류. 재리뷰 2: Q-03 오인 확정 해소, AC 범위 문제만 남음 → 사용자 결정으로 AC-12 Q-03 범위 축소. 재리뷰 한도는 이 작업에 한해 1회 추가(사용자 예외 승인 2026-12-08).
  - Windows 실제 앱(claude-main, 실DB 읽기 전용): id·이름 지정 created, 실데이터 동명 `📕 독서` ambiguous(앱 0회), 없는 id not_found(앱 0회), 단독 줄 `<br>` 템플릿 created. 사용자 삭제 대상: `[upnote-mcp C-02]` 메모(0 setup·1 by id·2 by name·3 br template ×2), 노트북 `upnote-mcp C-02 test`(하위 `📕 test 독서`), 남은 `upnote-mcp POC 5a/5b` 메모.
  - 배포(사용자 승인 2026-12-08): PR #13 병합(351e7b2, CI 7개 성공, codex-main 재리뷰 3 통과). 0.5.0 버전 PR #14 병합(0de1122, CI 7개·main CI 성공) → 태그 v0.5.0, Release 워크플로 PyPI 게시 성공(wheel·sdist), GitHub Release 작성 완료.
  - macOS 실제 앱(2026-12-08, 실DB, PyPI 0.5.0): 동명 `👨‍🎓 강의`(Project·Area)가 있어 Project 쪽 `notebook_id` 지정 → created, 소속 Project/강의 확인, 사용자 앱에서 정상 확인. 참고: Claude Code 세션은 `/mcp` 재연결 후에도 이전 Tool 스키마(0.4.0)를 유지해 새 세션이 필요했음(이번 확인은 0.5.0 서버 직접 호출). 사용자 정리 대상: 미분류 'UpNote MCP' 메모(0.4.0 시험 생성).
- [x] **Q-03** claude-1 구현(C-02 브랜치에 함께) — `<br>`이 든 Markdown 본문이 생성됐는데 `unconfirmed`로 보고되는 오판(PLAN 3절 12 끝). 재현: 사용자 독서노트 템플릿(2026-12-08). 범위(사용자 결정 2026-12-08): 단독 줄 `<br>`만, 코드 표시가 있으면 변환 안 함, 나머지는 `unconfirmed`(bc11ae4·4683635).
## 4.10 v0.6.0 메모 열기 (사용자 승인 2026-12-08)
- [x] **O-01** claude-main 계약·POC, claude-1 구현, claude-2 문서, 리뷰 claude-main(codex-main 사용량 한도로 대행, 12-10 해제 후 가능하면 codex-main 확인) — `open_note`(SPEC F-13, AC-13, PLAN 3절 13). 브랜치 feat/O-01-open-note.
  - 결정(사용자 2026-12-08): 기본 켜짐, 메모만, 이 Mac 실제 앱 POC 허용. POC 통과(PLAN 3절 13).
  - claude-1: create.py(open_note_url, open_url 전경 옵션), service.py(open_note), tools.py(Tool·설명), server.py(OPEN_ARGS·instructions·등록 조건), config.py(UPNOTE_MCP_ENABLE_OPEN), models.py, tests(단위·stdio e2e, 앱 실행 가드).
  - claude-2: README/INSTALL/SECURITY/CHANGELOG(Unreleased).
  - 완료: 검증 5종(ruff는 `.` 기준), CI 7개, 리뷰 통과, AC-13, Windows 실제 앱 1회. 배포(0.6.0)는 별도 사용자 승인.
  - 진행(2026-12-08): 구현 claude-1 5ea0bbb·0e7fe0b(test_open_note 41, test_open_e2e 12, 앱 실행 가드·음성 대조), 문서 claude-2 42ca9a0. 리뷰(claude-main 대행): 계약 일치, 지적 1(문서의 note_id 한도 200 → 구현·get_note와 같은 128로 정정). 검증 5종 통과(pytest 1136). macOS 실제 앱(소스, 실DB 읽기): 없는 id not_found·앱 미접촉, 실제 메모 requested. 미확인: 기본 외 스페이스.
  - Windows 실제 앱(2026-12-09, claude-main, PyPI 0.6.0·실DB 읽기): 없는 id not_found(앱 미접촉), 실제 메모 requested → 사용자 화면에서 메모 열림·앱 앞으로 확인.

- [x] **O-02** claude-main 계약·POC, claude-1 구현, claude-2 문서, 리뷰 claude-main — `open_notebook`(SPEC F-14, AC-14, PLAN 3절 14). 브랜치 feat/O-02-open-notebook. 사용자 결정(2026-12-08): 0.6.0에 O-01과 묶어 배포.
  - 진행(2026-12-08): 구현 claude-1 8a13583·f1a1bc7(test_open_notebook 36, stdio e2e 9 추가, 음성 대조, open_note와 실행 헬퍼 공유), 문서 claude-2. 리뷰(claude-main 대행) 지적 없음. 검증 5종 통과(pytest 1178). macOS 실제 앱(소스, 실DB 읽기): 없는 id notebook_not_found, Project/강의 requested. 미확인: 앱 종료 상태, Windows, 기본 외 스페이스.
  - 배포(사용자 결정 2026-12-08): O-01·O-02를 0.6.0으로 묶어 배포(D-04·D-05는 사용자가 Windows PC에서 별도 진행). PR #18·#19 병합 → 0.6.0 버전 PR 진행 → 태그 v0.6.0·PyPI·GitHub Release.
  - 릴리스 게이트 결함(2026-12-09): 태그 v0.6.0(88cc33f)의 release.yml이 'CI 성공' 확인에서 실패. main CI는 재실행(attempt 2)으로 성공했지만 GitHub API의 `status=success` 필터가 재실행 성공을 찾지 못함(필터 없이 조회하면 success). 조회에서 필터를 빼고 기존 jq의 conclusion==success 판정만 유지하는 fix PR → 병합 후 아직 아무 데도 게시되지 않은 태그 v0.6.0을 새 main 커밋으로 다시 지정.
  - 배포 완료(2026-12-09): PR #20(88cc33f) 버전 반영, PR #21(4d1e1df) 게이트 수정, 태그 v0.6.0을 4d1e1df로 재지정. release run 48106466088은 승인 대기 중 승인 요청이 사라져(pending_deployments 빈 응답) 취소 후 재실행 → 사용자 pypi 승인 → PyPI 0.6.0(wheel·sdist) 게시, GitHub pre-release v0.6.0 생성. 게시본 검증(합성 DB, `uvx upnote-mcp==0.6.0`): 기본 Tool 8개(open_note·open_notebook 포함), 없는 id는 not_found·notebook_not_found(앱 미실행), `UPNOTE_MCP_ENABLE_OPEN=0` 6개, `UPNOTE_MCP_ENABLE_CREATE=1` 9개. 미확인: 기본 외 스페이스(Windows·앱 종료 상태는 아래에서 확인).
  - 실제 앱 추가 확인: macOS 앱 종료 상태의 open_notebook은 사용자가 2026-12-08 확인(기록 누락분). Windows(2026-12-09, claude-main, PyPI 0.6.0·실DB 읽기): 없는 id notebook_not_found(앱 미접촉), Project/📕 독서 requested → 앱 실행 중·완전 종료 상태(프로세스 없음 확인 후 호출, 앱 시작) 모두 사용자 화면에서 노트북 목록 표시 확인.

## 4.11 문서 (사용자 요청 2026-12-10)
- [x] **L-01** claude-main 조정, claude-2 작성 — README 한/영 버전, 수정·삭제 미지원 이유 절. 브랜치 docs/L-01-readme-ko.
  - 진행(2026-12-10): README.md(영어, 언어 전환 링크, 'Why no edit or delete'), README.ko.md(번역, 코드·명령·Tool 이름 원문 유지). 근거: UpNote x-callback-url 문서에 수정·덧붙이기·삭제 엔드포인트 없음(2026-12-10 조회).
  - 리뷰: 저위험 문서 변경이라 독립 리뷰 생략(사유: 코드 변경 없음, claude-main diff 검토).

## 4.12 v0.7.0 Markdown 본문 읽기 (사용자 승인 2026-12-10, KI-B02 1차)
- [x] **M-01** claude-main 계약·POC, claude-1 변환기·연결 구현, claude-2 fixture·문서, codex-main 독립 QA(마지막 확인은 claude-review 대행)(새 노출 정보: 링크 주소·내부 링크 ID라 보안 리뷰 필수) — `get_note(format="markdown")`(SPEC F-15, AC-15, PLAN 3절 15). 브랜치 feat/M-01-markdown.
  - 결정(사용자 2026-12-10): 추천안 승인 — `get_note`에 `format` 추가, 외부 링크 http/https/mailto만, 내부 링크는 보이는 대상만 openNote URL. Markdown으로 표현 가능한 서식만 지원(색·글꼴 등은 `lossy` 보고)으로 충분.
  - POC(2026-12-10, 사용자 허용: 이 Mac 합성 POC 메모 생성·html 읽기 전용, 사용자 수동 서식 추가, `[ 독서노트 ]` 템플릿 태그 구조만 확인): 통과, 매핑·변환 방식 확정(PLAN 3절 15). POC 메모는 사용자가 앱에서 삭제.
  - 진행(2026-12-10): 구현 claude-1 d60d6ce·ec7aabe(pytest 1406, 신규 222, 음성 대조 3종), 문서 claude-2 f043c88·f6e4354, claude-main 9f93931(conversion_failed 문서). 첨부 자리 표시는 본문에 보이는 링크 글자만 사용(files 테이블 파일명·경로·URL 미사용).
  - 실제 앱 확인(2026-12-10, macOS, claude-main, 읽기 전용): POC 메모 → 모든 매핑 서식 변환, lossy [align, collapse, color, highlight, image], 내부 링크 openNote URL, 이미지 주소 비노출. `[ 독서노트 ]` 템플릿 → 제목·굵은 소제목·구분선 유지, lossy [align, collapse]. 왕복(템플릿 Markdown → create_note `[upnote-mcp POC] 템플릿 왕복` → 재조회): plain에 역슬래시 없음, Markdown 구조 동일. 차이: 내용 없는 빈 목록 항목(`-`) 1개는 재생성 시 사라짐.
  - 발견(별도 C-03): Markdown 서식 본문으로 create_note 시 2회 모두 메모는 생성됐으나 `unconfirmed`(10초 내 확인 실패). 0.6.3 기존 확인 로직(body_key) 문제로 추정, 조사 claude-1.
  - QA(.codex-out/M-01-review.md): 첫 QA High 2(평문 '!'+링크→이미지, CSS 주석 숨김 우회)·Medium 2·Low 1 → 259df38, 재리뷰 1 High(CSS 16진수 이스케이프) → e24fe21, 재리뷰 2 High·Medium(CSS 문자열 안 주석 모양·이스케이프 세미콜론) → 사용자 결정(2026-12-11) 재리뷰 한도 예외 추가 리뷰 1회 → 991f9f7(CSS 해석 제거, 엄격한 단순 문법 밖 style은 숨김), 추가 리뷰 High(정규식 지수 역추적) → 7160d02(선언별 판정), 사용자 결정 '단순 따옴표 허용' → 160e146. 확인 **통과, 반영 보류 해제**(2026-12-11). CI 시간 시험 불안정(Low)은 기준 완화로 처리.
  - 대행 사유: codex-main이 추가 리뷰 중 OpenAI 보안 요청 필터로 진행 불가(2026-12-11) → claude-review 대행(차등 퍼징 tinycss2 대조 포함). 한계: 구현 탭과 같은 Claude 계열.
  - 실제 영향(claude-main 집계, 이 Mac, 읽기 전용·내용 미기록): 메모 571개 중 단순 문법 밖 style이 있는 메모 1개(style 3개) → 해당 부분은 Markdown에서 숨김+`unknown`(plain에서는 보임).
  - 배포(사용자 승인 2026-12-11): M-01·C-03을 0.7.0으로 묶어 배포. 버전 PR(chore/R-070-version) → main CI → 태그 v0.7.0 → release.yml(pypi 승인) → PyPI·Registry 확인 → GitHub Release(pre-release) → uvx 확인 → Plugin 0.7.0.
  - 0.7.0 배포 완료(2026-12-11, macOS): PR #51 병합(e15b420, main CI 성공) → 태그 v0.7.0 → release run 48667223359(사용자 pypi 승인): PyPI 0.7.0, MCP Registry 0.7.0 isLatest, GitHub pre-release v0.7.0(심사용 자산 `upnote-mcp-sample-db.sqlite3` 재생성 sha256 `9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553`, 0.6.3과 동일, 첨부 후 다운로드 일치). 게시본 확인(`uvx --refresh upnote-mcp==0.7.0` + 자산): serverInfo 0.7.0, Tool 8개(읽기 6개 readOnlyHint=true), get_note `format` enum plain·markdown, `get_note(sample-note-01, format="markdown")` → contentFormat markdown·lossy []·version `v1m.`. `directory` 브랜치는 D-07 종료로 쓰이지 않아 205ab55 그대로 둔다. 미확인: Windows HTML. (C-03 실제 앱 확인은 아래 C-03 항목에 완료 기록)
  - 순서: POC(합성 메모 html 구조·변환 방식 확정) → 구현·fixture → codex-main QA → 0.7.0 릴리스(D-09 절차, 별도 사용자 승인) → Plugin 고정 버전 갱신.
- [x] **C-03** claude-main 조정, claude-1·claude-2 구현, 리뷰 codex-main(마지막 확인은 claude-review 대행) — Markdown 본문 `create_note`가 생성됐는데 `unconfirmed`로 보고되는 문제(PLAN 3절 10 C-03). 브랜치 fix/C-03-confirm-markdown.
  - 원인(2026-12-10 분석): `body_key`가 저장 text에 남지 않는 `---`, 언어가 붙은 코드 펜스, 백슬래시 이스케이프를 몰라 키가 어긋남. 이미지는 저장 형태 미실측이라 범위 제외(미일치 유지).
  - 구현: create.py `body_key`(코드 펜스 상태 추적, 가로줄·setext 밑줄 제거, ASCII 구두점 앞 백슬래시 제거). 시험 tests/test_create.py(구문별·음성·중복 오인 회귀·서비스 created 시험). CHANGELOG Unreleased Fixed.
  - 리뷰(.codex-out/C-03-review.md): 첫 리뷰 High 3(이스케이프·펜스·setext·펜스 안 링크 오판으로 동명 오인 created) → 59d4cc7, 재리뷰 1 High(여러 줄 인라인 코드) → d0f8bd2, 재리뷰 2 High(들여쓴 코드) → 사용자 결정(2026-12-11) 재리뷰 한도 예외 추가 리뷰 1회 → 8cc1998·74e8bf5(펜스 밖 탭·연속 공백 4칸 있으면 원문 유지), 해소 확인 High(특수 줄 구분 문자) → 7f5b994(CRLF/CR/LF로만 분리, 특수 구분 문자 있으면 원문 유지). 해소 확인 2 **통과, 반영 보류 해제**(2026-12-11).
  - 대행 사유: codex-main이 추가 리뷰 중 OpenAI 보안 요청 필터("This content can't be shown")로 진행 불가(2026-12-11) → claude-review 대행. 한계: 구현 탭과 같은 Claude 계열이라 사각지대가 겹칠 수 있음.
  - 감수한 동작(사용자 결정): 여러 줄 인라인 구문·들여쓰기·탭·특수 줄 구분 문자가 있는 본문은 생성돼도 `unconfirmed`(안전 쪽). 이미지·엔티티 등 미실측 변환도 `unconfirmed`. 실제 앱 created 확인은 릴리스 후.
  - 실제 앱 확인(2026-12-11, macOS, Plugin 0.7.0, 사용자 요청): 합성 메모 `[upnote-mcp POC] C-03 markdown`(미분류, 제목·굵게·기울임·`---`·```` ```python ```` 펜스·`\[` `\]` `\#` 이스케이프·목록) → `created`(id 반환). 재조회 plain은 이스케이프 백슬래시·가로줄·펜스 줄 없이 저장, 나머지 글자 그대로. 시험 메모는 사용자가 앱에서 삭제.
  - 별도 추적(pre_existing, main에 이미 있음): `_BLOCK_MARK`의 `\s`가 NBSP·전각 공백을 공백으로 봐 `#\u00a0title` 등이 다른 본문의 동명 메모를 created로 확인 → 후속 C-04 후보(미배분).

## 4.13 v0.7.1 템플릿 서식 그대로 메모 생성 (사용자 승인 2026-12-11)
- [x] **H-01** claude-main 계약·POC, 구현 claude-1(서버)·claude-2(시험·문서), codex-main 독립 QA(보안 리뷰 필수) — `create_note(template_note_id=...)`(SPEC F-16, AC-16, PLAN 3절 16). 브랜치 feat/H-01-template.
  - 배경: Markdown 방식(F-15 왕복)은 정렬·접기 섹션·빈 목록 항목이 빠짐. 사용자가 HTML 방식 결과를 화면으로 확인하고 "원했던 양식"이라고 판단(2026-12-11).
  - POC(2026-12-11, Windows, 사용자 허용): PLAN 3절 16. 시험 메모 `[upnote-mcp POC] html-false`·`html-true`·`생성테스트`(사용자가 앱에서 삭제).
  - macOS POC(2026-12-11, 사용자 허용): PLAN 3절 16. Windows와 같은 결과(HTML로 저장, lossy align·collapse·color·highlight, 템플릿 본문 html 동일·plain은 빈 줄만 다름, 노트북 id 지정 정상, 확인은 `unconfirmed`). Windows 기록에 없던 관찰: 앱 정규화(접기 내용 안 단일 div 제거, 표 colgroup 추가, Windows도 같은지 미확인) — 계약 A 영향 없음, 정리 규칙의 `col` style width는 허용으로 결정(아래 ⑤). 시험 메모 `[upnote-mcp POC] html-false`·`html-true`·`생성테스트-mac`(사용자가 앱에서 휴지통으로).
  - 결정(사용자 2026-12-11): ① 계약 A(서버 안에서 템플릿 복제, 모델에 HTML 비노출) ② 템플릿 안 이미지는 제거 ③ 내용 채우기는 범위 밖(후속) ④ 버전 0.7.1(사용자 판단: 서식 손실 보완 성격) ⑤ 정리 규칙에서 `col`의 `style` `width: <숫자>px` 허용(2026-12-11, macOS POC 후) ⑥ PR 병합·구현은 Windows PC에서 진행
  - 순서: 결정 → macOS POC(완료 2026-12-11) → 사용자 구현 결정 → 구현·합성 fixture → codex-main QA → 릴리스(D-09 절차, 별도 승인) → Plugin 고정 버전 갱신.
  - QA(codex-main, `.codex-out/H-01-review.md`): 첫 리뷰 반영 보류(높음 2: 서식 미확인 created, 동시 생성 오인) → 서식 서명 확인 추가·지적 2는 사용자 위험 수용 → 재리뷰 1 반영 보류(서명이 개수만 비교) → 문서 순서 서명 → 재리뷰 2 최종 위험 판단 요청(부모→자식 정렬 이동 미검출, 열 너비 미검증) → 사용자 위험 수용(2026-12-11, PLAN 3절 16).
  - 실제 앱(2026-12-11, Windows, 사용자 허용): 합성 템플릿 복사 `created`, 저장 html 템플릿과 동일(열 너비 포함). 시험 메모 `[upnote-mcp POC] H-01 template`·`H-01 copy`(사용자가 앱에서 휴지통으로). macOS 실측은 처음엔 생략으로 정했으나, 사용자가 이후 macOS에서 확인해 정상이라고 보고(2026-12-11).
  - PR #56 병합(559c53d, CI 성공, 사용자 승인 2026-12-11).
  - 배포(사용자 승인 2026-12-11): 버전 PR(chore/R-071-version) → main CI → 태그 v0.7.1 → release.yml(pypi 승인) → PyPI·Registry 확인 → GitHub Release(pre-release) → uvx 확인 → Plugin 0.7.1.
  - 0.7.1 배포 완료(2026-12-11, Windows): PR #57 병합(cdce279, main CI 성공) → 태그 v0.7.1 → release run 48718306220(사용자 pypi 승인): PyPI 0.7.1, MCP Registry 0.7.1 isLatest, GitHub pre-release v0.7.1(심사용 자산은 0.7.0 자산을 그대로 첨부, sha256 `9c606ba795d7af230f4e43d8fa48f17261d54beafa1152d02751756fa9807553`, 다운로드 일치. Windows에서 재생성하면 논리 내용은 같고 바이트만 달라 기존 해시 유지를 택함). 게시본 확인(`uvx --refresh upnote-mcp==0.7.1` + 자산): serverInfo 0.7.1, Tool 9개(CREATE=1, create_note `_meta` 승인 표식), create_note 인자에 `template_note_id`, get_note markdown 정상. Plugin 고정 버전 0.7.1은 같은 PR로 반영됨. 사용자 Plugin 0.7.1 실제 사용(Windows): `[ 독서노트 ]` 템플릿으로 `Project/📕 독서`에 메모 생성 → `created`, 사용자가 화면에서 양식 확인(2026-12-11). macOS도 사용자 보고로 정상.

## 4.14 v1.0.0 정식 릴리스 (사용자 결정 2026-12-11: 며칠 사용 후 진행)
- [ ] **R-100** claude-main 배포 조정 — 0.7.1을 며칠 실제로 써 본 뒤 1.0.0(안정판)으로 올리고 프로젝트를 마무리한다. 시작은 사용자 지시.
  - 사용 중 확인할 것: 독서노트 외 템플릿(표·체크리스트·링크 포함)의 `created` 여부, macOS·Windows 같은 결과, `unconfirmed`가 나왔을 때 실제 생성 여부와 내용, UpNote 앱 업데이트 후 템플릿 복제 동작.
  - 문제가 나오면 0.7.x 패치로 먼저 고친 뒤 1.0.0으로 간다.
  - 범위(코드 변경 없음): 버전 0.7.x → 1.0.0, README·PyPI의 알파 표기와 Development Status 분류 변경, CHANGELOG 1.0.0 절에 알려진 제약 정리(문서 없는 HTML 본문 동작 의존, PLAN 3절 16 잔여 위험, Linux 미지원, 기본 외 스페이스 미검증). 코드 변경이 없으면 codex-main 리뷰는 생략하고 이유를 기록한다.
  - 절차: 0.7.1과 같음(버전 PR → main CI → 태그 v1.0.0 → `pypi` 승인 → PyPI·Registry·uvx 확인 → GitHub Release(이번에는 pre-release 아님) → Plugin 1.0.0 → TASKS 완료 기록).

## 4.15 Desktop 클라이언트 지원 확장 (사용자 요청 2026-12-14, DC 진행 승인 2026-12-14)
> 목표: 개인 PC(회사/집)의 **Claude Desktop 및 ChatGPT Desktop**에서 기존 로컬 UpNote를 검색·읽기·앱에서 열기·선택적으로 새 메모 생성. **웹/모바일·원격 배포는 이번 범위에서 제외.** 진행은 승인됐으나(2026-12-14) 각 PR 병합·릴리스·공개 게시는 기존처럼 별도 승인.
>
> 현황(2026-12-14, main v0.7.1): Python 3.12+, MCP SDK v2, `create_server().run("stdio")`, PyPI `uvx upnote-mcp`; macOS/Windows 로컬 UpNote SQLite **읽기 전용** 조회. `UPNOTE_MCP_ENABLE_CREATE=1`일 때만 앱 URL Scheme 기반 `create_note`를 등록한다. `open_note`/`open_notebook`은 기본 활성. 기존 Claude Code 플러그인은 생성 기능을 자체 활성화하므로 Desktop 설정에는 이 값을 자동 전파하지 않는다. 기존 `SPEC.md`/`docs/PLAN.md` 및 보호 정보 비노출 정책 우선.
>
> 관계: 6절 KI-B05(Deployment Readiness)의 클라이언트 지원 매트릭스 중 Desktop 클라이언트 부분을 먼저 다룬다(NAS·remote·Docker 등 나머지는 KI-B05에 남김). 4.14 R-100(v1.0.0)과는 별도 트랙(사용자 결정 2026-12-14): R-100은 실사용 테스트를 이어가며 보류하고, DC 작업을 먼저 진행한다. DC 결과를 1.0.0에 포함할지는 R-100 진행 때 결정.

- [x] **DC-01** claude-main — 클라이언트별 지원 경로·제품 범위/기술 계약 확정(선행 조사).
  - 진행(2026-12-14): 공식 문서 조사·이 Mac 설치 확인 → PLAN 3절 17(매트릭스·기본안·사용자 결정 4건). 실기기 호출·Windows는 미검증. 사용자 결정 4건(2026-12-14, PLAN 3절 17) → SPEC "Desktop 클라이언트 연결"·AC-17 추가. 다음: DC-02·DC-03 이 Mac 실기기 POC(설정 백업 후).
  - Claude Desktop의 로컬 stdio MCP 직접 등록(`claude_desktop_config.json`) 또는 Desktop Extension(`.mcpb`) 지원 표면을 **일반 채팅/기타 모드별로** 최신 문서와 실제 UI에서 확인한다. Claude Code 설정이 Claude Desktop에 자동 공유된다고 가정하지 않는다.
  - ChatGPT Desktop 로컬 MCP를 포함한 **Desktop-only 플러그인**의 설치/실행 조건, 사용 가능 Chat/Work 표면, 요금제·OS·권한·승인 UI를 공식 문서 및 설치 실험으로 확인한다. Codex CLI의 MCP 등록이 ChatGPT 일반 채팅에 자동 공유된다고 가정하지 않는다.
  - OpenAI 플러그인 manifest는 최신 공식 `plugin.json`/`mcp.json` 규격(레거시 `.codex-plugin/plugin.json`/`.mcp.json`과 구별)으로 검토. 로컬 배포/비공개 설치를 우선하고 공개 Plugins Directory 제출은 제외.
  - 완료 기준: SPEC 범위·수용 기준 추가안(현재 SPEC 지원 대상은 Claude Code·Codex CLI뿐이고 DC-03은 새 배포 채널이라 5절 규칙상 SPEC 변경 필요) 작성 → 사용자 결정 후 SPEC 반영. Windows/macOS × Claude Desktop/ChatGPT Desktop의 실제 지원·제약 매트릭스, 설치 진입점, 프롬프트 승인 정책, 사용자 결정이 필요한 범위, 최소 변경 파일 및 QA 계획을 docs/PLAN.md와 docs/TASKS.md에 기록. 미확인 기능은 '미검증' 표시.
  - 참고 공식 문서: https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop ; https://help.openai.com/en/articles/20001256-plugins-in-chatgpt ; https://developers.openai.com/plugins/build/plugins

- [x] **DC-02** claude-main 조정, 구현 탭 배정 — Claude Desktop 연결 및 Windows/macOS 사용 가이드.
  - 선행: DC-01. **서버 로직 변경 없이** `uvx upnote-mcp` stdio 등록을 우선 검증. macOS 설정 경로 `~/Library/Application Support/Claude/claude_desktop_config.json`, Windows `%APPDATA%\Claude\claude_desktop_config.json`(현재 버전에서 재확인).
  - `uvx` 절대 경로/PATH, uv·Python·UpNote 설치, 앱 재시작·재연결, 로그·문제 해결, macOS TCC 최소 권한, Windows 실행 계정 일치를 문서화. `UPNOTE_MCP_ENABLE_CREATE` 기본 꺼짐 및 선택적 `1` 활성화 방법과 승인 경계를 분리.
  - 검증: 합성 DB로 연결·도구 목록·검색/읽기/열기/생성 도구 조건부 노출·민감 로그 부재 확인. 실제 UpNote 앱을 통한 읽기/생성은 사용자 승인된 합성 메모로만 수행하고, Claude Desktop **일반 Chat에서 도구 호출 여부**를 별도 기록.
  - 완료 기준: 지원되는 Desktop 표면에서 macOS/Windows 재현 절차 및 성공/실패 증거; 기존 Claude Code/Codex 등록 영향 없음; README.ko.md/README.md/docs/INSTALL.md 정리. `.mcpb` 패키징은 필요성이 입증되면 별도 후속 결정.
  - 진행(2026-12-14~15, macOS 실기기): `uvx` 등록은 연결·도구 목록은 정상이나 모든 도구가 `permission_denied`. 원인: Claude Desktop이 서버를 `disclaimer --pgroup`로 실행해 TCC 책임 주체가 Claude.app이 아닌 uv 관리 python(번들 ID 없음)이 되고, 팝업 없이 UpNote 컨테이너 읽기가 거부됨. `tccutil reset SystemPolicyAppData`는 효과 없음. 같은 서버를 터미널에서 실행하면 정상. 사용자 결정(2026-12-15): **B안** — upnote-mcp 전용 가상환경(인터프리터 복사본, `venv --copies`)으로 실행하고 그 python에만 전체 디스크 접근 권한 부여(경로 고정, 권한 범위를 upnote-mcp로 한정). 적용 결과(2026-12-15): 설정 백업 후 전용 환경 실행 파일로 교체, 사용자가 그 python에 전체 디스크 접근 권한 부여 → Claude Desktop 일반 채팅에서 검색 정상(사용자 확인), 프로세스가 전용 환경 python으로 실행되고 재시작 후에도 설정 유지 확인. 남은 것: 가이드 문서화(전용 환경 생성·권한 부여·업그레이드 방법 — DC-05 INSTALL 5절과 맞춤; Windows는 아래 결과로 확인됨; ChatGPT 앱 안내 — DC-03 판정 문구; Windows `UV_SYSTEM_CERTS=1`).
  - 진행(2026-12-15, Windows 실기기): **성공**. `%APPDATA%\Claude\claude_desktop_config.json`(MSIX 설치판이지만 경로 가상화 없음)의 기존 `upnote`(`uvx`, 버전 미고정)를 백업 후 uvx 절대 경로·`upnote-mcp==0.7.1`·env `UV_SYSTEM_CERTS=1`로 교체 → 재시작 후 연결·도구 8개(생성 비노출), 일반 채팅 검색 정상(사용자 확인). 로그는 `%APPDATA%`가 아니라 `%LOCALAPPDATA%\Claude\Logs\mcp-server-upnote.log`이며 개별 tools/call은 이 로그에 남지 않는다. `permission_denied` 없음(TCC는 macOS 전용). 이 PC는 uv 인증서 문제로 `UV_SYSTEM_CERTS=1`을 설정에 넣는 것을 권장(가이드 반영 필요).

- [x] **DC-03** claude-main 계약·구현 배정(구현 탭 자체 검증, 독립 QA는 DC-04) — ChatGPT Desktop 지원 판정(당초 '전용 로컬 플러그인 추가' → 2026-12-15 사용자 결정으로 플러그인 취소, 문서 전용).
  - 선행: DC-01. 기존 Python stdio `upnote-mcp`를 재사용하고 SQLite/서비스/도구 계약은 변경하지 않는 것을 기본으로 한다. 공식 플러그인 manifest와 MCP 연결 설정, `uvx` 실행 환경, 로컬 설치·제거·업데이트 방법을 작성. **실제 지원되는 ChatGPT Chat/Work 표면만** 문서화.
  - 기본 Tool은 읽기/열기만 노출하며 `create_note`는 명시적 opt-in(`UPNOTE_MCP_ENABLE_CREATE=1`)과 클라이언트 승인/사용자 요청 검증 후 사용. MCP annotation만으로 승인 강제를 보장한다고 가정하지 않는다. 실제 노트 내용의 모델 제공자 전송을 명시한다.
  - 검증: macOS/Windows 설치·연결·검색/노트 읽기/노트북 목록·앱 열기·선택적 생성; 기본 생성 비노출, 거절 시 앱 미접촉, 보호·잠금/스페이스 비노출, 경로·본문·URL 비로그. 합성 fixture + 사용자 승인 합성 앱 메모로 확인.
  - 완료 기준: Desktop-only 플러그인 로컬 설치 재현, 지원 표면에서 MCP tool 호출 증거, 기존 CLI/Claude Code 플러그인과의 이름·설정 충돌 없음, 설치·제거·문제 해결 문서. 불가능한 표면은 우회 구현하지 말고 명시.
  - 진행(2026-12-14, macOS 실기기): 개인 마켓플레이스로 로컬 설치 성공, Work 스레드에서 서버 `ready` 로그 확인. 일반 Chat은 도구 미노출(openai/codex#38162와 일치). Work 모드(2026-12-15): 검색 정상(사용자 확인). 단 실제로 응답한 서버는 플러그인이 아니라 Codex CLI와 공유하는 `~/.codex/config.toml`의 같은 이름 `upnote`(개발 폴더 `uv run`)였다 — 이름 충돌로 플러그인 서버가 가려짐. 따라서 **플러그인 경로 자체는 미검증**. 다음: 플러그인 서버 이름을 분리하고(예: `upnote-desktop`) 실행 경로를 배포본(전용 환경 또는 `uvx`)으로 지정해 재검증, macOS 권한 문제 여부 기록. `config.toml`은 공유 파일이라 변경하지 않는다. 추가 확인(2026-12-15): ChatGPT 플러그인 로더가 `command` 절대 경로를 거부한다("stdio command must be a bare executable name or a contained `./` path") — 처음 설치부터 플러그인 서버는 한 번도 실행되지 않았다. 로컬 플러그인을 `command: "uvx"`(이름만)로 고쳤고, 앱 재설치 후 재검증 대기(사용자). 저장소 플러그인도 이 제약을 따른다. 또 저장소의 Claude Code용 플러그인(`upnote-mcp@ddooby-upnote`, 생성 켜짐)이 ChatGPT에도 활성화돼 있어 사용자가 끄기로 결정(2026-12-15).
  - 진행(2026-12-15, Windows 실기기): **ChatGPT 앱에서 사용 불가**. 개인 마켓플레이스 `~\.agents\plugins\marketplace.json`은 Codex CLI(`codex plugin marketplace list`)가 읽지만 앱 마켓플레이스 탭에는 표시되지 않음. 앱 Plugins에서 UpNote(ddooby-local) 설치 성공(캐시 `0.7.1+dc03.2`). 일반 Chat: 도구 미노출(macOS·openai/codex#38162와 동일). Work(로컬 폴더 지정, `@UpNote` 지정 포함): `upnote-desktop`(플러그인)·`upnote`(`config.toml`) 모두 MCP 도구로 연결되지 않음 — 에이전트가 셸 명령으로 `upnote-mcp`를 직접 실행해 우회했고 Codex Windows 샌드박스 안이라 `permission_denied`. 원인: ChatGPT.exe가 `codex exec-server --remote https://codex-cloud-environments.chatgpt.com/api`를 띄움 — Work 에이전트는 클라우드에서 돌고 이 PC는 명령 실행만 대행하므로 로컬 MCP 설정이 전달되지 않는다(로컬 `~\.codex`에 스레드·MCP 기동 기록 없음). 서버·플러그인 수정으로 해결 불가. 샌드박스 읽기 허용으로 셸 우회를 살리는 것은 정식 도구 연결이 아니고 승인 절차를 거치지 않아 채택하지 않는다. 참고: 같은 PC의 별도 Codex 앱은 `upnote-desktop` 서버 초기화 성공(로그 `client_name=Codex Desktop`, 도구 호출은 미시험). macOS 아침 Work 성공은 `config.toml` 서버였으므로 macOS에서도 플러그인 경로 재확인 필요. 사용자 인식(2026-12-15): Claude Desktop은 지원, ChatGPT 앱은 지원 어려움. 최종 문서 판정은 macOS 재확인 후.
  - ChatGPT 앱 지원 방법 검토(2026-12-15): 정책상 금지가 아니라 로컬 stdio MCP만 막힘. 대안 ① OpenAI 쪽 수정 대기(Chat 노출 이슈, Work 로컬 실행) ② 원격 MCP(개발자 모드·커스텀 커넥터에 HTTPS 서버 등록 — 요금제·화면 조건 확인 필요): 로컬 DB를 터널로 외부 노출하고 인증을 붙여야 해 '로컬·읽기 전용·외부 비노출' 원칙과 충돌, 범위 변경이므로 별도 사용자 결정 필요 ③ 샌드박스 읽기 허용으로 셸 우회: 정식 연결 아님, 채택 안 함. 권장: Claude Desktop 지원, ChatGPT 앱은 보류. Windows PC 상태: Claude Desktop 설정 변경 유지(백업 `claude_desktop_config.json.bak-20261215`), ChatGPT `ddooby-local` UpNote 설치 유지(비교용), `ddooby-upnote`는 사용자가 다시 켬(`config.toml` 공유라 끄면 Codex CLI 플러그인도 꺼짐 — 가이드 주의사항). **다음(다른 PC, macOS)**: ChatGPT Work에서 `upnote-desktop`이 셸 우회가 아닌 MCP 도구 호출로 쓰이는지 확인(실행 과정 펼쳐서 '명령을 실행했습니다'인지 도구 호출인지 판별) → DC-03 최종 판정·PLAN 3절 17 반영 → `docs/verification/DC-windows-checklist.md` 삭제.
  - macOS 재확인·최종 판정(2026-12-15): 로컬 플러그인을 `0.7.1+dc03.2`(`command: "uvx"`)로 재설치 → 캐시 반영, 로그에 `server_name=upnote-desktop` 초기화 기록. Work에서 '셸 없이 도구 호출'로 검색 성공(사용자 확인)했으나, Work 도구를 실행하는 `exec-server --remote`의 하위 MCP 서버는 `config.toml`의 `upnote`(개발 폴더 `uv run`)뿐이었고 플러그인 서버는 `app-server`가 도구 목록 확인 때만 띄웠다가 종료(`Cancelled`)했다. 로컬 `~/.codex`에 Work 스레드 기록은 없다(원격 실행). 결론: **플러그인 MCP 서버는 Work 도구로 쓰이지 않는다**(호출별 로그는 없어 프로세스 구조로 판단). macOS Work는 Codex CLI와 같은 `config.toml` `[mcp_servers]` 등록으로 동작, Windows Work는 미동작, 일반 Chat은 양쪽 미노출. **사용자 결정(2026-12-15): 저장소 ChatGPT 플러그인 취소, 문서만**(macOS ChatGPT Work는 Codex CLI 등록으로 사용 가능, Windows Work·일반 Chat 미지원) → SPEC 4절·PLAN 3절 17 반영, 안내 문구는 DC-02 가이드에 포함. 이 Mac의 테스트 플러그인(ddooby-local)은 사용자가 앱에서 제거하고 로컬 폴더·마켓플레이스 파일은 백업 후 정리(사용자 결정 2026-12-15). 임시 지시서 `docs/verification/DC-windows-checklist.md` 삭제. DC-03 완료(구현 산출물 없음, 독립 QA 대상은 DC-02 문서의 ChatGPT 안내만).

- [x] **DC-05** claude-main 계약, 구현 탭 배정(독립 QA는 DC-04) — `permission_denied` 원인 안내(사용자 승인 2026-12-15, DC-02 실기기에서 파생).
  - 배경: macOS에서 클라이언트가 서버를 앱 귀속 없이 실행하면 TCC가 팝업 없이 거부하는데, 현재 메시지만으로는 원인을 알 수 없다.
  - 범위: ① `permission_denied` 메시지(`service.py` `_SOURCE_MESSAGES`, 모든 Tool 공통, `get_source_status` 포함)에 **경로 없는** 원인 힌트 추가 — macOS 개인정보 보호(TCC)가 막았을 수 있으며 upnote-mcp를 실행하는 Python에 전체 디스크 접근 권한이 필요할 수 있다는 것과 아래 진단 명령 안내. 오류 코드·응답 스키마·Tool 계약은 바꾸지 않는다. ② 로컬 진단 CLI `upnote-mcp --diagnose`: 표준 출력으로 실행 중인 인터프리터의 실제 경로(`os.path.realpath(sys.executable)`)와 권한 부여 방법을 출력하고 종료(MCP 서버를 띄우지 않음, DB를 열지 않음). 그 외 인수 처리는 기존과 동일.
  - 금지: Tool 응답·로그·예외 메시지에 절대 경로·사용자명·OS 오류 원문을 넣지 않는다(사용자 결정 2026-12-15, 기존 `db.py` 설계 유지). 경로는 사용자가 터미널에서 직접 실행한 진단 명령의 출력에만 나온다.
  - 검증: PermissionError/EPERM 모킹으로 모든 Tool의 메시지에 힌트가 있고 경로·사용자명이 없음을 테스트; `--diagnose` 출력·종료 코드·DB 미접촉 테스트; 기존 테스트 회귀 없음; push 전 5종.
  - 완료 기준: 위 테스트 통과, README/INSTALL 문제 해결 절 갱신(DC-02 문서와 충돌 시 DC-02 쪽에 맞춤), PR 생성. 릴리스(버전 업)는 별도 사용자 결정.
  - Windows 확인(2026-12-15): `UV_SYSTEM_CERTS=1 uvx --from git+...@fix/DC-05-permission-hint upnote-mcp --diagnose` 종료 코드 0. macOS TCC 안내가 Windows에서도 그대로 출력됨, 출력 경로가 uv 캐시 아카이브(`...\uv\cache\archive-v0\...`)라 버전·캐시 정리 시 바뀜(DC-04 판단 자료).
  - 범위 확장(사용자 승인 2026-12-15, PR #62에 추가, 다른 PC(macOS)에서 진행): `uvx` 캐시 경로는 버전·캐시 정리마다 바뀌어 TCC 권한이 풀린다. ① README/INSTALL: macOS 권한 문제 시 `uv tool install upnote-mcp==x.y.z`로 고정 위치에 설치하고 클라이언트 command를 `~/.local/bin/upnote-mcp`로 등록하는 안내 ② `--diagnose`: uvx 캐시(`archive-v0` 등)에서 실행 중이면 경로가 바뀔 수 있다는 경고와 `uv tool install` 권장 추가, macOS가 아니면 TCC 안내를 출력하지 않음(경로 비로그 규칙 유지) ③ 테스트: 플랫폼별 출력·캐시 경로 감지 ④ macOS 실기기: `uv tool install` 경로에 권한 부여 후 `uv tool upgrade`해도 유지되는지, TCC가 심볼릭 링크와 실제 인터프리터 중 무엇에 붙는지(패치 버전 업그레이드 때 재부여 필요 여부) 확인. 독립 QA는 DC-04.
  - 범위 조정(macOS 확인·사용자 결정 2026-12-15): `uvx` 캐시와 `uv tool install` venv 모두 실제 실행 파일이 uv 공유 python(`.../uv/python/cpython-3.12.x-.../bin/python3.12`)이다. 여기에 전체 디스크 접근을 주면 그 python을 쓰는 모든 uvx·uv 도구에도 권한이 생기고, python 패치 버전이 바뀌면 경로도 바뀐다. 전용 env(`venv --copies`)는 `bin/python`이 실제 파일이라 권한이 upnote-mcp에만 걸린다. Claude Desktop 실행 방식(`disclaimer --pgroup`)을 터미널에서 재현해 전용 env는 정상, 공유 python은 UpNote 폴더 접근에서 응답 없이 멈추는 것을 확인했다. **결정: macOS 안내는 전용 env를 기본으로 하고 ①의 `uv tool install` 안내는 이것으로 대체.** `--diagnose`는 macOS에서 uv 캐시나 공유 python으로 실행 중이면 경고하고 전용 env를 권장하며, macOS가 아니면 TCC 안내를 생략한다. ④ 실기기 확인은 전용 env의 `uv pip install` 업그레이드 뒤에도 권한이 유지되는지로 바꾼다. claude-1 배정(PR #62 추가 커밋).
  - 구현·자체 검증(2026-12-15): claude-1 `6b725b3`(PR #62) — `is_shared_uv_python` 감지, macOS 전용 안내·공유 python 경고, INSTALL 5절 전용 env 절차, 테스트 +25(pytest 1696). claude-main diff 확인: 계약 일치. macOS 실기기(claude-main): ① 문서 절차(`uv python find 3.12` → `venv --copies --without-pip` → `uv pip install`) 그대로 실행 성공, `--diagnose`가 env python 경로를 출력하고 경고 없음 ② uv 공유 python에서는 경고 출력 ③ 권한을 준 기존 전용 env에 PR 빌드를 `uv pip install --reinstall-package`로 재설치 → python 해시 불변, `disclaimer --pgroup` 실행(Claude Desktop과 같은 방식)으로 검색·상태 정상 = **패키지 업그레이드 후 권한 유지 확인**. 확인 후 PyPI 0.7.1로 복구, 다시 정상. 미확인: CI 재실행 결과, Windows 재확인(비macOS 출력은 테스트로만 확인). 독립 QA는 DC-04.

- [x] **DC-04** codex-main(불가 시 claude-review 대행 사유 기록) — 교차 클라이언트 보안·회귀 QA 및 출시 판단.
  - 범위: DC-02·DC-03·DC-05의 독립 QA를 이 항목에서 한 번에 수행(각 항목은 구현 탭 자체 검증만).
  - 선행: DC-02/03/05. 원본 SQLite DML/DDL/인덱스 작성 금지, 기본 `mode=ro`/`query_only`, 잠금·비허용 스페이스 fail-closed, 원본 경로·노트 텍스트·개인 식별자·DB·로그 반출 금지 점검.
  - `create_note` opt-in 및 요청/승인/거절 동작, `created`/`unconfirmed`/오배치 및 중복 생성 위험, UpNote 앱 호출 실패를 실제 OS별로 확인. 도구 응답의 외부 AI 모델 전달 고지. 실제 사용자 데이터 대신 합성 데이터 테스트 우선.
  - 검증 게이트: `uv sync --locked && uv run ruff check src tests && uv run ruff format --check src tests && uv run pytest && uv build`, CI, Windows/macOS 수동 스모크, 코드 변경이 없어도 도구 권한/데이터 노출 변화는 독립 리뷰.
  - 완료 기준: QA 산출물(`.codex-out/DC-04-review.md`)에 통과/보류·재현 증거·남은 위험 기록. **main 병합·PyPI/Registry 릴리스·공개 플러그인 게시·원격 접근**은 별도 사용자 승인 및 기존 WORKFLOW 품질 게이트 적용.
  - 1차 리뷰(2026-12-15, codex-main, 기준 #62 fa66ed5·#63 408912d·#61 85adde7): **지적 있음·반영 보류**(High 1, Medium 2, Low 2). High: #62 `--diagnose`가 공유 python 경고 뒤에도 그 경로에 전체 디스크 접근 단계를 안내. Medium: 배포판 0.7.1에는 `--diagnose`가 없어 서버가 시작됨(문서 구분 필요), #61 SPEC이 취소된 설치 방법을 지시. Low: 열기 두 Tool·생성 EPERM 테스트 누락, #63 생성 opt-in 예시의 JSON/TOML 미구분. 조치: claude-main 판단 — High는 경로 패턴 대신 'venv 안의 인터프리터 복사본인가'(`realpath(sys.executable)`가 `sys.prefix` 안)로 판정해 전용 복사본일 때만 권한 단계를 보이도록 계약 변경(이 Mac에서 전용 env True, uvx 캐시 False 확인), INSTALL 원본 선택은 `uv python find --managed-python 3.12`. #62·#63 지적은 claude-1 배정, #61 SPEC·DC-03 제목은 claude-main 수정. 수정 후 재리뷰 1회차 요청 예정.
  - 재리뷰 1(codex-main): 최초 5건 해소, 새 Medium 1건 — framework python 복사본(실제 프로세스가 환경 밖 Python.app)과 하드링크가 전용 복사본으로 오판. 조치: framework 빌드(`PYTHONFRAMEWORK`)·`st_nlink > 1`·stat 실패를 거부(claude-1 #62 bfe2d8b, #63 0fd1e11 merge). claude-main 실기기: framework 3.14 복사본 거부, uv 관리 3.12 복사본·실제 전용 env는 조건부 단계 유지.
  - **재리뷰 2(최종, codex-main): 통과**(#62 bfe2d8b, #63 0fd1e11, #61 0bbcc88). 반영 보류의 코드상 사유 해소, 회귀·의도 외 변경 없음. pytest 1726(구현자 보고), 진단 테스트 66개 독립 통과. 남은 것: #62 CI 7/7 최종 확인(macOS py3.12 러너 대기), AC-17 실기기 미확인 항목(Desktop 생성 opt-in 합성 메모 생성·승인/거절, 조회·열기 호출 증거, 잠금·비허용 스페이스 비노출, 민감 로그 부재, 기존 등록 영향) — 병합과 별개로 추적. 병합·릴리스는 사용자 승인.
  - 병합(2026-12-15~16, 사용자 승인): #62 → 37aa712, #63 → 3b7d8d0, #61 → 2eb2c8b(main). 병합 전 각 PR CI 7/7, main CI 7/7(macOS 러너 미배정 취소는 실패 작업만 재실행). 이에 따라 DC-01(조사·결정 기록)·DC-02(가이드, 양 OS 실기기)·DC-05(진단·문서, macOS 실기기, 독립 리뷰 통과) 완료 처리. **릴리스 보류(사용자 결정 2026-12-16)**: 실제 사용을 충분히 더 한 뒤 진행 — 그 전까지 PyPI 0.7.1에는 `--diagnose`가 없다(문서에 명시됨). R-100과 묶을지는 릴리스 때 결정.
  - 남은 것 = AC-17 실기기(지원 표면: Claude Desktop macOS·Windows, ChatGPT macOS Work). 확인됨: 설치(Claude 양 OS), Tool 8개(Windows; macOS는 서버 스모크), 검색(세 표면). 미확인: 조회·열기 호출, 생성 opt-in 합성 메모 1건(승인·거절), 잠금·비허용 스페이스 비노출, 로그에 경로·본문·URL 없음, 기존 Claude Code·Codex CLI 등록 영향 없음 기록, ChatGPT macOS Work 가이드 절차대로 등록. 일정(사용자 2026-12-16): Windows PC → `docs/verification/DC-04-ac17-windows.md`(임시), 이후 macOS. 결과 기록 뒤 DC-04 완료·AC-17 체크, 임시 지시서 삭제.
  - AC-17 Windows(2026-12-16, Claude Desktop, `upnote-mcp==0.7.1`): ① 설정 통과(uvx 절대 경로, env는 `UV_SYSTEM_CERTS`만, 생성·스페이스 env 없음) ② Tool 8개·`create_note` 없음 통과(위치: 설정 > 플러그인 > upnote) ③ `list_notebooks`·`search_notes`→`get_note`·`open_note`·`open_notebook` 모두 도구 호출로 통과 ④ 잠긴 노트북·비기본 스페이스: 해당 없음(미확인; UpNote 잠금은 노트가 아니라 노트북·스페이스 단위) ⑤ 생성 opt-in: 켜면 Tool 9개·`create_note` 노출 통과, 결과 `created`, 1건(중복 없음), 기본 스페이스·기본 노트북 통과. **거절 확인 실패**: `create_note` 권한이 '승인 필요'인데도 승인 창 없이 두 요청(거절용·승인용) 모두 바로 생성됨 — 서버는 승인 표시를 보내므로 앱 쪽 동작(원인 확인 필요). 합성 메모 2건은 사용자가 휴지통으로 이동(서버는 휴지통 노트를 노출하지 않음), 설정은 백업본으로 복원 후 Tool 8개 확인 ⑥ 로그 2종(`mcp-server-upnote.log`·`mcp.log`): 합성 제목·읽은 노트 제목 일부·`upnote://` 모두 0건. `\Users\`는 있으나 전부 Claude Desktop 자체의 실행 명령·PATH 기록이고 서버 메시지 유래 0건 ⑦ 기존 등록 통과: `claude mcp list` 플러그인 upnote Connected, `codex mcp list` `upnote`·`upnote-desktop` enabled(플러그인 `mcp.json`의 env가 서버에 전달됨 — DC-03 미확인 항목 해소). 판단 요청: Windows Claude Desktop에서 생성 승인이 강제되지 않으므로 생성은 기본 꺼짐 유지, 가이드에 '앱이 승인 창을 띄우지 않을 수 있음' 명시 필요(사용자 결정).
  - 사용자 결정(2026-12-16): 생성 승인은 앱이 강제하지 않을 수 있음을 가이드에 명시(INSTALL 3절 Desktop apps, 생성은 기본 꺼짐 유지). 덧붙여 `tests/test_diagnose.py`의 심볼릭 링크 테스트를 링크를 만들 수 없는 환경(개발자 모드 없는 Windows, WinError 1314)에서 건너뛰게 함 — 이 PC 로컬 pytest 1건 실패 원인, CI는 통과. 테스트 전용 2줄 변경이라 위험이 낮아 독립 리뷰 생략(사유 기록).
  - AC-17 macOS(2026-12-16, claude-main 확인·사용자 화면 조작): **Claude Desktop**(전용 env, `upnote-mcp==0.7.1`) ① 설정 통과(command 전용 env, env 없음) ② Tool 8개 통과 ③ `list_notebooks`·`search_notes`→`get_note`·`open_note`·`open_notebook` 도구 호출 통과 ④ 잠긴 노트북·비기본 스페이스 해당 없음(미확인, Windows와 같은 계정) ⑤ 생성 opt-in(설정 백업 후 env만 추가): Tool 9개, **승인 창 없이 바로 생성**(거절 시험 요청에서 생성됨 → 승인용 요청은 하지 않음), 결과 `created`, 1건, 사용자가 휴지통으로 이동, 설정은 env만 제거해 upnote 항목 백업과 일치(다른 차이는 앱이 스스로 갱신한 `preferences` 키 1개) ⑥ 로그(`mcp-server-upnote.log`·`mcp.log`): 합성 제목·본문·검색어·`upnote://` 0건, 홈 경로는 전부 Claude Desktop의 실행 명령·PATH 기록(서버 유래 0건). **ChatGPT Work**(`config.toml` `upnote`, 개발 폴더 `uv run`) ③ 같은 네 호출이 도구 호출로 통과 ⑤ 생성(사용자 승인 2026-12-16, `config.toml` 백업 후 `[mcp_servers.upnote]`에 env만 추가 → 시험 후 제거, 파일 전체가 백업과 일치): **승인 창 없이 생성**, 성공, 사용자가 휴지통으로 이동 ⑥ `logs_2.sqlite`: 같은 패턴·홈 경로 0건. 공통 ⑦ 기존 등록 통과(`claude mcp list` 플러그인 upnote Connected, `codex mcp list` upnote 등록 유지). 반영: INSTALL Desktop 절 생성 경고를 세 표면 [ran](앱이 승인을 묻지 않음)으로 갱신, ChatGPT Work 호출 [ran], Tool 확인 위치 문구 정정. 임시 지시서 `docs/verification/DC-04-ac17-windows.md` 삭제.
  - AC-17 정리: 지원 표면 3개(Claude Desktop macOS·Windows, ChatGPT macOS Work) 모두 설치·Tool 목록·검색·조회·열기·생성 opt-in·로그·기존 등록 확인 완료, 미지원 표면 문서화 완료. 남은 것: 잠금·비허용 스페이스 비노출은 실데이터에 해당 노트가 없어 실기기 미확인(합성 DB 자동 테스트와 D-08 샘플 DB 검증으로만 확인) — → **사용자 결정(2026-12-16): 합성 DB 테스트·D-08 검증으로 갈음, AC-17 완료.** DC-04 완료. 발견: Desktop 앱들은 `create_note`에 승인 창을 띄우지 않음 → 생성 기본 꺼짐 유지·가이드 경고(사용자 결정 2026-12-16).

## 5. 후속 범위(미승인)
- 후속 후보: 노트북 생성, 앱 검색 열기, 태그별 메모 열기, 생성 메모의 스페이스 지정(앱 대상 스페이스 POC 선행). 노트북 지정은 C-02로 승인.
- 기존 메모 수정·삭제: 공식 지원/데이터 무결성 확인 전 보류, SQLite 직접 쓰기 금지.
- Linux, Markdown 소스, 첨부파일, 4.4절 범위 외 외부 배포: 각각 별도 SPEC 변경 및 QA 필요. Semantic search/RAG는 별도 지식 플랫폼의 책임을 우선하며 이 저장소에 도입하려면 별도 범위 승인 필요.

## 6. Knowledge Integration Readiness / Deployment Backlog (미승인)
기존 P-01 → T-01~05 → Q-01 → R-01 및 완료 기준을 그대로 유지한다. 아래 항목은 실행 지시가 아닌 후속 후보이며, Phase 1 Core의 변경 Tool도 별도 승인·안전성 검증 후 진행한다. 상세: [KNOWLEDGE_INTEGRATION.md](KNOWLEDGE_INTEGRATION.md).

| ID | 후보 작업 | 선행/완료 기준 | QA 이유 |
|---|---|---|---|
| KI-B01 | 표준 Domain Model·메타데이터·링크·첨부 정보 계약 | Core 이후, 원본 ID/관계·optional·날짜·지원 필드 확인, 기존 Tool 호환 | 누락·관계 왜곡·민감 URL/경로 노출 |
| KI-B02 | Markdown Export POC 및 계약 (Core 이후 KI 1순위, P-01 결정; 1차 단일 메모 읽기는 M-01로 승인 2026-12-10) | B01, frontmatter·원본 보존·손실 보고·개별/일괄 경계 검증, Baalda Markdown 형식 호환 확인 | 변환 손실·경로 탈출·덮어쓰기 |
| KI-B03 | 증분 조회 POC | B01, 정렬/커서·revision/hash·동일 timestamp·삭제/권한변화·snapshot diff 검증 | 누락·중복·거짓 삭제 |
| KI-B04 | 확장 읽기 정책/후속 변경 Tool 안전성 | B01~03 관련 계약, 공통 fail-closed·명시적 승인·충돌/복구·멱등성 검증. 변경 기능은 공식 지원 확인 전 보류 | 보호 정보 유출·데이터 손상 |
| KI-B05 | Deployment Readiness | Core 및 해당 KI 기능 검증 후, OS/headless/Docker/NAS/remote 지원 매트릭스, 인증·권한·설치 및 장애 검증 | 접근 제어·호환·운영 리스크 |

claude-main이 착수 시 담당·범위·검증 명령·수용 기준을 확정하고 codex-main이 독립 검증한다. Knowledge Sync 서비스, Baalda, LLM Wiki, Hermes Agent, Dashboard, Publishing 및 NAS 인프라 자체 구축은 별도 프로젝트로 남긴다. 이번 문서 등록으로 어떤 구현 태스크도 완료 표시하지 않는다.
