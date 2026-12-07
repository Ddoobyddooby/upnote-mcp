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

## 4.4 Windows 지원 (사용자 결정 2026-12-07)
- [ ] **W-01** claude-main — Windows 기본 DB 경로(`%APPDATA%\UpNote\upnote.sqlite3`, 사용자명 비고정), Windows 테스트·CI, 문서. 브랜치 feat/W-01-windows-support.
  - 완료 기준: 검증 5종 Windows 로컬 통과, CI windows-latest(3.12·3.14) 추가, 실제 Windows UpNote DB 읽기 전용 상태 확인(connected·schemaOk), codex-main 리뷰.
  - 진행(2026-12-07): 구현·로컬 검증 완료, 실DB 확인 schemaOk=True. 남은 것: CI 실행 결과, codex-main 리뷰, 배포 여부(별도 승인).
  - Windows 차이(테스트 반영): `TZ=<IANA>`/`time.tzset` 없음(date e2e·tzset 테스트 skip, 시간대 로직은 tz 주입 단위 테스트로 검증), chmod로 읽기 차단 불가(permission 테스트 skip), symlink 권한 없으면 skip, 파일명 `?` 불가, 3000년 이후 시각은 fail-closed(None). 테스트용 tzdata(dev, win32 한정).
  - 미확인: Windows 권한 거부(`permission_denied`) 실제 사례, 3000년 이후 시각을 system-local로 표기하는 경로.

## 5. 후속 범위(미승인)
- v0.2 후보: URL Scheme 기반 메모 열기/생성, 노트북 열기/생성, 사용자 승인/중복 생성 방지 및 실제 결과 검증.
- 기존 메모 수정·삭제: 공식 지원/데이터 무결성 확인 전 보류, SQLite 직접 쓰기 금지.
- Linux, Markdown 소스, 첨부파일, 외부 배포: 각각 별도 SPEC 변경 및 QA 필요. Semantic search/RAG는 별도 지식 플랫폼의 책임을 우선하며 이 저장소에 도입하려면 별도 범위 승인 필요.

## 6. Knowledge Integration Readiness / Deployment Backlog (미승인)
기존 P-01 → T-01~05 → Q-01 → R-01 및 완료 기준을 그대로 유지한다. 아래 항목은 실행 지시가 아닌 후속 후보이며, Phase 1 Core의 변경 Tool도 별도 승인·안전성 검증 후 진행한다. 상세: [KNOWLEDGE_INTEGRATION.md](KNOWLEDGE_INTEGRATION.md).

| ID | 후보 작업 | 선행/완료 기준 | QA 이유 |
|---|---|---|---|
| KI-B01 | 표준 Domain Model·메타데이터·링크·첨부 정보 계약 | Core 이후, 원본 ID/관계·optional·날짜·지원 필드 확인, 기존 Tool 호환 | 누락·관계 왜곡·민감 URL/경로 노출 |
| KI-B02 | Markdown Export POC 및 계약 (Core 이후 KI 1순위, P-01 결정) | B01, frontmatter·원본 보존·손실 보고·개별/일괄 경계 검증, Baalda Markdown 형식 호환 확인 | 변환 손실·경로 탈출·덮어쓰기 |
| KI-B03 | 증분 조회 POC | B01, 정렬/커서·revision/hash·동일 timestamp·삭제/권한변화·snapshot diff 검증 | 누락·중복·거짓 삭제 |
| KI-B04 | 확장 읽기 정책/후속 변경 Tool 안전성 | B01~03 관련 계약, 공통 fail-closed·명시적 승인·충돌/복구·멱등성 검증. 변경 기능은 공식 지원 확인 전 보류 | 보호 정보 유출·데이터 손상 |
| KI-B05 | Deployment Readiness | Core 및 해당 KI 기능 검증 후, OS/headless/Docker/NAS/remote 지원 매트릭스, 인증·권한·설치 및 장애 검증 | 접근 제어·호환·운영 리스크 |

claude-main이 착수 시 담당·범위·검증 명령·수용 기준을 확정하고 codex-main이 독립 검증한다. Knowledge Sync 서비스, Baalda, LLM Wiki, Hermes Agent, Dashboard, Publishing 및 NAS 인프라 자체 구축은 별도 프로젝트로 남긴다. 이번 문서 등록으로 어떤 구현 태스크도 완료 표시하지 않는다.
