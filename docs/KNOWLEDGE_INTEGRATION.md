# Knowledge Integration Roadmap

> 상태: 장기 설계 방향 / 구현 미착수 · 2026-12-04
> 사용자 확장 요구사항 기반. SPEC.md와 PLAN.md의 승인 범위 및 TASKS.md의 기존 순서를 변경하지 않는다. Tool 이름·계약·기술 지원 여부는 설계 후보이다. claude-main이 착수 전 확정하고 codex-main이 독립 검증한다.

## 1. 비전 및 모듈 경계
UpNote는 기록을 담당하고, upnote-mcp는 데이터 접근을 담당하며, LLM Wiki는 지식을 담당하고, AI Agent는 지식의 활용을 담당한다. UpNote 원본을 Markdown으로 수집하여 개인 서버의 지식 저장소에서 Karpathy의 LLM Wiki 패턴을 적용하는 Personal Knowledge Platform / Personal Knowledge OS를 장기 목표로 한다. 특정 AI 모델·서비스에 대한 결합을 최소화한다.

```mermaid
flowchart TD
    A[UpNote 원본] -->|검증된 읽기| B[upnote-mcp]
    B --> C[Knowledge Sync Service]
    G[Claude Code / Codex / Hermes Agent] <--> B
    subgraph Home_Server[Home Server / NAS 배치 후보]
      C --> D[Raw Markdown]
      D --> E[LLM Wiki]
      F[Baalda] <--> E
      E --> H[Knowledge Dashboard]
      E --> I[Knowledge Publishing]
    end
    G <--> E
```

원본에 대한 생성·수정·삭제는 검증된 공식 인터페이스와 사용자 승인 하에 별도로 검토한다. 위 그림은 배치 가능성을 보장하지 않는다. UpNote 원본은 해당 기록의 Single Source of Truth이다. 초기에는 UpNote → 외부 저장소 단방향이며 Wiki → UpNote 자동 반영 및 자동 양방향 동기화는 제외한다.

| 모듈/후보 기술 | 책임 |
|---|---|
| UpNote | 원본 기록 및 앱 자체 동기화 |
| upnote-mcp | 범용 조회·검색·검증된 CRUD·메타데이터·관계·Export/변경 조회 인터페이스 |
| knowledge-sync | Full/Incremental Sync, checkpoint, snapshot, retry, idempotency, 외부 저장 및 스케줄링 |
| llm-wiki | AI 정제·연결·지식 축적, Baalda Markdown 관리/협업 연동 후보 |
| knowledge-agent | Codex/Claude Code/Hermes Agent 활용과 상시 자동화 |
| knowledge-dashboard | 검색·시각화·검토 후 게시/공유 |
| homelab-infrastructure | Synology NAS, Docker/Compose, Git, 필요 시 PostgreSQL 등 운영 |

나머지 모듈은 별도 프로젝트/Repository 후보이며 여기서 생성하지 않는다. RAG, 벡터 DB, Embedding, Knowledge Graph, AI 요약 및 분류, Baalda 전용 동기화, 대시보드 UI·게시 및 NAS 전체 관리도 upnote-mcp의 책임이 아니다. Git 지식 변경 이력은 비공개 저장소 및 별도 권한 정책을 전제로 검토한다.

## 2. 기능 계약 확장 후보
기존 SPEC F-01~08과 v0.1 Tool을 우선한다. 목록은 중복 구현 지시가 아니다.

| 영역 | Tool/기능 후보 | 제약 |
|---|---|---|
| Core | list_notebooks, list_notes, search_notes, get_note, list_tags, get_source_status | 기존 MVP 유지 |
| Action | create_note, update_note, delete_note, 노트북/태그 관리 | 읽기와 분리. URL Scheme 등 공식 지원 확인, 변경 기본 비활성, 명시적 승인·결과 검증·복구·충돌 보호. update/delete 미확인. 원본 SQL 쓰기 금지 |
| Metadata | get_note_metadata, get_note_attachments, get_note_links, get_notebook | 기존 get_note DTO 재사용 검토. ID/관계 의미·파일 접근 검증 |
| Export | export_note_markdown, export_notebook, export_notes | MCP Tool vs 내부 Service/Adapter 결정 필요. 응답 및 batch 제한 |
| Change | list_changed_notes, list_deleted_notes, Pagination, Cursor, Content Hash, Revision | 삭제 이력/변경 시각/버전 보존 여부 미확인. 불가능한 경우 snapshot diff·hash 대안 |

