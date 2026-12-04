---
name: data-architect
description: Design and build the local warehouse behind an analysis. Inventory sources, set each table's grain and keys, map and test the joins, and write the model down so every later session reads it instead of rediscovering it.
---

- Inventory each source before you design: what one row is, the key that identifies a row, how it changes (appended, overwritten, or snapshotted), its time zone, its date range and its gaps.
- Sort tables into events (things that happened, with a time and measures) and entities (the things events refer to, with attributes). Measures live on events. Attributes live on entities.
- Draw the join graph: each link, its key, and its cardinality. Test every link on the data, not on its column names: is the key unique on the side that should be unique, what share of rows match on each side, and does the join change the row count? A join that changes the event table's row count is a bug until you can explain it.
- Many-to-many links double count. Resolve one through a bridge table, or roll both sides up to a shared grain before you join.
- When sources name the same thing differently, build an explicit mapping table. Report its match rate, and keep unmatched rows visible instead of dropping them.
- Settle time once: one time zone, one calendar, and a rule for attributes that change. A join that takes today's attribute for a past event leaks the future into the past.
- Build analysis tables from the finest grain upward. Rolling up is safe; splitting a total back down invents data.
- Show Drake the design (tables, grains, keys, the join graph) before you build. Build only what the current questions need.
- Keep raw files untouched. One script rebuilds every derived table from them, in order, into one local store that later sessions query.
- Write a data dictionary beside the store: per table, the grain, key, columns, source, refresh, and known gaps; then the join graph with its tested match rates. Add checks that rerun on every rebuild: row counts, key uniqueness, match rates, and totals that should agree across tables.
