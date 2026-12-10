# Project Governance Operating Skill | v0.3 (2026-12-10)

## Purpose
Establish a consistent, reproducible workflow for daily AI-assisted development where:
1. Design decisions are recorded and approved before implementation
2. All code changes are tracked with before/after state
3. Skills and procedures are updated when new patterns emerge
4. Each new session seamlessly continues from previous work
5. GitHub history shows clean, reviewable commits

---

## Daily Workflow Protocol

### Session Start (Every Morning)
Every new session **MUST** begin by reading:
1. **Latest SKILL.md** in `.project_governance/releases/LATEST/` → Understand current procedures
2. **Latest DESIGN.md** in `.project_governance/releases/LATEST/` → Understand approved architecture
3. **Latest HANDOFF.md** in `.project_governance/releases/LATEST/` → Understand previous session's decisions & next actions
4. **Git log** (`git log --oneline -10`) → See last approved commits and release IDs
5. **Latest VERSION_LOG** → Understand what changed and why

This ensures continuity and no lost context across sessions.

### During Session: Change Recording

**Every** code change, design decision, or new rule follows this sequence:

#### Phase 1: CAPTURE (Proposal Stage)
- Document what you're changing and why
- Example: "BUG-001: Fix CSV parsing to handle trailing whitespace"
- Record in a session note or `.project_governance/current.json`

#### Phase 2: IMPLEMENT (Execution Stage)
- Make the code changes in `/v0_6_sqlwb/` or other app directories
- Do NOT commit yet
- Keep changes focused and reversible

#### Phase 3: RECORD (Documentation Stage)
**Before handoff**, document all changes:

a) **If code changes**: Create or update CHANGELOG entry
   - What file(s) changed
   - What was the problem
   - What was the fix
   - Who approved (you can say "AI-assisted" or "Copilot")

b) **If new procedure/rule introduced**: Update SKILL.md immediately
   - Add new section under "Procedures" or "Rules"
   - Date the change
   - Explain the why (rationale)
   - Example: "2026-12-10: New rule: All CSV imports must validate row count before processing"

c) **If new architectural decision**: Update DESIGN.md
   - Add decision to "Approved Decisions" section
   - Date and reference number
   - Approval status
   - Rationale

d) **Generate VERSION_LOG** (SHA-256 hashes of all artifacts)
   - Before and after for each changed file
   - SHA-256 of manifest.json (for integrity check)
   - See VERSION_LOG template below

#### Phase 4: APPROVE & COMMIT
- Review all changes together (governance diff)
- Once satisfied, commit to git with structured message:
  ```
  type: short description

  Detailed explanation of what changed and why.
  
  Release: 20261210_001
  Approvals: [list who approved]
  Changed files: [list what files changed]
  
  Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
  ```

#### Phase 5: HANDOFF PREPARATION
Create `.project_governance/releases/LATEST/HANDOFF.md`:
- Summary of session work
- Key decisions made and their status
- Any new rules added to SKILL.md
- Any architectural changes to DESIGN.md
- Clear next actions for next session
- Version control details (last commit SHA, release ID)

---

## End-of-Session Handoff

When you reach the end of your session, write:
**`.project_governance/releases/LATEST/HANDOFF.md`**

Template:
```markdown
# Handoff {DATE} | Release {RELEASE_ID}

## Session Summary
- What was accomplished
- What was decided
- What was changed

## Key Outputs
- Release ID: 20261210_001
- Files modified: [list]
- New rules added: [list]
- Last commit: [SHA] - [message]

## Status
- [ ] SKILL.md updated with new procedures
- [ ] DESIGN.md updated with new decisions
- [ ] All changes recorded in CHANGELOG.md
- [ ] VERSION_LOG generated with SHA-256
- [ ] Git commit created and pushed

## Next Actions
1. [Next task description]
2. [Next task description]
3. [Next task description]

## For Next Session
Read in this order:
1. This HANDOFF.md
2. Latest SKILL.md (procedures may have changed)
3. Latest DESIGN.md (architecture may have been updated)
4. Git log (what commits were made)
5. Latest VERSION_LOG (what files changed)
```

---

## Multi-Day Session Continuity Checklist

**At session start, verify:**
- [ ] Release ID pointer in `.project_governance/current.json` points to latest release
- [ ] HANDOFF.md from previous session explains what was done
- [ ] All previous session's changes are in git history
- [ ] VERSION_LOG shows before/after state of all artifacts
- [ ] SKILL.md matches current procedures you're using
- [ ] DESIGN.md reflects current architecture
- [ ] No work was lost between sessions

**If anything is missing**: Stop and investigate before proceeding.

---

## Procedures: Change Versioning

### File Structure for Releases
```
.project_governance/
└── releases/
    ├── 20261209_001/
    │   ├── SKILL.md
    │   ├── DESIGN.md
    │   ├── DECISIONS.md
    │   ├── HANDOFF.md
    │   ├── PROJECT_STATE.md
    │   ├── NEXT_ACTIONS.md
    │   ├── CHANGELOG.md
    │   ├── VERSION_LOG.md
    │   └── manifest.json
    └── 20261210_001/
        └── [same structure as above]
```

