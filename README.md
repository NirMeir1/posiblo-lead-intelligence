# Posiblo Lead Intelligence

Give Codex a spreadsheet of business websites and ask it to run the lead pipeline. It screens the list, researches relevant businesses, and produces two Hebrew Excel reports.

## Set up on Windows

Install Python 3.11–3.14 and the official Codex CLI. Open PowerShell in the project folder and run:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install -c constraints.txt -e '.[test,browser]'
.venv/Scripts/python -m playwright install chromium
codex login
.venv/Scripts/python -m posiblo doctor
```

Sign in with ChatGPT. The pipeline uses your Codex subscription allowance.

## Run a list

Give Codex the workbook or its path. The `$lead-pipeline` skill runs both stages and returns links to the reports. Use an Excel workbook (`.xlsx`) or UTF-8 CSV with a `Website` column. `Business Name` and `Business` are optional alternatives for the name column.

To use PowerShell directly:

```powershell
.venv/Scripts/python -m posiblo run --input 'C:/path/businesses.xlsx'
.venv/Scripts/python -m posiblo status
.venv/Scripts/python -m posiblo resume --run-id RUN_ID
```

Use `run --dry-run` with your input to check it without research, or add `--stage 1` to run screening only.

## Read the results

Each run writes to `output/<run-id>/`.

- **Stage 1 · Business screening** shows which businesses were relevant, uncertain, or irrelevant.
- **Stage 2 · Lead analysis** opens on **החלטות על לידים**, with the decision, evidence, problem to solve, a practical example, and the next step. Use Excel’s **Unhide** command for the detailed sources and scores. Outreach is draft-only.

New analyses use Hebrew. Source quotes and identifiers are preserved in their original form. Previously saved analyses keep their original wording when exported again.

See [configuration and scoring](config/), [architecture](docs/ARCHITECTURE.md), or [limitations](docs/LIMITATIONS.md). Run tests with `.venv/Scripts/python -m pytest -q`.
