통과

# C-02·Q-03 독립 리뷰

**반영 보류.** `feat/C-02-notebook-target`의 `d9497f9..de7ea0a`를 SPEC F-12·AC-12, PLAN 3절 12항, TASKS 4.9 기준으로 검토했다. C-02에서 앱이 찾을 수 없는 경로를 실행기에 보내는 경우와, Q-03에서 서로 다른 본문을 같은 생성 결과로 처리하는 경우를 재현했다.

## 지적 사항

1. **높음 · 조회용 DB에만 있는 노트북 경로도 앱에 전달** (`src/upnote_mcp/config.py:64`, `src/upnote_mcp/service.py:739`, `src/upnote_mcp/service.py:758`). `UPNOTE_MCP_DB_PATH`에 합성 복제 DB를 지정하고, 가짜 앱이 조회하는 별도 합성 DB에 없는 노트북을 요청했다. 서버가 경로를 실행기에 전달했고 확인은 `unconfirmed`였다. PLAN의 UpNote POC에서는 앱이 찾지 못한 경로 단계를 새로 만든다. C-01에서 확인한 조회 대상과 앱 대상의 불일치가 새 경로 구현에도 남아 있다. **해제 조건**은 앱의 대상과 조회 DB가 동일하다는 근거가 없으면 노트북 지정 호출을 실행 전에 거부하는 것이다. 대체 DB 회귀는 실행기 호출 0회로 검증한다.
2. **높음 · 경로 확인 뒤 바뀐 노트북의 옛 경로가 전달됨** (`src/upnote_mcp/service.py:739`, `src/upnote_mcp/service.py:752`, `src/upnote_mcp/service.py:825`). 같은 합성 DB에서 노트북을 조회한 뒤 제목을 변경했다. 이어진 실행 전 스냅샷은 기존 동명 메모만 조회하며 노트북을 재확인하지 않아, 가짜 앱 실행기에 이미 없어진 경로가 전달됐다. **해제 조건**은 실행 직전 스냅샷에서 노트북 경로와 메모 기준 집합을 함께 확인해 이 구간의 제목·부모 변경을 잡는 것이다. 실행 직전 확인과 앱 처리 사이의 변경까지 막는 방법이 없다면, 그 잔여 위험도 사용자에게 명시하고 결정을 받는다.
3. **높음 · Q-03이 코드 안의 리터럴 `<br>`까지 줄바꿈으로 처리해 다른 ID를 확정** (`src/upnote_mcp/create.py:45`, `src/upnote_mcp/create.py:64`, `src/upnote_mcp/service.py:887`). Markdown 인라인 코드로 `alpha<br>beta`를 요청하고, 가짜 실행기에서 동명 일반 본문 `alpha beta`만 보이게 했다. 정규식이 코드 구간의 `<br>`도 공백으로 바꿔 이를 `created`로 반환했다. 실제 개행 태그에 대한 수정은 유지하면서 코드 구간과 코드 블록, 이스케이프된 리터럴을 보존한다. 같은 제목의 다른 메모가 먼저 나타나는 회귀에서 다른 ID가 반환되지 않아야 한다. 실제 UpNote의 리터럴 저장 형식은 확인 필요다. [CommonMark 코드 구간](https://spec.commonmark.org/0.31.2/#code-spans)
4. **낮음 · 노트북 자동 생성에 관한 사용자 문구가 알려진 한계와 충돌** (`src/upnote_mcp/tools.py:157`, `docs/INSTALL.md:178`, `docs/SECURITY.md:31`). Tool 설명과 INSTALL은 노트북이 절대 생성되지 않는다고 단정한다. 같은 INSTALL과 CHANGELOG는 현재 스페이스에 따라 앱이 노트북을 만들 수 있다고 안내한다. 사전 확인 범위와 앱 실행의 잔여 위험을 Tool과 문서에서 일관되게 설명한다. INSTALL의 실제 검증 표시는 macOS C-01 기록과 macOS C-02 확인 필요를 구분한다.

## 확인 결과

- 부모 `NULL`·빈 문자열의 루트 처리, 잠금·삭제 상위와 순환·끊긴 경로 제외, `/`·앞뒤 공백·제어 문자 거부, 숨긴·다른 스페이스 노트북까지 포함한 형제 충돌의 보수적 차단을 확인했다. 숨긴 ID와 없는 ID가 같은 오류를 반환했고, 후보 이름과 경로는 보이는 레코드에서만 구성된다.
- ID·이름 검증과 인자 허용 목록, 한글·이모지·경로 `/` 인코딩과 URL 상한, 목표 소속이 늦게 연결되는 경우의 대기, `created`·`misplaced`·`unconfirmed` 분기와 재시도 금지 안내를 합성 테스트로 확인했다.
- Windows에서 `test_notebook_target.py`, `test_create.py`, `test_create_e2e.py`, `test_policy.py`, `test_repository.py` **362건 통과**. Ruff 검사와 포맷 검사, `git diff --check d9497f9..de7ea0a` 통과. 브랜치 PR 목록 조회 시 PR이 없어 해당 커밋의 원격 CI는 확인 필요다.
- 실제 앱과 실제 DB에는 접근하지 않았다. 앱에서의 동명 형제 선택, 대소문자·공백 처리, 비기본 스페이스, macOS C-02, 메모와 연결의 쓰기 순서, Windows AC-12 실앱 확인은 미검증이다. 비기본 스페이스 자동 생성 위험은 SPEC 8절에서 아직 사용자 수용 필요로 기록돼 있으므로 승인된 것으로 간주하지 않았다.

## 재리뷰 1

**반영 보류.** `feat/C-02-notebook-target`의 `de7ea0a..0c18443` 변경을 재검토했다. 재리뷰 1에서 수용된 네 지적에 대한 차단·스냅샷 일관성·문구 수정과 A+B 스페이스 보호를 확인했다. 아래 Q-03 회귀는 아직 해소되지 않았다.

### 지적 사항

1. **높음 · 여러 줄 인라인 코드의 `<br>`을 공백 처리해 다른 노트 ID를 `created`로 반환** (`src/upnote_mcp/create.py:62-73`, 사용자 문구 `docs/INSTALL.md:204`). `_breaks_to_space`가 줄마다 인라인 코드 구간을 판정하므로 여러 줄에 걸친 Markdown 코드 span을 보존하지 못한다. 합성 재현에서 요청 본문 `` `alpha\n<br>beta` ``의 `body_key`가 `alpha beta`가 되었고, 같은 제목·일반 본문 `alpha beta`인 다른 메모만 가짜 조회에 둔 결과 `created unrelated`를 반환했다. 코드의 실제 `<br>` 저장 형식이 확인되지 않았더라도, 비교 키가 달라야 할 리터럴을 정규화해 잘못된 ID를 확정하는 경로가 성립한다. 펜스도 닫는 줄을 `startswith`로만 판정해, 4개 백틱으로 연 펜스가 3개 백틱 줄에서 닫힌 것으로 처리되는 경계가 있다. **해제 조건:** 여러 줄 코드 span 및 펜스 길이 규칙을 포함해 코드 문맥을 줄 경계 너머에서 보존하고, 위 합성 오인 매칭과 짧은 닫기 펜스 뒤의 `<br>` 오인 매칭 회귀에서 `created`가 나오지 않는 것을 검증한다. INSTALL의 코드 span 보존 설명도 구현과 일치시킨다.

### 확인 결과

- 요청한 Windows 합성 테스트 묶음 `test_notebook_target.py`, `test_create.py`, `test_create_e2e.py`, `test_policy.py`, `test_repository.py`: **392 passed**.
- `ruff check src tests`, `ruff format --check src tests`: 통과. 실제 앱 및 실제 DB는 사용하지 않았다.
- claude-main이 전달한 5종 검증 및 Windows 앱 대조 결과는 메시지로 확인했으나, 이 재리뷰에서 직접 실행하거나 관찰한 결과는 아니다. macOS C-02와 원격 CI 상태는 확인하지 않았다.
- 재현 스크립트로 여러 줄 코드 span의 `body_key='alpha beta'`와 오인 결과 `created unrelated`를 확인했다.

## 재리뷰 2

**반영 보류.** `feat/C-02-notebook-target`의 `0c18443..4683635`를 재검토했다. 재리뷰 1의 여러 줄 코드 span 및 펜스 경계 오인 생성은 본문 전체를 보수적으로 처리해 해결했다. 다만 Q-03 구현 범위가 기존 수용 기준보다 좁아졌다.

### 지적 사항

1. **높음 · Q-03의 인라인 `<br>` 생성 확인 수용 기준 미충족** (`src/upnote_mcp/create.py:54-63`, `tests/test_create.py:587-591, 633-650`, `SPEC.md:99`). 새 규칙은 본문 전체에 백틱/`~~~`가 없고 `<br>` 줄이 앞 공백 없는 단독 줄일 때만 공백으로 바꾼다. 재리뷰 전 회귀 fixture는 `- 저자: <br />`와 `<BR/>끝`을 포함했지만 새 fixture에서는 인라인 태그를 제거했다. 이전 fixture와 그때 측정된 저장 본문으로 합성 대조하면 키가 일치하지 않고 서비스 결과가 `unconfirmed`다. SPEC의 AC-12는 Q-03을 단독 `<br>` 줄로 한정하지 않고 “`<br>`이 든 Markdown 본문이 created로 확인”한다고 남아 있다. claude-main이 전달한 앱 검증도 단독 줄 `<br>`만 확인했다. **해제 조건:** 기존 인라인 fixture까지 안전하게 `created`로 확인하거나, 범위를 단독 줄로 제한하는 제품 수용 기준을 사용자 결정에 따라 SPEC/테스트에 반영한다. 현재 동작은 오인 생성은 막지만 기존 Q-03 수용 범위를 충족했다고 볼 수 없다.

### 확인 결과

- 재리뷰 1 지적 경로: 다중 행 인라인 코드, 4-백틱 펜스와 짧은 닫기 줄 등 회귀 테스트를 추가했고 수정 구현은 해당 `<br>`을 정규화하지 않는다. 이전의 `created unrelated` 오인 경로는 막힌 것을 확인했다.
- `test_create.py`, `test_notebook_target.py`: **143 passed**. `ruff check src tests`, `ruff format --check src tests`, `git diff --check 0c18443..4683635`: 통과.
- claude-main 보고의 전체 5종 검증(1069 passed / 14 skipped) 및 Windows 실제 앱의 단독 줄 템플릿 확인은 수신 메시지로 확인했으며, 직접 실행·관찰한 결과는 아니다. 실제 앱/DB, macOS C-02 및 원격 CI는 확인하지 않았다.

## 재리뷰 3

**통과. 반영 보류 해제.** `feat/C-02-notebook-target`의 `4683635..a356e40` 문서 변경을 검토했다. 사용자가 결정한 AC-12 Q-03 축소가 SPEC·PLAN·TASKS에 반영됐으며, 코드·테스트·INSTALL·CHANGELOG가 같은 조건을 설명한다.

### 확인 결과

- 새 AC는 본문 전체에 백틱 또는 `~~~`가 없고 줄 전체가 `<br>`인 경우만 정규화하고, 줄 중간·들여쓴·이스케이프된 태그나 코드 표시가 있는 경우 `unconfirmed`가 될 수 있다고 명시한다. `create.py`의 보수적 동작과 `test_create.py` 회귀가 일치한다.
- INSTALL 7절과 CHANGELOG도 같은 제한 및 오인 생성 방지 목적을 설명한다. 새 문서 diff에 `git diff --check` 오류는 없다.
- 따라서 재리뷰 2에서 남긴 Q-03 수용 범위 불일치는 사용자 결정으로 해소됐고, 현재 품질 게이트를 막을 사유는 없다. 전체 테스트 1069 passed / 14 skipped, Windows 실앱 확인은 claude-main의 결과 보고로 확인했으며 이번 문서 전용 diff에서 재실행하지 않았다. macOS C-02와 원격 CI는 별도 확인하지 않았다.
- 비차단 작업 추적 메모: `docs/TASKS.md`의 Q-03 항목과 `SPEC.md`의 AC-12는 체크박스가 미완료(`[ ]`)로 남아 있다. C-02 작업 종료 시 저장소의 체크박스 운영 규칙에 맞춰 갱신할 수 있다.
