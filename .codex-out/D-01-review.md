지적 있음

# D-01 독립 리뷰

- 대상 `feat/D-01 @ 43d835a8b66f57229bdd559b963cc0540036bd41`, 기준 `main @ 78c15c2`. TASKS §4.1의 GitHub Release/PyPI Trusted Publishing을 검토했다.
- **공개 배포 보류.** 게시 승인과 검증된 커밋 연결, 배포물 파일 검사 두 건을 수정하고 재검증해야 한다.

## 지적

### 1. High · 게시 권한이 검증된 릴리스 커밋에 묶여 있지 않다

- 위치는 `.github/workflows/release.yml:6`–`:8`, `:36`–`:49`, `:81`–`:92`와 `docs/TASKS.md:78`이다. YAML상 브랜치 push와 수동 실행은 게시하지 않는다. 태그 push에서는 태그 이름과 **그 태그의** `pyproject.toml` 버전만 대조한다. 태그가 사용자가 승인한 커밋인지, 검증된 기본 브랜치의 이력에 속하는지 확인하는 조건은 없다.
- GitHub API에서 `pypi` 환경의 유일한 보호 규칙은 태그 `v*` 패턴이었다. 환경 승인자는 설정돼 있지 않았고 조회 가능한 저장소 ruleset 목록은 비어 있었다. 태그 패턴의 일치는 릴리스 커밋 검증이나 승인과 별개다. PyPI 게시자 설정도 저장소·워크플로 파일명·환경으로 연결되므로, 이 구성이 검증되지 않은 ref를 제외한다고 볼 근거가 없다. 실제 태그 push나 OIDC 토큰 발급은 수행하지 않았다. [GitHub 배포 환경 보호 규칙](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) · [PyPI 게시자 설정](https://docs.pypi.org/trusted-publishers/adding-a-publisher/)
- 제안은 릴리스 태그·SHA와 사용자 승인을 실제 게시 조건에 연결하는 것이다. 검증된 기본 브랜치 이력을 확인하고, 태그 생성·이동 제한 또는 환경 승인처럼 태그가 가리키는 워크플로 외부에도 통제를 둔다. 수용 기준은 승인된 커밋과 일치하는 릴리스만 게시 단계로 진행하고 수동 빌드·브랜치 실행·검증되지 않은 커밋은 차단되는 것이다. [GitHub 태그 ruleset](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)

### 2. High · 배포물 검사가 패키지 폴더의 임의 내부 문서를 허용한다

- 위치는 `.github/workflows/release.yml:55`–`:72`, `tests/test_packaging.py:170`–`:183`이다. 릴리스 단계는 일부 확장자·경로만 차단한다. 패키지 테스트는 wheel의 패키지 전체 접두어와 sdist의 `src/`를 허용한다.
- 지정 커밋을 임시 폴더에 풀어 `src/upnote_mcp/QA-NONRELEASE-SYNTH.md`에 합성 문장만 추가했다. 두 아카이브에 이 파일이 포함됐고, 워크플로의 아카이브 검사 스크립트는 종료 0, 패키징 테스트는 7개 통과였다. 실제 후보를 그대로 빌드한 두 아카이브에는 이 파일이 없었다.
- 게시 직전 검사에서 제품 모듈·라이선스·README와 예상 빌드 메타데이터만 허용하도록 명시한다. sdist와 wheel 모두에서 검증하며, 패키지 폴더에 들어간 합성 내부 문서 등 예상 밖 일반 파일이 게시 전 실패하는 음성 대조군을 둔다.

### 3. Medium · 변경 이력이 접힌 섹션의 본문 보존 여부를 확정적으로 표현한다

- 위치는 `CHANGELOG.md:30`, `docs/PLAN.md:59`다. PLAN은 plain text에서 접힘 상태가 손실되며, 접힌 부분의 본문 자체가 포함되는지는 미확인으로 기록한다. 릴리스 문구의 “Collapsed sections … are not preserved”는 본문도 반환되지 않는다는 의미로 읽힐 수 있다.
- 접힘 상태의 손실과 본문 포함 여부 미확인을 명시적으로 구분한다. 공개 노트 안의 접힌 부분을 보안 경계로 인식하게 하는 표현을 피한다.

## 직접 검증

- 지정 커밋에서 `git diff --check`, locked sync, Ruff 검사·포맷 검사, Python 3.14.2 pytest **597개**(skip 0), `uv build`, 두 배포물의 `twine check --strict`를 확인했다. 로컬 wheel을 `uvx --from`으로 실행해 임시 누락 DB 환경에서 stdin EOF 정상 종료를 확인했다. 공개 인덱스 설치는 게시 후 확인 대상이다.
- GitHub upstream의 태그를 읽기 전용으로 조회했다. checkout v7.0.1 `3d3c42e5…`, setup-uv v10.4.2 `36300bab…`, upload-artifact v7.0.2 `cf430e03…`, download-artifact v8.0.2 `9000827c…`, pypi-publish v1.14.3의 annotated tag가 가리키는 커밋 `7245906f…`까지 모두 workflow의 전체 SHA와 일치했다.
- 기본 workflow는 `contents: read`이고 build에서 checkout 자격 증명을 보존하지 않는다. 토큰 입력 없이 `id-token: write`는 게시 job에만 부여한다. 같은 workflow 실행에서 생성한 이름 지정 artifact를 build 이후 가져오며 다른 run의 artifact를 선택하는 입력이 없다. 태그 값은 환경변수로만 전달되고 고정 Python 스크립트를 실행한다. 스크립트에서 `v0.1.0` 성공 및 다른 버전 태그 거부를 직접 확인했다. [PyPI Trusted Publishing 사용법](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
- 후보 wheel 및 sdist의 파일 목록은 각각 19개 항목이었다. 테스트·내부 QA 문서·SQLite 데이터·로그·환경파일 징후를 발견하지 않았다. wheel SHA-256 `54625795598673f49bc2bfab1ec8b718e9386d9f491cc3024e659e7ff42142ea`, sdist `aef91fb17681880645cafdee809cd42ea2b6233be8f4934f18aa67f5c7b8a832`. 두 메타데이터에 작성자 이메일이 없고 Markdown 설명의 모든 외부 문서 링크는 절대 URL이다. `twine check --strict`는 후보의 렌더링 가능성 증거다.
- 버전 0.1.0, Python 3.12 이상, MIT, macOS alpha, 서버 진입점 및 README/INSTALL의 게시 후 설치 문구가 후보 설정과 일치한다. 실제 PyPI 렌더링, pending publisher 등록, OIDC·attestation, 태그 또는 수동 workflow 실행, GitHub Release 생성은 미검증이다. 조회한 origin/main은 기준 커밋이고 v0.1.0 태그는 없었다. 원격 설정은 변경하지 않았다.

## 재리뷰 1

**지적 있음 · 공개 배포 보류.** 배포 전 sdist 허용 목록이 아카이브의 최상위 디렉터리 밖 일반 파일을 거부하도록 수정한 뒤 재검증한다. 대상은 `feat/D-01 @ b28a9724de8460b81f1ead3c6c11f16bf9710f9f`다.

- 기존 지적 1은 해소됐다. release build는 태그 SHA가 `origin/main` 이력에 속하고 같은 SHA의 main push CI가 성공한 경우에만 진행한다. GitHub API에서 이 필터가 이미 성공한 main SHA의 실행을 반환하는 것을 직접 확인했다. `pypi` 환경의 필수 승인자 1명과 `v*` 태그 제한, 활성 `release-tags` ruleset의 태그 생성·변경·삭제 제한 및 저장소 관리자에 대한 예외를 읽기 전용으로 확인했다.
- 기존 지적 2의 재현 파일 `QA-NONRELEASE-SYNTH.md`는 수정된 워크플로 검사에서 wheel과 sdist 각각 종료 코드 1로 거부됐다. 원본 후보는 종료 코드 0이었다. 아래 경계 조건은 남아 있다.
- 기존 지적 3은 해소됐다. `CHANGELOG.md:30`–`:32`는 접힘 상태 손실과 접힌 본문 포함 여부 미확인을 각각 명시한다.

### Medium · sdist의 최상위 디렉터리 밖 일반 파일이 게시 전 검사를 통과한다

- 위치는 `.github/workflows/release.yml:125`–`:135`, `tests/test_packaging.py:196`–`:208`이다. 두 구현 모두 `upnote_mcp-0.1.0` 문자열 바로 뒤에 경로 구분자가 있는지 확인하지 않아, 최상위 일반 파일 `upnote_mcp-0.1.0README.md`를 허용 목록의 `README.md`로 해석한다.
- 임시 디렉터리에서 정상 sdist에 해당 이름의 합성 파일 한 개를 추가한 뒤 실제 워크플로의 검사 스크립트를 실행했다. 종료 코드 0으로 통과했다. 수정 전 정상 빌드 산출물과 수정 후 정상 빌드 산출물의 SHA-256은 두 형식 모두 일치했다. 이 재현은 게시 검사의 경계 결함을 확인한 것이며 정상 빌드에 이 파일이 포함됐다는 증거는 없다.
- 루트 이름 자체는 디렉터리 엔트리에만 허용하고 나머지 멤버는 `prefix + "/"` 경계 뒤의 상대 경로를 검사한다. 테스트의 검사에도 같은 경계를 적용하고, 루트 밖 합성 파일이 실제 워크플로 검사에서 실패하는 경우를 추가한다.

`git diff --check`, locked sync, Ruff 검사 및 포맷 검사, pytest 603개, `uv build`, 두 배포물의 `twine check --strict`를 직접 확인했다. 태그 push, 실제 GitHub Actions 실행, PyPI 게시 및 설치는 확인 필요다.

## 재리뷰 2

**통과 · QA의 공개 배포 보류 해제.** 대상은 `feat/D-01 @ 7d1daadedad89195a91c4d66ed71f7cb7227c1f7`이며, 재리뷰 1의 `b28a972` 이후 변경된 검사와 회귀 테스트를 확인했다.

- 재리뷰 1의 sdist 루트 경계 지적이 해소됐다. `.github/workflows/release.yml:129`–`:146`과 `tests/test_packaging.py:204`–`:224`에서 루트 자체는 디렉터리만 허용하고, 그 아래 항목에는 루트 이름 뒤의 `/`를 요구한 뒤 상대 경로를 검사한다.
- 전체 pytest **617개 통과**. 루트 이름 뒤에 허용 파일명을 붙인 기존 실패 유형을 포함해 합성 sdist 10건과 wheel 3건의 거부를 검사했다. 정상 합성 sdist 테스트와 실제 후보 두 파일에 대한 워크플로 검사 스크립트의 로컬 실행도 통과했다.
- `git diff --check`, Ruff 검사와 포맷 검사, `uv build`, 두 배포물의 `twine check --strict`가 통과했다. 정상 wheel과 sdist의 SHA-256은 재리뷰 1 후보와 각각 일치했다.
- GitHub Actions 실실행, 태그 발행, PyPI 게시 및 공개 인덱스 설치는 확인 필요다.