### Release ID Format
- `YYYYMMDD_NNN` where NNN is sequence number for that day
- Example: `20261210_001`, `20261210_002`, etc.
- Used in git commit messages and VERSION_LOG

### Artifact Versioning Rules
1. **UNCHANGED**: Carry forward from previous release with same SHA-256
2. **CHANGED**: Document before/after SHA-256 in VERSION_LOG
3. **NEW**: Generate SHA-256, record as "NEW" in VERSION_LOG
4. **ARCHIVED**: Old versions saved in git but not duplicated locally

### VERSION_LOG Template
```markdown
# VERSION LOG {RELEASE_ID}

| Artifact | Status | Before SHA256 | After SHA256 | Note |
|---|---|---|---|---|
| SKILL.md | CHANGED | abc123... | def456... | Added daily handoff protocol |
| DESIGN.md | CHANGED | xyz789... | uvw012... | Governance architecture |
| PROJECT_STATE.md | UNCHANGED | 111222... | 111222... | Carried forward |
| yip.py | CHANGED | aaa111... | bbb222... | Bug fix: CSV parsing |

## Evidence and Approvals
- SKILL.md: APPROVED; Daily handoff protocol documented
- DESIGN.md: APPROVED; Governance architecture finalized
- yip.py: APPROVED; Bug fix tested and verified

GitHub implementation: [link to commit if used]
```

---

## Procedures: Design Updates

When a new design decision emerges:

1. **Proposal phase**: Document in a note
2. **Discussion phase**: Review with stakeholders (Copilot, user, etc.)
3. **Approval**: "APPROVED" or "PENDING"
4. **Recording**: Add to DESIGN.md under new section
5. **VERSION_LOG**: Record the change
6. **Git commit**: Include design change in commit message

Example entry in DESIGN.md:
```markdown
## Decision: CSV Import Validation (2026-12-10)
**Status**: APPROVED
**Approver**: Chan (user)
**Date**: 2026-12-10

**Decision**:
All CSV imports from Spotfire must validate:
1. Row count matches expected (minimum 10 rows)
2. Required columns are present
3. No null values in key columns (Date, Bin, Fail count)

**Rationale**: Previous session found parsing errors from malformed CSV.

**Implementation**: Added validation in yip_app.py import_csv()
```

---

## Procedures: New Rules

When implementing a new procedure or discovering a new pattern:

1. **Document it immediately** in a temporary note
2. **Write it up for SKILL.md** at session end
3. **Date the new rule** with today's date
4. **Explain the why** (rationale/benefit)
5. **Include it in HANDOFF** as "New rule added"

Example:
```markdown
### Rule: Daily Release Snapshots (Added 2026-12-10)
**Purpose**: Ensure no work is lost between sessions

**Rule**: Create a new release folder for each working day
- Use date-based release ID: YYYYMMDD_001, YYYYMMDD_002, etc.
- Copy previous day's artifacts as baseline
- Record all changes with VERSION_LOG
- Commit to git before session end

**Why**: 
- Prevents data loss
- Enables rollback to any previous state
- Makes handoffs natural and reproducible
```

---

## GitHub Commits & Push Strategy

### Commit Message Format
```
{type}: {short description}

{detailed explanation}

Release: {RELEASE_ID}
Approvals: {who approved}
Changed files: {list}

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
```

### Commit Types
- `feat`: New feature (e.g., "feat: Add G5 decision tracking")
- `fix`: Bug fix (e.g., "fix: CSV parsing handles trailing whitespace")
- `docs`: Documentation change (e.g., "docs: Update DESIGN.md with governance protocol")
- `chore`: Housekeeping (e.g., "chore: Release v0.4 artifacts")
- `refactor`: Code restructuring (e.g., "refactor: Reorganize import logic")

### Push Timing
- **After session**: One clean push with VERSION_LOG recorded
- **Multiple commits OK**: If logically separate changes (design, app, docs)
- **Wait for approval**: Don't push until HANDOFF is ready

---

## Troubleshooting

**Q: Session was interrupted. How do I recover?**
A: Check git log and VERSION_LOG to see what was committed. If code changes exist but HANDOFF doesn't, write HANDOFF.md now and commit it.

**Q: Multiple design decisions came up. How do I record?**
A: Each gets its own dated entry in DESIGN.md. All go in one HANDOFF.md summary.

**Q: I made a mistake. How do I undo?**
A: Use `git reset --soft HEAD~1` to undo last commit, fix code, and re-commit with corrected message.

**Q: Next session can't find the HANDOFF. What happened?**
A: Check `.project_governance/current.json` pointer. If stale, update it to point to today's release.

---

## References & Links
- Design: `.project_governance/releases/LATEST/DESIGN.md`
- State: `v0_6_sqlwb/00_backbone/PROJECT_STATE.md`
- Decisions: `v0_6_sqlwb/00_backbone/decision_log.jsonl`
- Git history: `git log --all --oneline --decorate`

---

**Version**: 0.3 (2026-12-10)  
**Last Updated**: Added daily handoff protocol, change recording workflow, multi-day continuity  
**Next Review**: After first full day of using this protocol
