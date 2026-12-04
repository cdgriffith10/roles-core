---
name: "codebase-mapper"
description: "Map a project before planning or when CODEBASE_MAP.md is missing/stale: writes the map the other skills read (layers, files, project rules, testing)."
---

# Codebase Mapper

Write `CODEBASE_MAP.md` at the project root. Phase 1 of this suite: **codebase-mapper** → blueprint-architect → feature-builder → verification-auditor (+ sf-code-review); feature-builder and verification-auditor are not installed here, so implement, tdd and writing-good-test-cases take their place. The later skills read this file instead of re-exploring the repo.

## Steps
1. **List source files.** Walk the source root and skip `.git`, `build/`, `.gradle/`, `node_modules`. If shell exec fails, use the `ls`/`read` file tools; don't retry the same failing command. Done when you have the full file list with line counts.
2. **Extract declarations.** For each file, collect its top-level classes, objects, interfaces and functions (screens, ViewModels, DAOs, API clients). Done when every file has a one-line summary.
3. **Write the map** with these sections:
   - **Stack**: language, UI framework, DB, architecture pattern, package root
   - **Architecture**: the data flow from UI to DB and external APIs
   - **Entry points**: Application, Activity, navigation routes
   - **One section per layer** (data, logic, UI): `path (lines)` and its key symbols
   - **Build & release**: build scripts and how builds or installs are triggered
   - **Testing**: how to run the tests, where test helpers and outputs live
   - **Project rules / gotchas**: the user's standing rules (rate limits, fallback rules, interaction conventions, named constants) and known duplicates or hotspots. sf-code-review treats this section as the repo's coding standards, so never drop it.
   Done when every source file appears and every section exists, with "none" if empty.
4. **Keep it current.** On update, change only the affected entries and remove stale notes, such as a duplicate that has since been merged. Done when the map's contents match the code at HEAD.
