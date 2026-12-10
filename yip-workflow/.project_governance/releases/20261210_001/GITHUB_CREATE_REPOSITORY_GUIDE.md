# GitHub Repository 생성 완전 가이드

## 🎯 목표
GitHub에 `yip-workflow` repository 생성 후 로컬 커밋을 Push하기

---

## 📍 Step 1: GitHub 웹사이트 접속

**URL:**
```
https://github.com/new
```

이 주소를 웹 브라우저 주소창에 붙여넣으세요.

> ✅ 이미 로그인되어 있다면 바로 "Create a new repository" 페이지가 보입니다.

---

## 📋 Step 2: Repository 정보 입력

GitHub 웹사이트에서 다음과 같이 입력하세요:

### 2-1. Owner (소유자)
- **현재 상태:** `YOUR_USERNAME` 자동 선택됨
- **할 일:** 그대로 두기 (변경 금지)

### 2-2. Repository name (저장소 이름) ⭐ 필수
```
yip-workflow
```
- 텍스트 상자에 `yip-workflow` 입력
- 소문자, 하이픈(-) 사용 권장

### 2-3. Description (설명) - 선택사항
```
YIP (WLBI Yield Improvement) workflow with Project Governance
```
- 입력하면 GitHub에서 저장소 목록에 표시됨

### 2-4. Visibility (공개 범위)
```
⭕ Public  (선택)
○ Private  (선택 금지)
```
- **꼭 Public 선택!** (다른 사람들도 볼 수 있도록)

### 2-5. Initialize this repository with
다음 3개 모두 **체크 금지** ❌:
```
☐ Add a README file        (체크 금지)
☐ Add .gitignore           (체크 금지)
☐ Choose a license         (체크 금지)
```

> ⚠️ **중요:** 이미 로컬에 커밋이 있으므로 초기화 옵션을 선택하면 충돌 발생!

---

## 🟢 Step 3: Repository 생성

페이지 오른쪽 아래의 초록색 버튼 클릭:
```
[Create repository]
```

---

## 📲 Step 4: Git 명령어 복사 (매우 중요!)

버튼을 클릭하면 새 페이지가 열리고, 다음과 같은 섹션이 보입니다:

```
Quick setup — if you've done this kind of thing before

HTTPS  SSH  GitHub CLI
```

**HTTPS 탭이 선택되어 있는지 확인:**
- 선택되어 있으면 ✅ OK
- 아니면 "HTTPS" 클릭

**다음 명령어 3줄이 보입니다:**
```bash
git remote add origin https://github.com/YOUR_USERNAME/yip-workflow.git
git branch -M main
git push -u origin main
```

> 🔑 `YOUR_USERNAME`은 자신의 GitHub 사용자명으로 자동 채워짐

---

## 💻 Step 5: PowerShell에서 명령어 실행

### 5-1. PowerShell 열기
1. Windows 키 + R 누르기
2. `powershell` 입력
3. Enter 누르기

### 5-2. 올바른 폴더로 이동
```powershell
cd C:\Users\18296\Documents\temp_product\ai_workflow
```

### 5-3. Git 명령어 실행
GitHub 웹페이지에서 복사한 명령어 3줄을 PowerShell에 붙여넣으세요:

```powershell
git remote add origin https://github.com/YOUR_USERNAME/yip-workflow.git
git branch -M main
git push -u origin main
```

**완전한 예시 (YOUR_USERNAME이 "john-doe"인 경우):**
```powershell
git remote add origin https://github.com/john-doe/yip-workflow.git
git branch -M main
git push -u origin main
```

> 💡 **팁:** PowerShell에서 마우스 우클릭 → "Paste"로 붙여넣기 가능

### 5-4. 비밀번호/인증 입력
첫 번째 Push일 때:
- **Personal Access Token** 입력 요청 가능
- GitHub 계정 비밀번호가 아니라 **별도의 토큰** 필요

**토큰 생성 방법:**
1. GitHub 웹사이트 오른쪽 위 프로필 아이콘 → Settings
2. 왼쪽 메뉴 → "Developer settings"
3. "Personal access tokens" → "Tokens (classic)"
4. "Generate new token (classic)" 클릭
5. 이름: `yip-workflow-push`
6. 범위 선택: `repo` 체크
7. "Generate token" 클릭
8. 생성된 토큰 복사 (한 번만 보입니다!)
9. PowerShell의 비밀번호 입력 화면에 붙여넣기

---

## ✅ 성공 확인

명령어 실행 후 다음과 같이 보이면 성공입니다:

```
Enumerating objects: 328, done.
Counting objects: 100% (328/328), done.
Delta compression using up to 8 threads
Compressing objects: 100% (220/220), done.
Writing objects: 100% (328/328), 2.45 MiB | 1.23 MiB/s, done.
Total 328 (delta 56), reused 0 (delta 0), pack-reused 0
remote: Resolving deltas: 100% (56/56), done.
To https://github.com/YOUR_USERNAME/yip-workflow.git
 * [new branch]      main -> main
Branch 'main' set up to track remote branch 'main' from 'origin'.
```

---

## 🔍 GitHub에서 확인

이제 GitHub 웹사이트에서 확인하세요:

1. `https://github.com/YOUR_USERNAME/yip-workflow` 접속
2. 모든 파일이 보이는지 확인
3. `.project_governance/` 폴더 확인
4. `v0_6_sqlwb/` 폴더 확인

---

## ❌ 문제 해결

### 문제 1: "fatal: 'origin' already exists"
**해결:**
```powershell
git remote remove origin
# 그 다음 다시 add 명령어 실행
git remote add origin https://github.com/YOUR_USERNAME/yip-workflow.git
```

### 문제 2: "Permission denied (publickey)"
**해결:** SSH 키 설정 필요 (대신 Personal Access Token 사용)
```powershell
# HTTPS로 다시 시도
git remote set-url origin https://github.com/YOUR_USERNAME/yip-workflow.git
```

### 문제 3: "fatal: could not read Username"
**해결:** Personal Access Token을 비밀번호처럼 입력
- GitHub 설정 → Developer settings → Personal access tokens → 새로 생성

---

## 📌 체크리스트

완료 후 다음을 확인하세요:

```
☐ GitHub에 yip-workflow repository 생성됨
☐ 웹사이트에서 모든 파일 확인됨 (328개 파일)
☐ .project_governance/ 폴더 보임
☐ v0_6_sqlwb/ 폴더 보임
☐ PowerShell에서 "git push" 성공 메시지 확인
☐ 로컬 "master" 브랜치가 원격 "main" 브랜치로 변경됨
```

---

## 🎉 완료!

이제 모든 작업이 GitHub에 저장되었습니다!

**다음 세션에서:**
1. HANDOFF.md 읽기
2. 새로운 release 폴더 생성 (20261211_001)
3. 계속 작업하기

---

**작성일:** 2026-12-10  
**가이드 버전:** 1.0  
**대상:** yip-workflow repository 첫 번째 Push
