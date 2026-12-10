# Rules for GitHub Copilot in this repo
- Backbone: 00_backbone/ (WLBI Yield Improvement Backbone v1.1). Do not contradict DEC-001..006.
- Never modify approved code in 02_skills/ or any file in 00_backbone/ in place.
- Workflow: propose diff -> verify with golden data -> Chan approval -> new versioned file (_v0_2).
- Deterministic Python for analysis; AI only for proposals, interpretation, exceptions.
- Never invent measurements. Every evidence file must record source, snapshot time, filters, counts.
- Investigation state: 01_investigations/<ID>/manifest.json, review.json. Kanban: 06_kanban/board.json.
