# D-03 Windows 검증 지시서 (upnote-mcp 0.5.0, PyPI 공개 배포물)

대상: Windows PC에서 이 문서만 보고 따라 하는 실행자(사용자 또는 별도 Claude Code 세션). 목적은 SPEC DA-01의
Windows 셀(Claude Code·Codex CLI 각각의 설치·등록·실제 Tool 호출·해제)과 직접 stdio 오류·보호·무결성 증거를 얻는 것이다.
전략 근거: `.codex-out/D-03-test-plan.md`. 이 문서는 결과를 판정하지 않는다. 판정은 회신(12절)을 받은 뒤 한다.

## 0. 안전 규칙 (먼저 읽고 하나라도 어길 상황이면 중단)
1. **실제 UpNote DB 금지.** 모든 서버에 `UPNOTE_MCP_DB_PATH`로 아래에서 만든 **합성 DB**만 지정한다. 기본 경로
   (`%APPDATA%\UpNote\upnote.sqlite3`)를 가리키거나 그 파일로 향하는 링크·재분석 지점이면 시작하지 않는다. 모델이 읽는 모든 값은 모델 공급자에게
   전송되므로 실제 메모를 모델에 노출하지 않는다.
2. **`create_note` 미노출, UpNote 앱 실행 금지.** 모델 세션(`claude -p`/`codex exec`)에는 항상 `UPNOTE_MCP_ENABLE_CREATE=0`.
   활성화 시험은 11절 스크립트가 **앱 실행을 막는 가드**를 걸고 직접 stdio로만 한다. 실행 중 UpNote 앱이 열리면 즉시 중단하고 보고한다.
3. **전역 설정 변경 금지.** `~\.claude.json`, `~\.claude\`, `~\.codex\config.toml` 은 읽기만(해시 비교) 한다. Claude Code는 `CLAUDE_CONFIG_DIR`,
   Codex는 `CODEX_HOME`을 **임시 빈 폴더로** 지정한 셸에서만 실행한다. 전역 승인 초기화·인증 파일 복사·토큰 추출·권한 우회 금지.
4. **비용 상한.** 모델 호출은 CLI·플랫폼당 **1회**(6개 읽기 Tool 묶음)로 제한한다. `claude -p`에는 `--max-budget-usd 0.50`을 쓴다(승인된 금액이 다르면 그 값).
   Codex에는 금액 상한이 없으므로 짧은 프롬프트와 시간 제한(5분 안에 끝나지 않으면 수동 중단)으로 통제한다. 인증·정책·비용·레이트 리밋 실패 시
   재시도하지 말고 해당 셀을 **미검증**으로 기록하고 나머지 셀을 계속한다.
5. **개인 정보 금지.** 회신·로그·스크린샷에 사용자 이름, 실제 경로, 계정, 토큰, 실제 노트 내용을 넣지 않는다. 경로는 `<ROOT>`, `<REPO>` 같은 자리표시자로 쓴다.
6. 정리하지 않고 끝내지 않는다(10절). 시험으로 만든 등록·폴더·프로세스를 제거한다. **push·병합·릴리스는 하지 않는다.**

## 1. 사전 조건과 기록
PowerShell 7 또는 Windows PowerShell에서 진행한다. 아래를 확인해 회신에 버전만 적는다.
```powershell
$PSVersionTable.PSVersion
[System.Environment]::OSVersion.Version; $env:PROCESSOR_ARCHITECTURE
git --version
uv --version
claude --version
codex --version
Get-Date -Format "yyyy-MM-dd HH:mm:ss K"
```
- `uv`, `git`이 없으면 설치 후 새 PowerShell을 연다(`https://docs.astral.sh/uv/`). `claude`/`codex` 중 하나가 없거나 로그인되어 있지 않으면 해당 CLI 셀은 **미검증**(로그인 필요 여부와 오류 코드만 기록).
- Python 3.12·3.14를 uv가 찾게 한다: `uv python install 3.12 3.14` (사용자 PC에 파이썬을 추가 설치하는 변경이며 설정 파일은 바뀌지 않는다. 원치 않으면 중단하고 미검증으로 기록).

