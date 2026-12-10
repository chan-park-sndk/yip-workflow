#!/usr/bin/env pwsh
# Start-Session.ps1
# Purpose: Automatically load all context from previous session
# Usage: .\Start-Session.ps1

Write-Host "`n" -NoNewline
Write-Host "╔══════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║   YIP-Workflow Session Start - Context Loader        ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════╝" -ForegroundColor Cyan

# Step 1: Verify git repository
Write-Host "`n📋 Step 1: Git Status Check" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$gitCheck = & git rev-parse --git-dir 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Not in a git repository!" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Git repository found" -ForegroundColor Green

# Get last commit
$lastCommit = & git log --oneline -1
Write-Host "Last commit: $lastCommit" -ForegroundColor Cyan

# Get working tree status
$status = & git status --porcelain
if ($status.Count -eq 0) {
    Write-Host "✅ Working tree: CLEAN" -ForegroundColor Green
} else {
    Write-Host "⚠️  Working tree: DIRTY ($($status.Count) file(s) changed)" -ForegroundColor Yellow
    Write-Host $status | Select-Object -First 5
}

# Step 2: Load Release Info
Write-Host "`n📋 Step 2: Release Information" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$currentJsonPath = ".project_governance/current.json"
if (Test-Path $currentJsonPath) {
    $current = Get-Content $currentJsonPath | ConvertFrom-Json
    Write-Host "✅ Release ID: " -NoNewline
    Write-Host "$($current.last_release_id)" -ForegroundColor Green
    Write-Host "   Last commit SHA: $($current.last_commit_sha)" -ForegroundColor Cyan
    Write-Host "   Last push: $($current.last_push_time)" -ForegroundColor Cyan
} else {
    Write-Host "⚠️  current.json not found at $currentJsonPath" -ForegroundColor Yellow
    Write-Host "    Will create new release on first commit" -ForegroundColor Gray
}

# Step 3: Load HANDOFF.md
Write-Host "`n📋 Step 3: Previous Session Handoff" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$releaseId = $current.last_release_id
$handoffPath = ".project_governance/releases/$releaseId/HANDOFF.md"

if (Test-Path $handoffPath) {
    Write-Host "✅ HANDOFF.md found: $handoffPath" -ForegroundColor Green
    Write-Host "`n📄 Content (first 40 lines):" -ForegroundColor Cyan
    Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray
    
    $handoffContent = Get-Content $handoffPath | Select-Object -First 40
    $handoffContent | ForEach-Object { Write-Host "  $_" }
    
    Write-Host "`n...👉 Read full HANDOFF.md for complete context:" -ForegroundColor Cyan
    Write-Host "   code $handoffPath" -ForegroundColor Cyan
} else {
    Write-Host "⚠️  HANDOFF.md not found at $handoffPath" -ForegroundColor Yellow
    Write-Host "    Try looking in other releases:" -ForegroundColor Gray
    & ls -Path ".project_governance/releases/" | ForEach-Object { Write-Host "      - $_" }
}

# Step 4: Load SKILL.md Summary
Write-Host "`n📋 Step 4: Workflow Procedures (SKILL.md)" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$skillPath = ".project_governance/releases/$releaseId/SKILL.md"
if (Test-Path $skillPath) {
    Write-Host "✅ SKILL.md found (Governance v0.3)" -ForegroundColor Green
    Write-Host "`n📌 Procedure Summary:" -ForegroundColor Cyan
    Write-Host "   1. Session Start: Read SKILL, DESIGN, HANDOFF, git log, VERSION_LOG" -ForegroundColor Gray
    Write-Host "   2. During Session: Capture → Implement → Record → Approve → Commit → Handoff" -ForegroundColor Gray
    Write-Host "   3. End of Session: Write HANDOFF.md, commit all, push to GitHub" -ForegroundColor Gray
    Write-Host "`n👉 Full procedures: code $skillPath" -ForegroundColor Cyan
} else {
    Write-Host "⚠️  SKILL.md not found at $skillPath" -ForegroundColor Yellow
}

