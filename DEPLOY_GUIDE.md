# 핫딜모아 — 코딩 없이 무료로 인터넷에 올리기

이 문서는 **프로그래밍을 하지 않는 분**을 위한 설명서입니다.
순서대로 따라 하면 30분 안에 `https://내사이트.vercel.app` 주소로 핫딜 사이트가 열리고,
이후에는 **15분마다 자동으로 새 딜이 올라옵니다.**

> **2026-12-11 구조 변경 안내**
> 크롤링과 데이터는 이제 **`rofail025/hotdeal-data`** 저장소가 5분마다 처리합니다. (이 저장소는 화면만 배포)
> 그래서 이 문서의 "GitHub Actions 로 15분마다 자동 수집" 부분은 옛 설명입니다. 데이터·워크플로는 hotdeal-data 저장소를 보세요.

> 준비물: 이메일 하나, GitHub 계정(무료), Vercel 계정(무료)
> 돈: 0원 (Vercel 무료 플랜 + GitHub Actions 무료)

---

## 0. 먼저 알아둘 것 (1분)

- 이 사이트는 **서버도, 데이터베이스도 없습니다.** 크롤러가 만든 `deals.json` 파일 하나를 화면에서 읽는 방식이라, 무료로 가볍게 돌아갑니다.
- 구조는 딱 두 덩어리입니다.
  - `crawler/` → 15분마다 핫딜을 긁어오는 파이썬 프로그램
  - `web/` → 그 결과를 예쁘게 보여주는 화면
- GitHub가 "창고 + 자동 작업실", Vercel이 "전시장" 역할을 합니다.
  GitHub에 파일을 올리면 → GitHub가 15분마다 크롤러를 돌려 `deals.json`을 갱신하고 → Vercel이 바뀐 화면을 자동으로 다시 배포합니다.

---

## 1. GitHub 저장소(창고) 만들기

1. <https://github.com> 에 접속해 로그인합니다. (계정이 없다면 **Sign up**으로 3분 만에 만들 수 있어요.)
2. 오른쪽 위 **+** 버튼 → **New repository** 클릭.
3. 아래처럼 채웁니다.
   - **Repository name**: `hotdeal-moa` (원하는 이름 가능, 영어 소문자·하이픈 권장)
   - **Description**: `커뮤니티 핫딜 모음` (생략 가능)
   - **Public** 선택 ← 무료 자동 실행 한도가 넉넉합니다. (Private도 되지만 Actions 무료 시간이 월 2,000분으로 제한됩니다. 하루 96번 × 약 1~2분이면 빠듯할 수 있어요.)
   - **Add a README file** 은 체크하지 않습니다.
4. **Create repository** 클릭.

---

## 2. 프로젝트 파일 올리기

### 방법 A — 웹 화면에서 끌어다 놓기 (가장 쉬움)

1. 방금 만든 저장소 화면에서 **Add file** → **Upload files** 클릭.
2. 내 컴퓨터에서 `hotdeal-site` 폴더를 열고, **폴더 안의 내용물 전체**(`crawler`, `web`, `.github`, `README.md`, `DEPLOY_GUIDE.md`, `vercel.json`, `.gitignore`)를 선택해 업로드 영역에 끌어다 놓습니다.
3. 아래 **Commit changes** 클릭.

> ⚠️ `.github` 폴더가 함께 올라가지 않는 경우가 있습니다. 그럴 때는
> 저장소에서 **Add file → Create new file** 을 누르고 파일 이름 칸에
> `.github/workflows/crawl.yml` 을 입력한 뒤, `.github/workflows/crawl.yml` 파일 내용을 통째로 붙여넣고 Commit 하면 됩니다.
> (파일 이름에 `/`를 넣으면 GitHub가 자동으로 폴더를 만들어 줍니다.)

### 방법 B — GitHub Desktop 사용 (폴더째 관리하고 싶을 때)

1. <https://desktop.github.com> 에서 GitHub Desktop 설치 후 로그인.
2. **File → Add local repository** → `hotdeal-site` 폴더 선택 → **create a repository** 안내에 따라 생성.
3. **Publish repository** 클릭 (Public 유지).

### 올렸는지 확인

저장소 첫 화면에 `crawler`, `web`, `.github` 폴더가 보이면 성공입니다.
`web/public/data/deals.json` 도 들어 있어서 **처음부터 딜이 보입니다.**

