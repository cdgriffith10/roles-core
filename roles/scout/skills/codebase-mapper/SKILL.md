---
name: "codebase-mapper"
description: "Map a project before planning or when CODEBASE_MAP.md is missing/stale: writes the map the other skills read (layers, files, project rules, testing)."
---

# Codebase Mapper

Write `CODEBASE_MAP.md` at the project root when a repo maintains one (note: `codegraph` is the primary lookup tool for `builder` and `blueprint-architect`; `scout` reads `CODEBASE_MAP.md` and reports staleness—only a write-enabled session or `builder` writes/updates the file).

## Steps
1. **List source files.** Walk the source root and skip `.git`, `build/`, `target/`, `dist/`, `.venv/`, `node_modules/`. Done when you have the full file list with line counts.
2. **Extract declarations.** For each file, collect its top-level types, modules, and functions (domain types, core functions, edge adapters/handlers, CLI/routes). Done when every file has a one-line summary.
3. **Write the map** with these sections:
   - **Stack**: language, runtime/framework, persistence, architecture pattern, package root
   - **Architecture**: data flow across Types, Core, and Edge (storage, external APIs, CLI/UI)
   - **Entry points**: CLI commands, servers, workers, routes
   - **One section per layer** (Types, Core, Edge): `path (lines)` and its key symbols
   - **Build & release**: build scripts and how builds or installs are triggered
   - **Testing**: how to run the tests, where test helpers and outputs live
   - **Project rules / gotchas**: the user's standing rules (rate limits, fallback rules, interaction conventions, named constants) and known duplicates or hotspots. sf-code-review treats this section as the repo's coding standards, so never drop it.
   Done when every source file appears and every section exists, with "none" if empty.
4. **Keep it current.** On update, change only the affected entries and remove stale notes, such as a duplicate that has since been merged. Done when the map's contents match the code at HEAD.
