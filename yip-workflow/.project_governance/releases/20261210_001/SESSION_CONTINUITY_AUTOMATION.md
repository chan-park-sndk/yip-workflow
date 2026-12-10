# Session Continuity & Automation Framework | v1.0
**Date**: 2026-12-10 | **Release**: 20261210_001

---

## Executive Summary

**목표**: 며칠 후 새 창을 열었을 때 이전 작업을 자연스럽게 이어가기  
**방법**: 체계적인 handoff 문서 + 자동화 도구  
**결과**: 0시간 context loss, 100% session continuity

---

## Part 1: 새 세션 시작시 필요한 정보 (5가지)

### 1️⃣ Release ID & Git 상태
**필요 정보**:
- 마지막 successful push commit SHA-256
- Release ID (YYYYMMDD_NNN)
- Working tree status (clean/dirty)
- 마지막 커밋 메시지

**자동화 방법**:
```bash
# .project_governance/current.json (자동 업데이트)
{
  "last_release_id": "20261210_001",
  "last_commit_sha": "758b577",
  "last_commit_message": "docs: Add session summary for Failure Die Analysis phase",
  "working_tree_status": "clean",
  "last_push_time": "2026-12-10T10:24:00Z",
  "files_changed_count": 0
}
```

**Check 명령어**:
```powershell
# 세션 시작시 실행
git status
git log --oneline -1
cat .project_governance/current.json | ConvertFrom-Json
```

---

### 2️⃣ 이전 세션의 주요 의사결정 (HANDOFF.md)
**필요 정보**:
- 이전 세션에서 완료한 작업 (What)
- 의사결정 사항 (Why)
- 다음 세션 액션 아이템 (Next)

**HANDOFF.md 체크리스트**:
```markdown
# Session Handoff | {DATE} | Release {RELEASE_ID}

## ✅ What Was Done
- [ ] 항목 1 완료
- [ ] 항목 2 완료
- [ ] 항목 3 완료

## 🎯 Key Decisions
| Decision | Status | Reference |
|----------|--------|-----------|
| 의사결정 1 | APPROVED | Link |
| 의사결정 2 | PENDING | Link |

## 📋 For Next Session (READ IN THIS ORDER)
1. This HANDOFF.md (컨텍스트 복구)
2. Latest SKILL.md (규칙 확인)
3. Latest DESIGN.md (아키텍처 확인)
4. Latest CHANGELOG.md (변경사항 확인)
5. Git log (커밋 히스토리 확인)

## 🚀 Next Actions
1. [구체적 액션]
2. [구체적 액션]
3. [구체적 액션]
```

---

### 3️⃣ 현재 아키텍처 & 규칙 (DESIGN.md + SKILL.md)
**필요 정보**:
- 승인된 설계 결정 (approved architecture decisions)
- 현재 workflow procedures (어떻게 일하는가)
- 새로 추가된 규칙 (new rules this session)

**자동화 방법**:
```bash
# DESIGN.md 최신 버전 확인
# 모든 "APPROVED" 항목 목록화
grep -A 5 "Status.*APPROVED" DESIGN.md

# SKILL.md 최신 버전 확인
# 모든 절차가 현재 작업에 적용되는지 검증
grep -A 10 "^### " SKILL.md
```

**Key Questions to Answer**:
- Q: 현재 workflow는 어떻게 되는가?  
  A: SKILL.md의 "Daily Workflow Protocol" 참조
- Q: 아키텍처 결정은 뭐가 있는가?  
  A: DESIGN.md의 "Approved Decisions" 섹션 참조
- Q: 새로운 규칙이 생겼는가?  
  A: HANDOFF.md의 "New Rules Added" 섹션 참조

---

### 4️⃣ 이전 세션의 코드/문서 변경사항 (VERSION_LOG.md)
**필요 정보**:
- 어떤 파일이 변경되었는가
- Before/After 상태 (SHA-256)
- 각 변경의 이유

