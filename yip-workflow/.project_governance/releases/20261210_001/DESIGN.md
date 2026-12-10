# Project Governance Architecture | v0.3 (2026-12-10)

## Overview
YIP (WLBI Yield Improvement) uses a **dual-layer governance model**:

1. **Application Layer** (v0.4): WLBI kanban board, SQL workbench, yield analysis
2. **Governance Layer** (v0.2): Decision logging, skill management, artifact versioning

This design ensures that code changes, design decisions, and procedures are tracked, approved, and reproducible across multiple AI-assisted development sessions.

---

## Approved Decisions

### Decision 1: Project Governance as Standard Daily Workflow
**Status**: APPROVED  
**Date**: 2026-12-09  
**Approver**: Chan  
**Reference**: CHG-20261209_105020_292704

**Decision**:
Project Governance v0.2 will be used as the standard tool for recording and managing daily design decisions, project progress, skill changes, and session handoffs.

**Architecture**:
- Each project maintains its own Decision Ledger, Project State, Skill records, and Handoff history
- Project Governance is a shared management module, independent of YIP, SAGE, and other projects
- All changes follow: Capture → Review Diff → Approve → Commit → Handoff
- Approved changes preserve previous versions and maintain traceability
- Skill procedure changes and executable code changes require separate verification

**Rationale**:
Reduce manual documentation, prevent loss of design decisions across Copilot sessions, and establish a reusable governance workflow for engineering AI projects.

---

### Decision 2: Release ID Versioning (YYYYMMDD_NNN)
**Status**: APPROVED  
**Date**: 2026-12-09  
**Approver**: Chan

**Decision**:
One immutable release ID per day, format `YYYYMMDD_NNN` (e.g., 20261210_001), shared by all artifacts:
- Design, Decisions, Skill, State, Handoff, Next Actions
- Changelog, Version Log, Manifest

Unchanged artifacts are carried forward with same release ID.

**Rationale**:
Single source of truth for each day's work. VERSION_LOG shows before/after state.

---

### Decision 3: Daily Session Start Checklist
**Status**: APPROVED  
**Date**: 2026-12-10  
**Approver**: Chan (implied)

