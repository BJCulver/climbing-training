# 0010 — User-defined session types

**Context:** Session types were nine hardcoded enum values, so tracking anything else meant a code change and a deploy.

**Decision:** Each user has their own list, stored on their `users` item (`session_types`). Sessions and plan targets store a type's `key`, which never changes; its label, abbreviation, tracked flag and archived flag can. A null list means "never edited" and resolves to the original nine, with their original keys.

**Why:** The list is small and always wanted whole, so it needs no table of its own. Keeping the original keys means existing sessions and plans need no migration. Stable keys make renaming a type a one-item write instead of a rewrite of every session.

**Cost accepted:** The type is no longer checked by the schema alone. Routes that accept one check it against the user's list (`require_known`), and AI output is checked the same way. A type in use by a session or plan can't be deleted, only archived, because DynamoDB has no foreign keys to stop dangling references. That check and the delete aren't atomic, which is fine for one person editing their own list.