---

## 3. 자동 크롤링 켜기 (GitHub Actions)

GitHub는 기본적으로 자동 작업이 저장소에 **쓰기**를 못 하게 막아둡니다. 딱 한 번 풀어주면 됩니다.

1. 저장소 위쪽 **Settings** 클릭.
2. 왼쪽 메뉴에서 **Actions → General** 클릭.
3. 아래로 내려 **Workflow permissions** 항목에서
   **Read and write permissions** 을 선택 → **Save**.
4. 저장소 위쪽 **Actions** 탭 클릭.
   - "Workflows aren't being run on this repository" 같은 안내가 나오면 **I understand my workflows, go ahead and enable them** 클릭.
5. 왼쪽 목록에서 **핫딜 수집 (15분마다)** 선택 → 오른쪽 **Run workflow** 버튼 → **Run workflow**.
6. 1~2분 뒤 새로고침하면 실행 기록이 생깁니다. 초록 체크가 뜨면 자동 수집이 정상 동작하는 것입니다.

이제부터 **15분마다** 자동으로 돌아갑니다. (GitHub 무료 정책상 실제 시작은 5~15분 늦을 수 있습니다.)

---

## 4. Vercel에 올려서 주소 만들기

1. <https://vercel.com> 접속 → **Continue with GitHub** 로 가입/로그인 (카드 등록 없음).
2. 오른쪽 위 **Add New… → Project** 클릭.
3. **Import Git Repository** 목록에서 방금 만든 `hotdeal-moa` 옆 **Import** 클릭.
   - 목록에 안 보이면 **Adjust GitHub App Permissions** 를 눌러 저장소 접근을 허용하세요.
4. 설정 화면에서 **아무것도 건드리지 말고** 아래 **Deploy** 클릭.
   - 저장소에 들어 있는 `vercel.json` 이 "web 폴더에서 빌드해서 web/dist 를 서비스하라"고 알려주기 때문에 자동으로 맞춰집니다.
   - Framework Preset, Build Command, Output Directory 는 비워두세요.
5. 1~2분 기다리면 **Congratulations!** 화면과 함께 주소가 나옵니다.
   예: `https://hotdeal-moa-xxxx.vercel.app`

주소를 눌러보세요. 딜 카드들이 보이고, 카드를 누르면 원문 게시글로 이동합니다.

---

## 5. 내 주소로 바꾸기 (선택)

- **주소 이름 바꾸기**: Vercel 프로젝트 → **Settings → Domains** → `hotdeal-moa-xxxx.vercel.app` 옆 **Edit** → 원하는 이름(예: `my-hotdeal`) 입력 → **Save**. `https://my-hotdeal.vercel.app` 로 바뀝니다.
- **내 도메인 연결**: 같은 화면에서 **Add** → 가진 도메인 입력 → 안내되는 DNS 값을 도메인 업체(가비아, Cloudflare 등)에 추가하면 됩니다.

---

## 6. 잘 돌아가는지 확인하는 방법

| 확인할 것 | 어디서 |
|---|---|
| 크롤러가 도는지 | GitHub 저장소 → **Actions** 탭 → 실행 목록에 초록 체크 |
| 어떤 사이트가 성공/실패했는지 | Actions 실행 클릭 → 맨 아래 **요약** 단계 로그 (`[OK] 클리앙 31개` 처럼 표시) |
| 사이트에 새 딜이 올라오는지 | 사이트 상단의 `업데이트 N분 전` 표시 |
| 사이트별 수집 상태 | 사이트 맨 아래 footer (초록 점 = 정상, 회색 = 차단) |

---

## 7. 자주 생기는 문제

**Q. 사이트가 하얗게 나오고 딜이 하나도 없어요.**
`web/public/data/deals.json` 이 없거나 비어 있을 수 있습니다. GitHub에서 그 파일을 열어 `"deals": [...]` 안에 내용이 있는지 확인하세요. 비어 있다면 Actions 탭에서 **Run workflow** 를 한 번 실행해 주세요.

**Q. Actions가 빨간색(실패)으로 끝나요.**
- `Permission denied` / `403` 이 보이면 → 3번(Settings → Actions → General → Read and write permissions)을 다시 확인하세요.
- `pip install` 에서 실패하면 → **Run workflow** 로 한 번 더 실행해 보세요. (일시적인 네트워크 오류가 대부분입니다.)

