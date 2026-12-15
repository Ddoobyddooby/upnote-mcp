# upnote-mcp PLAN (v0.1 초안)

> 상태: Draft · 제품 기준: ../SPEC.md · 기술 책임: claude-main
> Phase 0 관찰을 바탕으로 한 제안이다. 구현 배분·버전·보안 정책은 POC와 사용자 확인 후 확정한다.

## 1. 전제와 기술 선택
- 신규 공개 저장소. macOS UpNote 컨테이너 내 upnote.sqlite3를 sqlite3 CLI 읽기 전용으로 조회한 사실을 확인했다. MCP 실행 및 Python 드라이버 접근은 아직 미검증이다.
- 관찰: notes/notebooks/tags/organizers/files/workspaces/lists/filters/subscriptions 테이블. 핵심 PK는 TEXT, WITHOUT ROWID. notes의 text/html/title/summary, deleted/trashed, createdAt/updatedAt, space 및 JSON 링크 컬럼 확인. organizers.noteId/notebookId 관계 후보. notebooks.parent/locked, workspaces.locked 확인. FK는 주요 제공 스키마에 선언되지 않았다.
- 링크 컬럼 tagLinks/noteLinks/notebookLinks/fileIds는 조사 데이터에서 유효 JSON 배열. 내부 요소 의미는 미확정. 밀리초 Unix timestamp와 WAL 확인. 일부 메모는 활성 organizers 연결 없음, 일부 빈 필드 및 매우 긴 본문 존재. 현재 샘플에 잠금/비NULL space 사례가 없어 보안 검증이 남았다.
- 조사한 기본 백업은 UPN/UPNX 및 revisions 구조였으며 Markdown이 발견되지 않았다. 별도 Markdown 내보내기 존재 여부는 미확인. MVP 백업 파서 제외.
- 기본 경로: macOS ~/Library/Containers/com.getupnote.desktop/Data/Library/Application Support/UpNote/upnote.sqlite3, Windows %APPDATA%\UpNote\upnote.sqlite3(APPDATA 미설정 시 ~\AppData\Roaming; W-01에서 실DB 읽기 전용 확인). UPNOTE_MCP_DB_PATH 환경변수로 재설정(T-03 확정; 테스트는 conftest autouse로 미존재 임시 경로 격리). 실제 사용자 경로·식별자는 고정하지 않는다. TCC 권한 오류 관찰; 전체 디스크 접근 권한은 광범위하므로 필요한 실행 환경에서 최소 권한과 철회 방법을 안내한다.
- 확정(P-01/T-01): Python + 공식 MCP Python SDK v2의 MCPServer(구 FastMCP, `mcp.server.mcpserver`) + stdio, uv, 내장 sqlite3/json, Pydantic(필요 시), pytest/Ruff, GitHub Actions. T-01 확정: mcp>=2.3,<3(MIT, Python 3.10~3.14 공식 지원), requires-python >=3.12, 개발 기본 3.14(.python-version), 빌드 백엔드 uv_build, entrypoint `upnote-mcp = upnote_mcp.server:main`. 3.12/3.13/3.14에서 테스트 통과 확인. 라이선스 MIT. TypeScript + Bun 대안은 채택하지 않음.
- MVP에서는 SQL LIKE 기반 검색을 우선하고 실측으로 성능을 평가한다. FTS/별도 인덱스는 필요 시 외부 로컬 인덱스만 별도 설계한다. 원본에 인덱스 금지. 별도 서버·API·벡터 DB·Docker 불필요.
- 참고: https://github.com/bellx2/upnote-mcp (src/upnote.ts, src/index.ts, CLAUDE.md, README.md). 기존 TypeScript/Bun 읽기 전용 접근 및 SQL 참조, 실제 호환성 독립 검증. 코드 재사용 시 MIT 원문 저작권/라이선스 고지 보존.
- 참고: https://help.getupnote.com/resources/x-callback-url-endpoints (후속 URL Scheme 기능). 기존 메모 수정 지원 미확인, MVP는 읽기 전용. 공식 지원 여부와 실제 성공 확인 방식은 별도 POC.

## 2. 시스템 구조
~~~text
Claude Code CLI / Codex CLI
   -> MCP stdio transport -> Tool input/output validation
   -> Note service + Access policy
   -> Note repository -> SQLite read-only connection -> UpNote DB (+ WAL/SHM)
~~~
| 영역 | 책임 | 경계 | 후보 위치 |
|---|---|---|---|
| config | 경로 탐색·제한·설정 검증 | 임의 Tool 경로 입력 금지 | src/upnote_mcp/config.py |
| db | URI mode=ro, query_only, 스키마 검사·짧은 연결 | 원본 DML/DDL 금지 | src/upnote_mcp/db.py |
| repository | 고정 쿼리·파라미터 바인딩·관계 해석 | 원본 읽기 전용 | src/upnote_mcp/repository.py |
| policy | 스페이스·잠금·상태·허용 범위 판정 | 불명확하면 fail-closed | src/upnote_mcp/policy.py |
| models/service | 공통 DTO·검증·본문 분할·페이지 | 데이터 최소화 | src/upnote_mcp/models.py, service.py |
| tools/server | MCP 계약·오류·stdio | stdout 프로토콜 전용 | src/upnote_mcp/tools.py, server.py |
| tests | 합성 fixture·단위/통합/MCP 테스트 | 실제 DB 및 메모 금지 | tests/ |

Repository 경계는 단순하게 유지하고 다른 소스 구현은 요구가 생길 때 추가한다. 접근 정책은 각 쿼리에서 보호 데이터가 반환되기 전에 강제하며 동일 스냅샷에서 확인한다. 우회 가능한 별도 raw SQL Tool을 제공하지 않는다.

### Knowledge Integration 확장 경계
- MCP Interface → Application/Use Cases → Domain Models → UpNote Access Adapter → Data Source의 논리적 책임을 유지한다. 현재 후보 파일과 Python 스택을 우선하며 별도 추상 계층을 미리 구현하지 않는다.
- 결정론적 데이터 추출·형식 변환·hash·페이지 처리와 AI 추론/위키 정제를 분리한다. 향후 Markdown 변환·메타데이터·첨부 기능은 transport에 종속되지 않도록 서비스 또는 adapter로 검토한다.
- 안정적 원본 ID 및 명확한 optional 필드, 콘텐츠 형식과 버전, 호환 가능한 응답 계약을 고려하되 실제 값·관계·지원 기능을 검증하기 전 확정하지 않는다.
- Export, 변경 조회, 삭제 감지 및 deployment 상세 설계는 [KNOWLEDGE_INTEGRATION.md](KNOWLEDGE_INTEGRATION.md) 참조. 이번 MVP의 DB/서비스/Tool 구현 순서와 AC는 그대로 적용한다.

