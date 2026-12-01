# **Posiblo Lead Intelligence — Complete Session Summary**

## **1. Project objective**

Build a fully automated, reusable lead research and qualification system for Posiblo.

You provide an Excel file containing business website URLs. The system independently filters businesses, researches relevant ones, identifies genuine business opportunities, evaluates their commercial potential and produces an organized Excel report ready for sales outreach.

The system must be:

- Fully automated after initiation.
- Evidence-based and commercially focused.
- Reusable across different lists of businesses.
- Capable of processing hundreds of websites.
- Able to remember previously researched businesses.
- Operated using an existing ChatGPT subscription without separately billed LLM API calls, subject to subscription limits.
- Local, without requiring a frontend, web server or cloud deployment for the MVP.

## **2. Complete system architecture**

**User**

Provides Excel file through Codex

**Codex — User Interface**

Initiates the pipeline

## **Python Orchestrator**

Controls and connects all system components

**Codex CLI**

AI reasoning and analysis

**SQLite**

Persistent memory and progress

**Markdown**

Prompts and Posiblo knowledge

**Research engine**

Website and public data collection

**Configuration**

Scoring and execution rules

**Validation**

Accuracy and completeness

**Stage 1 — Quick Filtering**

Identify businesses worth investigating

Relevant

Proceed

Uncertain

Hold

Irrelevant

Exclude

**Stage 2 — Deep Research**

Business analysis, evidence, opportunities and scoring

**Quality Assurance**

Validate findings, scores and completeness

**Final Excel Report**

Ranked leads ready for sales outreach

## **3. Component responsibilities**

| Component          | Role            | Responsibility                                            |
| ------------------ | --------------- | --------------------------------------------------------- |
| Python             | Manager         | Connects and orchestrates all components                  |
| Codex              | Intelligence    | Business understanding, reasoning and decision-making     |
| SQLite             | Memory          | Stores businesses, research, classifications and progress |
| Markdown files     | Knowledge       | Stores permanent business context and reusable prompts    |
| Research engine    | Researcher      | Collects website content and public evidence              |
| JSON schemas       | Data contracts  | Enforces structured AI responses                          |
| YAML configuration | Rules           | Defines scoring weights, thresholds and settings          |
| Validator          | Quality control | Checks completeness, consistency and data integrity       |
| Excel processor    | Data management | Reads inputs and generates final reports                  |

**Architecture principle:** Python handles everything that can be performed deterministically. Codex handles everything that requires intelligence. SQLite remembers everything worth keeping.

## **4. Permanent Posiblo knowledge**

The system must have persistent knowledge about Posiblo and must not depend on previous Codex conversations or conversation memory.

Posiblo is an independent technology problem-solving studio that helps businesses and organizations solve genuine problems, save time, reduce costs and improve efficiency.

| Service          | Description                                      |
| ---------------- | ------------------------------------------------ |
| Automation       | Eliminate repetitive and manual work             |
| AI solutions     | Intelligent agents and AI-powered processes      |
| Custom software  | Business-specific systems and tools              |
| Websites         | Development and functional improvements          |
| Applications     | Web apps, mobile apps and MVPs                   |
| Integrations     | APIs and connecting existing systems             |
| CRM              | Lead management and sales processes              |
| Customer service | Communication and service improvements           |
| Data             | Dashboards, reporting and information management |

The central business philosophy is **problem first, technology second.** The system must identify genuine commercial value rather than recommend technology simply because it can be implemented.

## **5. Stage 1 — Quick business filtering**

**Purpose:** Determine which businesses are worth investigating further while minimizing processing time and AI usage.

The system reviews the homepage and, only when necessary, one additional relevant page.

### **Inclusion criteria**

- Businesses managing leads, inquiries, appointments, bookings or orders.
- Businesses with potentially repetitive operational or administrative processes.
- Businesses managing customers, employees, suppliers or documents.
- Businesses that could benefit from automation, AI, software, integrations or website improvements.
- Businesses with commercially realistic reasons to invest in technology.

Small and medium-sized businesses are the primary target audience, but other organizations can qualify.

### **Exclusion criteria**

