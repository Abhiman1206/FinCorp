# Project Folder Structure

Snapshot date: 2026-04-17

```text
FinCorp/
├── configs/
├── data/
│   ├── processed/
│   │   └── .gitkeep
│   ├── raw/
│   │   └── .gitkeep
│   └── reference/
│       └── .gitkeep
├── docs/
│   ├── analysis.md
│   ├── architecture.md
│   ├── ingestion.md
│   ├── orchestrator.md
│   ├── PRD.md
│   ├── prediction.md
│   ├── reporting.md
│   └── folder-structure.md
├── infra/
│   └── docker/
├── scripts/
├── src/
│   └── fincorp_engine/
│       ├── api/
│       │   └── v1/
│       │       └── endpoints/
│       ├── clients/
│       ├── modules/
│       │   ├── analysis/
│       │   ├── ingestion/
│       │   ├── prediction/
│       │   └── reporting/
│       ├── observability/
│       ├── orchestrator/
│       └── repositories/
└── tests/
    ├── __init__.py
    ├── api/
    │   └── __init__.py
    └── modules/
        └── __init__.py
```