**Q. 특정 사이트만 계속 0개로 나와요.**
지금은 수집하는 7곳(뽐뿌·루리웹·클리앙·아카라이브·개드립·어미새·맘이베베)이 모두 정상이어야 합니다.
퀘이사존·에펨코리아·쿨엔조이는 해외/데이터센터 IP를 막아둔 사이트라 활성 목록에서 빼 두었습니다(파서만 보관).
그래도 한 곳이 0개/에러로 나오면 상대 사이트가 잠시 막았을 수 있으니 **Run workflow** 로 한 번 더 돌려 보세요.
→ 국내 서버나 프록시가 있다면 크롤러에 `PROXY_URL` 환경변수로 넣으면 살아납니다. (아래 8번 참고)

**Q. Vercel 빌드가 실패해요.**
프로젝트 → **Settings → General → Root Directory** 가 비어 있는지 확인하세요. (비어 있어야 `vercel.json` 설정이 적용됩니다.) 그래도 실패하면 **Deployments → 실패한 배포 → View Build Logs** 의 마지막 20줄을 보면 원인이 나옵니다.

**Q. 딜이 너무 많거나 적어요.**
`crawler/run.py` 실행 시 `--limit 40` 이 사이트당 개수입니다. `.github/workflows/crawl.yml` 의 그 숫자를 바꾸면 됩니다. (사이트당 20~60 권장)

**Q. 15분이 너무 자주예요.**
`.github/workflows/crawl.yml` 의 `- cron: "*/15 * * * *"` 를 `- cron: "0 * * * *"` (1시간마다) 또는 `- cron: "0 */3 * * *"` (3시간마다)로 바꾸면 됩니다. GitHub 웹에서 파일을 열고 오른쪽 위 연필 아이콘으로 수정 → Commit.

---

## 8. 조금 더 손보고 싶을 때 (선택)

- **사이트 이름/색 바꾸기**: `web/src/components/Header.jsx` 의 `핫딜모아` 글자, `web/tailwind.config.js` 의 색상, `web/index.html` 의 `<title>`.
- **카드에 보이는 정보 바꾸기**: `web/src/components/DealCard.jsx`.
- **필터 항목 추가**: `web/src/App.jsx` 의 `CATEGORIES`, `MALL_ORDER` 배열.
- **새 커뮤니티 추가**: `README.md` 의 "새 커뮤니티 추가하기" 참고 — 파이썬 파일 하나 + 한 줄 등록이면 끝입니다.
- **국내 프록시로 막힌 사이트 뚫기**:
  1. GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret**
  2. 이름 `PROXY_URL`, 값 `http://아이디:비밀번호@프록시주소:포트`
  3. `crawl.yml` 의 `핫딜 수집` 단계 `env:` 에 `PROXY_URL: ${{ secrets.PROXY_URL }}` 한 줄 추가.

---

## 9. 꼭 지켜야 할 것

- **저작권**: 이 사이트는 제목·가격·쇼핑몰·썸네일 링크만 보여주고 본문/댓글을 복사하지 않습니다. 카드를 누르면 원문으로 이동합니다. 이 방식이 가장 안전하지만, 운영 규모가 커지면 각 커뮤니티의 이용약관(크롤링·재게시 조항)을 한 번 확인하세요.
- **서버 예절**: 수집 주기를 15분보다 짧게 줄이지 마세요.
- **광고·수익화**: Vercel 무료 플랜은 상업적 이용도 가능하지만, 광고를 붙이려면 개인정보처리방침·쿠키 고지가 필요할 수 있습니다.
- **개인정보**: 이 사이트는 방문자의 개인정보를 수집하지 않습니다. (검색어·필터는 방문자 브라우저에만 저장됩니다.)

---

## 부록 — 로컬(내 컴퓨터)에서 직접 돌려보기

파이썬과 Node.js가 설치된 컴퓨터라면:

```bash
cd hotdeal-site/crawler
pip install -r requirements.txt
python run.py

cd ../web
npm install
npm run dev      # http://localhost:5173 에서 확인
```

크롤러만 다시 돌리고 싶을 때는 언제든 `python run.py` 를 실행하면 `web/public/data/` 의 JSON이 새로 만들어집니다.