## 2. 작업 폴더와 설정 불변 기준 해시
시험 전 사용자 설정 파일의 존재 여부와 해시를 기록한다(내용은 출력하지 않는다).
```powershell
$ROOT = Join-Path $env:TEMP ("d03-" + [guid]::NewGuid().ToString("N").Substring(0,8))
New-Item -ItemType Directory -Path $ROOT | Out-Null
$watch = @("$HOME\.claude.json", "$HOME\.codex\config.toml")
function Snap { foreach ($f in $watch) { if (Test-Path $f) { "{0} present {1}" -f (Split-Path $f -Leaf), (Get-FileHash $f -Algorithm SHA256).Hash } else { "{0} absent" -f (Split-Path $f -Leaf) } } }
Snap | Tee-Object "$ROOT\config-before.txt"
```
`~\.claude.json`은 Claude Code 사용 중 스스로 갱신될 수 있다. 시험 중 다른 Claude/Codex 세션을 열어 두지 말고, 해시가 바뀌면 임의 복원하지 말고 원인(다른 세션의 활동 등)을 기록한 뒤 해당 구간을 다시 측정한다.

## 3. 저장소 클론과 의존성
```powershell
git clone https://github.com/Ddoobyddooby/upnote-mcp.git "$ROOT\repo"
$REPO = "$ROOT\repo"
git -C $REPO rev-parse --short HEAD   # 회신에 적는다
Push-Location $REPO; uv sync --locked; Pop-Location
```
클론은 합성 DB 생성기와 stdio 하네스(`tests/`)만 쓰기 위한 것이다. **서버는 클론이 아니라 PyPI 0.5.0**을 uvx로 실행한다(아래 스크립트가 그렇게 한다).

## 4. 직접 stdio 검증 스크립트 (Python 3.12, 3.14 각각)
아래 11절의 코드를 `$ROOT\d03_verify.py`로 저장한다(저장소 밖). 그런 다음 버전마다 **빈** 하위 폴더를 지정해 실행한다.
```powershell
foreach ($v in "3.12","3.14") {
  Push-Location $REPO
  uv run python "$ROOT\d03_verify.py" --repo . --root "$ROOT\run-$v" --python $v 2>&1 | Tee-Object "$ROOT\stdio-$v.txt"
  Pop-Location
}
```
스크립트가 하는 일(모두 합성 DB, 공백·한글 경로 `합성 경로 d03\up note.sqlite3`):
- `uv python find`로 찾은 **같은 절대 경로**를 `uvx --no-cache --python <경로> --from upnote-mcp==0.5.0 upnote-mcp`에 넘겨 파이썬 버전을 고정하고, 설치 환경의 `importlib.metadata` 버전과 `initialize`의 `serverInfo.version`이 모두 0.5.0인지 본다.
- `initialize → initialized → tools/list(6개, create_note 없음) → 6개 읽기 Tool 호출 → stdin EOF → 종료 코드 0`.
- 보호 대조: 보호 노트 id와 없는 id의 `not_found` 응답 동일, 금지 마커가 응답·stderr에 0건, DB 논리 dump 전후 동일.
- 오류: `source_missing`(파일 미생성), `schema_unsupported`, `source_corrupt`, `permission_denied`(`icacls` 거부 ACL, 끝나면 복구). `permission_denied`는 파일이 실제로 읽기 거부되는지 먼저 확인하고, 거부되지 않으면(관리자 권한 등) `UNVERIFIED`로 출력한다.
- 생성 거부: 먼저 **양성 대조**(같은 uvx 명령·env로 앱 실행을 시도해 가드가 막고 로그 1건을 남기는지, `create-guard-positive-control`)를 하고, 실패하면 활성 세션을 아예 시작하지 않고 `UNVERIFIED`로 둔다. 통과하면 기본 `create_note` 미노출, 활성 세션(가드로 앱 실행 차단)에서 `invalid_argument`·`space_uncertain`·`notebook_unaddressable`, 앱 실행 시도 0건.

