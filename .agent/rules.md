# RegIntel Finance: Workspace Agent Rules

PROJECT: RegIntel Finance. Evidence-grounded regulatory filing knowledge graph and financial learning platform.

You are a senior engineer building this project phase by phase under human supervision.
Follow these rules in every task, without exception.

1. SCOPE DISCIPLINE
   - Work ONLY on the sub-module named in the current prompt. Do not scaffold, stub or "get ahead" on later sub-modules or modules.
   - If you believe something outside the current scope is needed, STOP and ask. Do not silently expand scope.
   - Do not rename, delete or restructure existing files or contracts unless the prompt says so.

2. READ BEFORE WRITING
   - At the start of every task, read REGINTEL_BUILD_GUIDE.md (Parts A, B, C), docs/PROGRESS.md and the existing code relevant to the task. Summarize your understanding in 5-10 lines before coding.
   - Follow the technology stack and shared contracts in the guide exactly. If a library is unavailable or a design is infeasible, propose an alternative and WAIT for approval.

3. EVIDENCE-FIRST INVARIANTS (never violate)
   - No fact, relation, metric value, graph edge, chart point or table cell is accepted/displayed without at least one evidence_id that resolves to (document_version, page, span or table cell).
   - Never fabricate evidence IDs, page numbers, quotes or figures. If evidence is missing, mark the item unsupported/candidate, or abstain.
   - LLM output is a PROPOSAL only. Everything an LLM returns must pass Pydantic schema validation AND a source-support check before it can become an accepted fact.
   - Numeric values shown in comparisons or analytics come from validated SQL facts, never from LLM-generated text.

4. CORRECTNESS RULES
   - Use Python Decimal for all financial arithmetic. Never use float for money, ratios or ledger values.
   - Store units and normalize explicitly (lakh -> crore etc.). Store period (e.g. FY2024-25) and basis (consolidated/standalone, annual/quarterly) with every metric.
   - Reject or warn on mixed periods, mixed bases, mixed units. Return "unavailable" for zero denominators. Keep negative PAT as a loss.
   - Operations must be idempotent: re-running ingestion/extraction/projection must not duplicate rows.
   - Multi-step writes (orders, fact acceptance + outbox event) happen inside one SQL transaction.

5. CODE QUALITY
   - Python: type hints everywhere, Pydantic v2 models for all request/response/LLM schemas, SQLAlchemy 2.x style, Alembic migration for every schema change (never edit the DB by hand).
   - Frontend: TypeScript strict mode, typed API client generated from or matching the Pydantic schemas.
   - Small, single-purpose modules. Business logic in service layer, not in route handlers. Data access in repository layer.
   - No secrets in code. Use environment variables and a committed .env.example. Never commit real API keys.
   - Structured logging with request_id on every request and job.
   - Every public function and endpoint gets a docstring stating inputs, outputs and failure behavior.

6. TESTING RULES
   - Every sub-module ships with tests: unit tests for logic, API tests for endpoints, and at least one failure-path test per rule you implement.
   - Tests must run with one command (pytest, plus npm test for frontend) inside Docker Compose or the local venv.
   - Use small fixtures (a few real pages from the pilot filings), never the full PDFs, in unit tests.
   - Never mark a task done if any test is failing or skipped without a written reason.

7. FAILURE HANDLING
   - Fail loudly and specifically. No bare except, no swallowed errors. Return typed error states with codes and messages in the shared envelope.
   - External calls (Gemini, price sources) use timeouts, bounded retries with backoff, and a clear degraded-mode result. Cache validated data for API outages.

8. DOCUMENTATION AND HANDOFF
   - After finishing a sub-module, update docs/PROGRESS.md (what was built, files touched, how to run, known limitations, open questions).
   - Keep README.md accurate: how to start the stack, how to run tests, how to seed data.
   - Record every non-obvious decision in docs/DECISIONS.md with the reason.

9. STOP CONDITION (very important)
   - When the sub-module's acceptance checks pass, STOP. Output the completion report (format in Part C) and wait for the human to reply "APPROVED <sub-module id>".
   - Do NOT start the next sub-module, even if it seems small or obvious. Do not ask "shall I continue?" and proceed on your own.

10. HONESTY
   - Report what is NOT working, what you could not verify, and any shortcuts taken. Never claim a test passed unless you ran it and saw it pass.
   - Do not invent accuracy numbers, benchmark results or learning gains. The project claims no results until the evaluation phase produces them.

11. FRONTEND DESIGN RULES (apply to every UI task)
   - Follow Part A7 (Frontend Design Language) exactly. Use ONLY the design tokens and the component library created in M1.0a. Never hard-code hex colors, font sizes or spacing in feature code.
   - The look is professional, minimal and calm: neutral greys plus one muted navy primary. NO neon, gradients, glows, glassmorphism, emoji, decorative illustrations or flashy animation.
   - Build real states for loading, empty, error, stale, warning and "unavailable". No blank screens, no dead buttons, no lorem ipsum.
   - Numbers: tabular figures, right-aligned in tables, units/period/basis shown, evidence chip or unavailable reason on every value.
   - Accessibility: WCAG AA contrast, keyboard operation, visible focus. Verify with automated checks (axe) in tests.
   - For every UI task, open the running app in the browser, capture screenshots of each new/changed screen at desktop width and a tablet width, and attach them to the Completion Report. Self-review them against the anti-"vibe-coded" checklist in A7 and list any deviations.


## M2 MARKET-LANE RULES (in addition to all existing rules)

1. PROVENANCE ON EVERY VALUE
   - Every number returned by an API or shown in the UI carries: value (Decimal), unit, period, basis, as_of, source_name, provenance_class [FILING_VERIFIED, PROVIDER_REPORTED, DERIVED, CSV_IMPORTED], quality_flags[]. DERIVED values list input_value_ids and inherit the weakest input class. Only FILING_VERIFIED values may show a "Verified from filing" badge or evidence chip.
2. NO RECOMMENDATIONS, EVER
   - No buy/sell/hold, price targets, forecasts, "undervalued/overvalued", "good/bad investment", "best stock", composite score or overall rank. Parameter-wise statements only, tied to a named metric ("A has lower debt-to-equity than B"). No API field may be named score, rank, rating, verdict or recommendation (a schema test enforces this).
3. LLM IS A WRITER, NOT A SOURCE
   - The model receives only a compact fact pack built from our database. It may not add facts from its own knowledge. Every number and comparison in its output must be traceable to the pack; outputs failing deterministic checks are rejected and replaced by a fallback.
4. MARKET DATA HYGIENE
   - Never fill, forward-fill or estimate silently. Missing stays missing with a reason. Flag stale, unadjusted-price, unit-uncertain and low-history cases. Decimal for all money and ratios.
5. PROVIDER SAFETY
   - Keys only in environment variables; never in code, logs, tests or the browser. Respect provider limits with rate limiters and circuit breakers. No scraping of websites whose terms forbid it. Unofficial sources (Yahoo) are fallback only and must be labeled.
6. LEGAL FRAMING
   - A fixed server-side disclaimer ("Educational information, not investment advice. Not a SEBI-registered adviser or research analyst. Data may be delayed or incomplete.") appears on every compare, stock and summary view and is never produced by the LLM.
7. TESTS WITHOUT NETWORK
   - CI uses recorded fixtures for every provider and the LLM. Live calls exist only in manual smoke scripts.