**Decision**:
Every new session starts by reading:
1. Latest SKILL.md (procedures, protocols)
2. Latest DESIGN.md (approved architecture)
3. Latest HANDOFF.md (previous session's decisions & next actions)
4. Git log (last approved commits)
5. Latest VERSION_LOG (what files changed)

**Rationale**:
Ensures seamless continuity. No lost context or duplicated work. Each session naturally extends previous work.

---

### Decision 4: Change Recording Protocol
**Status**: APPROVED  
**Date**: 2026-12-10  
**Approver**: Copilot

**Decision**:
Every code or design change follows: Capture → Implement → Record → Approve → Commit → Handoff

**Record** phase includes:
- CHANGELOG.md update (what changed, why, who approved)
- SKILL.md update (if new procedures introduced)
- DESIGN.md update (if architectural changes)
- VERSION_LOG generation (before/after SHA-256)
- Commit message with structured format

**Rationale**:
Traceability and reproducibility. Each change is documented before git commit.

---

## Technical Architecture

### Folder Structure
```
yip-workflow/
├── .project_governance/          # Governance layer (versioned)
│   ├── current.json              # Pointer to latest release
│   ├── exports/                  # Context snapshots for external use
│   └── releases/
│       ├── 20261209_001/         # Yesterday's release
│       │   ├── SKILL.md
│       │   ├── DESIGN.md
│       │   ├── DECISIONS.md
│       │   ├── HANDOFF.md
│       │   ├── PROJECT_STATE.md
│       │   ├── NEXT_ACTIONS.md
│       │   ├── CHANGELOG.md
│       │   ├── VERSION_LOG.md
│       │   └── manifest.json
│       └── 20261210_001/         # Today's release (in progress)
│
├── v0_6_sqlwb/                   # Application layer (working branch)
│   ├── 00_backbone/              # Decisions, state, handoff history
│   │   ├── CHANGELOG.md
│   │   ├── PROJECT_STATE.md
│   │   ├── decision_log.jsonl
│   │   └── handoffs/
│   ├── 04_data_sources/          # Spotfire CSV exports
│   │   └── spotfire_exports/
│   ├── 05_journal/               # Daily notes
│   ├── 06_kanban/                # Board state, pareto snapshots
│   │   ├── board.json
│   │   ├── import_config.json
│   │   ├── pareto_*.json
│   │   └── sqlwb_runs/
│   ├── 99_archive/               # Versioned code (old releases)
│   │   └── pre_v0_4_20261208/
│   │
│   ├── yip.py                    # Main CLI and orchestration
│   ├── yip_app.py                # Flask web app
│   ├── yip_kanban.py             # Kanban board logic
│   ├── yip_sqlwb.py              # SQL workbench
│   └── yip_app.html              # Frontend
```

### Release Flow
```
Session Start
    ↓
Read HANDOFF.md, SKILL.md, DESIGN.md
    ↓
Make changes (CAPTURE → IMPLEMENT)
    ↓
Record changes (CHANGELOG, SKILL, DESIGN, VERSION_LOG)
    ↓
Review & Approve (governance diff)
    ↓
Git Commit (structured message + Release ID)
    ↓
Write HANDOFF.md (summary + next actions)
    ↓
Session End / First Push
```

---

## Data Flow & Interfaces

### Input
- **Spotfire CSV Export**: B10_WLBI_KGD_Trend data
  - Columns: Date, Bin, Fail count, Tested die, etc.
  - Auto-detected: SBI1.* = per-wafer bin loss %
  - Validation: row count, required columns, no nulls

### Processing
- **YIP App**: Import CSV → Parse → Pareto analysis → Kanban board
- **Governance**: Record change → VERSION_LOG → Approve → Commit

### Output
- **Kanban Board**: Backlog → Investigating → DOE/FA → Action → Done
- **Governance Artifacts**: CHANGELOG.md, VERSION_LOG.md, HANDOFF.md
- **Git History**: Clean, reviewable commits

---

## Quality & Safety Rules

### Code Change Requirements
- [ ] Changes are focused (one concern per commit)
- [ ] CHANGELOG.md documents the why
- [ ] VERSION_LOG records before/after state
- [ ] Git commit includes Release ID and approvals
- [ ] No secrets in commit message

### Design Decision Requirements
- [ ] Decision documented in DESIGN.md
- [ ] Approval status recorded
- [ ] Rationale explained
- [ ] VERSION_LOG updated with change
- [ ] HANDOFF mentions decision for next session

### Handoff Requirements
- [ ] Summary of session work
- [ ] All decisions with status
- [ ] All new rules documented in SKILL.md
- [ ] Next actions clearly stated
- [ ] Git commit SHA recorded
- [ ] No work left undocumented

---

## Integration Points

### YIP App ↔ Governance
- YIP code lives in `v0_6_sqlwb/`
- Changes recorded in `.project_governance/` as artifacts
- Both versioned together in git commit
- VERSION_LOG connects both layers

### Single Day ↔ Multi-Day
- Release ID groups all artifacts from one working day
- Next session inherits via HANDOFF.md reference
- Git log provides immutable history
- VERSION_LOG enables rollback if needed

### Local Development ↔ GitHub
- Develop in `/v0_6_sqlwb/`
- Record in `.project_governance/releases/`
- Commit when ready with structured message
- Push when session complete (approved handoff + VERSION_LOG)

---

## Principles

1. **Traceability**: Every change has a reason, approver, and date
2. **Reproducibility**: Each session can read previous work and continue naturally
3. **Reversibility**: Old versions kept in git; rollback always possible
4. **Transparency**: All decisions documented before implementation
5. **Continuity**: HANDOFF protocol ensures next session starts informed

---

## Success Metrics

- [ ] Zero lost work between sessions
- [ ] Git history shows clear decision points
- [ ] VERSION_LOG matches actual file changes
- [ ] New sessions start by reading HANDOFF (not guessing)
- [ ] All design decisions recorded before coding
- [ ] All skill updates reviewed before next session

---

**Version**: 0.3 (2026-12-10)  
**Last Updated**: Added daily governance protocol, design decisions, technical architecture  
**Next Review**: After first full week of using this framework