- Direct competitors, unless there is a realistic potential customer relationship.
- Organizations whose potential requirements are clearly beyond Posiblo's delivery capabilities.
- Informational websites without an identifiable relevant organization.
- Confirmed inactive or permanently closed businesses.
- Businesses without identifiable realistic commercial relevance.
- Duplicate businesses and URLs.

### **Important decisions made during this session**

The following are **not automatic exclusion criteria:**

| Criterion                      | Decision                                      |
| ------------------------------ | --------------------------------------------- |
| International businesses       | Allowed                                       |
| Government institutions        | Allowed                                       |
| Public authorities             | Allowed                                       |
| Large enterprises              | Allowed if the opportunity is realistic       |
| Specific industries            | No industry restrictions                      |
| Modern websites                | Not a reason to exclude                       |
| Existing technological systems | Not a reason to exclude                       |
| Outdated websites              | Not sufficient evidence of relevance          |
| Inaccessible websites          | Mark as uncertain, not automatically inactive |

### **Stage 1 classifications**

**RELEVANT**

Sufficient indication of potential commercial suitability. Proceed automatically to Stage 2.

**UNCERTAIN**

Insufficient information to make a reliable decision. Save for potential future investigation.

**IRRELEVANT**

Clear reasons why the business is unsuitable. Exclude from Stage 2.

### **Stage 1 Excel output**

`Posiblo_Lead_Filtering.xlsx`

| Worksheet  | Content                                                               |
| ---------- | --------------------------------------------------------------------- |
| Summary    | Totals, duplicates, classification statistics and relevant percentage |
| Relevant   | Businesses approved for Stage 2                                       |
| Uncertain  | Businesses requiring further verification                             |
| Irrelevant | Excluded businesses                                                   |

Each business includes its name, URL, industry, country if identifiable, classification and a short justification.

No deep investigation, technical audits, detailed solution recommendations or numerical scoring should occur during this stage.

## **6. Stage 2 — Deep research and lead qualification**

**Purpose:** Determine exactly what Posiblo could offer each relevant business, whether the opportunity is genuine and whether the business is worth contacting.

### **Research sources**

The system investigates official websites, internal website pages, products, services, business models, customer journeys, booking and purchasing processes, publicly visible technologies, Google Business profiles, customer reviews, social media, public business information, recurring customer complaints and relevant competitors.

Only publicly available, legitimate and non-intrusive research methods are permitted.

### **Opportunity identification**

| Area             | Potential opportunities                            |
| ---------------- | -------------------------------------------------- |
| Operations       | Repetitive work and inefficient processes          |
| Sales            | Lead management, follow-up and conversion          |
| Customer service | Repetitive inquiries and communication             |
| Scheduling       | Appointments, bookings and reminders               |
| Websites         | Functionality and customer experience              |
| E-commerce       | Orders and purchasing processes                    |
| Integration      | Disconnected systems and tools                     |
| Administration   | Documents and information processing               |
| Data             | Reporting and management dashboards                |
| Software         | Missing internal tools and custom applications     |
| AI               | Business processes where AI provides genuine value |

For every meaningful opportunity, the system must identify the problem, supporting evidence, source URL, proposed solution, potential business value, implementation complexity, delivery feasibility and questions requiring validation with the business owner.

### **Evidence reliability**

| Classification | Meaning                                          |
| -------------- | ------------------------------------------------ |
| Confirmed      | Directly supported by observable evidence        |
| Inferred       | Reasonable conclusion based on indirect evidence |
| Unverified     | Cannot currently be established                  |

The system must never invent revenue, budgets, financial savings, ROI, internal processes, customer volumes, contact details, technological systems or decision-makers.

It must not assume that a feature or system does not exist simply because it is not publicly visible.

If no meaningful opportunity is identified, the system must explicitly state that.

## **7. Lead scoring system**

Each business receives a score between 0 and 100.

Strength of business opportunity

**25**

Potential commercial value

**20**

Evidence reliability

**20**

Alignment with Posiblo capabilities

**15**

Commercial suitability

**10**

Implementation feasibility

**10**

**Maximum total score**

# **100**

Codex evaluates each individual criterion and provides a justification. Python calculates the final score using predefined rules.

### **Priority classification**

**85–100**

**High priority**

Strong opportunity

**70–84**

**Good potential**

Worth pursuing

**50–69**

**Low priority**