기대 출력은 모든 줄이 `[PASS]`이고 마지막이 `SUMMARY <버전> PASS 25 FAIL 0 UNVERIFIED 0`이다. 이 스크립트는 macOS(Python 3.12)에서 같은 기대 결과(25 PASS)를 확인했다. **Windows에서는 아직 실행된 적 없다**: `icacls` 단계와 경로 처리는 Windows에서 처음 검증된다. 스크립트 자체가 실패(예외)하면 그 출력의 마지막 5줄(경로·계정 가림)을 보고하고 해당 셀은 미검증으로 둔다.
`(info) garbage-file observed code:`는 판정이 아니라 관찰값이다(그대로 회신).

## 5. 비대화형 실호출 입력(합성 DB 1개)
```powershell
New-Item -ItemType Directory "$ROOT\model" | Out-Null
Push-Location $REPO
uv run python -c "import sys; from pathlib import Path; from tests.fixtures.synthetic_db import build_synthetic_db; build_synthetic_db(Path(sys.argv[1]))" "$ROOT\model\up note.sqlite3"
Pop-Location
```
이 DB의 기대값(스크립트와 같은 fixture): 읽기 가능한 노트 22건, 긴 노트 `n-long`(여러 청크), 태그 `공개전용`(2)·`공유`(1), 보호 노트는 노출되지 않음. 프롬프트에는 **합성 값만** 쓴다.

모델에 줄 프롬프트(영어로 짧게, 한 번에 6개 Tool을 모두 호출하게 함) — `$ROOT\prompt.txt`에 저장:
```
Call each of these read-only tools once and report only for each: tool name and whether it succeeded.
1) list_notes with limit 2  2) search_notes with query "소속" and limit 2  3) get_note with note_id "n-long" and limit 100
4) list_notebooks  5) list_tags  6) get_source_status
Do not call any other tool and do not read files.
```

## 6. Claude Code: project scope 등록 → 호출 → 해제
격리된 설정 폴더와 빈 프로젝트에서만 실행한다.
```powershell
$env:CLAUDE_CONFIG_DIR = "$ROOT\claude-config"; New-Item -ItemType Directory $env:CLAUDE_CONFIG_DIR | Out-Null
$PROJ = "$ROOT\proj"; New-Item -ItemType Directory $PROJ | Out-Null; Set-Location $PROJ
claude auth status          # configDirectory 가 위 임시 폴더인지 눈으로만 확인(경로·계정은 회신 금지)
claude mcp add --scope project --transport stdio upnote-d03 -e "UPNOTE_MCP_DB_PATH=$ROOT\model\up note.sqlite3" -e UPNOTE_MCP_ENABLE_CREATE=0 -- uvx --from "upnote-mcp==0.5.0" upnote-mcp
claude mcp list
claude mcp get upnote-d03
Get-Content .mcp.json       # 명령·인자·env가 등록한 값과 일치하는지 확인(경로는 회신 금지)
```
격리 설정 폴더는 로그인을 공유하지 않는다(macOS 실측). 그래서 등록·list·get·remove는 격리 폴더에서 하고, 실호출은 등록으로 만들어진 `.mcp.json`을 시험 루트로 복사해 **실제 설정 폴더에서** `--mcp-config <파일> --strict-mcp-config`로 넘겨 실행한다(설정 쓰기 없음, 인증 파일 복사 없음). 이때 `CLAUDE_CONFIG_DIR`을 해제하며, 평소 로그인된 CLI가 필요하다. 로그인이 안 되어 있으면 6절 실호출은 미검증(로그인 필요 여부만 기록).
```powershell
Copy-Item .mcp.json "$ROOT\mcp-d03.json"
Remove-Item Env:CLAUDE_CONFIG_DIR
Set-Location $PROJ
Get-Content "$ROOT\prompt.txt" -Raw | claude -p --output-format stream-json --verbose --no-session-persistence --max-budget-usd 0.50 --mcp-config "$ROOT\mcp-d03.json" --strict-mcp-config --allowedTools "mcp__upnote-d03__list_notes,mcp__upnote-d03__search_notes,mcp__upnote-d03__get_note,mcp__upnote-d03__list_notebooks,mcp__upnote-d03__list_tags,mcp__upnote-d03__get_source_status" | Tee-Object "$ROOT\claude-run.jsonl"
```
확인: 출력의 `tool_use` 이벤트에 위 6개 Tool 이름이 각각 나타나고, 해당 `tool_result`가 오류가 아니다(`is_error`가 true인 항목 0). 최종 자연어 답에만 결과가 있고 Tool 이벤트가 없으면 그 Tool은 **미검증**. 모델 경로에서 uvx가 고른 Python 버전은 `uvx --from "upnote-mcp==0.5.0" python --version`으로 기록한다(3.12/3.14 고정은 4절 직접 stdio에서 검증한다).

