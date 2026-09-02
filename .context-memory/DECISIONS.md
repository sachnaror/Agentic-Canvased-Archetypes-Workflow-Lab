# Decisions

- Keep Phase 1 sequential and deterministic.
- Use SQLite for durable local state.
- Use JSON workflow configuration rather than hardcoding stages in the UI.
- Represent agents as deterministic services now, replaceable by richer agents later.
- Keep runtime dependencies separate from controlled vulnerable demo pins.
- Use catalog-backed scanning for stable demos; add `pip-audit` as a future adapter.
- Use simulated PR metadata unless `COMMAND_CENTER_REAL_PR=true` and GitHub CLI works.