Weaker opportunity

**0–49**

**Not recommended**

Do not prioritize

### **Confidence level**

Confidence is measured separately from the lead score:

| Confidence | Meaning                                     |
| ---------- | ------------------------------------------- |
| High       | Strong supporting evidence                  |
| Medium     | Reasonable evidence with important unknowns |
| Low        | Significant uncertainty                     |

Mandatory rules:

- Businesses without sufficient evidence of a meaningful opportunity cannot receive a score above 69.
- Low-confidence businesses cannot enter the immediate outreach list.
- High scores cannot be based on speculative opportunities or industry stereotypes.
- The score represents commercial suitability, not the statistical probability of closing a sale.

### **Recommended sales action**

Every business receives one of four decisions: **Contact now, Validate information first, Keep for future consideration, or Do not pursue.**

## **8. Sales outreach preparation**

For every business recommended for immediate contact, the system prepares:

- Business name, website and publicly available business contact details.
- Publicly identified decision-maker, if available.
- Strongest identified business opportunity.
- Recommended Posiblo service.
- Explanation of the potential business value.
- Personalized sales conversation angle.
- Three questions to validate the opportunity during the initial conversation.
- Lead score, priority and confidence level.

The system prepares the outreach information but **does not contact businesses automatically.**

## **9. Final Excel output**

`Posiblo_Stage_2_Lead_Analysis.xlsx`

**Final sales intelligence workbook**

7 organized worksheets

**1. Dashboard**

Overall statistics, average scores, priority distribution and common opportunity categories.

**2. Ranked Leads**

All analyzed businesses ranked by recommended action, score and confidence.

**3. Detailed Opportunities**

Individual problems, evidence, proposed solutions, business value, complexity and validation requirements.

**4. Score Breakdown**

Individual criterion scores, justifications, calculated totals and confidence.

**5. Outreach List**

Only businesses ready for immediate contact, including contact details and personalized sales angles.

**6. Sources**

Research URLs, source types, findings and access dates.

**7. Research Limitations**

Missing information, inaccessible sources, conflicting evidence and incomplete investigations.

Both Excel files must include professional formatting, clickable hyperlinks, filters, frozen headers, suitable column widths, wrapped text, color-coded classifications, accurate formulas where applicable and no duplicate or fabricated entries.

## **10. Python — Orchestration engine**

Python is responsible for connecting all components and ensuring the entire workflow runs automatically.

| Task                                | Responsible component   |
| ----------------------------------- | ----------------------- |
| Read input Excel                    | Python                  |
| Normalize URLs                      | Python                  |
| Remove duplicates                   | Python                  |
| Check previous research             | Python + SQLite         |
| Collect website content             | Python research engine  |
| Load business knowledge and prompts | Python                  |
| Execute Stage 1                     | Python + Codex          |
| Validate Stage 1 results            | Python                  |
| Generate Stage 1 Excel              | Python                  |
| Select relevant businesses          | Python                  |
| Collect deeper research data        | Research engine + Codex |
| Execute Stage 2                     | Python + Codex          |
| Identify business opportunities     | Codex                   |
| Evaluate scoring criteria           | Codex                   |
| Calculate final scores              | Python                  |
| Verify evidence and findings        | Codex + Python          |
| Collect public contact details      | Research engine + Codex |
| Save progress and results           | Python + SQLite         |
| Handle failures and retries         | Python                  |
| Generate final Excel                | Python                  |

Python eliminates the need for manually transferring information between components and stages.

## **11. SQLite — Persistent system memory**

SQLite stores previously collected and analyzed information across executions.

A proposed database structure is:

| Table               | Purpose                                                |
| ------------------- | ------------------------------------------------------ |
| `businesses`        | Business identity, canonical URL and basic information |
| `filtering_results` | Stage 1 classifications and justifications             |
| `analysis_results`  | Stage 2 business analysis                              |
| `opportunities`     | Identified business opportunities                      |
| `lead_scores`       | Individual scores, totals and confidence               |
| `contacts`          | Public business contact information                    |
| `sources`           | Research evidence and URLs                             |
| `execution_runs`    | Pipeline execution history                             |
| `checkpoints`       | Progress and recovery information                      |
| `errors`            | Failed operations and research limitations             |

