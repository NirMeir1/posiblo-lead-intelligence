---
name: lead-pipeline
description: Run, resume, inspect, refresh, and report on the Posiblo lead qualification pipeline for Excel or CSV business website lists.
---

Run the Python application from the repository root. Prefer the project's virtual-environment Python when available. Run doctor for environment diagnostics and read README.md for setup if the package is missing.

A supplied workbook or CSV path is enough to start. Use the file in place and run both stages for all rows unless the user requests a limit or a specific stage. Handle routine setup, input checks, monitoring, and recovery yourself. Return the generated reports when the run finishes or explain the specific blocker and provide any partial reports.

- Full qualification: python -m posiblo run --input INPUT
- Stage 1 only: add --stage 1. For a pilot add --limit N.
- Resume the previous execution: python -m posiblo resume. Add --run-id ID when specified.
- Review ranked leads: python -m posiblo leads --limit 10. Use --run-id ID to select history.
- Fresh research for a business: python -m posiblo refresh --url URL
- Inspect runs: python -m posiblo status
- Regenerate reports: python -m posiblo report --run-id ID

Use the application's stages and persisted results. Give the user the run ID, counts, report paths, and any paused or incomplete stages. Keep validation-first opportunities separate from immediate outreach. Prepare drafts only.
