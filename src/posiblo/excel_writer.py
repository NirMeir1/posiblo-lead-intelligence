from collections import Counter
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree
from zipfile import ZipFile

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import CRITERIA
from .report_hebrew import he
from .url_utils import normalize

FILTER_NAME = "Posiblo_Lead_Filtering.xlsx"
ANALYSIS_NAME = "Posiblo_Stage_2_Lead_Analysis.xlsx"
STATUS_COLORS = {
    "RELEVANT": "D3F3E1", "UNCERTAIN": "FFF0CB", "IRRELEVANT": "F5DCDC",
    "HIGH_PRIORITY": "D3F3E1", "GOOD_POTENTIAL": "DFF0FA", "LOW_PRIORITY": "FFF0CB",
    "NOT_RECOMMENDED": "F5DCDC", "HIGH": "D3F3E1", "MEDIUM": "FFF0CB", "LOW": "F5DCDC",
    "CONTACT_NOW": "D3F3E1", "VALIDATE_FIRST": "FFF0CB", "KEEP_FOR_LATER": "DFF0FA",
    "DO_NOT_PURSUE": "F5DCDC", "FAILED": "F5DCDC", "PAUSED": "FFF0CB",
    "לא פורסם": "F5DCDC",
}


def textify(value):
    if isinstance(value, list):
        return "\n".join(textify(item) for item in value)
    if isinstance(value, dict):
        return " | ".join(f"{key.replace('_', ' ')}: {textify(item)}" for key, item in value.items())
    return str(value) if value is not None else ""


