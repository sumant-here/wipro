#!/usr/bin/env bash
set -euo pipefail

echo "=== 1/3 Running Backend Pytest Suite ==="
(cd backend && .venv/bin/python -m pytest -v)

echo "=== 2/3 Running Frontend Vitest + TypeScript Build ==="
(cd frontend && npm test && npm run build)

echo "=== 3/3 Running Playwright End-to-End Tests ==="
(cd frontend && npx playwright test)