**VERSION_LOG.md 예시**:
```markdown
| Artifact | Status | Before SHA256 | After SHA256 | Note |
|---|---|---|---|---|
| SKILL.md | CHANGED | abc123... | def456... | Added daily handoff protocol |
| yip.py | NEW | - | xyz789... | Failure Die Analysis phase 1 |
| v0_6_sqlwb/app.py | UNCHANGED | 111222... | 111222... | Carried forward |
```

**자동화 방법**:
```bash
# SHA-256 자동 계산 (PowerShell)
$file = "SKILL.md"
$hash = (Get-FileHash $file -Algorithm SHA256).Hash
Write-Host "$file | $hash"
```

---

### 5️⃣ 현재 프로젝트 상태 (PROJECT_STATE.md)
**필요 정보**:
- Application version
- Governance version
- Dependencies
- Known issues
- Readiness checklist

**PROJECT_STATE.md 체크리스트**:
```markdown
# Project State | Release {RELEASE_ID}

## Application Status
- YIP Version: v0.4 (or later)
- Last tested: {DATE}
- Known issues: [list]

## Governance Status
- Governance version: v0.2 (or later)
- Last updated: {DATE}

## Infrastructure
- Python: 3.12+
- Spotfire: Installed & configured
- Git: Configured

## Readiness Checklist
- [ ] All changes committed & pushed
- [ ] No uncommitted changes (git status clean)
- [ ] HANDOFF.md written
- [ ] VERSION_LOG generated
- [ ] All tests passing
```

---

## Part 2: 자동화 & 최적화 전략

### Strategy A: Git Hooks (자동 상태 기록)

**Hook 1: Pre-commit (변경사항 자동 검증)**
```bash
# .git/hooks/pre-commit
# 목적: 커밋 전 모든 governance 파일 검증

#!/bin/bash
set -e

echo "🔍 Validating governance files..."

# HANDOFF.md 존재 확인
if [ ! -f ".project_governance/releases/LATEST/HANDOFF.md" ]; then
  echo "❌ HANDOFF.md missing!"
  exit 1
fi

# CHANGELOG.md 최신 항목 확인
if ! grep -q "^# " ".project_governance/releases/LATEST/CHANGELOG.md"; then
  echo "⚠️ CHANGELOG.md may not be updated"
fi

echo "✅ All checks passed"
exit 0
```

**Hook 2: Post-commit (상태 자동 업데이트)**
```bash
# .git/hooks/post-commit
# 목적: 커밋 후 current.json 자동 업데이트

#!/bin/bash

LATEST_COMMIT=$(git log --oneline -1 | cut -d' ' -f1)
LATEST_MESSAGE=$(git log --pretty=%B -1)

# current.json 업데이트
cat > .project_governance/current.json <<EOF
{
  "last_release_id": "$(date +%Y%m%d)_001",
  "last_commit_sha": "$LATEST_COMMIT",
  "last_commit_message": "$LATEST_MESSAGE",
  "working_tree_status": "clean",
  "last_push_time": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "files_changed_count": 0
}
EOF

echo "✅ current.json updated"
```

---

### Strategy B: Automated Handoff Generation Script

**목표**: 세션 종료시 HANDOFF.md 자동 생성

```powershell
# Generate-Handoff.ps1
# 사용법: .\Generate-Handoff.ps1 -ReleaseId "20261210_001"

param(
    [string]$ReleaseId,
    [string]$SessionSummary = ""
)

$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$lastCommit = git log --oneline -1

# HANDOFF.md 템플릿
$handoff = @"
# Session Handoff | $timestamp | Release $ReleaseId

## ✅ Session Summary
$SessionSummary

## 📋 Git Status
Last commit: $lastCommit

## 🎯 Key Files to Review Next Session
1. HANDOFF.md (this file)
2. SKILL.md
3. DESIGN.md
4. CHANGELOG.md
5. VERSION_LOG.md

## 🚀 Next Actions
- [ ] Review all documentation
- [ ] Check git log for context
- [ ] Verify project state
- [ ] Continue work from previous session

Generated: $timestamp
"@

$path = ".project_governance/releases/$ReleaseId/HANDOFF.md"
$handoff | Out-File -Path $path -Encoding UTF8

Write-Host "✅ HANDOFF.md generated: $path"
```

