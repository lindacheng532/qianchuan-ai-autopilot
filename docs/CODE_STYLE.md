# Code Style and Contribution Guide

This guide keeps the current Vue 3 + TypeScript and FastAPI + SQLAlchemy codebase consistent. It intentionally relies on the existing toolchain; it does not introduce a second formatter or linter during the structural refactor.

## 1. Frontend conventions

### File and symbol naming

- Vue page/component files use PascalCase, for example `AnalyticsPage.vue`.
- Composables use the `useXxx.ts` form and are named after the feature, for example `useOperationLogs.ts`.
- API modules and utility modules use camelCase, for example `operationLogs.ts` and `formatters.ts`.
- Vue components use PascalCase; functions and variables use camelCase; constants use UPPER_SNAKE_CASE only when they are true module-level constants.
- Shared API/domain types live in `src/types`; feature-only types stay with that feature unless another feature needs them.

### Responsibility boundaries

- `features/<domain>/*Page.vue`: feature UI and feature-local interaction state.
- `features/<domain>/use*.ts`: reusable feature state and orchestration; do not put template markup here.
- `services/api/<domain>.ts`: endpoint paths, request parameters, payload types, and response types.
- `services/http.ts`: shared Axios defaults only; no feature-specific endpoints.
- `utils/`: pure formatting, validation, and error helpers; no Vue component state or API calls.
- `app/App.vue`: application shell, navigation, and cross-feature data refresh only.

### TypeScript rules

- Keep `strict: true` and the `vue-tsc --noEmit` check enabled.
- Do not introduce `any` for API payloads, caught errors, or template refs when a concrete or structural type is practical.
- Use `unknown` for caught errors and narrow them in a shared helper or type guard.
- Define request payload and response interfaces in `types/domain.ts` or beside the relevant API service when they are endpoint-specific.
- API service functions should declare their return type and use typed Axios response generics.
- Use `import type` for type-only imports.
- Keep endpoint paths inside `services/api`; feature components should not call Axios directly.

## 2. Backend conventions

- Use 4 spaces, snake_case for modules/functions/variables, and PascalCase for classes.
- Keep API routers thin: validate input, call domain services, and shape HTTP responses.
- Keep business logic and database workflows in `services/<domain>`.
- Keep Celery tasks thin: create/close sessions, call services, log task failures, and handle rollback.
- Keep SQLAlchemy models free of FastAPI request/response concerns.
- Use Pydantic schemas for API contracts; do not return ad-hoc dictionaries when a response schema already exists.
- Preserve backward-compatible facade imports while modules are migrated; remove a facade only in a separate reviewed change after all imports are migrated.
- Do not create circular imports between API, services, models, and tasks.

## 3. Tests and verification

Run the checks from the relevant working directory:

```powershell
# Backend
cd backend
pip install -r requirements-dev.txt
pytest -q

# Frontend
cd ../frontend
npm install
npm run build
```

- Backend behavior changes require focused pytest coverage; schema/model changes must also verify Alembic metadata registration and compatibility imports.
- Frontend changes must pass Vue TypeScript checking and the production Vite build.
- API contract changes require explicit review of path, query/body fields, response shape, and status behavior.
- CI success, Docker deployment success, and visual acceptance are separate gates.

## 4. Change discipline

- Keep commits focused on one structural or behavioral concern.
- Avoid mixing formatting-only changes with business logic changes.
- Do not change database schema or migration history as part of a module move.
- Do not enable real advertising API access or real ad actions; `auto_execute=false` remains mandatory.
- Update `docs/DEVELOPMENT_STATUS.md` when a module or acceptance gate changes state.