Tool 이름은 기존 네이밍과 실제 계약 우선. 사용자 지정 scope, 읽기 권한, fail-closed를 모든 기능에서 적용하고 임의 SQL 또는 임의 경로를 받지 않는다. 기존 MCP Client 계약을 호환되게 확장한다.

## 3. 표준 데이터 모델
Python 기존 Domain Model/DTO를 우선하며 다음 필드는 개념 계약이다. 수집되지 않은 값은 누락/optional로 표현하고 빈 값·알 수 없음·권한 없음의 의미를 구별한다. 실제 반환 필드와 필수 여부는 POC 후 확정한다.

| 모델 | 필드 후보 |
|---|---|
| Note | id, title, content, contentFormat, notebookIds[], tags[], createdAt?, updatedAt?, deletedAt?, revision?, contentHash?, attachments[], links[] |
| NoteAttachment | id, name, mimeType?, size?, contentHash?, 안전한 참조(필요 시) |
| NoteLink | targetNoteId?, url?, type |

- 원본 ID는 제목 변경·노트북 이동과 무관하게 유지되는지 검증한다. 다중 원천 연동은 source namespace 및 계정 범위의 충돌 방지 방식을 설계한다.
- SQLite에서 관찰된 createdAt/updatedAt의 ms epoch를 검증 후 UTC ISO 8601로 변환하고 원본 형식·시간대 의미를 명시한다. revision과 링크 JSON 컬럼은 존재하지만 의미·신뢰성은 미확인이다. 삭제 시각을 임의 생성하지 않는다.
- 복수 노트북·태그 및 내부 링크를 검증된 방식으로 보존한다. 관계가 보호된 대상을 가리키면 관련 식별자·URL도 노출하지 않는다. sourcePath, files.downloadURL은 기본 응답/공개 로그/Export에 포함하지 않는다. 첨부 접근은 승인된 경로/핸들 및 크기 제한·검증으로 설계한다.
- Content Hash는 SHA-256 후보. 해시 대상(원본 또는 정규화된 표현, 메타데이터 포함 여부), canonicalization 및 버전을 명시하고 변경 감지 용도이지 원본의 공식 revision으로 오인하지 않는다.
- DTO 추가 필드는 호환 가능한 형태로 검토하며 schema/version, 오류 계약, nullable 처리 및 migration은 필요할 때 확정한다.

## 4. Markdown Export
원본 HTML/text를 확인된 규칙으로 Markdown으로 변환하며 AI가 요약·정제·재작성하는 과정과 분리한다. Markdown 백업 읽기와 다른 기능이다. 출력이 원문과 동일하다고 보장하지 말고 표현 손실을 명시한다.

합성 frontmatter 예시(실제 필드는 검증 후 확정):

```markdown
---
id: upnote-example-id
title: Example note
source: upnote
source_id: example-id
notebooks: [Example notebook]
tags: [example]
created_at: 2025-03-12T09:00:00Z
updated_at: 2026-12-04T09:00:00Z
content_hash: "sha256:example"
---

# Example note

Synthetic content.
```

Heading, paragraph, bold/italic, ordered/unordered list, task list, table, fenced code/syntax highlighting, blockquote, hyperlink, 내부 노트 링크, image, attachment 및 앱 고유 형식을 fixture로 확인한다. 제목 대신 원본 ID 기반 안정적 파일명/매핑을 검토하고 안전한 YAML 직렬화, Unicode, 경로 정규화/탈출·symlink·충돌·덮어쓰기 방지를 적용한다. MVP는 파일 출력 없음. 후속 MCP Export는 bounded content 반환을 우선 검토하고 실제 파일 저장/원자적 교체는 승인된 대상에서 Knowledge Sync 책임으로 분리한다. HTML/링크의 활성 콘텐츠는 실행하지 않는다. 원본 표현에서 손실되거나 지원하지 않는 항목은 변환 결과와 함께 보고한다.