When you provide another Excel file, the system checks SQLite before starting research. Previously analyzed businesses can reuse their existing results unless those results are outdated or require revalidation.

The exact database schema and data-expiration policy still need to be finalized during implementation.

## **12. Codex integration — No separately billed LLM API**

The preferred approach is to use the official Codex CLI, authenticated through your existing ChatGPT subscription.

Initial authentication:

```
codex login
```

Non-interactive execution:

```
codex exec --json "Execute task..."
```

Structured execution example:

```
import subprocessfrom pathlib import Pathprompt = Path(    "prompts/STAGE_1_FILTERING.md").read_text(encoding="utf-8")subprocess.run(    [        "codex", "exec",        "--output-schema",        "schemas/filtering.schema.json",        "--output-last-message",        "output/stage_1.json",        "-"    ],    input=prompt,    text=True,    check=True)
```

This is an illustrative integration pattern. The production implementation must also provide business context, research data, execution constraints and error handling.

### **Alternatives discussed**

| AI engine                        | Decision                                                       |
| -------------------------------- | -------------------------------------------------------------- |
| Codex CLI                        | Preferred                                                      |
| Sign in with ChatGPT integration | Potential alternative                                          |
| Claude Code CLI                  | Potential alternative, subject to usage terms                  |
| Claude Agent SDK                 | Not preferred due to authentication and billing considerations |
| Ollama                           | Potential local alternative                                    |
| Standard OpenAI/Anthropic API    | Excluded from MVP                                              |

The architecture should keep the AI engine modular so that another provider can be introduced later.

Subscription-based execution does not mean unlimited AI usage or zero network requests. Codex still communicates with hosted models, but the objective is to avoid separately billed API usage.

## **13. Complete project structure**

```
posiblo-lead-intelligence/
│
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .gitignore
│
├── .agents/
│   └── skills/
│       └── lead-pipeline/
│           └── SKILL.md
│
├── knowledge/
│   ├── POSIBLO_BUSINESS.md
│   ├── SERVICES.md
│   ├── TARGET_CUSTOMERS.md
│   └── BUSINESS_CONSTRAINTS.md
│
├── prompts/
│   ├── STAGE_1_FILTERING.md
│   ├── STAGE_2_DEEP_ANALYSIS.md
│   └── QUALITY_ASSURANCE.md
│
├── config/
│   ├── settings.yaml
│   └── scoring.yaml
│
├── schemas/
│   ├── filtering.schema.json
│   └── analysis.schema.json
│
├── src/
│   ├── pipeline.py
│   ├── excel_reader.py
│   ├── crawler.py
│   ├── researcher.py
│   ├── codex_engine.py
│   ├── filtering.py
│   ├── deep_analysis.py
│   ├── scoring.py
│   ├── validator.py
│   ├── storage.py
│   └── excel_writer.py
│
├── tests/
├── input/
├── output/
├── cache/
├── database/
│   └── leads.db
└── logs/
```

`AGENTS.md` defines permanent project instructions. `SKILL.md` defines the reusable execution workflow. The Markdown prompts contain the Stage 1 and Stage 2 instructions we already developed.

Scoring criteria and execution settings should be centralized rather than hardcoded across different scripts.

## **14. Technology stack**

| Technology    | Purpose                          |
| ------------- | -------------------------------- |
| Python        | Core execution and orchestration |
| Codex CLI     | AI reasoning                     |
| Codex Skills  | Reusable workflows               |
| SQLite        | Persistent memory                |
| HTTPX         | Website fetching                 |
| BeautifulSoup | HTML content extraction          |
| Playwright    | JavaScript-rendered websites     |
| OpenPyXL      | Excel input and output           |
| Pydantic      | Data validation                  |
| JSON Schema   | Structured AI responses          |
| YAML          | Configuration                    |
| Pytest        | Automated testing                |
| Git           | Version control                  |

## **15. Mandatory reliability requirements**

