# Contributing to Brenda

Thank you for your interest in contributing to Brenda.

## Development Workflow

1. Follow the setup steps in [docs/SETUP.md](docs/SETUP.md) to create `backend/.venv` and install dependencies.
2. Keep the 3-tier boundary intact:
   - **Tier 1 (`desktop/`, `apps/`)**: Presentation only; no direct database access.
   - **Tier 2 (`backend/api/`, `backend/core/`, `backend/security/`)**: Routing, orchestration, and security enforcement; no raw SQL outside `backend/storage/`.
   - **Tier 3 (`backend/storage/`)**: Persistence repositories (`SovereignDB`, `VectorStore`, `AuditLogRepository`).
3. Do not commit runtime artifacts (`backend/data/`, `models/*.gguf`, `*.log`, `.venv/`, `node_modules/`). See [.gitignore](.gitignore).

## Code Style

- **Python (`backend/`)**: Configured in [backend/pyproject.toml](backend/pyproject.toml) using `ruff` (`line-length = 100`, `target-version = "py39"`, rules `E`, `F`, `I`, `W`, ignoring `E501`).
  ```bash
  cd backend && ruff check .   # untested locally; runs in CI
  ```
- **JavaScript / React (`apps/`)**: ESLint configs are in `apps/site-generator/eslint.config.js` and `apps/sovereign-studio/workspace/eslint.config.js`:
  ```bash
  npm run lint   # untested
  ```

## Testing & Verification

CI (`.github/workflows/ci.yml`) runs on pushes and pull requests to `main`:

```bash
# Backend unit and regression tests (untested locally; runs in CI)
cd backend && pytest -v

# 50-sample deterministic tool-calling & taint-injection benchmark (tested)
python3 evals/run_bench.py --mode mock
```

## Pull Request Process

1. Create a focused branch and keep changes scoped to the issue or feature.
2. Add or update tests in `backend/tests/` for any new backend logic or security rules.
3. Ensure `ruff check .`, `pytest -v`, and `python3 evals/run_bench.py --mode mock` pass before opening a PR.
4. Update relevant documentation in `docs/` if you add or modify endpoints, environment variables, or workflows.
