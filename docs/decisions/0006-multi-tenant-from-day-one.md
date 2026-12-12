# 0006 — Multi-tenant data model from day one

**Context:** Ben is the only user today, but has real (if uncertain) interest in other people using this, or possibly selling it, later.

**Decision:** Every table carries a `user_id` from the first migration, and auth (Cognito) is real from the start rather than an auth-less personal script, even though there's exactly one account.

**Why:** Retrofitting multi-tenancy into a single-user schema later is far more disruptive than designing for it now — every query, every table, every API endpoint would need revisiting. The cost of doing it now is small (one extra column and a join, mostly) and is cheap insurance against a much more expensive migration if this ever has a second user.
