#!/usr/bin/env pwsh
# Create-NewRelease.ps1
# Purpose: Create a new daily release and prepare baseline artifacts
# Usage: .\Create-NewRelease.ps1 -ReleaseId "20261211_001"
#   or: .\Create-NewRelease.ps1  (uses today's date)

param(
    [Parameter(Mandatory=$false)]
    [string]$ReleaseId = ""
)

Write-Host "`n" -NoNewline
Write-Host "╔══════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║            Create New Daily Release                  ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════╝" -ForegroundColor Cyan

# Generate ReleaseId if not provided
if (-not $ReleaseId) {
    $today = Get-Date -Format "yyyyMMdd"
    $ReleaseId = "${today}_001"
    Write-Host "`n📋 Auto-generated ReleaseId: $ReleaseId" -ForegroundColor Yellow
} else {
    Write-Host "`n📋 Using provided ReleaseId: $ReleaseId" -ForegroundColor Yellow
}

# Validate format
if ($ReleaseId -notmatch '^\d{8}_\d{3}$') {
    Write-Host "❌ Invalid ReleaseId format. Expected: YYYYMMDD_NNN" -ForegroundColor Red
    Write-Host "   Example: 20261210_001" -ForegroundColor Yellow
    exit 1
}

$releasePath = ".project_governance/releases/$ReleaseId"

# Check if release already exists
if (Test-Path $releasePath) {
    Write-Host "`n⚠️  Release folder already exists: $releasePath" -ForegroundColor Yellow
    $confirm = Read-Host "Overwrite existing files? (y/n)"
    if ($confirm -ne "y") {
        Write-Host "❌ Cancelled" -ForegroundColor Red
        exit 1
    }
}

# Create release directory
Write-Host "`n📁 Creating release directory..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path $releasePath -Force | Out-Null
Write-Host "✅ Created: $releasePath" -ForegroundColor Green

# Find latest release to use as baseline
Write-Host "`n📋 Finding baseline artifacts..." -ForegroundColor Yellow

$releasesPath = ".project_governance/releases"
$releases = Get-ChildItem -Path $releasesPath -Directory | Sort-Object Name -Descending

if ($releases.Count -eq 0) {
    Write-Host "⚠️  No previous releases found. Creating empty release." -ForegroundColor Yellow
} else {
    # Get latest release (excluding current one being created)
    $latestRelease = $releases | Where-Object { $_.Name -ne $ReleaseId } | Select-Object -First 1
    
    if ($latestRelease) {
        $sourceDir = $latestRelease.FullName
        Write-Host "✅ Found baseline: $($latestRelease.Name)" -ForegroundColor Green
        
        # Files to copy as baseline
        $baselineFiles = @(
            "SKILL.md",
            "DESIGN.md",
            "PROJECT_STATE.md",
            "CHANGELOG.md",
            "manifest.json"
        )
        
        Write-Host "`n📋 Copying baseline files..." -ForegroundColor Yellow
        
        foreach ($file in $baselineFiles) {
            $sourcePath = Join-Path $sourceDir $file
            $destPath = Join-Path $releasePath $file
            
            if (Test-Path $sourcePath) {
                Copy-Item -Path $sourcePath -Destination $destPath -Force
                Write-Host "✅ Copied: $file" -ForegroundColor Green
            } else {
                Write-Host "⚠️  Not found: $file" -ForegroundColor Yellow
            }
        }
    }
}

# Create HANDOFF.md template
Write-Host "`n📋 Creating HANDOFF.md template..." -ForegroundColor Yellow

$handoffTemplate = @"
# Session Handoff | $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') | Release $ReleaseId

## ✅ Session Summary
[To be filled: What was accomplished this session?]

---

## 📋 Key Files to Review Next Session
1. HANDOFF.md (this file)
2. SKILL.md (workflow procedures)
3. DESIGN.md (architecture decisions)
4. CHANGELOG.md (what changed)
5. VERSION_LOG.md (artifact versioning)

---

## ✨ What Changed This Session
[To be filled: Code changes, documentation updates, new rules, decisions]

---

## 🚀 Next Actions
[To be filled: What should be done in the next session?]

---

Generated: $(Get-Date -u -Format 'O')
Status: PENDING COMPLETION
"@

$handoffPath = Join-Path $releasePath "HANDOFF.md"
$handoffTemplate | Out-File -Path $handoffPath -Encoding UTF8
Write-Host "✅ Created: HANDOFF.md (template)" -ForegroundColor Green

