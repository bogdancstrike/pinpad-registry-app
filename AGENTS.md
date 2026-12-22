<!-- opennheimer:begin -->
## Opennheimer

Opennheimer runs these checks on every change before a pull request opens (`.opennheimer/checks.yaml`). Run them yourself before you commit:

- backend-tests: `make test`
- frontend-typecheck: `cd frontend && npm ci --no-audit --no-fund --ignore-scripts && npx tsc --noEmit`
- frontend-tests: `cd frontend && npm ci --no-audit --no-fund --ignore-scripts && npm test`

Change the checks in `.opennheimer/checks.yaml`; Opennheimer rewrites this section to match.
<!-- opennheimer:end -->