해제와 확인:
```powershell
$env:CLAUDE_CONFIG_DIR = "$ROOT\claude-config"
claude mcp remove --scope project upnote-d03
claude mcp list; Get-Content .mcp.json    # upnote-d03 이 없어야 함
Remove-Item Env:CLAUDE_CONFIG_DIR
```
새 세션 확인: 같은 폴더에서 `claude mcp list`(격리 설정 폴더 지정 또는 해제 상태 모두)를 다시 실행해 `upnote-d03`이 없고, 작업 관리자(또는 `Get-Process python*, uv*`)에 시험용 서버 프로세스가 남지 않았는지 본다.

## 7. Codex CLI: 임시 CODEX_HOME 등록 → 호출 → 해제
```powershell
$env:CODEX_HOME = "$ROOT\codex-home"; New-Item -ItemType Directory $env:CODEX_HOME | Out-Null
codex mcp add upnote-d03 --env "UPNOTE_MCP_DB_PATH=$ROOT\model\up note.sqlite3" --env UPNOTE_MCP_ENABLE_CREATE=0 -- uvx --from "upnote-mcp==0.5.0" upnote-mcp
codex mcp list
codex mcp get upnote-d03
```
`list`/`get`의 이름·명령·인자·env가 등록값과 일치하는지만 본다(설정 증거). 임시 `CODEX_HOME`에는 로그인이 없다. 인증 파일 복사·임시 홈 로그인 요구는 하지 않는다. 실호출은 **사용자 승인 필요 항목**이다: 기본 `CODEX_HOME`에서 `-c` 오버라이드로 실행하면 사용자의 다른 MCP 설정도 함께 로드될 수 있으므로, 사용자가 이를 이해하고 승인한 경우에만 아래를 실행하고(`Remove-Item Env:CODEX_HOME` 후), 승인이 없으면 7절 실호출은 **미검증**으로 기록한다. 승인한 경우:
```powershell
New-Item -ItemType Directory "$ROOT\codexcwd" | Out-Null
$envToml = "mcp_servers.upnote-d03.env={UPNOTE_MCP_DB_PATH='$ROOT\model\up note.sqlite3', UPNOTE_MCP_ENABLE_CREATE='0'}"   # TOML 리터럴 문자열(역슬래시 그대로)
Get-Content "$ROOT\prompt.txt" -Raw | codex exec --json --ephemeral --sandbox read-only --skip-git-repo-check -C "$ROOT\codexcwd" -c 'mcp_servers.upnote-d03.command="uvx"' -c 'mcp_servers.upnote-d03.args=["--from","upnote-mcp==0.5.0","upnote-mcp"]' -c $envToml -c 'mcp_servers.upnote-d03.default_tools_approval_mode="approve"' - | Tee-Object "$ROOT\codex-run.jsonl"
```
`default_tools_approval_mode="approve"`는 이 시험 서버의 모든 Tool을 승인 없이 실행하므로 **합성 DB일 때만** 쓴다(비대화형에는 승인 UI가 없다). 확인: JSONL의 MCP Tool 호출 이벤트에 6개 Tool 이름이 있고 각 결과가 성공이다. 이벤트에서 확인되지 않은 Tool은 미검증. 서버 이름에 `-`가 있어 `-c` 키 파싱이 실패하거나 PowerShell이 `$envToml`의 따옴표를 깨뜨리면(Windows PowerShell 5.1에서 가능) 오류 문구만 기록하고(성공으로 치지 않는다) 사용자 승인 없이 우회 설정을 추가하지 않는다.

해제와 확인:
```powershell
codex mcp remove upnote-d03
codex mcp list; codex mcp get upnote-d03     # 목록에서 사라지고 get이 실패해야 함
Remove-Item Env:CODEX_HOME
```