## 5. 증분 동기화 인터페이스
- 초기 Full Sync 이후 Incremental Sync를 목표로 한다. 변경 조회는 안정적 정렬 및 tie-breaker(예: updatedAt + id), limit 및 opaque cursor 후보를 검증한다. 커서에는 scope/정렬/버전 경계가 일치해야 하며 고정 snapshot 또는 재조회 window·중복 제거 등 동시 변경에 대한 계약을 명시한다.
- 동일 시각 수정, 페이지 중간 수정/삭제/복구, 반복 호출, 오류 후 재개, 대용량 본문, 누락/중복·지연 도착을 테스트한다. timestamp/revision만으로 모든 변경을 감지한다고 보장하지 않는다. 필요 시 content hash 및 주기적 full snapshot 대조를 검토한다.
- 실제 삭제 기록/soft delete/tombstone 지원 여부를 검증한다. 잠금·권한 변경·필터 변경·소스 오류·불완전한 snapshot 때문에 보이지 않는 데이터를 삭제 이벤트로 간주하지 않는다. 확정할 수 없는 삭제는 unknown 처리하고 안전한 재대조를 수행한다.
- Knowledge Sync가 checkpoint 저장, 스케줄, retry/backoff, 원자적 저장, idempotent upsert, snapshot 비교, 원본-외부 매핑 및 lineage를 담당한다. 성공한 페이지의 내구성 있는 반영 후 checkpoint 이동을 검토한다. upnote-mcp는 독립적이고 가능한 한 stateless한 조회 인터페이스를 제공한다.
- 동기화된 Raw의 원본 ID·버전/해시·조회 시각·변환 버전과 provenance 유지. 클라우드 최신성 보장 없음. 비정상 스키마/권한에서 동기화 중단 후 재검증.

## 6. 외부 지식 저장소 (별도 프로젝트)
```text
personal-knowledge/
  AGENTS.md / CLAUDE.md / SCHEMA.md
  raw/{upnote,conversations,articles,documents}/
  wiki/{index.md,log.md,development,ai-engineering,infrastructure,personal,family,projects}/
  published/
  attachments/
  templates/
  metadata/
```
Raw는 원본에 충실한 수집 계층, Wiki는 AI 정제 계층, Published는 검토·승인된 공개 자료, Metadata는 동기화 상태 및 lineage, Schema는 관리 규칙이다. Baalda 동기화 백엔드와 실제 Markdown Vault를 동일시하지 않는다. 공식 파일 접근/MCP 인터페이스와 동기화 방식 검증 전 직접 내부 저장소 수정 금지. 실제 개인 기록을 공개 소스 Git에 저장하지 않는다. 게시 대상은 별도 승인과 민감정보 검토가 필요하다.

## 7. Deployment Readiness
현 MVP는 macOS 로컬 stdio, Python/MCP SDK(MCPServer)/SQLite 읽기 전용 후보이며 실제 서버·CLI 연동 미검증. 다음은 조건부 장기 배치안이다.

| Case | 후보 배치 | 검증 조건 |
|---|---|---|
| A | NAS에 upnote-mcp + knowledge-sync + Baalda server + LLM Wiki + Agent | UpNote 원본의 합법적·지원되는 접근, OS/CPU/파일 형식/headless 및 앱 비의존성 입증 |
| B | Desktop에 UpNote + upnote-mcp, NAS에는 별도 Sync/Wiki/Agent | Desktop 실행/절전/동기화 상태, 안전한 전송과 인증, 장애 복구, 연결 범위 검증 |

Windows/macOS/Linux, Docker/Compose, Synology NAS CPU 아키텍처, GUI 및 프로세스 의존성, 파일 권한/TCC, 패키징/설치·제거, WAL/SHM 접근 및 잠금 동작을 매트릭스로 검토한다. NAS에 활성 SQLite 파일을 단순 복사/공유하면 일관성을 보장한다고 가정하지 않는다. stdio 우선, 원격 Streamable HTTP는 공식 MCP 사양 및 SDK 지원·인증·TLS·접근 제어·세션/네트워크 제약 검증과 별도 승인 후 검토한다. 원격 노출 기본 비활성. 지원 불가능 환경은 명시한다.

