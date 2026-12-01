import argparse
import importlib.util
import json
import logging
import sqlite3
import sys
from pathlib import Path
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException

from .codex_engine import CodexEngine, EngineError
from .config import load_config
from .excel_reader import Entry, read_input
from .excel_writer import analysis, filtering, ranked, results
from .models import now
from .pipeline import Pipeline, run_lock, snapshot
from .storage import Store
from .url_utils import business_key, normalize


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Expected a positive integer")
    return number


def parser():
    cli = argparse.ArgumentParser(prog="posiblo", description="Qualify Posiblo leads from website lists.")
    cli.add_argument("--workspace", type=Path, default=Path.cwd(),
                     help="Repository workspace containing config, prompts and local data")
    commands = cli.add_subparsers(dest="command", required=True)
    doctor = commands.add_parser("doctor", help="Check configuration, database and Codex login")
    doctor.add_argument("--dry-run", action="store_true", help="Check only local Python configuration and data")
    run = commands.add_parser("run", help="Run the pipeline on an Excel or CSV file")
    run.add_argument("--input", type=Path, required=True)
    run.add_argument("--stage", type=int, choices=(1, 2), default=2, help="1 for filtering, 2 for both stages")
    run.add_argument("--limit", type=positive, help="Maximum unique businesses to process")
    run.add_argument("--refresh", action="store_true", help="Bypass earlier research and page cache")
    run.add_argument("--dry-run", action="store_true", help="Validate input without research, Codex or storage")
    for command, description in [
        ("resume", "Continue an execution from persisted checkpoints"),
        ("status", "Display run history and progress"), ("report", "Regenerate persisted Excel reports"),
        ("leads", "Display the highest-ranked completed leads"),
    ]:
        action = commands.add_parser(command, help=description)
        action.add_argument("--run-id", help="Use a specific run instead of the latest")
        if command == "leads":
            action.add_argument("--limit", type=positive, default=10)
    refresh = commands.add_parser("refresh", help="Run both stages for one URL using fresh evidence")
    refresh.add_argument("--url", required=True)
    return cli


def emit(value, file=None):
    stream = file or sys.stdout
    message = json.dumps(value, ensure_ascii=False, indent=2)
    try:
        print(message, file=stream, flush=True)
    except UnicodeEncodeError:
        print(json.dumps(value, ensure_ascii=True, indent=2), file=stream, flush=True)


class JsonLog(logging.Formatter):
    def format(self, record):
        return json.dumps({"utc": now(), "level": record.levelname, "event": record.getMessage(),
                           "run_id": getattr(record, "lead_run", None),
                           "stage": getattr(record, "lead_stage", None),
                           "row": getattr(record, "lead_row", None)})


def configure_logging(root: Path):
    directory = root / "logs"
    directory.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("posiblo")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    from logging.handlers import RotatingFileHandler
    for handler in (RotatingFileHandler(directory / "pipeline.jsonl", encoding="utf-8",
                                        maxBytes=2_000_000, backupCount=3), logging.StreamHandler()):
        handler.setFormatter(JsonLog())
        logger.addHandler(handler)


def counts(store, run_id):
    records = results(store, run_id)
    return {
        "input": len(records),
        "invalid": sum(bool(item["error"]) for item in records),
        "duplicates": sum(item["duplicate"] for item in records),
        "outside_pilot": sum(item["state1"] == "NOT_SELECTED" for item in records),
        "relevant": sum(bool(item["first"] and item["first"]["classification"] == "RELEVANT") for item in records),
        "uncertain": sum(bool(item["first"] and item["first"]["classification"] == "UNCERTAIN") for item in records),
        "irrelevant": sum(bool(item["first"] and item["first"]["classification"] == "IRRELEVANT") for item in records),
        "analyzed": sum(bool(item["second"]) for item in records),
        "contact_now": sum(bool(item["second"] and item["second"]["score"]["action"] == "CONTACT_NOW")
                           for item in records),
        "stage1_incomplete": sum(item["state1"] in {"PENDING", "RUNNING", "FAILED", "RETRYABLE", "PAUSED"}
                                 for item in records),
        "stage2_incomplete": sum(bool(item["state2"] and not item["second"]) for item in records),
    }