# Create VERSION_LOG.md template
Write-Host "`n📋 Creating VERSION_LOG.md template..." -ForegroundColor Yellow

$versionLogTemplate = @"
# VERSION LOG | Release $ReleaseId

## Summary
Artifact versioning for release $ReleaseId

| Artifact | Status | Before SHA256 | After SHA256 | Note |
|---|---|---|---|---|
| [file] | [NEW/CHANGED/UNCHANGED] | [hash] | [hash] | [description] |

## Instructions
Complete this table with:
1. All files that changed this session
2. Before and after SHA-256 hashes
3. Status: NEW (didn't exist), CHANGED (modified), or UNCHANGED (carried forward)
4. Brief note explaining the change

## SHA-256 Calculation (PowerShell)
\`\`\`powershell
(Get-FileHash "filename.md" -Algorithm SHA256).Hash
\`\`\`

---

Generated: $(Get-Date -u -Format 'O')
Status: PENDING COMPLETION
"@

$versionLogPath = Join-Path $releasePath "VERSION_LOG.md"
$versionLogTemplate | Out-File -Path $versionLogPath -Encoding UTF8
Write-Host "✅ Created: VERSION_LOG.md (template)" -ForegroundColor Green

# Create ANALYSIS.md template
Write-Host "`n📋 Creating ANALYSIS.md template..." -ForegroundColor Yellow

$analysisTemplate = @"
# Project Analysis | Release $ReleaseId

## Executive Summary
[To be filled: High-level overview of project state]

---

## Current Status
- **Application**: [version]
- **Governance**: [version]
- **Last tested**: $(Get-Date -Format 'yyyy-MM-dd')

---

## What's Complete
- [ ] Item 1
- [ ] Item 2

---

## What Needs Work
- [ ] Item 1
- [ ] Item 2

---

## Success Criteria
- [ ] Criterion 1
- [ ] Criterion 2

---

Generated: $(Get-Date -u -Format 'O')
"@

$analysisPath = Join-Path $releasePath "ANALYSIS.md"
$analysisTemplate | Out-File -Path $analysisPath -Encoding UTF8
Write-Host "✅ Created: ANALYSIS.md (template)" -ForegroundColor Green

# Update or create current.json
Write-Host "`n📋 Updating current.json..." -ForegroundColor Yellow

$currentJson = @{
    last_release_id = $ReleaseId
    last_commit_sha = "pending"
    last_commit_message = "New release created - $ReleaseId"
    working_tree_status = "clean"
    last_push_time = Get-Date -u -Format "O"
    files_changed_count = 0
    next_release_id = ""
}

$currentJson | ConvertTo-Json | Out-File -Path ".project_governance/current.json" -Encoding UTF8
Write-Host "✅ Updated: current.json" -ForegroundColor Green
Write-Host "   Release: $ReleaseId" -ForegroundColor Cyan

# List release contents
Write-Host "`n📁 Release Contents:" -ForegroundColor Yellow
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

Get-ChildItem -Path $releasePath | ForEach-Object {
    $size = if ($_.PSIsContainer) { "[DIR]" } else { "$([math]::Round($_.Length/1KB, 1))KB" }
    Write-Host "  ✓ $($_.Name) $size" -ForegroundColor Green
}

Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Gray

# Display next steps
Write-Host "`n" -NoNewline
Write-Host "╔══════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║                   📋 NEXT STEPS                       ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════╝" -ForegroundColor Cyan

Write-Host "`n✅ Release $ReleaseId is ready!" -ForegroundColor Green

Write-Host "`n📌 To prepare for next session:" -ForegroundColor Yellow
Write-Host "   1. Complete the [To be filled] sections in template files" -ForegroundColor Cyan
Write-Host "   2. Commit all changes:" -ForegroundColor Cyan
Write-Host "      git add .project_governance/releases/$ReleaseId/" -ForegroundColor Gray
Write-Host "      git commit -m 'docs: Create release $ReleaseId'" -ForegroundColor Gray
Write-Host "   3. Push to GitHub:" -ForegroundColor Cyan
Write-Host "      git push origin main" -ForegroundColor Gray
Write-Host "   4. When next session starts, run:" -ForegroundColor Cyan
Write-Host "      .\Start-Session.ps1" -ForegroundColor Gray

Write-Host "`n📚 Release files:" -ForegroundColor Yellow
Write-Host "   .project_governance/releases/$ReleaseId/" -ForegroundColor Cyan

Write-Host "`n🚀 Ready for next session!" -ForegroundColor Green
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━`n" -ForegroundColor Gray