**사용법**:
```powershell
.\Generate-Handoff.ps1 `
  -ReleaseId "20261210_001" `
  -SessionSummary "Completed Failure Die Analysis Feature proposal. Created 4 documents."
```

---

### Strategy C: Session Continuity Checklist (자동 실행)

**목표**: 새 세션 시작시 자동으로 필요한 정보 모두 로드

```powershell
# Start-Session.ps1
# 사용법: .\Start-Session.ps1

Write-Host "🚀 YIP-Workflow Session Start" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan

# Step 1: Git 상태 확인
Write-Host "`n📋 Step 1: Git Status" -ForegroundColor Yellow
git status
$lastCommit = git log --oneline -1
Write-Host "Last commit: $lastCommit" -ForegroundColor Green

# Step 2: Current.json 로드
Write-Host "`n📋 Step 2: Release Info" -ForegroundColor Yellow
$current = Get-Content ".project_governance/current.json" | ConvertFrom-Json
Write-Host "Release ID: $($current.last_release_id)" -ForegroundColor Green
Write-Host "Last commit SHA: $($current.last_commit_sha)" -ForegroundColor Green
Write-Host "Last push time: $($current.last_push_time)" -ForegroundColor Green

# Step 3: HANDOFF.md 읽기
Write-Host "`n📋 Step 3: Reading HANDOFF.md" -ForegroundColor Yellow
$releaseId = $current.last_release_id
$handoffPath = ".project_governance/releases/$releaseId/HANDOFF.md"
if (Test-Path $handoffPath) {
    Get-Content $handoffPath | Select-Object -First 30
    Write-Host "`n... (Read full file for complete context)" -ForegroundColor Cyan
} else {
    Write-Host "⚠️ HANDOFF.md not found at $handoffPath" -ForegroundColor Red
}

# Step 4: SKILL.md 요약
Write-Host "`n📋 Step 4: Workflow Procedures (from SKILL.md)" -ForegroundColor Yellow
$skillPath = ".project_governance/releases/$releaseId/SKILL.md"
if (Test-Path $skillPath) {
    Write-Host "✅ SKILL.md found. Daily workflow protocol active." -ForegroundColor Green
} else {
    Write-Host "⚠️ SKILL.md not found" -ForegroundColor Red
}

# Step 5: DESIGN.md 요약
Write-Host "`n📋 Step 5: Approved Decisions (from DESIGN.md)" -ForegroundColor Yellow
$designPath = ".project_governance/releases/$releaseId/DESIGN.md"
if (Test-Path $designPath) {
    Write-Host "✅ DESIGN.md found. Architecture confirmed." -ForegroundColor Green
} else {
    Write-Host "⚠️ DESIGN.md not found" -ForegroundColor Red
}

Write-Host "`n✅ Session start complete!" -ForegroundColor Green
Write-Host "Next: Read HANDOFF.md, SKILL.md, DESIGN.md in that order." -ForegroundColor Cyan
```

**사용법**:
```powershell
cd c:\Users\18296\Documents\temp_product\ai_workflow\yip-workflow
.\Start-Session.ps1
```

---

### Strategy D: Release Structure Automation

**목표**: 새로운 날의 release 폴더를 자동으로 생성 & 이전 artifact 복사

```powershell
# Create-NewRelease.ps1
# 사용법: .\Create-NewRelease.ps1

$today = Get-Date -Format "yyyyMMdd"
$releaseId = "${today}_001"
$releasePath = ".project_governance/releases/$releaseId"

Write-Host "🆕 Creating new release: $releaseId" -ForegroundColor Cyan

# 폴더 생성
if (-not (Test-Path $releasePath)) {
    New-Item -ItemType Directory -Path $releasePath -Force | Out-Null
    Write-Host "✅ Created directory: $releasePath" -ForegroundColor Green
} else {
    Write-Host "⚠️ Release folder already exists: $releasePath" -ForegroundColor Yellow
}

# 이전 release에서 주요 파일 복사 (baseline)
$latestPath = ".project_governance/releases/LATEST"
$sourceFiles = @("SKILL.md", "DESIGN.md", "PROJECT_STATE.md", "manifest.json")

