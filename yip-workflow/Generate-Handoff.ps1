#!/usr/bin/env pwsh
# Generate-Handoff.ps1
# Purpose: Automatically generate HANDOFF.md at session end
# Usage: .\Generate-Handoff.ps1 -ReleaseId "20261210_001" -SessionSummary "Completed Failure Die Analysis"

param(
    [Parameter(Mandatory=$true)]
    [string]$ReleaseId,
    
    [Parameter(Mandatory=$false)]
    [string]$SessionSummary = "Session work completed",
    
    [Parameter(Mandatory=$false)]
    [switch]$OpenInEditor = $false
)

Write-Host "`n" -NoNewline
Write-Host "╔══════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║          Generate Handoff for Next Session           ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════╝" -ForegroundColor Cyan

# Validate ReleaseId format
if ($ReleaseId -notmatch '^\d{8}_\d{3}$') {
    Write-Host "❌ Invalid ReleaseId format. Expected: YYYYMMDD_NNN" -ForegroundColor Red
    Write-Host "   Example: 20261210_001" -ForegroundColor Yellow
    exit 1
}

# Get git information
Write-Host "`n📋 Gathering information..." -ForegroundColor Yellow

$lastCommit = & git log --oneline -1
$lastCommitFull = & git log -1 --format="%H"
$lastCommitMessage = & git log -1 --pretty=%B

$handoffDir = ".project_governance/releases/$ReleaseId"
$handoffPath = "$handoffDir/HANDOFF.md"

# Create directory if not exists
if (-not (Test-Path $handoffDir)) {
    New-Item -ItemType Directory -Path $handoffDir -Force | Out-Null
    Write-Host "✅ Created directory: $handoffDir" -ForegroundColor Green
}

# Generate HANDOFF.md content
$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$isoTimestamp = Get-Date -u -Format "O"

$handoffContent = @"
# Session Handoff | $timestamp | Release $ReleaseId

## ✅ Session Summary
$SessionSummary

---

## 📋 Session Information
- **Release ID**: $ReleaseId
- **Date**: $(Get-Date -Format 'yyyy-MM-dd')
- **Time**: $timestamp UTC
- **Last commit**: $lastCommit
- **Commit SHA**: $lastCommitFull

---

## 🎯 Key Files to Review Next Session
Read in this order for best context continuity:

### 1️⃣ HANDOFF.md (this file)
Current session summary and next actions.
Location: `.project_governance/releases/$ReleaseId/HANDOFF.md`

### 2️⃣ SKILL.md
Workflow procedures and daily protocol.
Location: `.project_governance/releases/$ReleaseId/SKILL.md`

### 3️⃣ DESIGN.md
Approved architecture decisions.
Location: `.project_governance/releases/$ReleaseId/DESIGN.md`

### 4️⃣ CHANGELOG.md
Detailed change documentation.
Location: `.project_governance/releases/$ReleaseId/CHANGELOG.md`

### 5️⃣ VERSION_LOG.md
Before/after artifact versioning with SHA-256.
Location: `.project_governance/releases/$ReleaseId/VERSION_LOG.md`

---

## 🔧 Last Commit Details
**Message**:
```
$lastCommitMessage
```

**SHA**: $lastCommitFull

**Use to review**: \`git show $lastCommitFull\`

---

## 📊 Git Status at Session End
**Working tree**: $(if ((& git status --porcelain).Count -eq 0) { "CLEAN ✅" } else { "DIRTY ⚠️" })

**Branch**: $(& git rev-parse --abbrev-ref HEAD)

**Commits ahead of main**: $(& git rev-list --left-right --count main...HEAD | Select-Object -Last 1)

---

## ✨ What Changed This Session

### Code Changes
[To be filled: Which files were modified?]
- File 1: [change description]
- File 2: [change description]

### Documentation Updates
[To be filled: Which docs were updated?]
- CHANGELOG.md: [what changed]
- SKILL.md: [new rules added]
- DESIGN.md: [decisions made]

### New Rules Added (if any)
[To be filled: Any new procedures or rules?]
- Rule 1: [description]
- Rule 2: [description]

### Design Decisions Made (if any)
[To be filled: Any architectural decisions?]
- Decision 1: [description]
- Decision 2: [description]

---

## 🚀 Next Actions for Next Session

### Immediate (Start of next session)
1. [ ] Run \`.\Start-Session.ps1\` to load context
2. [ ] Read this HANDOFF.md completely
3. [ ] Review SKILL.md for current procedures
4. [ ] Check DESIGN.md for approved decisions

### Short Term (First hour)
1. [ ] [Action 1 - be specific]
2. [ ] [Action 2 - be specific]
3. [ ] [Action 3 - be specific]

### Medium Term (This week)
1. [ ] [Action 1 - be specific]
2. [ ] [Action 2 - be specific]

---

## 📌 Important Notes for Next Session

### Context Restoration
- Previous session Release ID: $ReleaseId
- All artifacts in: .project_governance/releases/$ReleaseId/
- Git repository is clean and pushed (or pending push)
- No work was lost between sessions

### Dependencies
[To be filled: Any external dependencies or prerequisites?]
- Dependency 1: [description]
- Dependency 2: [description]

### Known Issues
[To be filled: Any outstanding issues or blockers?]
- Issue 1: [description]
- Issue 2: [description]

---

## 🔄 Session Continuity Checklist

Before ending this session, verify:
- [x] HANDOFF.md written (this file)
- [ ] CHANGELOG.md updated with today's changes
- [ ] SKILL.md updated with new rules (if any)
- [ ] DESIGN.md updated with new decisions (if any)
- [ ] VERSION_LOG.md generated
- [ ] All changes committed to git
- [ ] Latest commit pushed to GitHub
- [ ] Working tree is clean

---

## 📚 Quick Reference Commands

**Start next session**:
\`\`\`powershell
.\Start-Session.ps1
\`\`\`

**View this handoff**:
\`\`\`powershell
code .project_governance/releases/$ReleaseId/HANDOFF.md
\`\`\`

**View git history**:
\`\`\`bash
git log --oneline -10
\`\`\`

**Review last commit**:
\`\`\`bash
git show $lastCommitFull
\`\`\`

---

**Generated**: $isoTimestamp  
**Handoff Version**: 1.0  
**Status**: PENDING REVIEW

---
*Please review and complete the [To be filled] sections before session end.*
"@

# Write to file
$handoffContent | Out-File -Path $handoffPath -Encoding UTF8

Write-Host "`n✅ HANDOFF.md generated successfully!" -ForegroundColor Green
Write-Host "   Location: $handoffPath" -ForegroundColor Cyan

# Display preview
Write-Host "`n📄 Preview (first 50 lines):" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray
$handoffContent -split "`n" | Select-Object -First 50 | ForEach-Object { Write-Host "  $_" }
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

# Option to open in editor
Write-Host "`n💡 Next steps:" -ForegroundColor Yellow
Write-Host "   1. Review and complete the [To be filled] sections" -ForegroundColor Cyan
Write-Host "   2. Commit: git add .project_governance/releases/$ReleaseId/HANDOFF.md" -ForegroundColor Cyan
Write-Host "   3. Commit: git commit -m 'docs: Add handoff for $ReleaseId'" -ForegroundColor Cyan
Write-Host "   4. Push: git push origin main" -ForegroundColor Cyan

if ($OpenInEditor) {
    Write-Host "`n📝 Opening in editor..." -ForegroundColor Cyan
    & code $handoffPath
}

Write-Host "`n✨ HANDOFF.md is ready for session end!" -ForegroundColor Green
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━`n" -ForegroundColor Gray