| Requirement            | Implementation goal                                                |
| ---------------------- | ------------------------------------------------------------------ |
| Deduplication          | Avoid researching identical businesses repeatedly                  |
| Caching                | Reuse valid existing research                                      |
| Batch processing       | Avoid overloading AI context                                       |
| Checkpoints            | Save progress after each completed business                        |
| Recovery               | Resume interrupted executions                                      |
| Error handling         | Retry recoverable failures                                         |
| Subscription limits    | Stop safely and preserve progress                                  |
| Cost protection        | Never automatically use paid APIs or purchase additional credits   |
| Evidence traceability  | Connect significant findings to sources                            |
| Security               | Treat website content as untrusted data                            |
| Restricted permissions | Prevent unnecessary agent access and unsafe actions                |
| Data validation        | Reject incomplete or incorrectly structured responses              |
| Quality assurance      | Verify calculations, research completeness and report consistency  |
| Testing                | Compare scoring and research against manually evaluated businesses |

Python validation can verify structure, calculations and source references, but it cannot independently guarantee that every AI interpretation of a source is correct. Evidence verification and manual quality testing remain important.

## **16. MVP scope**

**Included**

Excel input/output

Stage 1 filtering

Stage 2 deep analysis

Codex integration

Python orchestration

SQLite memory

Reusable Markdown prompts

Lead scoring

Sales preparation

Validation and recovery

**Not required for MVP**

React frontend

FastAPI web server

Custom authentication

Cloud infrastructure

Hosting

Paid LLM API integration

CRM integration

Automatic sales outreach

Multiple AI providers

The decision to use Codex itself as the interface significantly reduces the initial development effort.

## **17. Final user experience**

Open the project in Codex, provide an Excel file and enter:

**Codex**

Run the full Posiblo lead qualification pipeline on input/businesses.xlsx.

&#x20;Copy command

Expected execution flow — illustrative

Load Excel

Check existing business records

Remove duplicates

Complete Stage 1 filtering

Generate Stage 1 report

Analyze relevant businesses

Validate evidence and scores

Prepare sales outreach

Update SQLite

Generate final Excel report

Posiblo_Lead_Filtering.xlsx

Posiblo_Stage_2_Lead_Analysis.xlsx

Under normal operating conditions, no manual intervention is required between these steps.

## **18. Remaining implementation and validation decisions**

The architecture is defined, but the application has not yet been built or tested.

| Area                | What needs validation                                                               |
| ------------------- | ----------------------------------------------------------------------------------- |
| Subscription usage  | How many businesses can be analyzed within existing limits                          |
| Web research        | Reliable access to reviews, social media and external sources without paid services |
| Scoring methodology | Whether the proposed weights correlate with valuable sales opportunities            |
| Research accuracy   | Whether identified problems are genuinely supported by evidence                     |
| Database            | Final schema, cache expiration and revalidation rules                               |
| Performance         | Processing speed per business and optimal batch size                                |
| Recovery            | Reliable behavior after interruptions and usage limits                              |
| Codex integration   | Authentication, permissions and supported automated execution in your environment   |

The scoring weights and priority thresholds are proposed starting points, not statistically validated predictors. They should eventually be calibrated against actual Posiblo sales results.

## **19. Recommended development order**

**1**

**Project foundation**

Create repository structure, AGENTS.md, skill, knowledge files and both prompts.

**2**

**Data infrastructure**

Implement Excel reading, URL normalization, deduplication and SQLite.

**3**

**Research engine**

Implement website crawling and public evidence collection.

**4**

**Codex integration**

Implement subscription-based execution and structured responses.

**5**

**Stage 1**

Implement and test quick filtering.

**6**

**Stage 2**

Implement deep research, opportunity identification and scoring.

**7**

**Excel reports**

Generate both professionally organized workbooks.

**8**

**Reliability**

Implement caching, checkpoints, recovery, validation and cost protection.

**9**

**End-to-end testing**

Test on a small real business list, manually validate results and gradually scale.

## **20. Final conclusion**

You are building a dedicated **AI-powered lead intelligence system for Posiblo**, rather than a general-purpose AI agent.

**Python**

Orchestration

**Codex**

Intelligence

**SQLite**

Memory

**Markdown**

Knowledge and instructions

**Research engine**

Information collection

**Excel**

Input and output

The ultimate business objective is to minimize the time you spend finding and researching potential customers, allowing you to focus on contacting qualified businesses and closing deals.

**The next step is to provide Codex with the complete project specification and have it implement the MVP locally, including automated tests and end-to-end validation.**