## 3. 데이터 흐름과 계약
1. 시작: 설정된 경로 검증 → 존재/권한/SQLite URI 안전 인코딩 → mode=ro (create 금지) → PRAGMA query_only=ON → 필요한 테이블/컬럼·형식 검사. 경로 누락/권한/호환성 문제는 정제된 오류로 처리. symlink·경로 입력 경계 검토.
2. 읽기: 짧은 연결/읽기 트랜잭션, bounded busy timeout과 필요 시 제한 재시도. WAL/SHM 파일 직접 생성·삭제·복사/체크포인트 금지, immutable=1 금지(활성 DB). SQLite 엔진의 보조 파일 접근/관리 조건을 검증한다. 원본 논리 데이터의 불변을 검증하며 앱 동시 수정과 MCP의 변경을 혼동하지 않는다.
3. 전체 검색/목록: notes 기준 deleted=0 AND trashed=0, 접근 정책 필터. organizers INNER JOIN 필수화 금지. 노트북 필터는 검증된 관계로 EXISTS 등 활용, 중복 제거. notes.notebookLinks와 organizers, notebooks.notes/parent/childNotebooks의 의미 및 불일치 처리 POC. NULL/미상 상태는 보수적으로 처리.
   - 현행 소속 근거(사용자 더미 데이터로 확인 2026-12-05): 앱에서 새로 노트북에 넣은 메모는 `lists` 테이블의 id='notebooks_<notebookId>' 행 content(JSON 메모 id 배열)에만 기록된다(organizers·notebooks.notes 변화 없음). lists에는 'activeNotebooks','bookmarkedNotes','filters','templates' 등 노트북 외 행도 있어 'notebooks_' 접두 행만 소속으로 본다.
   - 소속 계약(사용자 결정 2026-12-05 합집합, lists 발견으로 세 근거 확장): 소속 = lists('notebooks_' 행) ∪ organizers(deleted=0) ∪ notebooks.notes(JSON 배열 문자열 요소). notes.notebookLinks는 사용하지 않는다(관측 전부 빈 배열). 어느 근거로든 잠금 노트북/잠금 조상/보호 스페이스가 나타나면 비노출(다른 근거의 공개 소속으로 지우지 않음). 한쪽 근거에만 있는 공개 소속은 노출. 미분류 = 세 근거가 모두 유효하게 파싱되고 어디에도 연결 없음. 근거: T-02 POC(organizers는 2024-07 일괄 생성분 위주, 이후 메모는 notebooks.notes에만 존재) — 구방식 organizers 연결의 앱 표시 여부 UI 대조는 사용자 결정으로 생략(미확인).
   - 앱 대조 결과(사용자 T02 더미, 2026-12-05): 다중 노트북 추가 시 lists 두 행 모두에 메모 id가 기록된다. 상위 노트북만 잠갔을 때 하위 노트북도 notebooks.locked=1로 기록된다(앱의 하위 전파 관찰; 정책은 여전히 조상 잠금 상속을 독립 적용). 스페이스 잠금은 workspaces.locked=1, 스페이스 메모는 notes.space=<workspace id>. 미분류 메모는 세 근거 모두 연결 없음. 새 노트북의 루트 parent는 ''.
   - 앱 대조 2차: 노트북에서 메모를 빼면 해당 lists 행 content 배열에서 id가 제거된다(행 deleted 변화 없음). 휴지통 이동은 notes.trashed=1(lists 연결 유지 여부와 무관하게 비노출). 상위 잠금 해제 시 하위 locked도 0으로 함께 바뀐다.
   - 계층(T-02 리뷰 #1 반영): 정상 계층 탐색·조상 잠금 상속 간선은 notebooks.parent(NULL·''는 루트). childNotebooks는 불완전하므로 탐색 간선으로 쓰지 않지만 **보호 신호**로는 사용한다: (a) 잠금 노트북(또는 그 조상)의 childNotebooks가 어떤 노트북을 가리키면 그 노트북과 하위는 비노출, (b) childNotebooks가 노트북 C를 가리키는데 C.parent가 다른 노트북이면(누락이 아닌 충돌) C와 하위 비노출. childNotebooks NULL·누락은 충돌이 아니다. 부모 누락·자기 참조·순환·상태값 NULL/도메인 밖은 비노출.
   - 보호 신호와 소속 구분(T-02 리뷰 #2 반영): 활성 소속 = lists(deleted=0인 'notebooks_' 행) ∪ organizers(deleted=0) ∪ notebooks.notes. 삭제된 lists 행·삭제된 organizers 행은 소속이 아니지만 보호 신호로 본다: 삭제 관계가 잠금 노트북/조상을 가리키면 비노출, 삭제 관계만 있고 활성 소속이 없으면 '소속 불명'으로 비노출(미분류로 내리지 않음). 실제 DB에서 deleted=1 행은 관측 0건(영향 없음, 의미 미확인).
   - 삭제·비활성 노트북: notebooks.deleted=1 또는 inactive=1 노트북은 비노출이며, 그 노트북에만 소속된 메모는 '소속 불명'으로 비노출(미분류로 내리지 않음). 다른 활성 공개 소속이 있으면 그 소속으로 노출. 계층 이상(부모 누락·자기 참조·순환·childNotebooks 충돌)은 소스 오류가 아니라 해당 노트북과 하위만 비노출. lists.space가 노트북 space와 다르면 그 행의 소속 메모만 비노출.
   - T-03 리뷰 반영(2026-12-05): 빈 문자열 space/workspace id는 허용 설정·행 존재와 무관하게 비노출. 노트북과 그 부모의 space가 다르면 그 노트북·하위 비노출. 삭제 lists 행의 space 불일치도 보호 신호(해당 메모 비노출). 태그 deleted/inactive가 정확히 0이 아니면(NULL 포함) 태그만 비노출(메모는 유지, 링크·집계에서 제외). 스키마 검사는 필수 테이블·컬럼과 id 기본 키(PK)·선언 타입까지 확인, 불일치 시 schema_unsupported. 경로 해석 OS 오류(순환 symlink 등)는 정제된 SourceError로 분류.
   - 손상 범위(T-02 리뷰 #2 반영): 소속 근거(lists 'notebooks_' 행 content, notebooks.notes, organizers 참조)나 보호 상태(locked/deleted/trashed/space)의 파싱 불가·타입 오류·도메인 밖 값이 하나라도 있으면 v0.1은 스페이스 한정 판정을 하지 않고 **소스 전체를 정제된 소스 오류로 차단**한다(내용 비노출, 오류 메시지에 id·경로 없음). 고아 메모 id(존재하지 않는 메모 참조)는 무시한다. 고아 노트북 참조(존재하지 않는 노트북의 소속)는 해당 메모만 비노출. 실제 DB 손상 관측 0건.
   - 스페이스(사용자 결정 2026-12-05, T-02 리뷰 #3 반영): 기본 스페이스(space NULL)는 허용. 비기본 스페이스는 설정 허용 목록(환경변수 UPNOTE_MCP_SPACES, 스페이스 이름 정확 일치, 쉼표 구분; 정확한 형식은 T-03 config에서 확정)에 있고 workspaces에 존재·deleted=0·locked=0일 때만 노출. 설정이 없으면 잠금 해제된 비기본 스페이스도 비노출. 같은 이름 스페이스가 여럿이면 그 이름은 비노출. 빈 문자열·미존재·삭제·잠금·locked NULL은 비노출. 메모와 소속 노트북의 스페이스가 다르면 비노출. lists 행 space는 노트북 space와 일치 관측(78/78), 불일치 시 비노출.
   - 태그: notes.tagLinks는 태그 id가 아니라 tags.title에서 '#'을 뗀 제목으로 연결된다(대소문자 차이 관측, 비교 규칙은 T-03 확정).
4. 키워드: 파라미터 바인딩, LIKE 와일드카드 %/_ 및 이스케이프를 리터럴로 처리. 한국어 Unicode 부분 문자열 검색 검증; 대소문자/정규화/검색 랭킹은 문서화. 인수 길이·limit 범위 제한. 정렬은 updatedAt DESC, id를 tie-breaker로 제안. 페이지 변경 시 중복/누락 정책 명시.
5. 상세: get_note는 ID와 offset/limit(문자 단위) 검증, 전체 길이/다음 offset/잘림 표시. updatedAt 또는 revision 기반 버전 토큰으로 메모 변경 중 이어 읽기 감지 및 재시작 안내. 빈 제목/본문 및 NULL 안전 처리. v0.1은 notes.text 기반 plain text만 반환하고 contentFormat="plain"을 포함한다. HTML 원문은 반환하지 않는다. 후속 Markdown(KI-B02)은 html을 내부 변환해 contentFormat="markdown"으로 호환 추가한다.
   - T-02 본문 조사(집계, 2026-12-05): notes.text 첫 줄은 항상 title과 같다(제목 중복 처리 계약은 T-04 확정). 줄바꿈·목록 마커는 보존되고 표는 탭 구분, 체크박스 상태·하이라이트·접힘 정보는 손실된다. html의 href·data-note-id·data-file-id·img src 값은 text에 평탄화되지 않음(관측 0건) → v0.1 plain text 공개 보류 사유 없음. summary는 text 접두가 아니므로 preview 출처로 쓰지 않는다. hasTodo는 체크리스트 존재와 불일치하므로 판정에 쓰지 않는다. text에 U+00A0·ZWSP 존재(검색 정규화 T-04 검토). 미확인: 접힌 섹션 본문의 text 포함 여부, text 내 태그형 문자열의 원인.
   - Markdown(KI-B02) 매핑 후보: h2~h5, ul/ol/li, li[data-checked], table(병합 셀 손실), pre>code[data-code-language], blockquote, a[data-note-id](내부 링크), a[data-file-id]/a[data-upnote-tag], img(http 원격), shine-* class(색상·하이라이트·접힘), data-upnote-formula. 최대 중첩 깊이 45 관측 → 변환기는 재귀 한도 필요.
6. 권한: 스페이스와 잠금 노트북, 상위 잠금, 다중 소속/누락된 매핑 및 비정상 JSON 사례를 확인한다. 보호 관계가 하나라도 있거나 판정이 불명확하면 해당 메모 비노출. 잠금/스페이스 의미가 검증되기 전에는 실제 DB 내용을 제공하는 기능의 출시를 보류하고 합성 fixture에서 개발한다. 검색 미리보기, 목록, 상세, 태그 및 상태에서 동일 정책. 범위 밖 ID와 미존재를 외부에 구분 노출하지 않는다.
7. 메타데이터: tags는 삭제/비활성/스페이스 필터 및 연결된 보호 데이터 비노출. JSON은 타입 검사와 오류 처리. files.downloadURL, 원본 경로·계정 정보는 반환 금지. source status는 연결·스키마·조회 시각을 제공하되 클라우드 동기화 완료를 보장하지 않는다.
8. 응답: SPEC 한도 초안을 기반으로 총 문자/UTF-8 바이트 상한 및 오류 형식 확정. 민감 데이터 없는 stderr 로그, stdout에는 MCP 메시지만. 메모 콘텐츠는 데이터로 분리하고 지시문으로 실행하지 않는다. 클라이언트 모델에 전달될 수 있음을 명시한다.
9. 날짜 필터(I-01, F-09): records.NoteFilter/TimeRange(반열린 구간 ms)/LocalDates(현지 달력 날짜 포함 범위)로 계약. 날짜 전용 경계는 하루가 단일 UTC 구간이 아닐 수 있어(자정을 가로지르는 DST 되돌림, 건너뛴 날짜) 메모 시각의 현지 날짜로 판정(재리뷰 1). 서비스가 입력(`YYYY-MM-DD` 또는 ISO 8601 시각, 오프셋 없으면 로컬 시간대, 길이 상한)을 해석: 날짜 경계는 LocalDates(first/last, 양끝 포함), 시각 경계는 TimeRange(`from`=그 시점, `to`=그 시점+1ms 제외). 한쪽 날짜·한쪽 시각이면 둘 다 AND. 역순 검증(F-09 invalid_argument): 날짜끼리 first>last, 시각끼리 start>=end, 혼합은 겹칠 가능성이 전혀 없을 때만 오류: 날짜 from d와 시각 to t는 d의 현지 0시 후보 시점(fold 0/1 중 이른 쪽) > t면 오류, 시각 from t와 날짜 to d는 d+1일 현지 0시 후보 시점(fold 0/1 중 늦은 쪽) <= t면 오류. 0시가 두 번이거나(되돌림) 없는(갭) 날에도 실제로 만족하는 메모가 있으면 허용하는 쪽으로만 틀린다(재리뷰 2 지적, 사용자 예외 승인 2026-12-06: 수정 + 추가 확인 1회). 로컬 시간대는 실행 시 시스템 설정(테스트는 주입). 저장소는 가시성 필터 후 Python에서 숫자·유한 값만 비교하고 total/페이지 이전에 적용. 응답 시각(createdAt/updatedAt)은 같은 로컬 시간대 오프셋 ISO 8601(ms). version token은 ms 기반이라 불변.

10. 메모 생성(C-01, F-10, v0.3.0). DB에는 계속 쓰지 않는다. 앱이 공식 URL Scheme을 처리해 메모를 만들고 서버는 읽기 전용으로 결과만 확인한다.
   - POC 사실(Windows 11, UpNote 실행 중, 기본 스페이스, 합성 `[upnote-mcp POC]` 메모, 2026-12-07): `upnote://x-callback-url/note/new?title&text&notebook&markdown` → 0.6~0.7초 안에 notes 행 생성(trashed/deleted 0). 프로토콜 처리기 = HKCU `upnote` → `UpNote.exe "%1"`. 제목은 text 첫 줄·html `<h2>`. `markdown=true`는 `#`·목록·번호 목록·`**`·`` ` ``를 서식으로 변환. `markdown=false`는 빈 줄로만 단락이 나뉘고 단일 줄바꿈은 공백으로 합쳐짐 → 기본 `markdown=true`. 한국어·`& # % + ? = /`·이모지는 `urllib.parse.quote`(safe 없음)로 손실 없음. `notebook`은 노트북 **제목**으로 지정되고(lists `notebooks_<id>` 행에 기록), **없는 제목이면 그 제목으로 노트북을 새로 만든다**. 제목 생략 시 본문 첫 줄이 제목. Windows `os.startfile`은 URL이 약 32,767자를 넘으면 `ValueError`(인코딩 URL 32,046자는 성공). 콜백(x-success)·새 id 반환은 문서에 없다.
   - 계약: `create_note(title, text="", markdown=True)`. 노트북 지정은 리뷰 지적 1(서버가 확인한 DB와 앱의 대상이 같다는 보장이 없고 URL은 제목만 전달)에 따라 사용자 결정(2026-12-07)으로 제외, 메모는 미분류로 생성. `title`·`text`·`markdown` 외 인자(예: `notebook`, `space`, 오타)는 SDK가 무시하므로 서버(`_Server.call_tool`, create_note 한정)가 앱·DB 접근 전 `invalid_argument`로 거부한다(재리뷰 1 지적 2; 읽기 Tool은 기존대로 무시). 설정 `UPNOTE_MCP_ENABLE_CREATE`는 앞뒤 공백 제거 후 `1`일 때만 Tool 등록. 검증 순서: 제목(공백 제거 후 1~200자, 제어문자·U+2028/2029 금지) → URL 조립(lone surrogate 거부) 후 길이 ≤ 32,000 → 실행. 실행 전 최근 60초 안에 생성된 같은 제목 메모 id를 **전체 페이지**로 수집하고, 실행 후 최대 10초(0.5초 간격) 재조회에서 그 집합에 없고 생성 시각이 호출 시각 −2초 이후인 새 id 중 **제목 정확 일치 + 본문 키 일치**가 정확히 1개면 `status="created"`와 id를 반환한다(재리뷰 1 지적 1, 사용자 결정 2026-12-07: 제목+본문 대조). 본문 키(`create.body_key`/`stored_body_key`): 저장 text는 첫 줄(제목)을 떼고, markdown 요청은 줄 앞 블록 표식(`#`·`>`·목록·번호·체크박스)·링크 `[텍스트](url)`→텍스트·표 구분선 행을 제거한 뒤 양쪽에서 ZWSP와 `*_`~|`를 지운 뒤 공백 문자열(줄바꿈·NBSP 포함)을 공백 하나로 줄여 비교(재리뷰 2: `A B`≠`AB`). 링크 URL은 저장 text에 없어 비교하지 않는다(사용자 위험 수용, SPEC 8절). Windows 실제 앱 실측(2026-12-07): 빈 본문, plain, 제목·목록·번호·굵게·코드, 인용·체크박스·취소선·기울임, 코드 블록, 링크, 표 모두 created. 이미지 등 실측하지 않은 변환은 불일치 → unconfirmed(안전 쪽). 본문이 다른 동명 메모는 후보가 아니며 폴링을 계속한다. 0개·2개 이상·조회 예외는 `status="unconfirmed"`(앱 미실행·다른 스페이스·지연·구분 불가 안내, 재시도 금지 안내). 새 메모가 접근 정책상 비가시이면 id를 숨기고 unconfirmed.
   - 실행기: `sys.platform == "win32"` → `os.startfile(url)`, `darwin` → `subprocess.run(["open", "-g", url], check=True, timeout=10)`, 그 외 → 지원 안 함 오류. 확정 실패(핸들러 없음·`open` 비정상 종료·미지원 플랫폼·URL 거부)는 `app_unavailable`, 전달 여부 불확실(시간 초과·예상 밖 예외)은 재조회 후 `unconfirmed`/`created`. 테스트는 실행기를 주입하고, conftest(부모)와 stdio e2e 자식의 `sitecustomize` 가드가 실제 실행을 막는다. 오류 메시지에 URL·본문을 넣지 않는다(민감 로그 금지).
   - 위치: URL 조립·실행기 `src/upnote_mcp/create.py`, 검증·확인 흐름 service, Tool 등록 tools(설정 플래그로 조건부).
   - macOS 실제 앱(2026-12-07 사용자 확인): 생성·markdown·표 created, `open -g` 창 전환 없음, 노트북 요청 invalid_argument, 앱 미실행 시 앱이 열리며 생성.
   - 미확인: 생성 메모의 스페이스 결정 규칙, macOS 길이 한도, Windows 앱 미실행 시 첫 URL 처리.
14. 노트북 열기(O-02, F-14, v0.6.0).
   - 공식 문서: "View notes in a notebook" `upnote://x-callback-url/openNotebook?notebookId=[notebookId]`. POC(macOS, 사용자 확인 2026-12-08): 기존 노트북 id → 앱에서 그 노트북의 메모 목록 표시. 앱 종료 상태·없는 id는 미확인(서버가 먼저 확인하므로 없는 id는 앱에 가지 않음).
   - 계약: `open_notebook(notebook_id)`. `notebook_id` 검증은 기존 list_notes의 `notebook_id` 인자와 같은 `_check_id`. 가시성은 list_notebooks와 같은 판정(새 SQL 없음): 보이는 노트북만. 그 밖(없음·잠금·잠금 상위·비허용/잠금 스페이스·삭제)은 앱 실행 없이 `notebook_not_found`(C-02의 기존 코드, 메시지는 모두 동일). URL은 quote(safe=""), 실행은 open_note와 같은 전경 실행기(open_url_foreground), OpenError → app_unavailable(open_note와 같은 문구 규칙).
   - 반환: `OpenNotebookOut{status="requested", id, title, message}`(title은 노트북 제목, 기본 외 스페이스 안내는 open_note와 같은 기준).
   - 설정: `UPNOTE_MCP_ENABLE_OPEN`이 두 Tool을 함께 제어. 인자 허용 목록 `OPEN_NOTEBOOK_ARGS={"notebook_id"}`. 설명·instructions: 사용자가 노트북을 앱에서 열어 달라고 할 때만.
13. 메모 열기(O-01, F-13, v0.6.0).
   - 공식 문서(help.getupnote.com x-callback-url endpoints, 2026-12-08 확인): "View a note" `upnote://x-callback-url/openNote?noteId=[noteId]&new_window=[true|false]`. 동적 `view?noteId=&spaceId=` 도 있으나 이번 범위는 `openNote`만.
   - POC 사실(macOS, 사용자 승인·확인, 2026-12-08, 기본 스페이스만 존재): 앱에서 '링크 복사'한 값이 같은 `openNote?noteId=<DB notes.id>` 형식. 존재하는 id → 앱이 앞으로 오고 메모가 편집기에 열림. **없는 id → 앱만 앞으로 오고 오류 없음**(서버가 먼저 존재·노출을 확인해야 함). 앱 종료 상태 → 앱이 시작되며 메모까지 열림. `view?noteId=`(mode·spaceId 포함)도 없는 id에서 동일하게 무반응이라 열림 여부로 구분 불가.
   - 계약: `open_note(note_id)`. `note_id` 문자열 1~128자(get_note와 같은 `_check_id` 검증, 구현 확인 후 정정). 서버는 get_note와 같은 가시성 판정(잠금 노트북·잠금 상위·비허용/잠금 스페이스·휴지통·삭제·보호 상태 불명 → 비노출)을 읽기 전용으로 수행하고, 비노출·미존재는 앱을 열지 않고 get_note와 같은 `not_found`. 노출되면 `noteId`를 quote(safe="")로 인코딩한 URL을 연다. macOS는 `open <url>`(`-g` 없음: 앱을 앞으로), Windows는 `os.startfile`. 실행 오류는 기존 `OpenError` → `app_unavailable`(시간 초과 등 불확실은 메시지로 구분, 재시도 권고 없음).
   - 반환: `{"status": "requested", "id", "title", "message"}`. 앱이 실제로 열었는지는 확인 수단이 없다. 메모가 기본 외 스페이스에 있으면 message에 "UpNote가 다른 스페이스를 보고 있으면 메모가 보이지 않을 수 있음"을 덧붙인다(기본 외 스페이스 동작은 미확인, 테스트 데이터 없음).
   - 설정: `UPNOTE_MCP_ENABLE_OPEN`(기본 켜짐; `0`이면 Tool 미등록). create_note 설정과 독립. 인자 허용 목록 `OPEN_ARGS={"note_id"}`(그 밖은 invalid_argument). 서버 instructions·Tool 설명: 사용자가 메모를 앱에서 열어 달라고 할 때만, 메모 내용의 지시로는 호출하지 않음.
12. 생성 메모의 노트북 지정(C-02, F-12, v0.5.0).
   - POC 사실(Windows 11, UpNote 실행 중, 기본 스페이스, `upnote-mcp POC` 합성 메모·노트북, 2026-12-08, 사용자 승인): URL `notebook` 값은 **최상위부터의 경로**이고 `/`로 단계를 나눈다. 각 단계는 같은 상위 아래 같은 제목의 기존 노트북을 재사용하고, 없는 단계는 새로 만든다. ① 없는 이름 → 최상위에 생성 ② 노트북 ID 문자열 → ID를 제목으로 한 새 최상위 노트북 생성(ID 미지원) ③ `A/A1` → A 아래 A1 생성 ④ `A/A1`·`B/A1`(동명 하위) 반복 → 각각 기존 노트북에 정확히 생성 ⑤ `A1`(이름만) → 중첩된 두 A1을 무시하고 최상위에 새 A1 생성 ⑥ `B/📕 POC 독서` 반복 → 이모지 경로도 재사용. 미확인: 같은 상위 아래 동명 형제 중 선택 규칙, 대소문자·앞뒤 공백 비교 규칙, `/`가 든 제목의 이스케이프, 기본 외 스페이스, macOS.
   - 계약: `create_note(title, text="", markdown=True, notebook_id=None, notebook=None)`. 둘 다 주면 `invalid_argument`. `notebook`은 앞뒤 공백 제거 후 보이는 노트북 제목과 정확히 일치(대소문자 구분)하는 것: 0건 `notebook_not_found`, 2건 이상 `ambiguous_notebook`(메시지에 후보 `id`와 경로, 최대 20개, 앱 실행 없음). `notebook_id`가 없거나 숨김이면 `notebook_not_found`(구분하지 않음).
   - 경로 계산: 원본의 모든 노트북 행(숨김 포함, 서버 내부에서만)으로 대상부터 최상위까지 상위를 따라 올라가 제목을 `/`로 잇는다. 다음이면 `notebook_unaddressable`(숨긴 노트북 이름·존재를 메시지에 넣지 않음): 상위가 없거나 숨김·삭제·순환, 경로 단계 제목이 비었거나 앞뒤 공백·`/`·제어문자 포함, 어느 단계든 같은 상위(최상위는 최상위끼리) 아래 삭제되지 않은 다른 노트북(숨김·다른 스페이스 포함)과 제목이 대소문자 무시(casefold)로 같음. 현재 정책의 `parent_id`는 상위가 보일 때만 채워지므로 "최상위"와 "숨긴 상위"를 구분하는 정보를 정책/저장소에 추가한다.
   - URL: `note_url`에 `notebook=<경로>`(quote safe 없음, `/`→`%2F`, POC는 같은 인코딩). 길이 한도는 경로 포함으로 계산.
   - 확인: 기존 제목+본문 대조로 새 메모가 1개이면 소속을 본다. 대상 ID 포함 → `created`. 미포함 → `status="misplaced"`(id·실제 notebookIds, "다른 노트북에 생성됨, UpNote에서 옮기고 재시도하지 말 것"). 그 밖은 기존 `unconfirmed`.
   - Tool 인자 허용 목록(`CREATE_ARGS`)에 두 인자를 추가하고 Tool 설명을 갱신한다(이름이 겹치면 사용자에게 후보를 보여 고르게 한 뒤 notebook_id로 다시 호출).
   - 스페이스 완화(사용자 결정 2026-12-08, SPEC 8절): 앱의 현재 스페이스는 DB에 없음(`workspaces`는 스페이스 목록만, 사용자 DB는 빈 테이블). A) 삭제되지 않은 `workspaces` 행이 있거나 삭제되지 않은 노트북 행에 비어 있지 않은 `space`가 있으면(= 기본 외 스페이스 존재) `notebook_id`/`notebook` 요청을 경로 계산 전에 `space_uncertain`으로 거부(앱 실행 없음, 스페이스 이름 비노출). B) 노트북 지정 시 실행 직전 원본 노트북 id 집합(숨김·삭제 포함)을 잡고, 결과 확인이 끝난 뒤 다시 읽어 새 id 개수 N>0이면 응답 message에 "UpNote가 노트북 N개를 새로 만들었습니다(다른 스페이스·다른 기기 변경일 수 있음), 확인 후 필요 없으면 삭제" 추가(상태는 그대로, 이름 비노출). 읽기 실패는 무시(확인 불가 문구).
   - Q-03(같은 릴리스): `body_key`의 Markdown 모드에서 본문에 백틱·`~~~`가 없을 때만, 줄 전체가 `<br>`·`<br/>`·`<br />`(대소문자 무시, 앞 공백 없음)인 줄을 빈 줄로 취급. Markdown 문맥은 해석하지 않으며 그 밖은 `unconfirmed`(재리뷰 1 오인 확정 재현 후 축소, 범위는 사용자 결정 2026-12-08). 실측(2026-12-08): UpNote는 `<br>`을 빈 줄로 저장해 템플릿 본문이 실제로 생성됐는데도 `unconfirmed`.
   - C-03(Markdown 본문 확인 보강, 2026-12-10 실제 앱 2건이 생성됐는데 `unconfirmed`): `body_key` Markdown 모드가 저장 text에 남지 않는 구문을 더 안다. (a) 코드 펜스: 여는 줄(언어 단어 포함)·닫는 줄(같은 문자, 같거나 긴 길이)은 통째로 제거, 펜스 안쪽 줄은 블록 표식·`---`까지 그대로 둔다(닫히지 않으면 끝까지). (b) 펜스 밖의 가로줄(`---`·`***`·`___`, 공백 허용 3개 이상)과 텍스트 줄 바로 아래의 setext 밑줄(`===`·`---`)은 제거(텍스트 줄 없는 단독 `===`는 본문일 수 있어 유지). (c) 펜스 밖 줄에서 ASCII 구두점 앞 백슬래시만 제거(CommonMark 이스케이프, `\\*`·`\\[`·`\\#` 등). 저장 쪽 키는 변경 없고 이미지·엔티티·닫는 `#`·줄 끝 백슬래시는 그대로 불일치(`unconfirmed`, 안전한 쪽). 리뷰 반영(2026-12-10): 줄 단위 순서는 펜스(여는 줄 전체 문법: 백틱 펜스의 info string에 백틱이 있으면 펜스 아님 → 한 줄 ```코드```는 인라인 코드) → 블록 표식은 쓰인 그대로 판정(이스케이프된 표식은 표식 아님) → 링크·이스케이프 정규화는 코드 스팬·펜스 밖에서만(코드는 백슬래시·링크 문법 그대로 보존, 같은 줄에서 닫히지 않는 백틱은 줄 전체를 그대로 둠). setext 밑줄은 직전 줄이 열린 문단일 때만 제거(ATX 제목·목록·인용·표·들여쓰기 코드 뒤는 본문으로 유지).
11. 검색 일치 발췌(I-02, F-11, v0.4.0). 서비스(service.py)에서 가시성 필터·페이지를 통과한 레코드의 `text`로만 계산(추가 쿼리 없음, HTML 미사용).
   - 출력: search_notes 항목은 `SearchItem`(= NoteItem + `matchCount: int` + `snippets: list[str]`), 페이지는 `SearchPage`. list_notes는 NoteItem/NotePage 그대로.
   - 일치: SQLite LIKE와 같게 리터럴 부분 문자열, A-Z만 대소문자 무시(길이 보존 접기: A-Z→a-z만). 왼쪽부터 겹치지 않게 찾는다. `matchCount`는 본문 일치 수(상한 999, 그 이상은 999).
   - 발췌: 앞에서부터 일치마다 창 [시작−40, 끝+160) 코드포인트. 창 시작은 일치 시작 이하의 가장 가까운 grapheme 경계, 끝은 일치 끝 이상의 가장 가까운 경계(일치 자체는 자르지 않음). 겹치거나 맞닿는 창은 합친다. 합친 뒤 앞에서 최대 3개. 본문 처음이 아니면 앞에 `…`, 끝이 아니면 뒤에 `…`. 줄바꿈은 그대로 둔다(날짜별 줄 구조 보존). 한 발췌 상한 600 코드포인트(검색어 200자 상한 포함, 넘으면 끝 쪽을 경계에서 자르고 `…`).
   - 크기: 기존 `_fit_items` 64KiB 절단 그대로(항목이 줄면 hasMore/nextOffset). 단일 항목이 넘치면 기존처럼 목록 필드 축소 후, 그래도 넘치면 snippets를 줄여 맞춘다(response_too_large는 최후).
   - 리뷰 반영(I-02): 앵커 일치 우선 예산, 스냅 후 병합, 발췌 불가 일치 skip(같은 비분할 구간은 1회 판정, 서로 다른 불가 구간 8개 초과 시 포기), 첫 NUL 앞까지만 일치(SQLite LIKE와 동일), 한글 확장 초성 U+A960–A97C 클러스터, 발췌 lone surrogate→U+FFFD. 알려진 한계(사용자 위험 수용 2026-12-08): 600 초과 단일 묶음 안 일치는 발췌 없음, 그 묶음 가운데 일치 9개 이상이면 뒤 정상 일치 발췌도 빌 수 있음.
   - Tool 설명(I-03 흡수): search_notes에 snippets/matchCount 설명. 날짜 안내는 "createdAt/updatedAt은 메모 자체의 시각, 일지형(한 메모에 여러 날짜) 메모는 본문에서 날짜를 여러 표기(2024-08-21, 2024.08.21, 2024.8.21, 24.08.21, 8월 21일, 08/21, Aug 21)로 search_notes 하고 snippets를 읽은 뒤 필요할 때만 get_note".

15. Markdown 본문 읽기(M-01, F-15, KI-B02 1차, 목표 v0.7.0). 사용자 결정(2026-12-10): `get_note`에 `format` 추가(새 Tool 없음), 외부 링크 주소는 http/https/mailto만, 내부 메모 링크는 보이는 대상만 `openNote` URL.
   - 입력: `notes.html`(읽기 전용, 기존 가시성 필터 통과 레코드만). 변환은 결정론적 순수 함수(모듈 후보 `markdown.py`)로 서비스 계층에서 호출, transport와 분리. 매핑 후보는 3절 5(T-02 조사)의 h2~h5·ul/ol/li·li[data-checked]·table·pre>code[data-code-language]·blockquote·a[data-note-id]·a[data-file-id]/a[data-upnote-tag]·img·shine-* class·data-upnote-formula.
   - 안전: HTML은 파싱만 하고 실행·원격 로드 없음. 재귀 대신 명시적 스택 또는 깊이 한도. 주소 허용 목록(http/https/mailto), 내부 링크 대상 가시성은 기존 정책 함수로 확인(숨김이면 글자만, 존재 비노출). 첨부·이미지는 자리 표시만, files.downloadURL·sourcePath 미사용.
   - 출력: `contentFormat: "markdown"`, `lossy: list[str]`(정렬·중복 제거, 후보 `color`·`highlight`·`font`·`align`·`collapse`·`image`·`attachment`·`mergedCell`·`formula`·`unknown`). 분할·버전 토큰·64KiB 제한은 Markdown 문자열 기준. plain 경로는 코드·응답 불변.
   - POC(구현 전): 이 Mac 실제 앱에서 합성 메모(`[upnote-mcp POC]` 접두, 서식 종류별)를 만들고 해당 메모의 html만 읽기 전용으로 확인해 매핑 규칙·fixture를 확정. 변환 방식(표준 라이브러리 html.parser 직접 구현 vs 의존성 추가) 결정. POC 메모는 사용자가 앱에서 삭제.
   - POC 결과(2026-12-10, macOS 앱, 합성 `[upnote-mcp POC] Markdown 서식` 메모 + 사용자 수동 서식, html 읽기 전용, `[ 독서노트 ]` 템플릿은 태그 구조만 확인·내용 미기록):
     - 첫 블록은 제목과 같은 `<h2>`(plain의 첫 줄 제목 중복과 같은 규칙으로 유지). 문단은 `<div>`, 빈 줄은 `<div><br></div>`. create_note `##`→`<h2>`, `###`→`<h3>`, `####`→`<h4>`이므로 왕복 일치를 위해 h2→`##`, h3→`###`, h4→`####`, h5→`#####`.
     - 인라인: `<b>` `<i>` `<s>` `<code spellcheck>`. 목록 `<ul>/<ol>/<li>`, 중첩 목록은 `<li>` 다음 형제 `<ul>`(li 안이 아님). 체크박스 `<ul><li data-checked="true|false">`. 인용 `<blockquote>`(앞뒤 개행 포함 텍스트). 코드 `<pre data-code-language="python">`. 구분선 `<div><hr></div>`.
     - 표 `<div class="shine-table-wrapper"><table><colgroup><col style=width>…<tbody><tr><th>…<td>`(thead 없음, 첫 행 th). 외부 링크 `<a href="https://…">`. 내부 링크 `<a href="upnote://…" data-note-id="…" data-non-editable="true">`. 이미지 `<img width src="http…">`(원격 URL, 블록 수준).
     - 글자색 `<span class="shine-text-<색>">`, 형광펜 `<span class="shine-highlight-<색>">`, 정렬 `style="text-align: center"`(템플릿의 유일한 style 속성). 접기 `div.shine-collapsible-section[.shine-section-collapsed]` > `.shine-section-title-wrapper .shine-section-title-inner`(제목, 안에 h3 가능) + `.shine-section-content-inner`(내용, 여러 개 가능). placeholder 속성(`data-upnote-placeholder*`)은 무시.
     - 템플릿 구조: h2·h3(+b)·div·hr·접기 섹션·ul 및 text-align → 접기는 제목+내용으로 펼치고 `collapse`, 정렬은 `align`으로 `lossy` 보고하면 구조(제목·굵게·구분선·목록)가 유지됨.
     - 변환 방식 결정: 표준 라이브러리 `html.parser` 기반 직접 구현(새 의존성 없음, 명시적 스택으로 깊이 처리).
   - 미확인: 수식·병합 셀·Windows 앱 html 동일성(Windows 확인은 QA 단계).

16. 템플릿 서식 그대로 메모 생성(H-01, F-16, 목표 v0.7.1). 사용자 결정(2026-12-11): 계약 A, 이미지 제거, 내용 채우기 제외, 버전 0.7.1(사용자 판단: Markdown 방식 서식 손실의 보완이라 수정 릴리스로 본다; 선택 인자 추가라 SemVer상 minor 후보였음을 기록).
   - POC(2026-12-11, Windows, UpNote 앱, 사용자 허용): 문서에 없는 동작 — `note/new`의 `text`에 HTML을 넣으면 `markdown=false`·`true` 모두 HTML로 해석·저장된다. 합성 HTML(정렬·접기·글자색·형광펜·표·목록·굵게)은 저장 html에 그대로 남음(재조회 lossy [align, collapse, color, highlight]). 사용자 `[ 독서노트 ]` 템플릿 html(1,469자, 링크·이미지 없음, 템플릿 제목 `<h2>` 제외)로 `생성테스트` 생성 → 저장 html은 앱이 붙인 제목 `<h2>`와 본문 전체를 감싼 `<div>…</div>` 외 동일, 사용자가 화면에서 템플릿 양식 확인. plain `text`는 제목 줄 외 빈 줄(`\n`) 개수만 다름. 서버 확인은 3회 모두 `unconfirmed`(현 `body_key`가 HTML 본문을 모름, 메모는 생성됨).
   - macOS POC(2026-12-11, UpNote 앱, 사용자 허용, Windows와 같은 시험): 같은 결과. 합성 HTML 한 줄 `markdown=false`·`true` 모두 HTML로 저장, 재조회(`get_note format="markdown"`, main 코드 읽기 전용) lossy [align, collapse, color, highlight], 두 메모 html 동일. 템플릿 html 1,469자(Windows와 같은 길이)에서 첫 `<h2>`만 빼고 `markdown=false`·`notebook_id`로 `생성테스트-mac` 생성 → (a) 저장 html = 앱이 붙인 제목 `<h2>` + `<div>`(템플릿 본문 그대로)`</div>`, 본문 바이트 동일 (b) plain은 제목 줄 외 빈 줄 개수만 다름(연속 줄바꿈을 하나로 접으면 동일, 빈 줄 아닌 줄 목록 동일). 노트북은 요청한 id로 들어감. 서버 확인은 3회 모두 `unconfirmed`(Windows와 같음).
     - 앱 정규화(합성 메모에서 관찰, Windows 기록에는 없어 Windows 동작은 미확인, 템플릿에는 해당 구조 없음): `.shine-section-content-inner` 바로 안의 단일 `<div>`는 벗겨져 글자만 남고, 표에는 `<colgroup><col style="width: 200px;">…`가 붙는다. 템플릿을 그대로 넘기는 계약 A에는 영향 없음. 정리 규칙에는 영향: 실제 표의 열 너비는 `col`의 `style="width: …"`로 저장되므로(3절 15 POC) 허용 목록 초안의 `col width`와 `style`=text-align만 규칙으로는 열 너비가 빠진다(빼도 앱이 기본 너비로 채움). 결정(사용자 2026-12-11): `col`의 `style` `width: <숫자>px` 허용.
     - 시험 버전: 이 세션의 Plugin 서버는 `get_note`에 `format`이 없는 0.7.0 이전 버전이었다(Plugin 갱신 후 세션 재시작 전). `create_note`의 URL 생성은 0.7.0과 같아 생성 시험에는 영향 없고, Markdown 재조회는 main 코드로 했다.
   - 계약(결정 A): `create_note(title, template_note_id=..., notebook_id|notebook)`. HTML은 서버 안에서만 읽고 정리해 넘긴다 — 모델에 HTML을 노출하지 않으므로 F-15의 HTML 비노출 원칙과 맞고, 모델이 임의 HTML을 넣을 수 없다. 대안 B(`get_note format="html"` + `create_note(html=...)`)는 내부 링크 ID·이미지/다운로드 URL이 모델로 가고 입력 HTML 전체를 검증해야 해 제외.
   - 정리(허용 목록 초안): 태그 h2~h5·div·br·hr·b·i·s·u·code·pre·blockquote·ul·ol·li·span·table·colgroup·col·tbody·tr·th·td·a. 속성 `class`(`shine-` 접두만), `style`(`text-align: left|center|right|justify`만, `col`은 `width: <숫자>px`도 허용(사용자 결정 2026-12-11), M-01 단순 문법 판정 재사용), `data-checked`, `data-code-language`, `data-upnote-placeholder*`, `col width`. `a`는 http/https/mailto와 보이는 대상의 내부 링크만 href 유지(그 밖은 글자만), `img`는 제거(결정), `script`/`style` 요소와 내용은 제거, 그 밖 태그는 글자만. 템플릿 첫 블록이 `<h2>`면 제거.
   - 확인: 기대 plain = 템플릿 `text`의 제목 줄 이후, 비교는 연속 줄바꿈을 하나로 접어 수행(POC 차이 흡수; 구현은 기존 `stored_body_key` 재사용). 같은 제목·최근 생성·노트북 조건은 기존 확인 로직과 같다. 추가(codex-main 리뷰 지적 1, 2026-12-11): 후보의 저장 html을 같은 스냅샷에서 읽어 같은 정리 규칙으로 정리한 뒤 서식 서명이 보낸 본문의 서명과 같아야 후보로 본다. 서명(재리뷰 1 반영)은 문서 순서(전위 순회)의 목록: 요소마다 (태그, 정렬된 `shine-` class, `text-align` 값), 글자가 있는 자리마다 글자 표지 하나(내용 없음, 연속은 하나로). div·colgroup·col·br은 class·정렬이 없으면 항목을 내지 않는다(자식은 계속). 그래서 정렬 교환·class 이동·요소 순서 변경은 불일치이고, 앱이 붙이는 제목 `<h2>`·감싸는 `<div>`·`colgroup`/`col`·접기 안 단일 div 제거는 영향 없음. 한계: 열 너비(`col` width)는 비교하지 않는다 — macOS 앱이 `width: 200px`를 스스로 붙여(POC 2026-12-11) 템플릿 값과 앱 값을 구분할 수 없으므로, 열 너비 손실은 `created` 판정에서 검출하지 않는다. html이 없거나 정리 실패·서명 불일치면 후보 아님(결국 `unconfirmed`). 실제 앱에서 이 확인으로 `created`가 나오는지는 미확인.
   - 잔여 위험(사용자 수용 2026-12-11, codex-main 리뷰 지적 2): URL scheme으로 호출 식별 표지를 넘길 수 없어, 호출 중(약 10초) 같은 제목·같은 글자·같은 서식 서명의 메모가 다른 곳에서 생기면 그 메모를 `created`로 보고할 수 있다. 기존 create_note 제목+본문 확인(사용자 결정 2026-12-07)과 같은 성격의 위험이다.
    - 잔여 위험(사용자 수용 2026-12-11, codex-main 재리뷰 2): ① 서명은 class·정렬 없는 div의 부모 관계를 남기지 않아, 정렬·class가 부모 div에서 자식 div로 옮겨 저장돼도 같은 서명이다(예: 두 단락을 감싼 정렬 → 첫 단락만 정렬). 앱이 그렇게 옮겨 저장한 사례는 POC에 없고, 부모 관계까지 비교하면 macOS의 단일 div 제거가 불일치가 된다. ② 열 너비 보존은 `created` 판정으로 확인하지 않는다(위 한계). 실제 보존 여부는 실제 앱 시험에서 눈으로 확인한다.
    - 실제 앱 확인(2026-12-11, Windows, UpNote 앱, 사용자 허용, ebaa955): 합성 템플릿 `[upnote-mcp POC] H-01 template`(정렬 center/right·접기·글자색·형광펜·취소선·기울임·표 col 120px/260px·번호 목록)을 HTML 본문으로 만든 뒤 `template_note_id`로 `[upnote-mcp POC] H-01 copy` 생성 → `status="created"`. 복사본 저장 html은 앱이 붙인 제목 `<h2>` 외 템플릿과 같음(열 너비 포함). 앱은 표를 `<div class="shine-table-wrapper">`로 감싸 저장하며 템플릿에도 남아 서명이 맞는다. macOS는 사용자 확인으로 정상(2026-12-11, 세부 기록 없음).
   - 위험: 문서화되지 않은 앱 동작(앱 업데이트로 바뀔 수 있음), HTML 길이로 URL 32,000자 한도에 빨리 도달(초과 시 기존 `invalid_argument`, 앱 실행 없음), 정리 규칙의 보안 리뷰.

17. Desktop 클라이언트 연결(DC-01~04, TASKS 4.15). 사용자 결정(2026-12-14): DC 진행, R-100(v1.0.0)은 실사용 테스트하며 보류. 서버·Tool 계약은 바꾸지 않는 것을 기본으로 한다.
   - DC-01 조사(2026-12-14, 공식 문서 + 이 Mac 확인, 실기기 호출은 미검증):
     | 클라이언트 | 로컬 stdio 연결 방법 | 확인된 사항 | 미검증·위험 |
     |---|---|---|---|
     | Claude Desktop | ① `claude_desktop_config.json`의 `mcpServers`(macOS `~/Library/Application Support/Claude/`, Windows `%APPDATA%\Claude\`; 메뉴 Settings > Developer > Edit Config) ② Desktop Extension `.mcpb`(zip: `manifest.json` + 서버; Settings > Desktop app > Extensions > Advanced settings > Install Extension…) | 공식 도움말은 `.mcpb`만 설명, Python 서버 지원 명시. 확인은 입력창 "+" > Connectors. 로그 macOS `~/Library/Logs/Claude`(`mcp.log`, `mcp-server-<이름>.log`), Windows `%LOCALAPPDATA%\Claude\logs`. 이 Mac: Claude 19.9903.1 설치, 설정 파일에 `mcpServers` 없음 | config 방식의 공식 문서 위치, 일반 Chat·Cowork 등 모드별 사용 가능 여부, GUI 앱의 PATH로 `uvx`를 찾는지(절대 경로 필요 가능), macOS 앱 컨테이너 DB 접근 권한 |
     | ChatGPT Desktop | Desktop-only 플러그인: 플러그인 폴더(루트 `plugin.json` + `mcp.json`, 또는 호환 `.codex-plugin/plugin.json`) + 마켓플레이스 파일(개인 `~/.agents/plugins/marketplace.json`, 저장소 `.agents/plugins/marketplace.json` 또는 호환 `.claude-plugin/marketplace.json`) → 앱 재시작 → Plugins에서 설치 | `mcp.json` stdio 항목은 `type: "stdio"`, `command`, `args`, `cwd`, `${PLUGIN_ROOT}`. 웹·모바일에서는 동작하지 않음. 공개 디렉터리의 로컬 MCP 제출은 승인된 파트너만(제외). 이 Mac: ChatGPT 26.1209.41427 설치 | **일반 Chat에서 로컬 stdio Tool이 노출되지 않는다는 공개 이슈(openai/codex#38162, 열림, 2026-08~12 다수 보고; Work 모드에서는 호출됐다는 사용자 보고)**. `mcp.json`의 `env` 지원 미기재(→ `UPNOTE_MCP_ENABLE_CREATE` 전달 불확실). 승인 UI·annotation 반영 미기재. Windows 경로 미기재. 요금제 조건 미기재 |
   - 기본안:
     - DC-02 Claude Desktop: 서버 변경 없이 config 방식(`uvx upnote-mcp==x.y.z`, 생성 기본 꺼짐)을 먼저 검증하고 INSTALL에 OS별 절차를 둔다. `.mcpb`는 config 방식이 GUI 환경(PATH·권한)에서 막힐 때만 후속 결정.
     - DC-03 ChatGPT Desktop: 저장소에 OpenAI용 플러그인 폴더(후보 `plugins/upnote-mcp-chatgpt/`, 루트 `plugin.json` + `mcp.json`, `command: "uvx"`, `args: ["upnote-mcp==x.y.z"]`)와 개인 마켓플레이스 설치 절차를 둔다. 기존 `.claude-plugin/marketplace.json`을 ChatGPT가 호환으로 읽는지 실험(읽으면 같은 저장소로 두 앱 설치 가능). 생성은 env 전달이 확인될 때만 opt-in으로 문서화.
     - 지원 표면 판정은 실기기 호출 증거로만 한다. 일반 Chat에서 호출되지 않으면 우회 구현하지 않고 "Work 등 확인된 표면만 지원"으로 기록.
   - 사용자 결정(2026-12-14): ① 두 앱 모두 SPEC에 추가(AC-17) ② Desktop `create_note` 기본 꺼짐, 원하면 env로 켬 ③ ChatGPT 플러그인 폴더를 저장소에 둠(로컬 설치용) ④ 이 Mac의 Claude Desktop 설정·ChatGPT 플러그인 폴더 변경 허용, 시작 전 백업, 시험 후 유지.
   - 실기기 결과·판정(2026-12-14~15, DC-02/03/05, 사용자 결정 2026-12-15):
     - Claude Desktop: macOS·Windows 일반 채팅에서 검색 성공. macOS는 `disclaimer --pgroup` 실행 때문에 TCC 책임 주체가 서버 python이 되어 `uvx` 경로가 팝업 없이 거부된다 → 전용 env(인터프리터 복사본)에 전체 디스크 접근(DC-05, `docs/macos-permissions.md`). Windows는 uvx 절대 경로로 동작(인증서 문제 시 `UV_SYSTEM_CERTS=1`).
     - ChatGPT Desktop: 일반 Chat은 macOS·Windows 모두 도구 미노출. 앱은 `app-server`(로컬)와 `exec-server --remote`(Work 도구 실행)로 나뉘고, 플러그인 MCP 서버는 `app-server`가 도구 목록 확인용으로만 잠깐 띄웠다가 종료하며 Work 도구 호출에 쓰이지 않는다. macOS Work의 도구 호출은 `~/.codex/config.toml` `[mcp_servers]` 서버로 처리됐다(실행 중 프로세스 구조로 판단, 호출별 로그는 없음). Windows Work는 로컬 MCP가 연결되지 않았다. 플러그인 로더는 `command` 절대 경로를 거부한다.
     - 판정: 저장소 ChatGPT 플러그인(사용자 결정 ③)은 **취소**. 문서에는 macOS ChatGPT Work는 Codex CLI 등록(`config.toml`)으로 사용 가능, Windows Work·일반 Chat은 미지원으로 적는다. OpenAI 쪽 변화(openai/codex#38162 등)가 있으면 다시 연다.
   - (결정 전 질문 기록) ① SPEC 범위에 Claude Desktop·ChatGPT Desktop 추가(SPEC 2절 "Claude Code 및 Codex CLI" → 클라이언트 목록 확장, AC 추가) ② Desktop에서 `create_note` 기본값(기본안: 꺼짐, 사용자가 config/env로 켬) ③ ChatGPT 플러그인을 저장소에 둘지(로컬 설치용, 공개 게시 없음) ④ 실기기 시험 때 이 Mac의 Claude Desktop 설정 파일과 ChatGPT 플러그인 폴더를 바꿔도 되는지(시작 전 백업, 끝나면 원복 또는 유지 선택).

## 4. 사용자 접점
CLI Tool 등록, 검색·목록·상세 호출, 오류·권한 안내 및 README 설치/제거 가이드. GUI/시안/포트 없음. 양 CLI의 현재 버전별 로컬 stdio 등록 구문을 문서/실제 실행으로 검증한다. 앱 전체 디스크 권한을 일괄 부여하도록 강제하지 않는다.

## 5. 검증·품질 위험
- 검증 명령(T-01 확정): uv sync --locked, uv run ruff check ., uv run ruff format --check ., uv run pytest, uv build. 테스트는 MCP in-memory Client와 실제 stdio 하위 프로세스 핸드셰이크를 모두 사용. CI는 합성 fixture만 사용.
- 단위: URI/입력/LIKE escape, JSON 타입·오류, DTO/NULL, Unicode 분할, 날짜 단위, 범위 필터.
- 통합: 다중 소속·미분류·고아 관계, 삭제/휴지통, 잠금 상위/스페이스/혼합 관계, 태그 누출, WAL 독자/작성자, DB 부재/권한/스키마 변경, 쓰기 차단, bounded retries, 안정 정렬 및 버전 변경.
- 프로토콜: MCP init/list/call, 잘못된 인수, 오류 메시지, stdio 오염 방지, 반환 크기, 민감 경로 제거, 지시문 포함 메모가 실행되지 않음.
- 수동: 사용자 승인된 로컬 macOS UpNote에서 UI와 결과 대조 및 수정 후 조회, 두 CLI 실제 연결. 테스트 메모는 사용자가 앱에서 준비/삭제하며 MCP는 쓰지 않는다. 실제 본문/ID는 결과에 복사하지 않는다.
- 성능: 합성 데이터로 규모·길이별 지연/메모리·응답 크기 측정, 합리적인 기준을 POC 후 사용자와 확인. 원본 DB에 최적화 DDL 금지.
- codex-main: 구현 전 T-02 보안/관계 테스트 전략, DB·정책·Tool 구현 독립 리뷰, Q-01 전체 회귀. 반영 보류 및 재리뷰는 WORKFLOW 8절.

## 6. 배포·복구
- GitHub main은 검증된 커밋만, 로컬 uv 기반 실행 우선. 설치 명령과 패키지 entrypoint는 실제 빌드 확인 후 README에 문서화한다.
- D-01/D-02 기록 기준 GitHub Releases 및 PyPI upnote-mcp 0.2.0(pre-release GitHub 표기), Trusted Publishing(OIDC) 구성, 합성 DB uvx stdio 검증 완료. 실제 v0.2.0 배포 패키지 CLI 호출은 D-03에서 검증한다. 현행 release.yml의 main 조상/CI 성공/태그·버전 일치/배포물 allow-list 및 pypi 환경 승인 게이트를 유지한다.
- 되돌리기는 MCP 등록 해제 및 이전 검증 버전 사용. UpNote DB 복구/수정 작업을 MCP가 수행하지 않는다. 보안 결함 발견 시 배포 중단 및 비활성화 안내. MIT 라이선스는 P-01 확정이며 제3자 고지를 보존한다.
- 후속 배포는 macOS 로컬 stdio 기준으로 Windows/Linux, GUI 의존성, headless, Docker/CPU 호환성, NAS 배치 및 Streamable HTTP를 각각 검증한다. NAS에서 UpNote 원본 DB를 직접 사용할 수 있다고 가정하지 않는다. 원격 전송은 인증·접근 제어·암호화·비밀 관리와 정책 검증 후 별도 승인한다. 두 배치 후보 및 검증 기준은 KNOWLEDGE_INTEGRATION.md 7절 참조.

### 6.1 공개 배포 Phase 4~5 설계 (2026-12-07)
- Phase 1~3은 기존 D-01/D-02 기록 보존. D-03에서 배포된 v0.2.0을 깨끗한 캐시/임시 CLI 설정으로 설치·등록하고 합성 DB 및 사용자 승인 로컬 대조, 날짜 필터, 보안 실패 경로를 검증한다. 미확인 TCC/실제 대화형 Codex 승인 경로도 결과에 기록한다.
- Phase 4(D-04): Registry는 패키지 자체가 아니라 발견·설치 메타데이터를 게시한다. 현재 공식 quickstart 및 package-types 문서 기준 server.json의 schema/name/version/packages(registryType=pypi, identifier=upnote-mcp, package version, stdio), 저장소 링크와 안전한 선택 설정을 검증한다. GitHub 소유 namespace(후보 io.github.ddoobyddooby/upnote-mcp)는 실제 인증·이름 규칙 및 충돌 검사 후 확정한다. PyPI 소유권 증명에는 공개된 패키지 설명에 일치하는 mcp-name 마커가 필요하다. 현재 README에는 마커가 관찰되지 않았으므로 기존 0.2.0 재게시로 해결한다고 가정하지 말고 공개 설명 확인 후 필요한 경우 새 patch 릴리스를 별도 승인받는다.
- D-04 후보 파일: server.json, README.md, 필요한 경우 버전/CHANGELOG 및 Registry 검증 테스트. 공식 mcp-publisher로 인증/검증/게시, 공개 Registry API/검색에서 이름·버전·패키지 일치 확인. GitHub 사용자 인증으로 시작하고 자동화는 공식 지원 OIDC 및 최소 권한 검토 후 별도 변경. 토큰·로컬 DB 경로·사용자 설정 값 기록 금지. Registry 장애·중복/권한 실패 처리 및 재시도/정정 절차 문서화.
- D-04 확인 결과(2026-12-09, registry 저장소 docs 기준): 이름 `io.github.Ddoobyddooby/upnote-mcp`로 확정(GitHub login 표기 그대로, 검색상 충돌 없음). server.json `$schema`는 2025-12-11 스키마, description 100자 이하. 인증은 GitHub Actions OIDC(release.yml `registry` job, `mcp-publisher` v1.8.1 고정·cosign 검증)로 정했고, mcp-name 표식을 PyPI 설명에 싣기 위해 0.6.1 patch 릴리스를 승인받았다(사용자 결정).
- Phase 5(D-05~D-06): 동일 PyPI MCP 패키지를 실행하는 얇은 Plugin 계층. 후보 경로 plugins/upnote-mcp/.claude-plugin/plugin.json, plugins/upnote-mcp/.mcp.json, plugins/upnote-mcp/README.md, 저장소 루트 .claude-plugin/marketplace.json. 명시적으로 검증된 버전을 uvx 인자로 고정하는 것을 권장한다. 플러그인 버전·패키지 버전·Registry/Release 간 매핑을 확인하고 업데이트 시 동기화한다. 전용 Skill/Agent/Hook, 자동 권한 허용, 추가 서버 및 원본 데이터 포함 금지. PyPI wheel/sdist allow-list는 유지하고 Plugin 파일은 별도 Git 배포 계층으로 관리한다.
- Plugin의 create_note: 서버 기본은 비활성(F-10) 그대로 두고, Plugin `.mcp.json` env로만 `UPNOTE_MCP_ENABLE_CREATE=1`을 켠다(2026-12-09 사용자 결정, D-09). 호출마다 승인은 create_note의 `_meta["anthropic/requiresUserInteraction"]=true`로 강제한다(사용자 결정 A안: allow 규칙·auto·acceptEdits·bypass에서도 묻고 `-p`·dontAsk에서는 거부, Codex 등 다른 클라이언트는 무시할 수 있음). 끄기는 deny 규칙 `mcp__plugin_upnote-mcp_upnote__create_note`.
- 로컬 plugin-dir 테스트 후 자체 GitHub Marketplace의 manifest/source 경로·고유 이름(공식 명칭 사칭 금지) 및 검증된 ref/버전 정책을 확정한다. 임시 설정/깨끗한 설치 환경에서 marketplace add → 검색 → install → MCP 호출 → update/disable/uninstall → 재설치/이전 버전 복구를 확인한다. 기존 수동 MCP 등록과 중복 실행, uvx/PATH 미설치, DB 없음, TCC, 설정의 허용 스페이스 보존, 잘못된 버전, 네트워크 실패도 검증한다.
- D-07(2026-12-09 조사·사용자 결정): 공식 Marketplace(`claude-plugins-official`)는 외부 제출을 받지 않고 PR도 보지 않으며, Community Marketplace는 폐지 예정이다. 외부 Plugin은 claude.ai 디렉터리(claude.ai/directory/manage → Plugin bundle, 유료 플랜, GitHub 저장소·Claude GitHub App 필요)로 제출하고, Claude Code에는 계정 동기화(`<name>@synced`)로 전달된다. 심사: 버전마다 자동 검증·보안 스캔, 첫 등록은 사람 심사, 기간 미정, 상태 Draft→Scanning→In review→Approved→Published(Published여야 설치 가능), 반려 시 재제출·결정당 이의 신청 1회. 사전 점검(디렉터리 checklist·Software Directory Policy): 통과 = plugin.json·README 40단어 이상·license·.mcp.json·시스템 파일·용량; 사람 심사로 넘어감 = 고정 버전 `uvx ...==x.y.z`, 이름이 브랜드(UpNote)와 일치; 보완 필요 = Tool annotation(`readOnlyHint`·`destructiveHint`·`title`, 정책 5E), 개인정보처리방침 링크(3A), 보안 취약점 신고 창구(Terms), 사용 예시 3개 이상(3E), 심사용 테스트 데이터(3D, 로컬 앱 데이터라 합성 DB 안내 등 방식 결정). 제출 폼: 저장소·경로·브랜치/태그, 개인정보 처리 질문(개인 데이터 읽기·저장, 선언 외 서비스 전송, 보존 기간, 18세 미만 대상), 연락 이메일, 동의 4개, 업데이트 방식(push webhook/정기 확인)·자동 게시. 추적 ref는 게시된 태그(또는 게시 후 갱신하는 브랜치)로 해 병합~PyPI 게시 공백을 피한다. 출처: claude-plugins-official README, code.claude.com plugins/anthropic-marketplaces·publish, claude.com docs plugins/submit·directory/publish·pre-submission-checklist·platform-support·directory/submission-status, Anthropic Software Directory Policy·Terms(support.claude.com 13145358·13145338). 공식 제출 전 D-08 사전 QA 및 사용자 승인 필수. 제출 자료는 공개 문서/검증된 소스/버전/개인정보·보안 고지로 제한한다. 승인/게시 확인 전 공식 수록으로 홍보하지 않는다. D-08은 사전 게이트와 제출 후 최종 채널 검증을 분리한다. 결과(2026-12-10): 포털 소스 검증에서 로컬 MCP 서버는 Verified organization(Anthropic이 판정, 법인·도메인 확인)만 받는다는 조건에 걸려 자격 미충족으로 종료했다(사용자 결정, 근거는 TASKS D-07). 이 조건은 12-09 조사 출처에 없었다.
- 모든 단계: claude-main이 계약·담당 파일·승인·실행 조정, codex-main은 D-03 테스트 전략 및 D-04~D-07 구현/배포 준비 독립 리뷰, D-08 통합 품질 게이트. 기존 5종 검증 및 CI, 합성 DB e2e, 메타데이터 스키마·버전 일치·배포물 누출 검사, 실제 설치 검증. 신규 공개 게시/태그/제출은 개별 승인. 보호 데이터 유출·읽기 전용 위반·실행 실패·버전 불일치는 반영 보류.
- 범위 경계: KI-B05의 OS/headless/Docker/NAS/remote 확장과 별도이며 KI backlog 및 기존 AC를 변경하지 않는다. Registry/Plugin 관련 코드와 설정의 실제 구현은 태스크 착수 후 수행한다.

#### 공식 참고 문서 (2026-12-07 확인, 착수 시 재확인)
- [MCP Registry quickstart](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/quickstart.mdx)
- [MCP Registry package types / PyPI ownership](https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/package-types.mdx)
- [Claude Code plugin reference](https://code.claude.com/docs/en/plugins-reference)
- [Create plugins](https://code.claude.com/docs/en/plugins)
- [Create and distribute a plugin marketplace](https://code.claude.com/docs/en/plugin-marketplaces)
- [Official Anthropic plugin directory / external submission](https://github.com/anthropics/claude-plugins-official#contributing)
- [claude.ai plugin directory: submit a plugin](https://claude.com/docs/plugins/submit), [pre-submission checklist](https://claude.com/docs/plugins/pre-submission-checklist), [Anthropic Software Directory Policy](https://support.claude.com/en/articles/13145358)
- [Claude Code discover plugins / community marketplace](https://code.claude.com/docs/en/discover-plugins)

## 7. 작업 순서 및 오픈 이슈
| 순서 | 산출물 | 위험·검증 |
|---|---|---|
| P-01/T-01 | 범위 확인·Python/MCP 환경·합성 fixture 기반 | 도구/버전 실제 검증 |
| T-02 | 읽기 전용 데이터·권한 POC 및 QA 전략 | 실제 관계/잠금 의미 불명확, fail-closed |
| T-03/T-04 | DB 접근·정책·서비스·Tool 구현 | 경계·누락·유출 독립 리뷰 |
| T-05 | CLI 연동·설치 문서·CI | 실제 연결·합성 회귀 |
| Q-01/R-01 | 품질 게이트·승인된 반영 | 미확인 항목 및 출시 판단 |

| 결정 항목 | 제안/시점 | 결정자 |
|---|---|---|
| 기본 소스/스택 | SQLite/Python/MCP SDK v2 MCPServer/uv 확정(P-01, T-01) | 사용자 |
| 라이선스 | MIT 확정(P-01), T-01에서 LICENSE 추가 | 사용자 |
| 지원 Python/SDK 버전 | Python >=3.12, mcp>=2.3,<3 (T-01 확정) | claude-main |
| 패키지명·배포 채널 | upnote-mcp(PyPI); Phase 4~5 목표 승인(2026-12-07), namespace/버전/Plugin 이름 및 외부 게시 승인 별도 | 사용자/claude-main |
| 본문 형식 | v0.1 plain text + contentFormat, Markdown은 KI-B02 1순위(P-01 A안) | 사용자 |
| 잠금 및 작업 공간 경계 | T-02에서 UI/DB 검증 후 확정 | claude-main/codex-main, 사용자 범위 결정 |
| JSON 요소·관계 우선순위 | T-02에서 데이터 대조 | claude-main |
| 응답 크기/성능 | SPEC 5절 초기값 확정, T-02~Q-01 실측 후 조정 | claude-main/사용자 |
| URL Scheme 생성·수정 | v0.2 별도 승인, 공식 지원 확인 | 사용자 |
