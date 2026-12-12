# 0008 — Monorepo over split repos

**Context:** Could split infra/api/web into separate repos (common at team scale for blast-radius/permission separation) or keep one repo.

**Decision:** One monorepo (`infra/`, `api/`, `web/`, `e2e/`, `docs/`).

**Why:** Solo developer, no team-scale permission boundaries to enforce. A monorepo gives atomic commits across infra+app changes and a single place to look, at the cost of nothing meaningful at this scale. Revisit if/when there's an actual team with different access needs per piece.