foreach ($file in $sourceFiles) {
    $source = Join-Path $latestPath $file
    $dest = Join-Path $releasePath $file
    
    if (Test-Path $source) {
        Copy-Item -Path $source -Destination $dest -Force
        Write-Host "✅ Copied $file" -ForegroundColor Green
    } else {
        Write-Host "⚠️ Source not found: $source" -ForegroundColor Yellow
    }
}

# HANDOFF.md 테마플릿 생성
$handoffTemplate = @"
# Session Handoff | $(Get-Date -Format 'yyyy-MM-dd') | Release $releaseId

## ✅ Session Summary
[To be filled by session]

## 📋 Key Items to Review
1. HANDOFF.md (this file)
2. SKILL.md (workflow procedures)
3. DESIGN.md (architecture decisions)
4. CHANGELOG.md (what changed)
5. VERSION_LOG.md (artifact versioning)

## 🚀 Next Actions
[To be filled by session]

---
**Created**: $(Get-Date -u -Format 'O')
"@

$handoffPath = Join-Path $releasePath "HANDOFF.md"
$handoffTemplate | Out-File -Path $handoffPath -Encoding UTF8
Write-Host "✅ Created HANDOFF.md template" -ForegroundColor Green

# current.json 업데이트 (새로운 release 가리키기)
$current = @{
    last_release_id = $releaseId
    last_commit_sha = "pending"
    last_commit_message = "New release created"
    working_tree_status = "clean"
    last_push_time = Get-Date -u -Format "O"
    files_changed_count = 0
} | ConvertTo-Json

$current | Out-File -Path ".project_governance/current.json" -Encoding UTF8
Write-Host "✅ Updated current.json to point to new release" -ForegroundColor Green

Write-Host "`n✅ New release ready: $releasePath" -ForegroundColor Green
```

**사용법**:
```powershell
.\Create-NewRelease.ps1
```

---

## Part 3: 완벽한 Session Continuity 플로우

### 📅 Day 1 (오늘) - 세션 종료시
```
1. 모든 코드 변경 완료
2. CHANGELOG.md 업데이트
3. SKILL.md 새 규칙 추가 (있으면)
4. DESIGN.md 의사결정 기록 (있으면)
5. VERSION_LOG.md 생성
6. HANDOFF.md 작성
7. Git commit & push
8. .\Generate-Handoff.ps1 실행 (또는 수동 작성)
9. .\Create-NewRelease.ps1 실행 (내일 준비)
```

**최종 명령어**:
```powershell
# 세션 종료 체크리스트
git status
git add .project_governance/releases/20261210_001/
git commit -m "docs: Session 20261210_001 complete"
git push origin main
.\Generate-Handoff.ps1 -ReleaseId "20261210_001"
.\Create-NewRelease.ps1  # 내일 release 미리 준비
```

---

### 📅 Day 2 (며칠 후) - 세션 시작시
```
1. .\Start-Session.ps1 실행
   ↓ 자동으로 현재 Release ID, Git 상태, HANDOFF.md 로드
2. .project_governance/releases/{LATEST}/HANDOFF.md 읽기
   ↓ 이전 세션의 무엇을 했는지, 왜 했는지 이해
3. SKILL.md, DESIGN.md 읽기
   ↓ 현재 workflow와 아키텍처 확인
4. CHANGELOG.md, VERSION_LOG.md 읽기
   ↓ 정확히 어떤 파일이 변경되었는지 확인
5. 새 작업 시작
   ↓ 완벽한 context 상태에서 시작
