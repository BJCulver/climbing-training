# 0007 — Generic JSONB fields over the spreadsheet's column shape

**Status:** still in effect. Since 0009 these are nested DynamoDB attributes, not JSONB columns.

**Context:** The data model's concepts were proved out in a Google Sheet first. Porting it to Postgres raised the question of whether to copy the Sheet's exact columns or redesign where the Sheet's shape was actually a spreadsheet-specific workaround rather than a real design choice.

**Decision:** Keep the concepts (cycles, block templates, schedule, sessions, tests — all generic by construction already), but replace two column sets that only existed because Sheets can't represent variable-shaped data: `workout_entries`'s `Value1/Unit1/Value2/Unit2` becomes a `metrics` JSONB column, and `block_template_weeks`'s fixed `Session A/B/C/Fingerboard/Prehab` columns become a `prescription` JSONB column holding a variable-length list of session objects.

**Why:** A spreadsheet needs fixed columns; Postgres doesn't. Forcing "however many sessions a week actually needs" into three named slots, or forcing "whatever two numbers an exercise needs" into generically-named Value1/Value2, was never a real constraint — it was the Sheet's. JSONB also happens to be the natural shape for a future AI-generation/extraction workflow to emit (see `docs/data-model.md`'s "designed for, not built yet" section) — one more reason not to lock in the rigid version now. Tradeoff accepted: JSONB fields are less strictly typed and slightly more awkward to query/aggregate in raw SQL than normalized columns would be — acceptable here since these specific fields are the parts of the schema that are genuinely variable-shaped by nature.