def reports(root, store, run):
    store.check()
    directory = root / "output" / run["id"]
    paths = [filtering(store, run, directory)]
    if run["mode"] == 2:
        paths.append(analysis(store, run, directory))
    return [str(path) for path in paths]


def execute(root, store, run):
    run_id = run["id"]
    with run_lock(root / "database/locks", run_id):
        run = store.run(run_id)
        configure_logging(root)
        pause = None
        try:
            if run["state"] != "COMPLETED":
                pipeline = Pipeline(store, run)
                pipeline.execute(lambda: filtering(store, run, root / "output" / run_id))
        except EngineError as error:
            pause = {"code": error.code, "detail": str(error)}
        except KeyboardInterrupt:
            pause = {"code": "INTERRUPTED", "detail": "Run paused. Completed checkpoints are preserved."}
        current = store.run(run_id)
        paths = reports(root, store, current)
        emit({"run_id": run_id, "state": current["state"], **counts(store, run_id), "reports": paths,
              **({"pause": pause} if pause else {})})
        return 2 if current["state"] != "COMPLETED" else 0


def dry_run(entries, settings):
    seen = set()
    output = []
    for entry in entries:
        identity = business_key(entry.url, settings.shared_hosts) if entry.url else None
        state = "INVALID" if entry.error else "NORMALIZED_DUPLICATE" if identity in seen else "VALID"
        if identity:
            seen.add(identity)
        output.append({"row": entry.row_number, "state": state, "original_url": entry.original_url,
                       "normalized_url": entry.url, "error": entry.error})
    emit({"input": len(entries), "normalized_unique": len(seen), "rows": output})
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.workspace.resolve()
    try:
        command = args.command
        if command in {"doctor", "run", "refresh"}:
            settings, scoring = load_config(root)
        if command == "run":
            source = args.input if args.input.is_absolute() else root / args.input
            entries = read_input(source, settings)
            if args.dry_run:
                return dry_run(entries, settings)
        elif command == "refresh":
            entries = [Entry(2, "", args.url, normalize(args.url))]
        store = Store(root / "database/leads.db")
        if command == "doctor":
            store.check()
            import shutil
            status = {"python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version, "git": bool(shutil.which("git")),
                      "playwright_package": bool(importlib.util.find_spec("playwright")),
                      "database": str(store.path), "research_version": snapshot(root, settings, scoring, None)["version"]}
            if status["playwright_package"]:
                from playwright.sync_api import sync_playwright
                with sync_playwright() as driver:
                    status["chromium_installed"] = Path(driver.chromium.executable_path).is_file()
            if not args.dry_run:
                status["codex"] = CodexEngine(settings.codex_timeout).doctor()
            emit(status)
            return 0
        if command in {"run", "refresh"}:
            mode = args.stage if command == "run" else 2
            limit = args.limit if command == "run" else None
            refresh = command == "refresh" or args.refresh
            run_id = store.create(entries, str(source) if command == "run" else "single URL refresh", mode, refresh,
                                  snapshot(root, settings, scoring, limit))
            emit({"run_id": run_id, "state": "PENDING"})
            return execute(root, store, store.run(run_id))
        if command == "status" and not args.run_id:
            emit([{**run, **counts(store, run["id"])} for run in store.runs()])
            return 0
        run = store.run(args.run_id)
        if command == "resume":
            return execute(root, store, run)
        if command == "status":
            errors = store.errors(run["id"])
            emit({key: value for key, value in run.items() if key != "snapshot"} | counts(store, run["id"]) |
                 {"error_count": len(errors), "recent_errors": errors[-20:]})
        elif command == "report":
            with run_lock(root / "database/locks", run["id"]):
                run = store.run(run["id"])
                emit({"run_id": run["id"], "reports": reports(root, store, run)})
        else:
            leads = ranked(results(store, run["id"]))[:args.limit]
            emit([{"business": lead["business_name"], "website": lead["canonical_url"],
                   **{key: lead["score"][key] for key in ("adjusted", "priority", "confidence", "action")},
                   "validation_question": lead["sales"]["validation_question"]} for lead in leads])
        return 0
    except (ValueError, OSError, BadZipFile, InvalidFileException, sqlite3.Error, EngineError) as error:
        emit({"error": str(error), "code": getattr(error, "code", "OPERATION_FAILED")}, file=sys.stderr)
        return 2