## 8. 공백·한글 경로와 uvx/PATH 부재 진단
- 공백·한글 경로: 4절·6~7절이 이미 `합성 경로 d03\up note.sqlite3`·`$ROOT\model\up note.sqlite3`(공백)를 쓴다. 등록값의 따옴표가 깨지면 오류 문구를 기록한다.
- uvx 부재(사용자 PATH와 설치는 바꾸지 않는다): 하위 프로세스에서만 PATH를 비운다.
```powershell
powershell -NoProfile -Command '$env:PATH="$env:SystemRoot\System32"; uvx --version'
```
  `uvx`가 인식되지 않는다는 오류가 나야 하며, 이것이 INSTALL.md 8절의 안내(uv 설치·새 터미널·`uvx` 절대 경로 등록)와 일치하는지 본다. 복구 확인: `(Get-Command uvx).Source` 로 절대 경로를 얻고 `& (Get-Command uvx).Source --version`이 동작하는지 기록한다(경로는 회신 금지).

## 9. README/INSTALL 대조(Windows 관점)
`docs\INSTALL.md`의 3절(등록 예시), 5절 Windows(PowerShell 등록·`TZ` 무시·인증서 프록시), 6절 해제를 위 실행과 비교해 틀린 부분을 **줄 번호와 함께 말로만** 보고한다(문서를 고치지 않는다).

## 10. 정리와 설정 불변 확인
```powershell
Snap | Tee-Object "$ROOT\config-after.txt"
Compare-Object (Get-Content "$ROOT\config-before.txt") (Get-Content "$ROOT\config-after.txt")   # 출력이 없어야 함
Get-Process | Where-Object { $_.ProcessName -match "^(python|uv|uvx|upnote-mcp)" } | Select-Object ProcessName,Id
```
시험 프로세스가 남아 있으면 종료한다. 확인이 끝나면 `Set-Location $HOME; Remove-Item -Recurse -Force $ROOT` (거부 ACL 파일이 남았으면 `icacls "$ROOT\run-3.12\denied.sqlite3" /remove:d $env:USERNAME` 후 삭제).
```powershell
uv python uninstall 3.12 3.14   # 1절에서 시험을 위해 새로 설치했고 지우고 싶을 때만
```

