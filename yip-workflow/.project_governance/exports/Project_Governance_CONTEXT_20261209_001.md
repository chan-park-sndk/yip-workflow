# Project Context

```json
{
  "schema": "project_context_v1",
  "project": "Project_Governance",
  "base_release": "20261209_001",
  "hashes": {
    "DESIGN.md": "ff59d4422006ddade16a69da03c2a0dfdbe5f24a95e8f0ba9052d85c9066a1dd",
    "DECISIONS.md": "e01bf7a18e92579fe0a3e010a98a170264d82f4eee328dccd52cf24dcbb36b3a",
    "PROJECT_STATE.md": "969bee2d40fc459e65a2c7d17a7e1a55cdccf27fdb1fa26a58665a4018ac95a4",
    "SKILL.md": "3c21a1ce35622c512e1c6b08a149548a25916d6ffb8bdc26dc9cfeb9c4110df2",
    "HANDOFF.md": "5c46594961c67e83633f99ff7e7fb04d71904aeda30c5814a831307314c5dc4f",
    "NEXT_ACTIONS.md": "cd03add412fdad6f33c6c73eac1a2f699665c8a979f8899dd0b91578e317dd9a",
    "CHANGELOG.md": "8153dc66db0b21b7fde274515dcefce188b9362971830c4b8ead0e2b744608fc"
  }
}
```

## DESIGN.md

# Project Governance Architecture

One project-wide immutable release ID YYYYMMDD_NNN, shared by Design, Decisions, Skill, State, Handoff, Next Actions, Changelog and Version Log. Unchanged artifacts are carried forward with the same release ID and recorded as UNCHANGED. Microsoft Copilot prepares design and handoff; GitHub Copilot implements and tests; Governance validates, previews and commits. Context Export and AI Handoff Import are the daily interfaces.

## DECISIONS.md

# DECISIONS.md

Status: NOT YET RECORDED

## GOV-DEC-004: Unified Release and Daily Handoff

Use YYYYMMDD_NNN across all governed artifacts. Mandatory per-release VERSION_LOG and hashes. Begin each day with a new Chat using exported context; end with one structured AI Handoff import. GitHub Copilot reports changed files, Git commit and actual test evidence. Skill procedure changes are collected and approved at handoff; active Copilot Skill publication remains separate. Track deployment status as UNCHANGED, UPDATED_NOT_DEPLOYED, or DEPLOYED only with evidence.

## PROJECT_STATE.md

# PROJECT_STATE.md

Status: NOT YET RECORDED

## SKILL.md

# Project Governance Operating Skill

At session start read the latest exported context and base release. During work separate proposals, verified findings and approved decisions. At 'handoff 써줘' create a single schema-valid project_governance_import_v1 Markdown with base_release, per-artifact changes, evidence, approval states and next action. When GitHub Copilot was used, attach a factual implementation_report.json. Do not modify or publish active Copilot Skills automatically. Require Governance Diff review, Chan approval, immutable snapshot commit, mandatory VERSION_LOG and manifest verification.

## HANDOFF.md

# Handoff 20261209_001

Base: BASELINE
Summary: Unified project release, AI handoff import, and GitHub Copilot implementation evidence
Next: Configure sandbox Project_Governance root; Import and Review Diff; verify VERSION_LOG and manifest; confirm Skill deployment status separately; then approve real OneDrive deployment

- DESIGN.md: APPROVED
- DECISIONS.md: APPROVED
- SKILL.md: APPROVED
- NEXT_ACTIONS.md: APPROVED

## NEXT_ACTIONS.md

# Next Actions

1. Verify v0.4 sandbox release and failure guards.
2. Install side-by-side in OneDrive Project_Governance/v0_4.
3. Set actual sandbox project path in projects.json.
4. Export context, import handoff, review diff and commit.
5. Verify VERSION_LOG, SHA-256 manifest, current pointer and OneDrive sync.
6. Connect GitHub Copilot implementation report to future release reviews.

## CHANGELOG.md

# CHANGELOG.md

Status: NOT YET RECORDED
- 20261209_001: Unified project release, AI handoff import, and GitHub Copilot implementation evidence