## 8. 보안·품질 확장
- 현재 읽기 전용·공통 접근 정책·fail-closed 유지. 노트북/태그/스페이스 범위 제한은 조회·Export·변경 피드·첨부에서도 적용한다. 민감한 존재 정보와 로그/경로/Secret/다운로드 URL 보호.
- 변경 Tool은 읽기 Tool과 분리, 승인된 범위에서만 활성화. 사용자 명시적 승인(삭제/대량 수정 특히 중요), 실행 전 대상·변경·복구 수단 확인, 동시 수정/revision 충돌 방지, 실패·중복 실행 결과 검증. 공식 지원·서비스 이용 조건·배포 가능성 확인 전 보류. 직접 DB DML/DDL 금지.
- 노트·Markdown·첨부 콘텐츠는 신뢰할 수 없는 데이터이며 Agent 지침으로 실행하지 않는다. 외부 LLM/서비스에 필요한 최소 데이터만 승인된 범위에서 전송한다. 공개 저장소/CI/QA는 합성 fixture만 사용.
- 추가 테스트 후보: 대량 페이지/동일 timestamp/재시도/변경·삭제·복구·권한 변경, 제목/노트북/태그 변경 후 ID 안정성, 링크·첨부 보존, Markdown 표현/Unicode/한글·다국어/대용량, 경로 경계, 변경 충돌/복구/멱등성, 권한 없는 Tool, remote 인증·오류, 민감 로그, 기존 Client 계약 회귀. 실제 사용자의 데이터 대신 합성 fixture 우선.
- codex-main 독립 리뷰 및 WORKFLOW 품질 게이트 적용. 삭제 오인·데이터 손상·보호 데이터 누출·기존 핵심 계약 회귀 시 반영 보류. 요구사항별 수용 기준은 해당 KI 태스크 착수 시 확정하며 기존 AC를 대체하지 않는다.

## 9. 단계별 로드맵 및 Gap
아래 Phase 번호는 장기 제품 로드맵이며 기존 Phase 0 조사 및 P-01~R-01 태스크를 재번호화하지 않는다.

| Phase | 범위 | 상태/진입 조건 |
|---|---|---|
| 1. Core MCP Server | 초기 설정, 읽기·검색·목록·보안·CLI·문서. 이후 검증된 CRUD/노트북·태그 관리 후보 | 현 v0.1 계획 유지. R-01 및 별도 승인 전 후속 변경 기능 착수 금지 |
| 2. Knowledge Integration Readiness | KI-B01~04: 메타데이터·Markdown·첨부·링크·페이지·변경 조회·hash·읽기 보호 | Core 안정화, 해당 기능 승인·계약 검증 후 |
| 3. Deployment Readiness | KI-B05: OS/headless/Docker/NAS/remote·인증·오류·배포 문서 | 실제 호환성/보안 검증 후 |
| 4. External Knowledge Platform | Sync/Baalda/LLM Wiki/Hermes Agent/NAS/Dashboard/Publishing | 별도 프로젝트. upnote-mcp 내부 구현 금지 |

이미 반영: 독립 MCP, SQLite read-only, 기본 페이지·메타데이터, 보안·QA. 추가: 표준화, Export, 변경 조회·배포 readiness. 조정: 백업 파서 제외와 Export의 차이, 기존 CRUD 후속 범위 유지, semantic search/RAG는 외부 지식 서비스 책임 우선. 충돌: 목표 CRUD와 현재 read-only 및 NAS 구상과 desktop 의존성은 후속 공식 인터페이스/배치 POC로 해결하며 MVP를 변경하지 않는다. 현재 구현되지 않은 사항: 모든 MCP/Export/sync/remote 기능. 검증 필요: JSON 요소, 잠금 및 스페이스, revision·삭제 이력, 공식 변경 인터페이스, 실제 HTML/첨부 형식, Baalda 접근, headless/OS/원격 지원, 라이선스/이용 조건. 다음 작업은 기존 P-01 → T-01 → T-02 순서로 진행한다.

## 10. 참고 자료
사용자 첨부문서의 참고 목록이다. 실제 연동 시 공식 지원 범위와 최신 버전을 검증한다.
- UpNote: https://getupnote.com/ · https://help.getupnote.com/
- MCP: https://modelcontextprotocol.io/
- Baalda: https://baalda.com/ · https://baalda.com/docs
- Karpathy LLM Wiki: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
- Hermes Agent: https://github.com/NousResearch/hermes-agent
- SQLite 접근 참고: https://github.com/bellx2/upnote-mcp (재사용 시 라이선스 조건 준수)