# Step 5: Load DESIGN.md Summary
Write-Host "`n📋 Step 5: Approved Decisions (DESIGN.md)" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$designPath = ".project_governance/releases/$releaseId/DESIGN.md"
if (Test-Path $designPath) {
    Write-Host "✅ DESIGN.md found" -ForegroundColor Green
    Write-Host "`n📌 Architecture Summary:" -ForegroundColor Cyan
    
    $approvedCount = (Select-String -Path $designPath -Pattern "Status.*APPROVED" | Measure-Object).Count
    Write-Host "   Total approved decisions: $approvedCount" -ForegroundColor Gray
    
    # Extract first few decisions
    $decisions = Select-String -Path $designPath -Pattern "^## Decision:" -Context 2
    if ($decisions) {
        $decisions | Select-Object -First 3 | ForEach-Object {
            $decision = $_.Line
            Write-Host "   • $decision" -ForegroundColor Gray
        }
    }
    
    Write-Host "`n👉 Full architecture: code $designPath" -ForegroundColor Cyan
} else {
    Write-Host "⚠️  DESIGN.md not found at $designPath" -ForegroundColor Yellow
}

# Step 6: Load VERSION_LOG
Write-Host "`n📋 Step 6: Change History (VERSION_LOG.md)" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$versionLogPath = ".project_governance/releases/$releaseId/VERSION_LOG.md"
if (Test-Path $versionLogPath) {
    Write-Host "✅ VERSION_LOG.md found" -ForegroundColor Green
    Write-Host "`n📌 Recent Changes:" -ForegroundColor Cyan
    
    $changes = Select-String -Path $versionLogPath -Pattern "CHANGED|NEW" | Select-Object -First 5
    if ($changes) {
        $changes | ForEach-Object { Write-Host "   $_" -ForegroundColor Gray }
    }
    
    Write-Host "`n👉 Full changelog: code $versionLogPath" -ForegroundColor Cyan
} else {
    Write-Host "⚠️  VERSION_LOG.md not found" -ForegroundColor Yellow
}

# Step 7: Load PROJECT_STATE
Write-Host "`n📋 Step 7: Project Status (PROJECT_STATE.md)" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

$projectStatePath = ".project_governance/releases/$releaseId/PROJECT_STATE.md"
if (Test-Path $projectStatePath) {
    Write-Host "✅ PROJECT_STATE.md found" -ForegroundColor Green
    
    # Extract version info
    $appVersion = (Select-String -Path $projectStatePath -Pattern "YIP Version" | Select-Object -First 1).Line
    $govVersion = (Select-String -Path $projectStatePath -Pattern "Governance Version" | Select-Object -First 1).Line
    
    Write-Host "`n📌 Current Status:" -ForegroundColor Cyan
    if ($appVersion) { Write-Host "   $appVersion" -ForegroundColor Gray }
    if ($govVersion) { Write-Host "   $govVersion" -ForegroundColor Gray }
    
    Write-Host "`n👉 Full status: code $projectStatePath" -ForegroundColor Cyan
} else {
    Write-Host "⚠️  PROJECT_STATE.md not found" -ForegroundColor Yellow
}

# Final Summary
Write-Host "`n" -NoNewline
Write-Host "╔══════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║                   📋 NEXT STEPS                       ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════╝" -ForegroundColor Cyan

Write-Host "`n✅ Session start complete! Context loaded." -ForegroundColor Green
Write-Host "`n📌 Recommended reading order:" -ForegroundColor Yellow
Write-Host "   1. code .project_governance/releases/$releaseId/HANDOFF.md" -ForegroundColor Cyan
Write-Host "   2. code .project_governance/releases/$releaseId/SKILL.md" -ForegroundColor Cyan
Write-Host "   3. code .project_governance/releases/$releaseId/DESIGN.md" -ForegroundColor Cyan
Write-Host "   4. code .project_governance/releases/$releaseId/CHANGELOG.md" -ForegroundColor Cyan
Write-Host "   5. git log --oneline -10" -ForegroundColor Cyan

Write-Host "`n🚀 Ready to continue work!" -ForegroundColor Green
Write-Host "`n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━`n" -ForegroundColor Gray