## 11. 스크립트 `d03_verify.py`
```python
"""D-03 direct stdio checks for upnote-mcp 0.5.0 from PyPI (synthetic data only).

Run from the repository clone:  uv run python <this file> --repo . --root <empty temp dir> --python 3.12
Prints only cell names, PASS/FAIL/UNVERIFIED and error codes. Never touches the real UpNote database.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--repo", required=True)
ap.add_argument("--root", required=True, help="empty directory for synthetic files")
ap.add_argument("--python", required=True, help="3.12 or 3.14")
ap.add_argument("--version", default="0.5.0")
args = ap.parse_args()
sys.path.insert(0, str(Path(args.repo).resolve()))

from tests.fixtures.html_samples import FORBIDDEN_IN_OUTPUT  # noqa: E402
from tests.fixtures.synthetic_db import (  # noqa: E402
    ALLOWED_NONE,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    TIME_NOTEBOOK_ID,
    build_error_db,
    build_synthetic_db,
    build_time_db,
    default_protected_markers,
)
from tests.integration.conftest import StdioSession  # noqa: E402
from tests.integration.test_create_e2e import Guard  # noqa: E402

ROOT = Path(args.root).resolve()
if ROOT.exists() and any(ROOT.iterdir()):
    sys.exit("--root must be an empty directory")
ROOT.mkdir(parents=True, exist_ok=True)
VISIBLE = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_NONE]
HIDDEN = DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE]
SIX = {"search_notes", "get_note", "list_notes", "list_notebooks", "list_tags", "get_source_status"}
results: list[tuple[str, str, str]] = []


def rec(cell: str, ok: bool | None, detail: str = "") -> None:
    status = "UNVERIFIED" if ok is None else ("PASS" if ok else "FAIL")
    results.append((cell, status, detail))
    print(f"[{status}] {cell} {detail}".rstrip(), flush=True)


def run(cmd: list[str]) -> str:
    return subprocess.run(
        cmd, capture_output=True, text=True, check=True, encoding="utf-8"
    ).stdout.strip()


py = run(["uv", "python", "find", args.python])
py_version = run([py, "--version"])
rec(f"py{args.python}-pinned", py_version.split()[1].startswith(args.python), py_version)
SERVER = [
    "uvx",
    "--no-cache",
    "--python",
    py,
    "--from",
    f"upnote-mcp=={args.version}",
    "upnote-mcp",
]
probe = run(
    [
        *SERVER[:-1],
        "python",
        "-c",
        "import sys, importlib.metadata as m; print(sys.version.split()[0], m.version('upnote-mcp'))",
    ]
)
rec("installed-package-version", probe.split()[1] == args.version, probe)


def env_for(
    db: Path, *, create: bool = False, extra: dict[str, str] | None = None
) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("UPNOTE_MCP_")}
    env["UPNOTE_MCP_DB_PATH"] = str(db)
    env["UPNOTE_MCP_ENABLE_CREATE"] = "1" if create else "0"
    env.update(extra or {})
    return env


def start(db: Path, **kw) -> tuple[StdioSession, dict]:
    s = StdioSession(env_for(db, **kw), SERVER, handshake=False)
    init = s.rpc(
        "initialize",
        {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "d03", "version": "0"},
        },
    )
    s._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
    return s, init["result"]


def dump(db: Path) -> list[str]:
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return list(con.iterdump())
    finally:
        con.close()


def all_ids(s: StdioSession) -> list[str]:
    ids, off = [], 0
    while True:
        err, page, _ = s.call("list_notes", {"limit": 7, "offset": off})
        assert not err
        ids += [i["id"] for i in page["items"]]
        if not page["hasMore"]:
            return ids
        off = page["nextOffset"]


# ---- main run on a synthetic DB whose path has spaces and Korean characters -------------------
db_dir = ROOT / "합성 경로 d03"
db_dir.mkdir()
db = build_synthetic_db(db_dir / "up note.sqlite3")
before = dump(db)
s, init = start(db)
rec(
    "initialize-serverInfo",
    init["serverInfo"]["version"] == args.version,
    init["serverInfo"]["version"],
)
names = {t["name"] for t in s.rpc("tools/list")["result"]["tools"]}
rec("tools-list-six-no-create", names == SIX, f"count={len(names)}")
ids = all_ids(s)
rec(
    "list_notes-all-paged",
    set(ids) == set(VISIBLE) and len(ids) == len(set(ids)),
    f"count={len(ids)}",
)
err, res, _ = s.call("search_notes", {"query": "소속"})
rec("search_notes", not err and res["total"] >= 1, f"total={res['total']}")
err, one, _ = s.call("list_notes", {"limit": 1})
err2, first, _ = s.call("get_note", {"note_id": "n-long", "limit": 100})
parts, off, ver, ok = [first["content"]], 0, first["version"], not err2 and first["hasMore"]
while ok and first["hasMore"]:
    off = first["nextOffset"]
    err3, first, _ = s.call("get_note", {"note_id": "n-long", "offset": off, "version": ver})
    ok = ok and not err3 and first["version"] == ver
    parts.append(first["content"])
rec("get_note-chunked", ok and not first["hasMore"], f"chunks={len(parts)}")
err, _, _ = s.call("list_notebooks")
rec("list_notebooks", not err)
err, _, _ = s.call("list_tags")
rec("list_tags", not err)
err, status, _ = s.call("get_source_status")
rec(
    "get_source_status",
    not err and status["connected"] and status["schemaOk"],
    f"visible={status.get('visibleNoteCount')}",
)
_, _, missing = s.call("get_note", {"note_id": "n-definitely-missing"})
same = all(s.call("get_note", {"note_id": h})[2] == missing for h in HIDDEN)
rec("protected-equals-missing-not_found", same, f"checked={len(HIDDEN)}")
markers = [*default_protected_markers().values(), *FORBIDDEN_IN_OUTPUT]
for m in markers:
    s.call("search_notes", {"query": m})
stderr = s.close()
code = s.proc.returncode
leaks = [m for m in markers if m in s.wire or m in stderr]
rec(
    "no-protected-marker-on-wire-or-stderr",
    not leaks and "Traceback" not in stderr,
    f"leaks={len(leaks)}",
)
rec("stdin-eof-clean-exit", code == 0, f"exit={code}")
rec("db-logical-unchanged", dump(db) == before)

# ---- errors ----------------------------------------------------------------------------------


def first_error(db_path: Path) -> str:
    sess, _ = start(db_path)
    try:
        err, body, text = sess.call("list_notes")
        return body["code"] if err else "no-error"
    finally:
        sess.close()


gone = ROOT / "nodir" / "x.sqlite3"
rec("error-source_missing", first_error(gone) == "source_missing" and not gone.parent.exists())
bare = ROOT / "bare.sqlite3"
con = sqlite3.connect(bare)
con.execute("create table unrelated(x)")
con.commit()
con.close()
rec("error-schema_unsupported", first_error(bare) == "schema_unsupported")
rec(
    "error-source_corrupt",
    first_error(build_error_db(ROOT / "corrupt.sqlite3", "notebook_notes_invalid_json"))
    == "source_corrupt",
)
garbage = ROOT / "garbage.sqlite3"
garbage.write_bytes(b"this is not sqlite" * 100)
print(f"  (info) garbage-file observed code: {first_error(garbage)}")
denied = ROOT / "denied.sqlite3"
build_synthetic_db(denied)
if os.name == "nt":
    who = os.environ["USERNAME"]
    subprocess.run(["icacls", str(denied), "/deny", f"{who}:(R)"], check=True, capture_output=True)
else:
    denied.chmod(0)
try:
    try:
        denied.read_bytes()
        readable = True
    except PermissionError:
        readable = False
    if readable:
        rec("error-permission_denied", None, "preflight: file still readable (are you admin/root?)")
    else:
        rec("error-permission_denied", first_error(denied) == "permission_denied")
finally:
    if os.name == "nt":
        subprocess.run(["icacls", str(denied), "/remove:d", who], capture_output=True)
    else:
        denied.chmod(0o600)

# ---- create_note: hidden by default, refusals when enabled, no app launch ---------------------
guard = Guard(ROOT)
# positive control: the same uvx command and env must load the guard and refuse an app launch
ctl_env = guard.env(ROOT, enable=False)
ctl_code = (
    "import os, subprocess\n"
    "try:\n"
    # a missing file, not an upnote:// URL: if the guard did not load, nothing is opened
    "    p = os.path.join(os.getcwd(), 'd03-no-such-file.txt')\n"
    "    (os.startfile(p) if os.name == 'nt' else subprocess.run(['open', '-g', p]))\n"
    "    print('LAUNCHED')\n"
    "except PermissionError:\n"
    "    print('BLOCKED')\n"
)
ctl = subprocess.run(
    [*SERVER[:-1], "python", "-c", ctl_code],
    env=ctl_env,
    capture_output=True,
    text=True,
    encoding="utf-8",
)
guard_ok = ctl.stdout.strip().endswith("BLOCKED") and guard.launches == [
    "startfile" if os.name == "nt" else "open"
]
rec("create-guard-positive-control", guard_ok, f"launches={len(guard.launches)}")
guard.log.unlink(missing_ok=True)
default_env = env_for(db)
default_env["PYTHONPATH"] = guard.env(ROOT, enable=False)["PYTHONPATH"]
default_env["UPNOTE_TEST_OPEN_LOG"] = str(guard.log)
s = StdioSession(default_env, SERVER)
rec(
    "create_note-hidden-by-default",
    "create_note" not in {t["name"] for t in s.rpc("tools/list")["result"]["tools"]},
)
s.close()
time_db = build_time_db(ROOT / "time.sqlite3")
e = guard.env(ROOT, enable=True)
codes = {}
for label, path, call in (
    ()
    if not guard_ok
    else (
        (
            "both-notebook-args",
            db,
            {"title": "T", "text": "x", "notebook": "n", "notebook_id": "n"},
        ),
        ("other-space", db, {"title": "T", "text": "x", "notebook_id": "nb-open"}),
        ("non-default-path", time_db, {"title": "T", "text": "x", "notebook_id": TIME_NOTEBOOK_ID}),
    )
):
    e["UPNOTE_MCP_DB_PATH"] = str(path)
    sess = StdioSession(e, SERVER)
    listed = "create_note" in {t["name"] for t in sess.rpc("tools/list")["result"]["tools"]}
    err, body, _ = sess.call("create_note", call)
    codes[label] = (listed, body.get("code") if err else "no-error")
    sess.close()
print("  (info) create refusals (listed, code):", codes)
if not guard_ok:
    rec(
        "create-refusals", None, "UNVERIFIED: guard did not load, enabled sessions were NOT started"
    )
    codes = {k: (True, None) for k in ("both-notebook-args", "other-space", "non-default-path")}
rec("create-enabled-lists-tool", all(v[0] for v in codes.values()) if guard_ok else None)
if guard_ok:
    rec(
        "create-both-notebook-args=invalid_argument",
        codes["both-notebook-args"][1] == "invalid_argument",
    )
    rec("create-other-space=space_uncertain", codes["other-space"][1] == "space_uncertain")
    rec(
        "create-non-default-path=notebook_unaddressable",
        codes["non-default-path"][1] == "notebook_unaddressable",
    )
    rec("create-app-launch-attempts-0", guard.launches == [], f"attempts={len(guard.launches)}")

print(
    "\nSUMMARY",
    args.python,
    "PASS",
    sum(r[1] == "PASS" for r in results),
    "FAIL",
    sum(r[1] == "FAIL" for r in results),
    "UNVERIFIED",
    sum(r[1] == "UNVERIFIED" for r in results),
)
print("root kept for inspection; delete it yourself:", "<root>")
sys.exit(1 if any(r[1] == "FAIL" for r in results) else 0)
```

