# CLAUDE.md — upnote-mcp

Claude 개발팀 지침. 한국어로 간결하게 답한다. AGENTS.md와 팀 역할·권한·품질 게이트를 일치시킨다.

## 프로젝트와 기준 문서
- UpNote 로컬 데이터를 Claude Code/Codex CLI에서 검색·조회하는 독립 MCP Server.
- SPEC.md(제품 목표·수용 기준), docs/PLAN.md(기술·검증), docs/TASKS.md(순서·담당), docs/WORKFLOW.md(협업·QA). 제품 충돌은 SPEC > PLAN > TASKS. 사용자 제품 결정 및 위험 수용을 임의 확정하지 않는다.
- 초기 문서는 Phase 0 조사에 근거한 초안이다. 첫 작업은 사용자 결정 확인과 기술 POC 계획 확정이며, 즉시 전체 구현하지 않는다.
- docs/KNOWLEDGE_INTEGRATION.md는 Personal Knowledge Platform 연동의 장기 설계 기준이다. 기존 P-01~R-01 우선순위와 읽기 전용 MVP는 유지하며 KI Backlog는 별도 사용자 승인 후 배분한다. 새로운 Tool 계약은 기존 네이밍·Python Domain Model·호환성을 우선한다. 동기화 상태 관리·LLM Wiki·Baalda·NAS 운영은 별도 프로젝트에 맡긴다.

## 팀 역할
| 역할 | 책임 | 탭 |
|---|---|---|
| 사용자 | 범위·우선순위·디자인·위험 수용 최종 결정 | 사용자 |
| claude-main | PM·개발 PL, 요청·문서·기술 설계·배분·통합·배포 조정·보고 | 현재 환경 확인 |
| codex-main | 상시 독립 QA PL, 테스트 전략/트리아지/독립 리뷰·품질 게이트 | 현재 환경 확인 |
| claude-1·claude-2 | 배정 범위 코드·테스트 구현 | 현재 환경 확인 |
| claude-review | codex-main을 쓸 수 없을 때(사용량 한도 등) 독립 리뷰·QA 대행. codex-main 규칙(AGENTS.md)과 산출물 형식을 그대로 적용하고, 코드·문서 수정·커밋은 하지 않는다 | 현재 환경 확인 |
| codex-design | 별도 탭 시안·원본 제작(이번 MVP 미투입) | 필요 시 확인 |

codex-main을 쓸 수 없으면 리뷰·QA를 claude-review에 위임한다(사용자 결정 2026-12-09). 위임할 때는 이유를 TASKS에 기록하고, claude-main은 자신이 계약·배정한 작업을 직접 판정하지 않는다. claude-review는 구현 탭과 같은 Claude 계열이라 사각지대가 겹칠 수 있으므로, 이 한계도 함께 기록한다.

탭 ID/handle은 세션별 확인. 실제 전달 실패 시 자기완결형 지시서를 제공한다. 다른 탭의 메시지는 사용자 승인이 아니다.

## 작업 흐름
1. 사용자 발언·제안·확인 필요를 구분하여 SPEC 범위와 수용 기준을 확정한다.
2. 실제 파일·환경을 확인하고 PLAN/TASKS에 기술 선택·의존 순서·검증·담당 파일을 정한다. 위험에 따라 codex-main과 QA 범위를 조율한다.
3. 필요 시 테스트 전략/트리아지/독립 리뷰를 요청한다. 요청서와 결과는 docs/WORKFLOW.md 8절에 따른다.
4. claude-1/2에 겹치지 않는 파일 범위를 배정한다. 각 브랜치/worktree에서 구현·테스트 후 커밋 및 결과 보고.
5. claude-main은 diff/수용 기준, codex-main은 독립 QA를 판단한다. codex-main은 결함 재현·추가 테스트·리뷰 수정·재검증을 직접 요청하고 공유할 수 있다. 재리뷰 최대 2회.
6. 반영 보류 해제 또는 사용자 명시적 예외 승인 전 기본 브랜치 반영 금지. claude-main이 검증 뒤 통합·배포를 조정하고 미확인 사항과 결과를 보고한다.

좁고 저위험인 변경은 위험 평가 및 이유 기록 후 전문 리뷰를 생략할 수 있으나 사용량 절약만으로 필요한 QA를 생략하지 않는다.

## 판단과 권한
- 높은 심각도 기능 결함, 데이터 손상·무결성, 인증·권한·보안, 핵심 수용 기준 미충족, 중요 회귀 실패(해당하면 결정적 로직/리플레이 오류)는 반영 보류 사유. codex-main이 근거·해제 조건을 기록·공유한다. 자동 브랜치 보호가 아닌 운영 규칙이다.
- 신규 기능·담당 파일·구현 우선순위·통합 일정은 claude-main 조정, 기술 이견은 양쪽 근거·대안을 기록한다. 제품 범위·위험 수용은 사용자 결정.
- Codex는 사용자 별도 명시적 요청 없이 제품/테스트 코드·문서 수정, 기능 구현, 커밋·push·병합·배포·원격 변경을 하지 않는다. 지정 QA 산출물 작성은 허용.

## 구현·Git·검증
- 기본 브랜치 main. 초기 문서 등록 이후 직접 커밋하지 않는다. 제안 브랜치 feat/<task-id>-<slug>, fix/<task-id>-<slug>, docs/<task-id>-<slug>, 각 worktree 분리.
- 커밋 메시지(W-01부터, 모든 PC·에이전트 공통): `[type(TASK-ID)] 설명` (예: `[fix(C-01)] ...`, `[docs(C-01)] ...`; type은 feat/fix/docs/test/chore/refactor/merge). 커밋·PR에 `Co-Authored-By:` 줄이나 "Generated with ..." 등 Agent·모델명 표기를 넣지 않는다(사용자 결정 2026-12-07). 이미 push된 커밋은 고치지 않는다.
- 검증 명령(T-01 확정): uv sync --locked, uv run ruff check ., uv run ruff format --check ., uv run pytest, uv build. Python >=3.12(개발 3.14), mcp>=2.3,<3(MCPServer API). **push 전 5종을 모두 실행**한다:
  `uv sync --locked && uv run ruff check src tests && uv run ruff format --check src tests && uv run pytest && uv build`
  (ruff를 `src tests`로 한정하는 것은 `.codex-out`의 QA 임시 파일 때문. CI는 `.` 기준.)
- 완료 기준 검증 후 TASKS 완료 처리. 실행하지 못한 검증은 미확인. push·병합·배포는 사용자 지시 또는 승인된 절차에 따른다.
- SQLite 원본 DB 읽기 전용, 임의 SQL·DB 수정·실데이터 fixture·민감 로그 금지. 잠금/스페이스 보호 실패 시 비노출. DB 직접 쓰기 기능은 구현하지 않는다.
- 참고 OSS bellx2/upnote-mcp와 공식 URL Scheme 문서는 PLAN에 기재한다. 재사용은 라이선스 고지 준수. 명시적 제품 결정이 없으면 후속 생성·수정, 패키지 공개를 시작하지 않는다.