def row(ws, values, safe_urls=None):
    index = ws.max_row + 1 if ws["A1"].value is not None else 1
    for col, value in enumerate(values, 1):
        cell = ws.cell(index, col)
        if isinstance(value, (int, float, bool)):
            cell.value = value
        else:
            value = ILLEGAL_CHARACTERS_RE.sub("", textify(value))[:32767]
            cell.value = value
            cell.data_type = "s"
            if safe_urls and value in safe_urls:
                try:
                    if normalize(value) == value:
                        cell.hyperlink = value
                except ValueError:
                    pass
        shade = HEBREW_STATUS_COLORS.get(value) if isinstance(value, str) else None
        bg = shade or ("EDF4F8" if index % 2 == 0 else "FFFFFF")
        cell.fill = PatternFill("solid", fgColor="173451" if index == 1 else bg)
        cell.font = Font(name="Arial", size=10, bold=index == 1 or bool(shade),
                         color="FFFFFF" if index == 1 else "11628D" if cell.hyperlink else "172B3D",
                         underline="single" if cell.hyperlink else None)
        cell.alignment = Alignment(vertical="top", wrap_text=True)
    if index > 1:
        def lines(value, width):
            return sum(max(1, (len(line) + width - 1) // width) for line in textify(value).splitlines())
        height = max((lines(value, int(ws.column_dimensions[get_column_letter(col)].width) - 2)
                      for col, value in enumerate(values, 1)), default=1)
        ws.row_dimensions[index].height = min(160, max(19, height * 13))


HEBREW_STATUS_COLORS = {he(label): color for label, color in STATUS_COLORS.items()}


def sheet(book, name, headers):
    ws = book.create_sheet(he(name))
    ws.freeze_panes = "A2"
    ws.sheet_view.showGridLines = False
    ws.sheet_view.rightToLeft = True
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.row_dimensions[1].height = 30
    short = {"rank", "row", "score", "raw", "adjusted", "cap", "stage", "points", "maximum", "count"}
    wide = ("evidence", "summary", "reason", "question", "draft", "finding", "message",
            "limitations", "workflow", "solution", "excerpt", "opening", "justification", "url", "website")
    for index, header in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(index)].width = (
            14 if header.lower() in short else 49 if any(word in header.lower() for word in wide) else 27)
    row(ws, [he(header) for header in headers])
    return ws


def cache_summary_formulas(path: Path, values: dict):
    # OpenPyXL omits cached formula values. Keep the snapshot usable in read-only viewers too.
    sheet_xml = "xl/worksheets/sheet1.xml"
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    archive = BytesIO()
    with ZipFile(path) as original, ZipFile(archive, "w") as updated:
        for entry in original.infolist():
            data = original.read(entry)
            if entry.filename == sheet_xml:
                xml = ElementTree.fromstring(data)
                for cell in xml.findall(f".//{{{namespace}}}c"):
                    if cell.attrib["r"] in values:
                        result = cell.find(f"{{{namespace}}}v")
                        result.text = str(values[cell.attrib["r"]])
                data = ElementTree.tostring(xml, encoding="utf-8")
            updated.writestr(entry, data)
    path.write_bytes(archive.getvalue())


def save(book, target, formula_values=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    for ws in book.worksheets:
        ws.auto_filter.ref = ws.dimensions
    with NamedTemporaryFile(dir=target.parent, suffix=".xlsx", delete=False) as temp:
        temporary = Path(temp.name)
    try:
        book.save(temporary)
        if formula_values:
            cache_summary_formulas(temporary, formula_values)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
        book.close()
    return target


def results(store, run_id):
    records = []
    with store.db() as db:
        db.execute("BEGIN")
        import json
        rows = db.execute("""SELECT i.*, c1.state AS state1, c2.state AS state2,
                             r1.document AS first, r2.document AS second,
                             p1.document AS research1, p2.document AS research2
                             FROM inputs i
                             LEFT JOIN checkpoints c1 ON c1.run_id=i.run_id AND c1.row_number=i.row_number AND c1.stage=1
                             LEFT JOIN checkpoints c2 ON c2.run_id=i.run_id AND c2.row_number=i.row_number AND c2.stage=2
                             LEFT JOIN results r1 ON r1.id=c1.result_id
                             LEFT JOIN results r2 ON r2.id=c2.result_id
                             LEFT JOIN research p1 ON p1.run_id=i.run_id AND p1.row_number=i.row_number AND p1.stage=1
                             LEFT JOIN research p2 ON p2.run_id=i.run_id AND p2.row_number=i.row_number AND p2.stage=2
                             WHERE i.run_id=? ORDER BY i.row_number""", (run_id,))
        for item in rows:
            record = dict(item)
            for key in ("first", "second", "research1", "research2"):
                record[key] = json.loads(record[key]) if record[key] else None
            records.append(record)
    return records


def safe_links(document):
    return {source["url"] for source in document["sources"] if source["verification"] == "FULL_PAGE"} | {
        item["value"] for item in document.get("contacts", []) if item["kind"] in {"whatsapp", "contact_page"}}


def filtering(store, run, directory):
    records = results(store, run["id"])
    book = Workbook()
    book.remove(book.active)
    overview = sheet(book, "Summary", ["Metric", "Value", "Definition / detail", "Input row", "Original URL", "Business name"])
    groups = {key: sheet(book, key.title(), ["Business ID", "Business name", "Original URL", "Canonical URL",
              "Industry", "Country", "Classification", "Justification", "Accessibility", "Source IDs",
              "Source URLs", "Researched UTC", "Limitations", "Input row"])
              for key in ("RELEVANT", "UNCERTAIN", "IRRELEVANT")}
    counts = Counter(item["first"]["classification"] for item in records if item["first"])
    selected = [item for item in records if item["url"] and not item["duplicate"] and item["state1"] != "NOT_SELECTED"]
    duplicate = sum(item["duplicate"] for item in records)
    invalid = sum(bool(item["error"]) for item in records)
    excluded = sum(item["state1"] == "NOT_SELECTED" for item in records)
    classified = sum(counts.values())
    if len(records) != len(selected) + duplicate + invalid + excluded:
        raise ValueError("Filtering report input accounting does not reconcile")
    stats = [
        ("Run ID", run["id"], ""), ("Total input entries", len(records), "Nonblank input rows"),
        ("Valid unique businesses", len(selected), "Selected valid rows after observed deduplication"),
        ("Duplicate entries", duplicate, "Rows resolved to an earlier business"), ("Invalid entries", invalid, ""),
        ("Outside pilot selection", excluded, "Valid rows left outside the pilot and not deduplicated"),
        *((key.title(), counts[key], "") for key in groups),
        ("Failed or incomplete", len(selected) - classified, "Selected unique rows without a classification"),
        ("Classified businesses", classified, "Completed Stage 1 classifications"),
        ("Relevant percentage", counts["RELEVANT"] / classified if classified else 0, "Relevant / classified"),
        ("Processing completion", classified / len(selected) if selected else 0, "Classified / selected valid unique"),
    ]
    for label, value, detail in stats:
        row(overview, [he(label), value, he(detail)])
        if label in {"Relevant percentage", "Processing completion"}:
            overview.cell(overview.max_row, 2).number_format = "0.0%"
    metric_rows = {label: index for index, (label, _, _) in enumerate(stats, 2)}
    ratios = [("Relevant percentage", "Relevant", "Classified businesses"),
              ("Processing completion", "Classified businesses", "Valid unique businesses")]
    values = {}
    for label, numerator, denominator in ratios:
        cell = overview.cell(metric_rows[label], 2)
        values[cell.coordinate] = cell.value
        cell.value = f"=IFERROR(B{metric_rows[numerator]}/B{metric_rows[denominator]},0)"
    errors = {(error["row_number"], error["stage"]): error for error in store.errors(run["id"])}
    for record in records:
        if doc := record["first"]:
            refs = {source["source_id"]: source["url"] for source in doc["sources"]}
            row(groups[doc["classification"]], [
                doc["business_id"], doc["business_name"], record["original_url"], doc["canonical_url"],
                doc["industry"], doc["country"], he(doc["classification"]), he(doc["justification"]), he(doc["accessibility"]),
                doc["source_ids"], [refs[key] for key in doc["source_ids"]], doc["researched_at"],
                he(doc["limitations"]), record["row_number"]
            ], safe_links(doc))
        else:
            label = "INVALID" if record["error"] else "DUPLICATE" if record["duplicate"] else record["state1"]
            error = errors.get((record["row_number"], 1), {})
            row(overview, [he("Input detail"), he(label), he(record["error"] or error.get("detail", "")),
                           record["row_number"], record["original_url"], record["name"]])
    return save(book, directory / FILTER_NAME, values)


def ranked(records):
    return sorted((item["second"] for item in records if item["second"]),
                  key=lambda doc: (-doc["score"]["primary_strength"], -doc["score"]["adjusted"],
                                   doc["business_name"].casefold(), doc["business_id"]))


OP_COLUMNS = (
    "opportunity_id", "category", "pain_point", "supporting_evidence", "source_ids", "root_cause",
    "existing_technology", "existing_capabilities", "identified_gap", "gap_classification", "gap_evidence",
    "existing_capability_check", "proposed_solution", "current_workflow", "proposed_workflow", "implementation",
    "integrations", "prerequisites", "exception_handling", "complexity", "feasibility", "commercial_value",
    "ai_necessary", "ai_rationale", "evidence_classification", "contradictory_evidence",
    "unresolved_material_contradiction", "confidence", "validation_questions", "limitations", "recommended_action",
)


def short_text(value, limit=260, *, whole_sentences=False):
    text = " ".join(value.split())
    if len(text) <= limit:
        return text
    if whole_sentences:
        sentence, separator, _ = text[:limit].rpartition(". ")
        if separator:
            return sentence + "."
    return text[:limit].rsplit(" ", 1)[0] + "…"


def decision_reason(doc, primary):
    if not primary:
        return short_text(doc["no_opportunity_reason"])
    observation = primary.get("supporting_evidence") or primary["pain_point"]
    first_sentence, separator, _ = " ".join(observation.split()).partition(". ")
    reason = short_text(first_sentence + ("." if separator else ""), 220)
    score = doc["score"]
    if score["action"] == "VALIDATE_FIRST":
        if primary["gap_classification"] != "CONFIRMED_GAP":
            reason += "\nיש לברר אם הדבר גורם לבעיה חוזרת."
        elif primary["feasibility"] != "FEASIBLE":
            reason += "\nיש לבדוק אם אפשר ליישם את השינוי המוצע."
        elif score["confidence"] == "LOW":
            reason += "\nיש לאסוף ראיות נוספות לפני הפנייה."
        else:
            reason += "\nיש לבדוק את התנאים שנותרו לפני הפנייה."
    return reason


def analysis(store, run, directory):
    records = results(store, run["id"])
    leads = ranked(records)
    book = Workbook()
    book.remove(book.active)
    decisions = sheet(book, "Lead Decisions", ["Business", "Score / 100", "Decision", "Why this decision?",
                      "What would we solve?", "Example of what Posiblo would do", "Next step"])
    for column, width in zip("ABCDEFG", (24, 12, 18, 37, 35, 42, 36)):
        decisions.column_dimensions[column].width = width
    decisions.sheet_view.zoomScale = 85
    dashboard = sheet(book, "Dashboard", ["Metric group", "Metric", "Count"])
    lead_sheet = sheet(book, "Ranked Leads", ["Rank", "Business ID", "Business", "Website URL", "Country", "Industry",
                      "Score", "Priority", "Confidence", "Action", "Primary opportunity", "Business summary",
                      "Findings", "Existing technology", "No opportunity reason", "Validation question",
                      "Validation message", "Researched UTC"])
    opportunities = sheet(book, "Detailed Opportunities", ["Business ID", "Business", "Primary", *(
                          key.replace("_", " ").capitalize() for key in OP_COLUMNS)])
    breakdown = sheet(book, "Score Breakdown", ["Business ID", "Business", "Criterion", "Points", "Maximum",
                      "Justification", "Source IDs", "Raw", "Adjusted", "Cap", "Cap reasons", "Action reasons",
                      "Excluded points"])
    outreach = sheet(book, "Outreach List", ["Business ID", "Business", "Website URL", "Phone", "Email",
                     "Contact page URL", "WhatsApp URL", "Decision maker", "Contact roles / evidence", "Pain point",
                     "Supporting evidence", "Source IDs", "Solution", "Value proposition", "Opening", "Email draft",
                     "WhatsApp draft", "Qualification questions", "Language", "Score", "Priority", "Confidence"])
    source_sheet = sheet(book, "Sources", ["Business ID", "Business", "Stage", "Source ID", "URL", "Source type",
                         "Title", "Retrieved UTC", "Published", "Evidence excerpt", "Extracted finding",
                         "Accessibility", "Verification", "Technology indicators", "Retrieval method"])
    limitations = sheet(book, "Research Limitations", ["Business ID", "Business", "Input row", "Stage", "Type",
                        "Detail", "Source IDs", "Timestamp"])
    for metric, value in [("Run ID", run["id"]), ("Run state", run["state"]), ("Relevant for Stage 2",
                          sum(bool(item["first"] and item["first"]["classification"] == "RELEVANT") for item in records)),
                          ("Successfully analyzed", len(leads)), ("Stage 2 incomplete", sum(
                              bool(item["state2"] and not item["second"]) for item in records))]:
        row(dashboard, [he("Execution"), he(metric), he(value)])
    if leads:
        row(dashboard, [he("Scoring"), he("Average adjusted score"),
                        round(sum(doc["score"]["adjusted"] for doc in leads) / len(leads), 1)])
    for key, members in {
        "Priority": ["HIGH_PRIORITY", "GOOD_POTENTIAL", "LOW_PRIORITY", "NOT_RECOMMENDED"],
        "Confidence": ["HIGH", "MEDIUM", "LOW"],
        "Action": ["CONTACT_NOW", "VALIDATE_FIRST", "KEEP_FOR_LATER", "DO_NOT_PURSUE"],
    }.items():
        for value in members:
            row(dashboard, [he(key), he(value), sum(doc["score"][key.lower()] == value for doc in leads)])
    for category, count in sorted(Counter(
            item["category"] for doc in leads for item in doc["opportunities"]).items()):
        row(dashboard, [he("Opportunity category"), category, count])

    for rank, doc in enumerate(leads, 1):
        business_id, name = doc["business_id"], doc["business_name"]
        score, sales = doc["score"], doc["sales"]
        index = doc["primary_opportunity_index"]
        primary = doc["opportunities"][index] if index is not None else {}
        excluded_points = score.get("excluded_points", 0)
        if (sum(score["criteria"][key]["points"] for key in CRITERIA) != score["raw"]
                or score["adjusted"] != min(score["raw"] - excluded_points,
                                            score["cap"] if score["cap"] is not None else 100)):
            raise ValueError("Persisted lead score does not reconcile")
        links = safe_links(doc)
        action = score["action"]
        next_step = {
            "CONTACT_NOW": "אפשר להשתמש בטיוטה שבגיליון רשימת פנייה.",
            "VALIDATE_FIRST": sales["validation_question"],
            "KEEP_FOR_LATER": "כדאי לחזור לכך כשיתקבל מידע נוסף.",
            "DO_NOT_PURSUE": "",
        }[action]
        example = short_text(primary.get("proposed_workflow", ""), 220, whole_sentences=True)
        if example and action == "VALIDATE_FIRST" and primary["gap_classification"] != "CONFIRMED_GAP":
            example = "אם הפער יאומת\n" + example
        row(decisions, [name, score["adjusted"], he(action),
                        decision_reason(doc, primary), short_text(primary.get("identified_gap", ""), 200),
                        example, short_text(next_step)])
        website = doc["canonical_url"]
        if website in links and normalize(website) == website:
            cell = decisions.cell(decisions.max_row, 1)
            cell.hyperlink = website
            cell.font = Font(name="Arial", size=10, color="11628D", underline="single")
        row(lead_sheet, [rank, business_id, name, doc["canonical_url"], doc["country"], doc["industry"],
                         score["adjusted"], he(score["priority"]), he(score["confidence"]), he(score["action"]),
                         primary.get("pain_point", ""), doc["business_summary"], doc["findings"],
                         doc["existing_technology"], doc["no_opportunity_reason"], sales["validation_question"],
                         sales["validation_message"], doc["researched_at"]], links)
        for number, opportunity in enumerate(doc["opportunities"]):
            row(opportunities, [business_id, name, "כן" if number == index else "לא",
                                *(he(opportunity[key]) for key in OP_COLUMNS)])
        for key in CRITERIA:
            criterion = score["criteria"][key]
            row(breakdown, [business_id, name, he(key), criterion["points"], score["weights"][key],
                            criterion["justification"], criterion["source_ids"], score["raw"], score["adjusted"],
                            score["cap"], he(score["cap_reasons"]), he(score["action_reasons"]), excluded_points])
        if score["action"] == "CONTACT_NOW":
            by_kind = {kind: [item["value"] for item in doc["contacts"] if item["kind"] == kind]
                       for kind in ("phone", "email", "contact_page", "whatsapp", "decision_maker")}
            row(outreach, [business_id, name, doc["canonical_url"], *by_kind.values(), doc["contacts"],
                           primary["pain_point"], primary["supporting_evidence"], primary["source_ids"],
                           primary["proposed_solution"], primary["commercial_value"], sales["opening"],
                           sales["email_draft"], sales["whatsapp_draft"], sales["qualification_questions"],
                           he(sales["language"]), score["adjusted"], he(score["priority"]), he(score["confidence"])], links)

    for record in records:
        for stage, key in [(1, "first"), (2, "second")]:
            doc = record[key] or record[f"research{stage}"]
            if not doc:
                continue
            names = (doc.get("business_id", record["business_id"]), doc.get("business_name", record["name"]))
            for source in doc["sources"]:
                row(source_sheet, [*names, stage, source["source_id"], source["url"], he(source["source_type"]),
                    source["title"], source["retrieved_at"], source["publication_date"], source["excerpt"],
                    he(source["extracted_finding"]), he(source["accessibility"]), he(source["verification"]), source["technologies"],
                    source.get("retrieval_method", "HTTP")], safe_links(doc))
            for note in doc["limitations"]:
                row(limitations, [*names, record["row_number"], stage, he("Research limitation"),
                                  he(note), "", doc.get("researched_at", "")])
            for item in doc.get("opportunities", []):
                for note in item["limitations"]:
                    row(limitations, [*names, record["row_number"], stage, item["opportunity_id"], note,
                                      item["source_ids"], doc["researched_at"]])
                for claim in item["contradictory_evidence"]:
                    row(limitations, [*names, record["row_number"], stage, he("Contradictory evidence"),
                                      claim["finding"], claim["source_ids"], doc["researched_at"]])
    by_row = {item["row_number"]: item for item in records}
    errors = store.errors(run["id"])
    latest_stage2_errors = {error["row_number"]: error for error in errors if error["stage"] == 2}
    for record in records:
        state = record["state2"]
        if not state or record["second"]:
            continue
        name = (record["first"] or {}).get("business_name") or record["name"] or record["url"]
        error = latest_stage2_errors.get(record["row_number"], {})
        reason = error.get("detail", "") if state in {"FAILED", "PAUSED", "RETRYABLE"} else ""
        if state == "FAILED":
            reason = "הניתוח לא עבר את בדיקת האיכות. פרטים בגיליון מגבלות המחקר."
        if error.get("code") == "SUBSCRIPTION_LIMIT" and state == "PAUSED":
            reason = "ההרצה הגיעה למגבלת השימוש ב־Codex."
        decision = "לא פורסם" if state == "FAILED" else he(state)
        row(decisions, [name, "", decision, short_text(he(reason)), "", "", ""])
    for error in errors:
        record = by_row[error["row_number"]]
        row(limitations, [record["business_id"], record["name"], error["row_number"], error["stage"],
                          error["code"], error["detail"], "", error["created"]])
    for ws in book.worksheets[1:]:
        if ws != outreach or outreach.max_row == 1:
            ws.sheet_state = "hidden"
    return save(book, directory / ANALYSIS_NAME)