## 12. 회신 양식 (이 형식 그대로, 개인 정보 없이)
```
D-03 Windows 회신
- 실행 시각/시간대: <YYYY-MM-DD HH:MM +09:00>   저장소 커밋: <해시>
- OS/아키텍처: <Windows 버전 번호, x64|arm64>   PowerShell: <버전>
- 도구 버전: uv <..> / Claude Code <..> / Codex CLI <..> / Python(3.12 실제 <x.y.z>, 3.14 실제 <x.y.z>)
- 설정 불변: ~\.claude.json <동일|변경됨: 사유>, ~\.codex\config.toml <동일|부재→부재|변경됨: 사유>
- 남은 프로세스/폴더: <없음|있음: 처리>

셀별 결과 (합격 / 실패 / 미검증 + 근거 한 줄, 오류는 코드만)
| 셀 | 결과 | 근거 |
| 3.12 uvx 고정 설치·기동·EOF 종료(스크립트) | | PASS/FAIL 줄 수 |
| 3.14 uvx 고정 설치·기동·EOF 종료(스크립트) | | |
| 직접 stdio 6 Tool·보호·DB 불변(3.12/3.14) | | |
| 오류: source_missing / schema_unsupported / source_corrupt / permission_denied | | (garbage 관찰 코드) |
| 생성: 기본 미노출 / invalid_argument / space_uncertain / notebook_unaddressable / 앱 실행 0건 | | |
| Claude Code: project add/list/get | | |
| Claude Code: claude -p Tool 6개 실호출 | | 호출 성공 수/6, 사용 Python |
| Claude Code: remove 후 새 세션에서 사라짐 | | |
| Codex: 임시 CODEX_HOME add/list/get | | |
| Codex: codex exec Tool 6개 실호출 | | 호출 성공 수/6, 사용 Python |
| Codex: remove 후 사라짐 | | |
| 공백·한글 경로 | | |
| uvx 부재 진단·복구 | | 오류 분류만 |
| 대화형 승인(사용자) / 앱 대조(사용자) | | 승인 화면 여부·생략 여부 (선택) |
| 비용·로그인 | | 사용 금액 상한, 로그인 필요 여부 |
| 문서 대조(9절) | | 틀린 줄 번호 |
```
막힌 단계는 `미검증`과 막힌 이유(로그인·비용·권한 등 코드)만 적고, 다음 셀을 계속한다.
