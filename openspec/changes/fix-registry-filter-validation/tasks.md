# Tasks

1. Add `BadRequestError` (400, `invalid_parameter`) to `src/common/errors.py`.
2. Parse `page`/`size` strictly in `src/api/registry.py`; parse `from`/`to` and apply the date-only `to` rule in `src/domain/registry/service.py`.
3. Tests: one per scenario above, through `list_events` (service) and the HTTP route.
4. Run `make test`.