```

**최종 명령어**:
```powershell
cd c:\Users\18296\Documents\temp_product\ai_workflow\yip-workflow
.\Start-Session.ps1  # 자동으로 모든 필요한 정보 로드
```

---

## Part 4: 자동화 도구 설정 (Ready-to-Use Scripts)

### 📦 Setup Instructions

**Step 1**: 다음 파일들을 프로젝트 루트에 저장:
```
yip-workflow/
├── Start-Session.ps1          # 세션 시작
├── Generate-Handoff.ps1        # Handoff 생성
└── Create-NewRelease.ps1       # 새 release 생성
```

**Step 2**: PowerShell 실행 권한 설정
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

**Step 3**: Git hooks 설정 (선택사항)
```bash
# .git/hooks 디렉토리에 scripts 복사
cp pre-commit .git/hooks/
cp post-commit .git/hooks/
chmod +x .git/hooks/*
```

**Step 4**: 프로젝트 README에 추가
```markdown
## Session Management

### Starting a New Session
```powershell
.\Start-Session.ps1
```
This automatically loads:
- Current Release ID
- Last commit info
- HANDOFF.md context
- Workflow procedures
- Architecture decisions

### Ending a Session
```powershell
.\Generate-Handoff.ps1 -ReleaseId "20261210_001" `
  -SessionSummary "Completed Failure Die Analysis"
git commit -m "..."
git push
.\Create-NewRelease.ps1
```

### Creating a New Daily Release
```powershell
.\Create-NewRelease.ps1
```
This creates tomorrow's release folder and copies baseline artifacts.
```

---

## Part 5: FAQ & Troubleshooting

### Q: 새 세션 시작시 HANDOFF.md를 못 찾았어요
**A**: 
1. 확인: `git log --oneline -5` (마지막 커밋이 뭔지)
2. 경로 확인: `.project_governance/releases/{RELEASE_ID}/HANDOFF.md`
3. current.json 확인: `.project_governance/current.json`
4. 복구: 이전 release의 HANDOFF.md 복사

### Q: 여러 release가 있는데 어느 것을 봐야 하나요?
**A**: 
1. current.json의 `last_release_id` 확인
2. 그 release의 HANDOFF.md 읽기
3. 모르겠으면: `git log --oneline -1` 로 마지막 commit 확인

### Q: Script가 실행 안 되요
**A**:
```powershell
# 실행 권한 설정
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# 또는 직접 실행
powershell -ExecutionPolicy Bypass -File .\Start-Session.ps1
```

### Q: 자동 생성된 HANDOFF.md가 너무 짧아요
**A**:
```powershell
# 수동으로 더 자세히 작성
notepad .project_governance/releases/20261210_001/HANDOFF.md
# 저장 후 git commit
```

---

## Part 6: 연속성 메트릭 (Success Criteria)

이 프레임워크가 잘 작동하는지 측정하는 방법:

| 메트릭 | 목표 | 측정 방법 |
|--------|------|---------|
| **Context Loss** | 0시간 | 새 세션에서 "이게 뭐였지?"라는 질문 없음 |
| **Setup Time** | < 5분 | .\Start-Session.ps1 실행부터 작업 시작까지 |
| **Change Tracking** | 100% | 모든 코드/문서 변경이 VERSION_LOG에 기록됨 |
| **Handoff Quality** | "명확함" | HANDOFF.md를 읽고 다음 액션이 100% 이해됨 |
| **Git History** | "깔끔함" | commit log가 session-by-session으로 구분됨 |
| **Documentation Sync** | 최신 | SKILL, DESIGN, CHANGELOG가 항상 현재 상태 반영 |

---

## Summary

**필요한 정보 (5가지)**:
1. Release ID & Git 상태 → `current.json` + `git log`
2. 이전 세션 의사결정 → `HANDOFF.md`
3. 아키텍처 & 규칙 → `DESIGN.md` + `SKILL.md`
4. 변경사항 추적 → `VERSION_LOG.md`
5. 프로젝트 상태 → `PROJECT_STATE.md`

**자동화 도구 (4가지)**:
1. `Start-Session.ps1` - 세션 시작시 모든 정보 자동 로드
2. `Generate-Handoff.ps1` - 세션 종료시 HANDOFF.md 자동 생성
3. `Create-NewRelease.ps1` - 새 day의 release 폴더 자동 생성
4. Git hooks - 커밋시 자동 검증 & 상태 업데이트

**결과**: 
- ✅ 0 시간 context loss
- ✅ < 5분 setup time per session
- ✅ 100% change tracking
- ✅ 완벽한 reproducibility

---

**Version**: 1.0 (2026-12-10)  
**Status**: READY FOR IMPLEMENTATION  
**Next**: Create PowerShell scripts and deploy to project root
