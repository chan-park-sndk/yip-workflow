# GitHub에서 New Repository 생성하고 Push하는 완전 가이드

## 🎯 목표
Local 커밋을 GitHub에 올리기

---

## 📱 STEP 1️⃣: GitHub에 로그인

**현재 상태 확인:**
- 웹 브라우저에서 `https://github.com` 접속
- 화면 오른쪽 위를 보세요

**로그인 여부:**
```
✅ 로그인됨:  프로필 사진/아이콘이 보임
❌ 로그인 안됨: 'Sign in' 버튼이 보임 → 클릭하고 로그인
```

---

## 🆕 STEP 2️⃣: New Repository 만들기

**가장 빠른 방법 (URL 직접 입력):**
1. 주소창에 다음을 복붙하고 엔터 👇
   ```
   https://github.com/new
   ```
2. 바로 "Create a new repository" 페이지로 이동!

**다른 방법들:**
- 오른쪽 위 프로필 아이콘 클릭 → 드롭다운 메뉴 → "New repository"
- 왼쪽 위 GitHub 로고 옆 '+' 버튼 → "New repository"

---

## 📝 STEP 3️⃣: Repository 정보 입력

Create a new repository 페이지에서:

### ✏️ 필드 1: Repository name (필수)
```
📌 입력: yip-workflow
```

### ✏️ 필드 2: Description (선택)
```
📌 입력: YIP (WLBI Yield Improvement) workflow with Project Governance
```
(또는 자유롭게 써도 됨)

### ✏️ 필드 3: Visibility
```
⭕ Public  ← 추천 (공개)
🔒 Private ← 비공개
```

### ✏️ 필드 4: Initialize this repository
```
❌ Add a README file        (체크 금지!)
❌ Add .gitignore           (체크 금지!)
❌ Choose a license         (체크 금지!)
```

**💡 왜 체크 금지?**
- Local에 이미 파일이 있음
- 충돌 방지

---

## ✅ STEP 4️⃣: Create Repository 버튼 클릭

오른쪽 아래의 초록색 버튼:
```
🟢 [Create repository]
```

**클릭하면:**
- Repository 생성 완료
- 새 페이지 표시
- URL과 git 명령어 보여줌

---

## 🔗 STEP 5️⃣: Local에서 Git 명령어 실행

**GitHub에서 보여주는 명령어들을 복사해서 아래 대로 실행:**

### 명령어 1️⃣: Remote 추가
```powershell
cd C:\Users\18296\Documents\temp_product\ai_workflow

git remote add origin https://github.com/YOUR_USERNAME/yip-workflow.git
```

⚠️ **YOUR_USERNAME을 실제 GitHub 사용자명으로 바꾸기!**

예시:
```powershell
git remote add origin https://github.com/chan-park/yip-workflow.git
```

### 명령어 2️⃣: Branch 이름 변경 (master → main)
```powershell
git branch -M main
```

### 명령어 3️⃣: Push! (로컬 → GitHub)
```powershell
git push -u origin main
```

**완료!** ✅

---

## 🎓 화면 설명

### Create Repository 페이지 모습

```
┌─────────────────────────────────────────────────────────┐
│                                                         │
│  📄 Create a new repository                           │
│                                                         │
│  Repository name *                                     │
│  ┌────────────────────────────┐                       │
│  │ yip-workflow               │                        │
│  └────────────────────────────┘                        │
│                                                         │
│  Description (optional)                                │
│  ┌────────────────────────────┐                       │
│  │ YIP workflow...            │                        │
│  └────────────────────────────┘                        │
│                                                         │
│  Visibility                                            │
│  ⭕ Public                                             │
│  ○ Private                                             │
│                                                         │
│  ☐ Add a README file                                  │
│  ☐ Add .gitignore                                     │
│  ☐ Choose a license                                   │
│                                                         │
│                            🟢 [Create repository]      │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## ✨ Push 후 GitHub에서 보이는 것

Repository 생성 후:
```
✅ 모든 커밋 표시됨
   - c532f45: chore: Initial commit...
   - 2be50e5: docs: Add session complete summary...

✅ Governance 파일들 보임
   - SKILL.md
   - DESIGN.md
   - HANDOFF.md
   - ... 등 모두

✅ 파일 개수, 커밋 수 표시

✅ 다른 사람이 git clone으로 받을 수 있음
```

---

## 🆘 문제 해결

### Q: "fatal: could not read Username"
```
A: GitHub Personal Access Token (PAT) 필요
   1. GitHub Settings → Developer settings → Personal access tokens
   2. 토큰 생성
   3. 명령어 실행 시 비번 대신 토큰 입력
```

### Q: "fatal: remote origin already exists"
```
A: 이미 연결되어 있음
   git remote remove origin
   그 후 다시 추가
```

### Q: 실패했을 때 처음부터 하려면?
```powershell
git remote remove origin
# 그 후 위의 명령어들 다시 실행
```

---

## 📌 체크리스트

```
GitHub 사이트:
  ☐ https://github.com 접속
  ☐ 로그인 확인 (프로필 사진 보임)
  ☐ https://github.com/new 접속
  ☐ Repository name: yip-workflow 입력
  ☐ Description 입력 (선택)
  ☐ Public 선택
  ☐ 초기화 옵션 모두 체크 금지
  ☐ [Create repository] 클릭
  ☐ 화면의 URL 복사

Local 터미널:
  ☐ cd C:\Users\18296\Documents\temp_product\ai_workflow
  ☐ git remote add origin https://github.com/USERNAME/yip-workflow.git
  ☐ git branch -M main
  ☐ git push -u origin main
  ☐ 완료! GitHub에서 파일들 보이는지 확인
```

---

## 🎉 완료!

이제 GitHub에 모든 코드와 governance 파일이 저장됨!

**다음:**
- 다른 컴퓨터에서 `git clone https://github.com/USERNAME/yip-workflow.git` 로 받을 수 있음
- 팀원들과 공유 가능
- 다음 세션에서도 GitHub에서 최신 버전 가져올 수 있음
