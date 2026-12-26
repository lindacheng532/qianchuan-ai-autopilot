# Code Architecture and Refactoring Plan

## 1. Why this refactor is needed

The current application has a workable backend separation, but the frontend is concentrated in a single component:

- `frontend/src/App.vue` contains the application shell, page templates, API calls, business state, form state, ECharts lifecycle, and a large global stylesheet.
- The backend already separates API routers, services, models, tasks, core configuration, and database access. However, `schemas.py` and `models/entities.py` are centralized files that will become harder to maintain as features grow.
- The current goal is to improve maintainability without changing product behavior.

## 2. Target architecture

### Frontend: feature-oriented structure

```text
frontend/src/
├── app/
│   ├── App.vue                 # Application shell only
│   └── navigation.ts           # Navigation metadata
├── components/
│   ├── layout/                 # Header, navigation, page container
│   ├── common/                 # Shared loading, empty state, status tags
│   └── charts/                 # Reusable chart wrappers
├── features/
│   ├── overview/               # OverviewPage.vue
│   ├── plans/                  # PlansPage.vue and Mock data editor
│   ├── alerts/                 # Alert center and read-only diagnosis
│   ├── rules/                  # Rule list and editor
│   ├── analytics/              # AnalyticsPage.vue and snapshot trends
│   └── operation-logs/         # Read-only operation log page
├── services/
│   ├── http.ts                 # Shared Axios instance and defaults
│   └── api/                    # API functions grouped by domain
├── types/                      # Shared API/domain types
├── utils/                      # Formatting and pure helper functions
├── styles/                     # Global tokens, base styles, Element Plus overrides
└── main.ts
```

Responsibilities:

- Pages compose feature components; they should not contain raw HTTP requests or large business workflows.
- Feature composables own feature state, loading, filters, and user actions.
- Feature components render focused UI and emit user intent.
- `services/api` owns HTTP endpoints and request/response typing.
- `utils` contains pure functions only; no Vue state or network access.
- `app/App.vue` owns the global shell and navigation, not individual feature implementations.
- Keep the existing navigation behavior initially; adopting Vue Router is a separate decision, not a prerequisite for modularization.

### Backend: domain-oriented modules with explicit layers

```text
backend/app/
├── api/
│   ├── accounts.py
│   ├── plans.py
│   ├── rules.py
│   ├── alerts.py
│   ├── diagnostics.py
│   ├── analytics.py
│   ├── operation_logs.py
│   └── health.py
├── schemas/
│   ├── accounts.py
│   ├── plans.py
│   ├── rules.py
│   └── alerts.py
├── models/
│   ├── accounts.py
│   ├── plans.py
│   ├── rules.py
│   ├── alerts.py
│   ├── metric_snapshots.py
│   └── operation_logs.py
├── services/
│   ├── monitoring/
│   │   └── rule_engine.py
│   ├── diagnostics/
│   │   └── alert_diagnosis.py
│   ├── analytics/
│   │   └── metric_snapshots.py
│   ├── mock_data/
│   │   └── metrics.py
│   └── bootstrap/
│       └── seed.py
├── tasks/
│   ├── monitoring.py
│   ├── snapshots.py
│   └── mock_metrics.py
├── core/                       # Settings and cross-cutting configuration
├── db/                         # Engine, session, declarative Base
└── main.py                     # Application composition and router registration
```

Backend layer rules:

1. API routers validate input, call a service, and serialize the response. They should not contain multi-step business logic.
2. Schemas define request/response contracts. Split by domain; preserve existing API payloads.
3. Services implement business rules and database workflows. They must not depend on FastAPI request objects.
4. Models define persistence only. Alembic metadata imports must continue to load every model.
5. Celery tasks are thin orchestration adapters: open a session, call a service, handle task-level logging/rollback, close the session.
6. `main.py` wires application dependencies and routers; it should not implement domain behavior.

## 3. Dependency direction

Allowed direction:

```text
Frontend Page -> Feature Components / Composables -> API Service -> HTTP Client
Backend API -> Schema + Service -> Model / Database
Celery Task -> Service -> Model / Database
```

Avoid:

- Components importing other feature pages.
- API modules importing frontend code or task modules.
- Services importing FastAPI routers.
- Models importing API schemas.
- Celery tasks duplicating business rules already implemented in services.
- Circular imports between domain modules.

## 4. Refactoring phases

### Phase A — Frontend foundation

- Extract shared API client and domain types.
- Extract formatting helpers.
- Separate the application shell from feature pages.
- Preserve current navigation and visible UI.

### Phase B — Frontend feature extraction

Extract one feature at a time, in this order:

1. Operation logs (read-only and relatively isolated).
2. Analytics and snapshot trend chart.
3. Alerts and diagnosis.
4. Rules and Mock plan editor.
5. Overview and plan list.

Each feature gets its own page/components/composables and API module where appropriate.

### Phase C — Backend contract organization

- Split `schemas.py` into domain modules and preserve the `app.schemas` public import facade.
- Split SQLAlchemy entities by domain and preserve `app.models` plus `app.models.entities` compatibility exports.
- Verify every model remains registered in `Base.metadata` for Alembic.
- Keep API routes and service behavior unchanged.

### Phase D — Backend service boundaries

- Group related services by domain where it improves discoverability.
- Keep Celery tasks thin and preserve task names and Beat schedules.
- Add or retain tests for service behavior and API contracts.

### Phase E — Quality gates and documentation

- Keep the strict TypeScript check and production build as required frontend quality gates.
- Document naming, module ownership, import direction, testing, and how to add a feature in `docs/CODE_STYLE.md`.
- Do not add a formatter/linter dependency without first checking the existing codebase for compatibility and noise.
- Require CI to pass before merging the refactor.

## 5. Non-negotiable compatibility constraints

The refactor must not:

- Change existing API paths, request fields, response fields, or status semantics.
- Change database table names, columns, indexes, constraints, or migration history.
- Change the 10-minute Mock metric refresh or 30-minute snapshot schedule.
- Change the data-quality rules or cumulative metric semantics.
- Enable real Qianchuan API access or real advertising actions.
- Change `auto_execute=false` or allow any real pause/resume/budget/bid operation.
- Remove existing screens, filters, dialogs, charts, or alert workflows.
- Introduce a visual redesign as part of a structural refactor.

## 6. Acceptance criteria

- Existing backend tests pass.
- Frontend TypeScript check and production build pass.
- Existing API contract tests remain unchanged or are expanded without breaking compatibility.
- Docker Compose build succeeds.
- Local smoke tests confirm health, accounts, plans, alerts, rules, analytics, snapshots, and operation logs still work.
- The frontend entry component is reduced to application-shell responsibilities.
- A new feature can be added without adding its full implementation to a single global component.
- Documentation explains where new API routes, schemas, services, tasks, pages, components, and tests belong.

## 7. Working method

Refactor in small, reviewable commits on `refactor/modular-architecture`. Do not commit broad mechanical moves and behavior changes together. Run the narrowest relevant tests after each extraction, then run the complete CI suite. Merge into `main` only after CI and local Docker acceptance pass.
