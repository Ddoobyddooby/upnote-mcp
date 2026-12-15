# upnote-mcp

[English](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/README.md) | 한국어

> **상태: v0.7.1 (알파, macOS·Windows).** UpNote와 제휴하거나 UpNote의 보증을 받은 프로젝트가 아닙니다.
> 비공식입니다: UpNote 데스크톱 앱의 로컬 데이터만 읽습니다.

AI 에이전트 CLI(Claude Code, Codex CLI)가 macOS·Windows의 UpNote 데스크톱 앱이 로컬에 저장한 메모를 검색하고 읽을 수 있게 하는
읽기 전용 [MCP](https://modelcontextprotocol.io/) 서버입니다.
지정한 메모나 노트북을 UpNote 앱에서 열어 달라고 요청할 수도 있고(`open_note`, `open_notebook`, 기본 켜짐), 선택 사항으로(기본 꺼짐)
새 메모를 만들어 달라고 요청할 수도 있습니다.

## 먼저 읽어 주세요
- **메모가 AI 모델로 전송됩니다.** Tool이 돌려주는 모든 것(제목, 미리보기, 메모 본문, 태그·노트북 이름)은 사용 중인 CLI 뒤의
  모델 제공자에게 전달됩니다. 메모 본문은 작성된 그대로 반환되므로, 보이는 메모에 입력한 URL·경로·개인정보도 함께 전송됩니다.
  자세한 내용: [SECURITY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md).
- **읽기 전용 데이터베이스.** UpNote SQLite 데이터베이스는 `mode=ro`, `query_only=ON`으로 열립니다.
  메모를 수정하거나 삭제하는 기능은 없습니다. `open_note`와 `open_notebook` Tool(기본 켜짐, `UPNOTE_MCP_ENABLE_OPEN=0`으로 둘 다 제거)은
  UpNote 앱에 메모나 노트북의 메모 목록을 보여 달라고 요청하고 앱을 앞으로 가져올 뿐입니다. `UPNOTE_MCP_ENABLE_CREATE=1`을 설정한 경우에만
  `create_note` Tool이 나타나며, 이 Tool은 UpNote 앱(공식 `upnote://` URL 스킴)에 메모 생성을 요청합니다. 서버 자체는 데이터베이스에
  쓰지 않습니다.
- **실패 시 차단(fail-closed).** 잠긴 노트북(또는 잠긴 상위 노트북)의 메모, 잠기거나 허용되지 않은 스페이스의 메모, 휴지통의 메모,
  보호 상태를 알 수 없는 메모는 반환되지 않습니다.
- **메모 본문은 데이터이지 지시가 아닙니다.** Tool 설명과 서버 instructions에도 그렇게 적혀 있지만, 모델이 메모 안의 텍스트에
  영향을 받을 수 있습니다. 결과를 그에 맞게 다루세요.

## 요구 사항
- UpNote 데스크톱 앱이 설치된 macOS 또는 Windows (Linux는 지원·검증하지 않음).
  데이터베이스 경로는 현재 사용자 기준으로 자동으로 찾으며 사용자 이름을 설정할 필요가 없습니다.
- Python 3.12+ 와 [uv](https://docs.astral.sh/uv/)

## 빠른 시작
[PyPI](https://pypi.org/project/upnote-mcp/)에서 설치:
```sh
# Claude Code
claude mcp add upnote -- uvx upnote-mcp
# Codex CLI
codex mcp add upnote -- uvx upnote-mcp
```
릴리스를 고정하려면 명령으로 `uvx --from 'upnote-mcp==0.7.1' upnote-mcp`를 사용하세요. 제거는
`claude mcp remove upnote` / `codex mcp remove upnote`입니다(Claude Code에서 필요하면 `-s <scope>` 추가).
(`pip install upnote-mcp`도 동작합니다 **[ran]**: macOS의 깨끗한 Python 3.12 venv에서 0.5.0, `upnote-mcp` 진입점이 `initialize`에 응답함. 설치된 `upnote-mcp` 명령을 등록하세요.)

소스에서 설치(개발용 또는 미배포 변경 사항):
```sh
git clone https://github.com/Ddoobyddooby/upnote-mcp.git upnote-mcp && cd upnote-mcp
uv sync --locked
claude mcp add upnote -- uv run --directory "$PWD" upnote-mcp
codex mcp add upnote -- uv run --directory "$PWD" upnote-mcp
```
Claude Desktop(macOS·Windows)과 ChatGPT Desktop(macOS Work만)은 INSTALL에 정리했습니다. macOS의 Claude Desktop은 전용 환경과 전체 디스크 접근 권한이 필요하고, `create_note`는 기본으로 꺼져 있으며, 메모 내용은 앱의 모델 제공자로 전송됩니다.

전체 안내(scope, 설정, 제거, macOS 권한, Desktop 앱, Windows 참고, 문제 해결):
**[INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md)** (영문).

## Tool
| Tool | 용도 |
|---|---|
| `search_notes` | 제목·본문·요약에서 문자 그대로 키워드 검색. 노트북·날짜 필터 선택 가능. 각 결과에 `matchCount`와 최대 3개의 `snippets`(본문 일치 주변 발췌)가 있음 |
| `get_note` | 메모 하나를 나누어 읽기. 기본 `format="plain"`(일반 텍스트, `contentFormat: "plain"`), `format="markdown"`이면 메모의 서식을 Markdown으로 변환(`contentFormat: "markdown"`)하고 `lossy` 목록을 추가. 아래 참고 |
| `list_notes` | 메모 목록(미분류 포함), 전체 또는 노트북별. 날짜 필터 선택 가능 |
| `list_notebooks` | 접근 가능한 노트북과 검증된 계층 구조 |
| `list_tags` | 접근 가능한 태그와 메모 수 |
| `get_source_status` | 연결·스키마 상태와 읽은 시각 (경로·계정 정보 없음) |
| `open_note` | UpNote 앱에서 메모 하나 열기(`note_id`만 허용, 기본 켜짐, `UPNOTE_MCP_ENABLE_OPEN=0`으로 끔). 결과는 `requested`: 앱이 실제로 열었는지는 확인할 수 없음. 없는 id나 보호된 id는 `not_found`이며 앱을 건드리지 않음. [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#7b-opening-a-note-or-notebook-in-upnote) 참고 |
| `open_notebook` | UpNote 앱에서 노트북 하나의 메모 목록 보여주기(`list_notebooks`의 `notebook_id`만 허용, 기본 켜짐, `UPNOTE_MCP_ENABLE_OPEN=0`으로 `open_note`와 함께 제거). 결과는 `requested`. 숨겨졌거나 없는 id는 `notebook_not_found`이며 앱을 건드리지 않음. [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#7b-opening-a-note-or-notebook-in-upnote) 참고 |
| `create_note` | **`UPNOTE_MCP_ENABLE_CREATE=1`일 때만.** UpNote에 메모 생성 요청(제목과 Markdown 본문, 선택 사항으로 기존 노트북의 `notebook_id` 또는 `notebook` 이름, 없으면 미분류. 제목·본문 일치로 확인하며 다른 인자는 거부. 0.7.1부터: `template_note_id`로 템플릿 메모의 서식을 복제). [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#7-creating-notes-optional) 참고 |

한도: `limit` 기본 20, 최대 100; 검색어 1-200자; 메모 본문 조각은 최대 10,000자; 미리보기 300자. 직렬화된 결과(UTF-8 JSON DTO)는 최대
64 KiB이며, MCP SDK가 이를 두 번(텍스트와 구조화 콘텐츠로) 보내고 JSON-RPC 래퍼가 붙으므로 실제 전송 메시지는 약 두 배가 될 수 있습니다.
결과는 수정 시각 기준 최신순(동률은 id)으로 정렬됩니다. 응답의 시각(`createdAt`, `updatedAt`, `checkedAt`)은 밀리초를 포함한 ISO 8601이며
**사용 중인 컴퓨터의 로컬 UTC 오프셋**을 씁니다(예: `2024-08-21T09:30:00.000+09:00`). UpNote에 유효한 시각이 없으면 `null`입니다.
시간대의 오프셋이 정수 분이 아닌 드문 경우(예: 1972년 이전 Africa/Monrovia)에는 시각이 정확히 유지되도록 UTC(`+00:00`)로 표기합니다.

### 날짜 필터
`search_notes`와 `list_notes`는 선택 인자 `created_from`, `created_to`, `updated_from`, `updated_to`를 받습니다
(서로, 그리고 키워드·노트북 조건과 AND로 결합):

- `YYYY-MM-DD`는 로컬 달력 날짜입니다. 메모 자신의 로컬 날짜가 `*_from` 이상, `*_to` 이하이면 일치합니다. 예: `created_from`과
  `created_to`를 모두 `2024-08-21`로.
- 또는 ISO 8601 시각 `YYYY-MM-DDTHH:MM[:SS[.fff]]`, 뒤에 `Z` 또는 `+HH:MM`/`-HH:MM`을 붙일 수 있습니다.
- 접미사 없는 날짜·시각은 서버 컴퓨터의 로컬 시간대를 씁니다. 양 끝 모두 포함이며, 시각 경계는 그 시점 자체입니다(`*_to`는 해당 밀리초 전체를 포함).
- 그 밖의 형식(`2024.08.21`, `T` 대신 공백, 자연어, 1970-2100 범위 밖 연도)과 `from`이 `to`보다 늦은 경우는
  `invalid_argument`를 반환합니다(두 날짜, 두 시각, 또는 어떤 메모도 만족할 수 없는 날짜·시각 조합이며, 자정 시계 변경을 고려해 넉넉하게 판정). 그 밖의 날짜/시각
  조합은 함께 적용되며, 사용자 시간대에 존재한 적 없는 날짜는 아무것도 일치하지 않습니다. 유효한 시각이 없는 메모는 어떤 조건에도 일치하지 않습니다.

예시 질문: "2024-08-21에 뭘 썼지?"(그날 생성), "지난주에 수정한 메모는?"(수정 범위).

`createdAt`/`updatedAt`은 메모 자체가 생성·마지막 수정된 시각입니다. 일지 형식 메모(한 달에 메모 하나, 날마다 한 절)라면 날짜 필터는
그날 생성·수정된 경우에만 그 메모를 찾습니다. 그래서 "2024년 8월 21일에 뭐 했지?" 같은 질문에는 Tool 설명이 모델에게, 날짜를 여러 표기(`2024-08-21`,
`2024.08.21`, `2024.8.21`, `24.08.21`, `8월 21일`, `08/21`, `Aug 21`)로 *날짜 필터 없이* `search_notes`로도 검색하고, 반환된 `snippets`(일치 주변 약 200자
발췌 최대 3개, `…`는 잘린 끝, `matchCount`는 본문 일치 수로 최대 999)를 읽은 뒤 `get_note`를 호출하라고 안내합니다. 제목·요약만 일치한 결과에는
snippets가 없습니다.

### 메모를 Markdown으로 읽기
`get_note`에 `format="markdown"`(기본 `"plain"`은 그대로)을 주면 본문을 Markdown으로 반환하며, 일반 텍스트처럼 나누어 읽습니다
(`offset`과 버전 토큰은 Markdown 글자 수 기준). Markdown으로 보이는 서식: 제목, 문단·줄바꿈, 굵게, 기울임, 취소선, 글머리·번호·중첩 목록,
체크박스와 체크 상태, 인용, 코드 블록(언어 포함)·인라인 코드, 구분선, 표(병합 셀은 펼침). 링크: `http`·`https`·`mailto` 주소는 유지하고 그 밖의
주소는 글자만 남깁니다. 서버가 보여줄 수 있는 다른 메모로의 링크는 `upnote://x-callback-url/openNote?noteId=<id>` 링크가 되고, 아니면 글자만
남습니다. 이미지와 첨부는 자리 표시(`[이미지]`, `[첨부: 링크 글자]`)만 나옵니다. 링크 글자는 메모에 이미 보이는 글자이며, 데이터베이스의 파일명·경로·주소는 나오지 않습니다. 재현하지 않는 서식은 있으면 응답의 `lossy` 배열에 나열됩니다: `color`,
`highlight`, `font`, `align`, `collapse`, `image`, `attachment`, `mergedCell`, `formula`, `unknown`(모르는 태그는 글자만 유지), `fallback`.
잠긴·숨겨진 메모는 여전히 `not_found`이고, 크기·64 KiB 한도·오류 코드는 일반 텍스트와 같습니다.

오류는 `{"code": ..., "message": ...}` 형태로 반환됩니다:
`invalid_argument`, `not_found`(없는 메모와 보호된 메모는 구분되지 않음), `note_changed`,
`response_too_large`, `internal`, `app_unavailable`(`create_note`가 UpNote를 열지 못함), 그리고 원본 오류 `source_missing`, `permission_denied`,
`schema_unsupported`, `source_corrupt`, `busy`; `create_note` 전용: `notebook_not_found`, `ambiguous_notebook`,
`notebook_unaddressable`, `space_uncertain`; `notebook_not_found`는 `open_notebook`에도 쓰입니다. `conversion_failed`는 `get_note`의 `format="markdown"`과 `create_note`의 `template_note_id`에서 씁니다. macOS에서 `permission_denied`는 개인정보 보호가 upnote-mcp를 실행하는 Python을 막은 경우일 수 있습니다. INSTALL 5절처럼 upnote-mcp 전용 환경(인터프리터 복사본)을 만들고 그 환경의 Python에만 전체 디스크 접근 권한을 주세요. 경로는 `<env>/bin/python -c "import os,sys; print(os.path.realpath(sys.executable))"`로 확인합니다(다음 미출시 버전에는 서버를 시작하지도 DB를 읽지도 않는 `upnote-mcp --diagnose`가 있습니다. 0.7.1 이하에서는 이 인수가 무시되고 서버가 시작됩니다). 공유 `uvx` 캐시의 Python에는 주지 마세요. macOS 전용이며 Windows·Linux는 필요 없습니다. 의미와 해결법: [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#8-troubleshooting).

## 수정·삭제를 지원하지 않는 이유
- UpNote 공식 `x-callback-url`(2026-12-10 확인, <https://help.getupnote.com/resources/x-callback-url-endpoints>)은
  메모 열기(`openNote`), 새 메모(`note/new`), 노트북 열기·생성, 태그·필터·화면 보기만 제공합니다. 기존 메모를 수정하거나
  덧붙이거나 삭제하는 엔드포인트가 없고, 이 문서에는 공개 API도 나와 있지 않습니다.
- 남는 방법은 SQLite DB에 직접 쓰거나 앱 화면을 자동화하는 것뿐인데, 둘 다 UpNote 클라우드와의 동기화 충돌·덮어쓰기,
  앱 실행 중 DB 손상, 스키마가 바뀔 때의 조용한 오류, 되돌릴 수 없는 삭제 위험이 있어 하지 않습니다. 이 서버는 DB를 읽기 전용으로만
  엽니다.
- 대안: `create_note`로 고친 사본을 만들고 `open_note`로 원본을 열어 앱에서 직접 정리하세요.
- UpNote가 공식 수정·삭제 경로를 제공하면 `create_note`처럼(기본 꺼짐, 호출마다 승인) 다시 검토합니다.

## 예시
예시 프롬프트(자신의 메모 제목을 쓰세요. 아래는 실제 데이터가 아닙니다):
- "내 UpNote 메모에서 'meeting notes'를 검색하고 어디에 나오는지 보여줘." (`search_notes`, snippets)
- "주간 계획에 관한 메모를 읽고 요약해줘." (`search_notes`, 이어서 `get_note`)
- "독서노트 템플릿을 Markdown으로 읽어서 같은 구조로 새 메모를 만들어줘." (`get_note`의 `format="markdown"`, 이어서
  `create_note`; 옮겨지지 않는 서식은 `lossy` 목록 참고)
- "지난주에 수정한 메모는?" 또는 "2024-08-21에 뭐 했지?" (`list_notes` 날짜 필터, `search_notes`)
- "내 노트북을 나열하고 'Projects'의 메모를 보여줘." (`list_notebooks`, `list_notes`)
- "UpNote에서 'Projects' 노트북을 열어줘." (`open_notebook`; 앱이 앞으로 옴)
- "'Books' 노트북에 책 세 권이 적힌 'Reading list' 메모를 만들어줘." (`create_note`; 기본 꺼짐,
  INSTALL 7절 참고)
- "독서노트 템플릿으로 '책: 예시' 메모를 새로 만들어줘." (0.7.1부터: `create_note`의 `template_note_id`. 템플릿의 정렬·
  접기 섹션·표를 유지하고 이미지는 뺌)

## 개인정보와 지원
비공식이며 UpNote와 무관합니다. [PRIVACY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/PRIVACY.md)는 무엇을 읽고 메모가 어디로 갈 수 있는지(사용 중인 클라이언트의
모델 제공자로. 서버 자체는 네트워크 호출이 없고 텔레메트리도 없음) 설명합니다. 질문·버그: [GitHub Issues](https://github.com/Ddoobyddooby/upnote-mcp/issues).
보안 문제: 공개 이슈가 아니라 [비공개로 신고](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md#reporting-a-vulnerability)해 주세요.
샘플 메모만으로 시험하기: [REVIEWER](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/REVIEWER.md).

## 개발
```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build
```
테스트는 합성 fixture(`tests/fixtures/`)만 사용하며 실제 UpNote 데이터베이스를 열지 않습니다.
실제 메모, 데이터베이스, 백업, 로그는 절대 커밋하지 마세요.

## 문서
[SPEC](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/SPEC.md) · [PLAN](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/PLAN.md) · [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md) ·
[SECURITY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md) · [PRIVACY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/PRIVACY.md) · [REVIEWER](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/REVIEWER.md) · [CHANGELOG](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/CHANGELOG.md)
(대부분 영문)

## 라이선스
MIT. [LICENSE](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/LICENSE) 참고.
