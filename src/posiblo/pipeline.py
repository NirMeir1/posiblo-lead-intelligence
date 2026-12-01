import hashlib
import json
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from .codex_engine import CONTRACTS, CodexEngine, EngineError, InvalidResult, schema_for
from .config import ScoringConfig, Settings
from .crawler import Crawler
from .deep_analysis import analyze
from .filtering import classify
from .researcher import ExternalDiscovery, Research, deep, quick
from .storage import Store, encode, fresh
from .url_utils import business_key
from .validator import SemanticRejection

logger = logging.getLogger("posiblo")
PAUSE_CODES = {"AUTH", "SUBSCRIPTION_LIMIT", "CLI_UNAVAILABLE"}
RETRY_CODES = {"CODEX_FAILURE", "CODEX_TIMEOUT"}
RETRY_STATES = {"PENDING", "RUNNING", "PAUSED", "RETRYABLE"}


def snapshot(root: Path, settings: Settings, scoring: ScoringConfig, limit: int | None):
    knowledge = "\n\n".join(path.read_text(encoding="utf-8")
                             for path in sorted((root / "knowledge").glob("*.md")))
    prompts = {path.stem: path.read_text(encoding="utf-8")
               for path in sorted((root / "prompts").glob("*.md"))}
    schemas = {path.stem: json.loads(path.read_text(encoding="utf-8"))
               for path in sorted((root / "schemas").glob("*.json"))}
    if schemas != {key + ".schema": schema_for(contract) for key, contract in CONTRACTS.items()}:
        raise ValueError("Checked-in JSON Schemas differ from the application contracts")
    if not knowledge.strip() or not {"STAGE_1_FILTERING", "STAGE_2_DEEP_ANALYSIS", "OPPORTUNITY_VALIDATION",
                                    "SALES_PREPARATION", "QUALITY_ASSURANCE", "EXTERNAL_DISCOVERY"} <= prompts.keys():
        raise ValueError("Research prompts or Posiblo business knowledge are missing")
    result = {"settings": settings.model_dump(), "scoring": scoring.model_dump(), "knowledge": knowledge,
              "prompts": prompts, "schemas": schemas, "pipeline_revision": 4}
    result["version"] = hashlib.sha256(encode(result).encode()).hexdigest()
    return {**result, "limit": limit}


@contextmanager
def run_lock(directory: Path, run_id: str):
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        raise ValueError("Invalid run ID")
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / (run_id + ".lock")).open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("Execution or report generation is already active for this run") from None
        yield


class Pipeline:
    def __init__(self, store: Store, run: dict, engine=None, crawler=None):
        self.store = store
        self.run = run
        self.run_id = run["id"]
        self.snapshot = json.loads(run["snapshot"])
        self.settings = Settings.model_validate(self.snapshot["settings"])
        self.scoring = ScoringConfig.model_validate(self.snapshot["scoring"])
        self.engine = engine or CodexEngine(self.settings.codex_timeout)
        self.crawler = crawler or Crawler(self.settings, store)
        self.external = ExternalDiscovery(self.engine, self.prompt("EXTERNAL_DISCOVERY"), self.settings)
        self.refresh = bool(run["refresh"])
        self.version = self.snapshot["version"]

    def prompt(self, *names: str):
        return "\n\n".join([self.snapshot["knowledge"], *(self.snapshot["prompts"][key] for key in names)])

    def reuse(self, row, business_id, stage):
        if self.refresh:
            return False
        ttl = self.settings.stage1_days if stage == 1 else self.settings.stage2_days
        cached = self.store.reusable(business_id, stage, self.version, ttl,
                                     self.settings.source_days, self.settings.contact_days)
        if cached is None:
            return False
        self.store.finish(self.run_id, row["row_number"], stage, business_id, self.version, result_id=cached)
        return True

    def stage1(self, row):
        known = self.store.alias(row["url"])
        if known and not self.refresh:
            business_id, duplicate = self.store.identify(
                self.run_id, row["row_number"], row["url"], known["canonical_url"],
                business_key(known["canonical_url"], self.settings.shared_hosts),
            )
            if duplicate or self.reuse(row, business_id, 1):
                return
        home = self.crawler.fetch(row["url"], self.refresh)
        original = row["original_url"].strip()
        if (home.state == "NETWORK_ERROR"
                and "://" not in original and not original.startswith("//")):
            candidate = self.crawler.fetch(row["url"].replace("https://", "http://", 1), self.refresh)
            if candidate.state == "ACCESSIBLE":
                home = candidate
        business_id, duplicate = self.store.identify(self.run_id, row["row_number"], row["url"], home.url,
                                                      business_key(home.url, self.settings.shared_hosts))
        if duplicate or self.reuse(row, business_id, 1):
            return
        research = quick(self.crawler, home, self.refresh)
        self.store.save_research(self.run_id, row["row_number"], 1, research.as_document())
        result = classify(self.engine, self.prompt("STAGE_1_FILTERING"), row["name"], home, research,
                          self.settings.repairs)
        document = result.model_dump()
        document.update(canonical_url=home.url, accessibility=home.state,
                        limitations=list(dict.fromkeys(research.limitations + result.limitations)),
                        sources=[source.model_dump() for source in research.sources])
        self.store.finish(self.run_id, row["row_number"], 1, business_id, self.version, document=document)

    def stage2(self, row):
        business_id = row["business_id"]
        if self.reuse(row, business_id, 2):
            return
        first = self.store.result(row["result1"])
        max_age = min(self.settings.source_days, self.settings.contact_days)
        collected = self.store.saved_research(self.run_id, row["row_number"], 2, max_age)
        if collected is not None and all(fresh(item["retrieved_at"], max_age) for item in collected["sources"]):
            research = Research.from_document(collected)
        else:
            home = self.crawler.fetch(first["canonical_url"], max_age=max_age)
            if home.state != "ACCESSIBLE":
                raise EngineError("WEBSITE_UNAVAILABLE", "Official site became inaccessible before deep research")
            research = deep(self.crawler, self.external, home, first["business_name"], self.refresh)
            self.store.save_research(self.run_id, row["row_number"], 2, research.as_document())
        document = analyze(self.engine, self.prompt("STAGE_2_DEEP_ANALYSIS", "OPPORTUNITY_VALIDATION",
                                                    "SALES_PREPARATION"), self.prompt("QUALITY_ASSURANCE"),
                           business_id, first, research, self.settings, self.scoring)
        self.store.finish(self.run_id, row["row_number"], 2, business_id, self.version, document=document)

    def process(self, stage, row):
        row_number = row["row_number"]
        self.store.state(self.run_id, row_number, stage, "RUNNING")
        try:
            (self.stage1 if stage == 1 else self.stage2)(row)
            logger.info("completed", extra={"lead_run": self.run_id, "lead_stage": stage, "lead_row": row_number})
            return None
        except EngineError as error:
            state = "PAUSED" if error.code in PAUSE_CODES else "RETRYABLE"
            self.store.failure(self.run_id, row_number, stage, state, error.code, str(error))
            logger.warning(error.code, extra={"lead_run": self.run_id, "lead_stage": stage, "lead_row": row_number})
            return error if state == "PAUSED" else None
        except InvalidResult as error:
            self.store.failure(self.run_id, row_number, stage, "FAILED", "QA_FAILED",
                               error.diagnostic if isinstance(error, SemanticRejection) else str(error)[:300])
            logger.warning("QA_FAILED", extra={"lead_run": self.run_id, "lead_stage": stage, "lead_row": row_number})
            return None

    def execute(self, after_filter):
        self.store.set_run(self.run_id, "RUNNING")
        try:
            rows = self.store.rows(self.run_id)
            selected = 0
            for row in rows:
                if row["state1"] not in RETRY_STATES:
                    selected += bool(row["state1"] in {"COMPLETED", "FAILED"} and not row["duplicate"])
                    continue
                if self.snapshot["limit"] is not None and selected >= self.snapshot["limit"]:
                    self.store.state(self.run_id, row["row_number"], 1, "NOT_SELECTED")
                    continue
                pause = self.process(1, row)
                if pause:
                    raise pause
                selected += int(not self.store.is_duplicate(self.run_id, row["row_number"]))
            after_filter()
            if self.run["mode"] == 2:
                pending = [row for row in self.store.rows(self.run_id) if row["state2"] in RETRY_STATES]
                workers = min(self.settings.concurrency, self.settings.batch_size)
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    for offset in range(0, len(pending), self.settings.batch_size):
                        batch = pending[offset:offset + self.settings.batch_size]
                        for start in range(0, len(batch), workers):
                            futures = [pool.submit(self.process, 2, row) for row in batch[start:start + workers]]
                            errors = [future.result() for future in futures]
                            if pause := next((error for error in errors if error), None):
                                raise pause
            incomplete = any(row[key] in RETRY_STATES or row[key] == "FAILED"
                             for row in self.store.rows(self.run_id) for key in ("state1", "state2"))
            status = "INCOMPLETE" if incomplete else "COMPLETED"
            self.store.set_run(self.run_id, status)
            return status
        except (EngineError, KeyboardInterrupt):
            self.store.set_run(self.run_id, "PAUSED")
            raise
        finally:
            self.crawler.close()
