# Implementation status and validation

## PR #54 review fixes — 2026-12-14

The worker checks consent before and after planning, rejects plans without required tools or chat, bounds order text with matching links and isolates invalid answers. Submissions lock the account before checking keys and quota. Explicit sources anchor their own five-minute window. Oversized selections need clarification. The launcher forwards all four settings. Common dotted numbers are masked. The panel keeps ambiguous submissions and loads recovered drafts.

Windows, isolated PostgreSQL 17.9, synthetic data. First backend run 1,348 passed, 14 skipped, two failures. After correcting the oversized-answer fixture, all 148 assistant and product-mode tests passed, including concurrent submissions. The loopback vendor test passed separately with NO_PROXY for localhost. No second full local run. Web 254 passed, API type check, formatting, typecheck and build passed with the existing bundle warning. Ruff, contract export check and baseline passed. No paid model or phone acceptance.

## Bounded merchant assistant, batch 5: reviewed model planner and composer — 2026-11-30

Added the model-backed planner and composer (`assistant_model.py`, versioned prompts in `assistant_prompts/`). They are used only when `GIGMATE_ASSISTANT_ENGINE=model` and every existing reviewed model gate is open (live, live origin, vendor/model, key, endpoint config, both operator prices, budget); otherwise the offline rules answer and `GET /api/v1/assistant/capabilities` gives `model_unavailable_reason`. With the model, capabilities report the vendor and `sends_customer_text: true`, which switches the batch 4 disclosure. Each call runs in a child process with a 20-second total deadline, no retry, and the extraction seam's endpoint, credential, cost and HTTP code; at most two calls per turn. Inputs follow owner decision O2: the planner gets no customer text; the composer gets the bounded consented messages with phones and emails masked, the selected order's summary/status/open items and server-computed free windows. The server still validates and binds everything and now also rejects drafts with links the merchant did not dictate. Refusal, budget overrun or malformed output → `failed` `ASSISTANT_MODEL_REFUSED`; deadline → `unknown`, never retried. Traces keep only stage, prompt version, model, request ID, latency, tokens, cost and note. The lease became 90 seconds. `.env.example` documents `GIGMATE_ASSISTANT_ENGINE`. See [batch 5 in the design](assistant.md#implemented-versus-target).

Evidence: new `test_assistant_model.py` (27 cases, no network): rules unless selected; each missing gate reported and the rules used (live gate, live origin, partial and missing prices, key, unknown vendor); vendor disclosure when all gates are open; planner input without customer text; masked composer input; trace without content; refusal and child deadline (unknown, one call, no retry); the child process exercised in-process against a fake HTTP client: one bounded JSON request, no retry after a vendor error, refusal before spending when a gate is closed or the budget is zero, malformed response and post-call budget overrun; and the nine-case injection set `contracts/evaluation/assistant_injection.json` (including a model draft claiming confirmation stored unsent). Full backend on a disposable PostgreSQL 17.9 container: **1337 passed / 14 skipped / 0 failed** (the malformed-response case was added afterwards and passes on SQLite). Frontend **250 passed**; format, API type check and build pass; Ruff, contract export and baseline pass. No paid model call, real vendor or WhatsApp was used: real-vendor quality and real-phone acceptance need the owner's key and consent.

## Bounded merchant assistant, batch 4: assistant panel and disclosure — 2026-11-25

Added the assistant panel (`AssistantPanel.tsx`, `assistant-api.ts`) on the Today page (below "Needs you") and at the bottom of the Customer chats order side panel. In a chat it sends the selected chat with its context version read fresh at ask time, the selected order (exposed by `ConversationBusiness` through `onOrderChange`) and the customer messages ticked as sources. Draft answers offer **Put in composer (does not send)**: one consume, then the existing composer receives the text as `agent_assisted`; the usual sending permission, review and approval still apply. New backend route `GET /api/v1/assistant/capabilities` (`AssistantCapabilities`) drives a disclosure shown before asking; it currently reports the offline rule engine and that no chat content is sent to a model vendor. A question keeps one `Idempotency-Key`; an unknown submission offers **Check last question**, resending the identical body and key so the server returns the original turn. An unknown draft consumption is never repeated; **Check draft status** only reads. Questions and answers render as text and are never translated; 45 new labels have English and Cantonese translations. Leaving the page starts a new thread.

Browser QA against the real backend (local SQLite in replay mode with the synthetic seed, a loop running the assistant worker, built UI behind a loopback proxy; no WhatsApp, model or send): the Today panel showed the rules-only disclosure; "下周二下午有空吗？要两小时" answered 12/01 13:30–18:00; "我现在有哪些订单？" listed the two seeded open orders and "Open related order 1" opened the order; a reply request without a chat asked to select one; English UI and question answered "Thu 12/03 09:00–12:00"; no horizontal overflow at 375 px; no console errors. QA moved the panel below "Needs you" so it does not displace the main card. The chat-side panel needs a WhatsApp connection and was verified by component tests only.

Evidence: new `assistant-panel.test.mjs` (12 cases: disclosure for rules/model/off, posting with key and threading, chat context with fresh version/order/sources, unknown submission re-checked with the same key and body, single consume into the composer, consumed/revoked/expired drafts without adoption, unknown consume read-only check, superseded/unknown/failed messages, order links and untranslated text, expired session, unmount stops polling); full frontend **250 passed**; format, API type check and build pass. `app.test.mjs` registers the two new modules. Backend: capabilities test added. Full backend on a disposable PostgreSQL 17.9 container: **1311 passed / 14 skipped / 0 failed**; Ruff, contract export and baseline pass.

## Bounded merchant assistant, batch 3: reply and polish drafts — 2026-11-25

Reply and polish turns now produce assistant drafts. After the read-only tools, a second phase outside any database transaction asks a composer for an `AssistantComposition` 1.0.0; the server rejects a different kind or citations outside the merchant's selection or the bounded context, re-checks the lease and selection, and stores the draft. Drafts live in their own table (additive migration `0026_assistant_drafts`) because a reply may concern a chat with no order; they mirror agent-draft rules: validity computed on read (new/edited/revoked message, changed order, revoked consent or a no-longer-current cited revision → `revoked` with `revoke_reason`), 24-hour expiry (`GIGMATE_ASSISTANT_DRAFT_TTL_MINUTES`), consume once, merchant revoke, text scrubbed after 30 days. New routes: `GET /api/v1/assistant/drafts/{id}`, `POST …/consume`, `POST …/revoke`. `agent_drafts` is unchanged. ADR 0011 decision 3 now names the separate table.

The offline `RuleComposer` never invents content: it wraps only text the merchant dictated (quoted, after a colon, or after 说/話/say/tell them, not "客户说的") with a greeting and closing in the question's language; without dictation the answer asks what to say, and without a consented customer message it declines. Polish requires a selected chat. A model composer arrives in batch 5 through the same interface.

Evidence: new `test_assistant_drafts.py` (29 cases) plus the earlier assistant suites: **100 passed** on SQLite. Cases cover dictation parsing, bound unsent drafts, latest-message citation, no draft without consented messages, polish, English/Traditional output, four read-time revocation reasons with consume refused, consume-once and revoke rules, expiry, account scoping and CSRF, composer timeout/invalid/kind/extra-field failures storing nothing, unverified claims carried through, supersession and lost lease during composition, scrubbing and log redaction. Alembic upgrade/check/downgrade/re-upgrade pass on SQLite and PostgreSQL with single head `0026_assistant_drafts`. Full backend on a disposable PostgreSQL 17.9 container: **1310 passed / 14 skipped / 0 failed**. Frontend **238 passed**, format, regenerated API type check and build pass; Ruff, contract export and baseline pass. Before commit the tests also caught a missing space in English drafts ("works.Thanks!"), now fixed.

## Bounded merchant assistant, batch 2: date-range availability and order answers — 2026-11-24

Added `scheduling.free_windows`: deterministic free windows per local day over a date range (working days/hours minus breaks, minus confirmed appointments padded by the buffer, starting at now plus the preparation lead), optionally morning/afternoon/evening. The `find_free_slots` tool returns these windows; `AssistantPlan` 1.0.0 gained optional `part_of_day` (unreleased schema, regenerated). The offline rule planner now reads this/next week, weekends, specific weekdays (including 下周二 and next Tuesday), today/tomorrow/the day after, durations such as 一个半小时, 两小时, 45 分钟, 半個鐘 and 2 hours, and parts of the day; without a stated duration it uses the selected order's appointment length or the merchant's default. Order questions filter by status; "this order" reports only the selected order's status, version and open key items or pending details; without a selection the answer states how many open orders the chosen chat has. Availability answers that mention the customer say these are the merchant's own free times. See [batch 2 in the design](assistant.md#implemented-versus-target).

Three defects found by the new tests were fixed before commit: 一个半小时 was read as 30 minutes; a bare 回复 in "等客户回复的订单" was treated as a reply request (reply detection now needs explicit phrases such as 帮我回 or 回复这条); and the order detail listed empty optional fields as "still to confirm" (only key items, or fields with pending proposals, are now listed).

Evidence: new `test_assistant_answers.py` (22 cases, fixed clock) plus the batch 0–1 assistant suites: **71 passed** on SQLite. Full backend on a disposable PostgreSQL 17.9 container: **1281 passed / 14 skipped / 0 failed**. Ruff, contract export, generated API type check and baseline pass. No model, WhatsApp or network call; no OpenAPI or migration change in this batch.

## Bounded merchant assistant, batch 1: durable turns, read-only tools, offline planner — 2026-11-24

Implemented the assistant's backend skeleton under [ADR 0011](adr/0011-bounded-merchant-assistant.md); see [behaviour and limits](assistant.md#batch-1-behaviour). Additive migration `0025_assistant` adds `assistant_threads` and `assistant_turns`. New routes: `POST /api/v1/assistant/turns` (session, CSRF, `Idempotency-Key`, 202), `GET /api/v1/assistant/turns/{id}`, `GET /api/v1/assistant/threads/{id}/turns`. Submission re-checks ownership, consent, context/order versions, the order–chat link and that selected messages are current consented revisions; a per-account 24-hour cap (`GIGMATE_ASSISTANT_DAILY_TURNS`, default 200) and an off switch (`GIGMATE_ASSISTANT_ENABLED`, default on) apply. The worker claims turns with a 60-second lease (`SKIP LOCKED` on PostgreSQL), plans outside the transaction, re-resolves the selection, runs only allowlisted read-only tools (`assistant_tools.py`) and writes the answer only while holding the lease. Changed selections supersede; expired leases and interrupted planner calls become `unknown` with no retry. Worker maintenance scrubs question/answer text after 30 days. `message_context.bounded_incoming` reads at most five minutes, eight messages and 8000 bytes of consented incoming text with internal IDs only.

The batch 1 planner is offline and keyword-based (`engine: "rules"`): availability (with simple week/day and duration parsing), order status, reply/polish (answered `unsupported` until batch 3 rather than inventing text), clarification when a needed chat or order is not selected, and refusal otherwise. Answers are rendered by the server in the question's language. `AssistantTurnView.question` became nullable and gained `scrubbed_at` for retention. OpenAPI and generated frontend types were regenerated; no UI yet.

Evidence: new `test_assistant_turns.py` (26 cases) plus updated `test_assistant_contracts.py`: **49 passed** on SQLite and, with the migration suite, **70 passed** on a disposable PostgreSQL 17.9 container. Cases cover idempotency, cross-account 404s, stale/unlinked/unconsented selections, supersession, expired-lease unknown without retry, planner failure codes, lost leases, a second worker not picking up a running turn, selection-required clarification, bounded context, no business-data writes, cap and off switch, account-scoped threads, CSRF/key requirements, retention and log redaction. Alembic upgrade/check/downgrade/re-upgrade pass on SQLite and PostgreSQL with single head `0025_assistant`. Full backend on that PostgreSQL container: **1259 passed / 14 skipped / 0 failed** (the 14 skips are platform-only cases such as Linux-only PDF isolation). Frontend **238 passed**, format, API type check and build pass. Ruff, contract export and baseline pass.

## Bounded merchant assistant, batch 0: ADR, contracts and threat model — 2026-11-24

Added [ADR 0011](adr/0011-bounded-merchant-assistant.md) for a merchant-facing assistant ("which days am I free next week?", "reply to this message for me") that stays inside the existing rules: the model only plans read-only tool calls and composes drafts; there is no write, confirm, approve or send tool, and every output has `execution_authority: false`. It amends, without removing, the `agent_drafts.py` "no free-form Q&A" boundary. [Design and threat model](assistant.md) covers intents, the tool allowlist with server checks, the turn flow, ten threats with mitigations and the batch 1–5 plan.

Added source models `AssistantContext`, `AssistantTurnCommand`, `AssistantCitation`, `AssistantAnswer` and `AssistantTurnView` in `contracts.py`, and independently versioned AI DTOs `AssistantPlan`/`AssistantComposition` 1.0.0 in `assistant_plan.py`, with generated `contracts/ai/assistant-plan.schema.json` and `assistant-composition.schema.json`. Tools address only the merchant's selection (`target: "selected"`), never model-supplied IDs; each intent has its own tool subset; reply drafts must cite customer message revisions. Seven synthetic fixtures (four valid, three invalid: execution authority, a send tool, a recipient/approval field) are in the manifest. No route, table, migration, worker job, model call or UI was added; OpenAPI and generated frontend types are unchanged.

Owner decisions accepted 2026-11-24 and recorded in the ADR: O1 version 1 covers availability, order status, reply draft and polish, with no open chat; O2 only the bounded consented context of the selected chat, the merchant's question and tool results may reach the vendor, with phone numbers/chat IDs replaced by opaque handles and disclosure before enabling.

Evidence: new `test_assistant_contracts.py` **23 passed**, including cross-validation of every assistant fixture against the source models and a check that no assistant route exists. Full backend on SQLite: **1216 passed / 31 skipped / 0 failed** (an earlier run was interrupted externally at about 10% with exit code 120 and no test failure; the rerun completed). Ruff check/format, `export_contracts.py --check` and `check_baseline.py` (102 Markdown files, 1047 links, 6 schemas, 18 valid / 11 rejected fixtures) pass. PostgreSQL was not run because Docker Desktop was not running; this batch adds no database code. JSON Schema cannot express the intent-to-tool rules; the source-model validators are authoritative and tested.

## PR #39 customer chats: main `80350b7` integration and Kyrie review fix — 2026-11-13

Merged main `80350b7` (#45–#52) into `andy/customer-conversations`. Conflicts in App navigation/state, guided tour, navigation icons, order creation, translations, test list and both progress records were resolved by keeping both sides: main's Today home page (now the landing page), theme toggle, new-request suggestion banner and secondary WhatsApp connection entry remain; customer chats stay in the primary navigation, and chat-selected source hints and main's suggestion prefill both reach order creation.

Kyrie's [review](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/39#pullrequestreview-5877745450) (P2): `WahaSend` re-initialised the reply origin to `manual` whenever a chat was re-entered, so an adopted AI reply came back labelled manual and its next send draft carried the wrong origin. The scope reset now restores the saved `initialMode` together with `initialText`. New regression: adopt the AI draft → switch chat → write manual text → return → save draft in both chats; asserts text, origin select and draft requests (`agent_assisted` for the adopted chat, `manual` for the hand-written one) and a single consume.

Integration defect found while re-running the suite: the chat workspace and main's sibling Today page both used `key={account_id}`. Duplicate sibling keys made React keep extra hidden `CustomerConversations` instances (four after one Today→business→chat hop in the test DOM) with their own polling. The workspace now has its own key; the source-navigation test starts from the Today page and asserts exactly one chat workspace.

Evidence (Windows, Python 3.12.10, Node 24.15.0, isolated worktree): frontend **238 passed / 0 failed** (32 conversation cases), Prettier, generated API type check, TypeScript/Vite build pass; bundle advisory 746.51 kB / 237.00 kB gzip. Ruff check/format, `export_contracts.py --check` and `check_baseline.py` pass. Isolated disposable PostgreSQL 17.9 container: full backend **1207 passed / 14 skipped / 0 failed** (12 skips are Linux-only PDF-isolation cases on this Windows host); Alembic `upgrade head` reaches single head `0024_context_clarification` and `alembic check` detects no drift. Supplementary SQLite run: **1190 passed / 31 skipped / 0 failed** (not row-lock evidence). No backend, contract or migration file differs from main, so the backend runs re-verify main's backend on the merged tree. Browser QA used a disposable loopback synthetic service (no WAHA, database, model or send): adopt AI suggestion → switch → return kept `agent_assisted`, saved draft requests carried `agent_assisted`/`manual` per chat, one consume, Today↔business hops kept a single chat workspace, source navigation highlighted the revision; console errors were only the fixture's intentional 409s. The adopt confirmation dialog was accepted by a test stub in that browser. Real phone, real chat, model and send acceptance remain pending; Draft status and independent review remain.

Follow-up 2026-11-15: after Kyrie's approval of `5e8ecdb`, merged main `d45fc81` (#53, Ubuntu runner pin; workflows and progress records only, no application change). The only conflicts were these two progress records; both sections are kept. CI on the merged head is the integration check Kyrie asked for.

## CI Linux runner pinned to Ubuntu 24.04 — 2026-11-13

GitHub moved `ubuntu-latest` to Ubuntu 26.04 from 2026-10-19, and `actions/setup-python@v5` has no Python 3.12.10 x64 build for that image, so every Linux job (`backend`, `frontend (ubuntu-latest)`, `pdf-isolation`, `desktop-safety`) failed at Python setup while macOS/Windows passed. All `ubuntu-latest` runner labels in `skeleton.yml`, `baseline.yml` and `desktop-release.yml` (direct `runs-on` and matrix entries) are now `ubuntu-24.04`; the pinned Python 3.12.10 and Node 24.15.0 are unchanged. No application code, dependency or contract changed. Linux job names now read `ubuntu-24.04`; existing `runner.os == 'Linux'` conditions are unaffected. Moving to a newer Ubuntu image requires a Python version available for it and is a separate decision.

Verification: `python scripts/check_baseline.py` passed locally; GitHub Actions results for this change are recorded in the pull request.

## Mainline context and source-bound clarification — 2026-10-25

Ported bounded recent incoming revisions (five minutes, eight messages, 8000 UTF-8 bytes), exact supplied source binding and AI clarification semantics into ordinary merchant-authorized conversations. The existing reviewed provider decides known/missing/ambiguous/deferred date/start/end/duration/address, question order and tone. Server-side coverage/provenance checks render bounded customer wording; invalid assessments retain the existing template/manual path. A full interval remains necessary for calendar writes; no model or send gate is enabled by this feature.

Added mainline migration `0024_context_clarification` from `0023_agent_drafts`: nullable proposal metadata plus an internal consent context boundary. Existing business rows are retained; old conversations conservatively start at their existing context version. Reauthorization never silently reopens earlier text to model context. Private finals migrations remain unchanged and require an explicitly designed migration-history reconciliation before moving that installation to main; this PR is not deployed onto the finals database.

Removed finals enrollment/model permits, named-contact handling, seeded scenarios, audience replies and reset paths from this port. Tests use ordinary authorized synthetic chats. [Behavior and boundaries](ai-clarification.md) document the feature; actual verification is recorded after checks complete. Previous finals vendor results are not claimed as fresh mainline acceptance or independent accuracy evidence.

Verification: the isolated PostgreSQL 17.9 full run passed **1219**, skipped **1**, and exposed one legacy migration fixture failure: it seeded a 0009 database using today's ORM. Replaced that fixture with reflected historical tables; **all 22 migration tests then passed** on PostgreSQL, including the new upgrade/check/downgrade/re-upgrade/data-preservation case. Application code was unchanged after the full run; the entire backend suite was not repeated after this fixture-only fix. Final frontend **199 passed**, type checking and Vite build passed; Ruff check/format, contract/API generation consistency and baseline passed. Local SQLite checks are supplementary, not PostgreSQL locking evidence. No production database, real model call or WhatsApp send was used; the finals deployment remains unchanged. Existing bundle-size/deprecation warnings remain.

## Per-message assignment, partial extraction, stale proposals after re-authorization — 2026-10-18 (batch 2)

Extraction: every open order's summary and version is sent to the model, which decides per message whether it changes one of them or is a new request; a new request is recognised even when orders exist. The server re-checks the chosen order's own version and discards the result if any offered order moved during the call. An invalid field, a field without a source, or a date without a reliable time basis is dropped and turned into a question while the remaining fields are proposed; only a message with nothing usable left goes to review, keeping the previous stable refusal codes. Foreign orders, stale versions and wrong conversations still refuse the whole message. Prompt 1.4.0 writes free text in `output_language` (default `zh-Hans`, configurable with `GIGMATE_OUTPUT_LANGUAGE`) without stray English and runs a seven-point self-check. Contracts are unchanged: one message still maps to one order or one new suggestion.

Authorization: revoking or re-granting a chat now also moves that chat's `proposed` changes to `needs_review` and cancels unsent drafts, so the page no longer offers to confirm them.

Web: review and business management show the contact's phone number (`@c.us`) instead of a short conversation id, with text labels for groups and contacts without a shared number; review items and conversation messages are ordered by time with Hong Kong timestamps; a failed contact lookup does not block the page. The help page no longer links to the team's GitHub progress or shows issue numbers.

Also in this batch: AI free text now follows the language of the customer's message (the server detects Simplified/Traditional/English by character; code-mixed counts as Chinese; `GIGMATE_OUTPUT_LANGUAGE` is the fallback), prompt 1.4.1. New `POST /new-order-suggestions/{proposal_id}/dismiss` lets the merchant discard an AI order suggestion, reusing the "not business" decision's receipt and version check; the new-order page can discard its draft, shows field names instead of keys and the contact number in the chat picker. A first sign-in starts an interactive walkthrough that highlights the real controls and waits for the user's own clicks; it can be skipped and replayed from the help page, and "seen" is stored per account in the browser.

Batch 3 (same day): a new message no longer supersedes every open proposal. On arrival old proposals are only temporarily unconfirmable; after the worker has read the message the AI's judgement decides (`gigmate/pending.py`): a change to order A's field F supersedes only A/F (including a field the AI tried but failed to read); a message the AI marks unrelated to any order (thanks, OK, emoji) or a different new job keeps the others and moves them to the new context version, confirmable; ambiguity, failure or no analysis supersedes all, as before. Only proposals from the immediately preceding message can be carried; an unanalysed message in between supersedes older ones. A revocation supersedes only proposals quoting that message; an edit waits for re-reading. When one message changes order A and also asks for a separate new job, A's change is proposed as usual and the second job is stored as a new-order suggestion with the question "The customer also mentioned X — open a separate order?"; the workspace shows a banner that opens order creation prefilled with summary, address, time and sources. Prompt 1.5.0 adds `relevance` and `also_new_work_order` outside the ChangeProposal contract. The incomplete-time question is localized.

Verification: backend 1115 passed, 17 skipped (SQLite, Python 3.13; PostgreSQL suite not run); ruff, contract export check and baseline check passed; frontend 185 tests, format, API types and build passed. Not verified against a real model or a real WhatsApp account.


## Single user deployment and partial-time recovery — 2026-10-18

The default runtime is now `product`. Health/login report the actual mode,
and product mode rejects fixture replay/custom replay and legacy replay status
with 404. `scripts/start_product.py` builds the compiled web UI, backend and
worker together, uses the existing owned WAHA/PostgreSQL installation, and
checks both product health and exact implemented OpenAPI before reporting ready
at http://127.0.0.1:18780. No fictional account/order/chat is seeded by this
startup. New installations use a configured private password or an initially
generated private random login; existing accounts are never reset. Model keys
are copied via stdin into a backend-only read-only file volume, not Compose
environment values, process arguments, frontend assets or Git.

A model's schedule can legally be a scalar `FieldValue` (for example, a
start timestamp with no end). The old conflict-draft path called `.get()` on
that string, rolling back the entire proposal including a valid address.
Synthetic reproduction confirms this failure. Worker promotion now keeps such
time evidence as `needs_review`, persists the other changes and model trace,
and never invents an end time/calendar interval. Draft generation independently
tolerates partial values. The frontend explains why time needs review in all
three UI languages. Prompt 1.3.1 documents complete intervals, missing duration
and valid customer-confirmation values. Error logs add exception class and code
location without exception messages or customer content.

On the existing local installation, one explicitly requested manual analysis
used a new request identifier and reproduced the same string-valued schedule.
Its saved result was promoted after source/context/order/consent checks. The
original request fence and an explicit original-unknown diagnostic remain,
alongside the new trace/audit; no automatic model retry, field confirmation,
calendar mutation or message send was performed. Actual authenticated HTTP
checks through the compiled frontend confirm product mode, model availability,
an address proposal, a time needing review and a 404 replay response.

The two obsolete local replay deployments were checked to contain no WAHA
connections/messages and then removed with their fictional database volumes and
networks, as requested. Only the real installation remains running. Python
`.venv` is a dependency directory, not a fictional business environment.

Verification: clean source snapshot (no ignored private files) in Linux against
isolated PostgreSQL schemas: **1105 passed / 1 skipped**; frontend **179 passed**;
Ruff check/format, generated contracts/API type check and compiled production
frontend/backend startup pass. Native focused checks passed as well. This is
one local installation, not new Windows installer, fresh-device, commercial
deployment or broad vendor-quality acceptance. The desktop installer remains
separate work; no binary has been published by this correction.

Integrated latest main `f47e740` (PR37 UI label/count fixes) before the final
frontend check and rebuilt the product deployment. Main introduced no backend
changes relative to the PostgreSQL-tested backend tree; both progress histories
were preserved. Repository baseline and whitespace checks pass.


## Status action labels, change count and approval filter — 2026-10-17

Status controls now name the action they perform (start work, mark waiting for customer, complete order, cancel order) instead of repeating the resulting state. A `pending_confirmation` order previously offered a single control labelled "cancelled", which read as an outcome rather than the one legal action.

The changes heading counts awaited proposals and the total recorded changes, so a confirmed change no longer appears beside "0 proposals". The approvals list no longer prints "no drafts for this filter" while a selected draft is deliberately retained outside that filter.

The review queue grouped four different missing fields under one "address" label, printing the same line four times per order. Each missing field now uses its own name (address, specification, quantity, deadline).

Evidence: frontend **176 passed**, including a new regression that action labels never repeat a state name; TypeScript and Prettier pass. No API, contract, migration or backend change. These are implementation checks, not teammate or device acceptance.


## PR35/main integration — 2026-10-17

Under Kyrie's instruction to resolve and merge PR35, integrate main `0b665f0` (PR36) into the reviewed PR35 repair. Only these bilingual progress records conflicted; preserve both PR35 and PR36 entries. No API/code/migration conflict required a new implementation. Linux with locked dependencies and a fresh isolated PostgreSQL: integrated full backend **1090 passed / 1 skipped**; frontend **175 passed**, generated API check, Ruff check/format, contract export, baseline and whitespace checks pass. These are integration checks, not a new teammate approval or live-vendor/WhatsApp acceptance.

## PR35 draft-binding and configuration review fixes — 2026-10-17

Kyrie authorised the follow-up implementation on William's PR35; William will independently review this commit. Draft creation now requires a matched proposal for the exact order, its current version and the proposal's explicitly linked, owned, allowlisted conversation. Multiple conversation links no longer select an arbitrary first chat: proposals choose their own valid link; merchant-written drafts without a proposal reject ambiguity. Reads and consumption share current ownership, context/order version, consent, link and proposal checks. Invalid unconsumed bindings read as `revoked` without a database write; `revoked_at` remains reserved for explicit revocation. Consumed history stays consumed. Valid original-proposal retries recover their draft before new-creation limits and cannot return another order's draft.

The private configuration checker recognises the selected `reviewed_llm` runtime and reuses its availability helper rather than treating the permanently closed legacy `llm` seam as the live entry. It additionally requires operator prices, live-origin opt-in and a timezone for deployment readiness, retains value/file credential presence without exposing keys, and makes no vendor call. Legacy/offline/unknown providers and missing or closed gates still fail clearly. Daily model call/token budgets and a model account allowlist remain unimplemented, and are no longer advertised as enforced by the checker/checklist. Existing per-call cost/token bounds are unchanged.

Evidence: the five previously reproduced failure probes are covered by **37 added regression cases**. SQLite draft/configuration suites **43 passed / 1 PostgreSQL-only skip**. Linux with locked dependencies and a fresh isolated PostgreSQL: full backend **1073 passed / 1 skipped**, including concurrent consumption yielding one 200 and one 409. Alembic upgrade to `0023_agent_drafts` and drift check pass. Frontend **175 passed**; API type check, Prettier, TypeScript/Vite, Ruff check/format, generated contract check and baseline pass. Existing bundle-size warning remains. No schema/migration/frontend change, no live model or WhatsApp calls, no private configuration committed; normal local services/database were not restarted or reset. These are implementation checks, pending William's independent review.

## PostgreSQL-only defects behind the PR #35 CI hang — 2026-10-17

**Symptom.** On PR #35 every check except one finished: the `backend` job stopped inside its last step, `pytest apps/backend/tests -q` (started `2026-10-17T05:03:50Z`, never completed). The same job finished in about five minutes on `main`.

**Root cause (evidence, not a guess).** `POST /api/v1/work-orders/{id}/evidence` declared `db=Depends(database, scope="function")` while the `actor` dependency uses the request-scoped `Depends(database)`. FastAPI's dependency cache key is `(call, scopes, computed_scope)`, so one request received **two** sessions and therefore **two PostgreSQL connections**. `identity.authenticate` locks the merchant row with `SELECT ... FOR UPDATE` on mutation requests (`identity.py:47`); the second transaction's `INSERT INTO work_order_evidence` has to take a `KEY SHARE` lock on that same row because of its `accounts` foreign key. The lock is released only when the identity transaction commits, which happens after the endpoint returns — a self-deadlock, and PostgreSQL had no `lock_timeout`, so the request waited forever. Reproduced locally in a `postgres:17.9` container: `pg_stat_activity` showed the INSERT waiting on a `transactionid` ShareLock blocked by the `idle in transaction` authentication session, and the Python stack sat in `work_evidence.py:160 db.flush()`. SQLite never showed it because pysqlite keeps one connection per thread, so both sessions share a single transaction.

**Changes.**

- `api.py`: the evidence endpoint uses the request-scoped dependency again, so the identity lock and the write live in one transaction (the sibling `GET` evidence route already did this).
- `work_evidence.attach`: bounded waits on PostgreSQL (`SET LOCAL lock_timeout = '3s'`, `SET LOCAL statement_timeout = '5s'`), the same guard already used by `waha_ingress`, `waha_sync`, `waha_recovery` and `waha_media`, so any future cross-transaction wait fails loudly instead of blocking an HTTP worker or a CI job indefinitely.
- `tests/test_waha_media.py::test_media_bookkeeping_does_not_require_new_tables_for_existing_pause`: drop `work_order_evidence` before `waha_attachments`. The new table's foreign key made this "older schema without evidence" case fail on PostgreSQL only; SQLite does not enforce drop dependencies, so it stayed green locally.
- Guard rails: every workflow job now declares an explicit `timeout-minutes` (`backend` 20, `pdf-isolation` 15, `frontend_platforms` 25, `frontend` 5, `documentation-and-contracts` 10) and `apps/backend/pyproject.toml` sets `faulthandler_timeout = 300`, so a wedged test dumps every thread's stack and exits instead of hanging until the platform timeout.

**Second pass: the same defect in the draft routes.** After the push the `backend` job returned in 4m29s instead of hanging, so the CI timeout is gone, but the first full PostgreSQL run of the batch found the identical pattern on three more routes: `POST /work-orders/{id}/drafts`, `POST /drafts/{id}/revoke` and `POST /drafts/{id}/consume` also declare `account=Depends(actor)` together with `db=Depends(database, scope="function")`, so the agent-draft insert waited on the same `accounts` row lock held by the identity session (stack: `agent_drafts.py:227 db.flush()`, blocked on `psycopg ... cursor.execute`). `logout` had the same mixed declaration but no write behind it. All four now use the request-scoped dependency, matching `setup_actor`/`sending_io_actor`, which pair a function-scoped `database` with a function-scoped identity on purpose. Both new routes also carried the `0021_work_order_evidence` revision literal inside a file renamed to `0022`, and `test_agent_drafts` cited a random `event_id` that SQLite ignores and PostgreSQL rejects as a foreign key; both are fixed.

**Merging main.** `main` had moved to `c516656` (PR #34), which adds `0021_reviewed_product` on top of `0020_business_model_heads`. This branch's `0022_work_order_evidence` pointed at the same parent, producing two Alembic heads (`assert 2 == 1` in `test_waha_migration.py`, 22 failures). `0022` now sits on `0021_reviewed_product`, giving one chain `0020 -> 0021 -> 0022 -> 0023_agent_drafts`. `.env.example`, `contracts/openapi.json` and `apps/web/src/generated/api.d.ts` were resolved by regenerating them (`export_contracts.py`, `npm run generate:api`) rather than editing generated files; the two status documents keep both sides' dated sections.

**Evidence.** Reproduced with `TEST_DATABASE_URL` against a local `postgres:17.9` container: before the change the promotion case never returns and `-o faulthandler_timeout=60` dumps the two waits described above; after it `pytest apps/backend/tests/test_work_evidence.py` **8 passed in 5.24s**, and `test_agent_drafts.py` + `test_work_evidence.py` together **16 passed in 9.46s** (previously wedged). After merging main, the full backend suite is **1058 passed, 14 skipped, 12 failed** on PostgreSQL and **1045 passed, 27 skipped, 12 failed** on SQLite, where in both cases all 12 failures are the documented macOS PDF resource-isolation cases (`pdf_child` refuses off Linux); `test_waha_migration.py` **21 passed**. `alembic upgrade head` + `check`: no new operations on a throwaway SQLite file and on PostgreSQL, single head `0023_agent_drafts`. `ruff check` / `ruff format --check apps/backend`: clean. `export_contracts.py --check`: synchronized. `check_baseline.py`: PASS (95 Markdown, 1041 local links).

**Still to be confirmed.** The first Linux run after the push finished the `backend` job in 4m29s (no hang) but failed, which is what surfaced the draft-route defect and the two Alembic heads. The next run has to confirm the whole PostgreSQL job end to end on Ubuntu; both local suites run on macOS and inherit its known PDF failures, so they can prove the lock behaviour but not the Linux PDF sandbox.

## Media authorization and work-order evidence (roles B/C) — 2026-10-17

Rebased onto main after PR #31 landed. The text-model gates this batch originally carried (source provenance re-binding, time basis, token/cost accounting, retry classification, `SOURCE_SUPERSEDED`) already exist on main in a stricter form, so the duplicate provider implementation was **dropped** and main's `extraction/llm.py` is used unchanged; `0014_llm_usage` was deleted because `0017_model_call_request_id` / `0018_model_call_cost` already add the request id, token and cost columns. What remains is the part main did not have.

**Media**

- **Per-modality authorization:** `GIGMATE_MEDIA_MODALITIES` (`ocr,asr,pdf,text`) is empty by default and refuses with `MEDIA_MODALITY_NOT_AUTHORIZED` after the live switch but before any client is built, so verifying one modality cannot silently enable another.
- **Vision vendor allowlist:** `GIGMATE_MEDIA_VISION_VENDORS` refuses OCR to an unlisted vendor with `MEDIA_VISION_VENDOR_UNVERIFIED`; a chat-completions vendor is not assumed to accept images.
- **The seam stays locked:** `_ENABLED` remains `False` because no real OCR/ASR/PDF acceptance run has been recorded. The adapters and gates are exercised only with the flag patched on in tests, and `test_default_seam_flag_stays_locked` asserts that live switch + credentials + every modality exported still cannot pass a locked seam.

**Work-order evidence (merchant decision)**

- Migration `0022_work_order_evidence` (unique `(work_order_id, attachment_id, attachment_version)`), `gigmate/work_evidence.py`, and `POST/GET /api/v1/work-orders/{id}/evidence`.
- Attach re-validates account ownership, active connection/source, consent, expiry, review, original bytes (`waha_media.evidence`) and that the attachment's conversation is linked to the order (`MEDIA_ORDER_LINK_REQUIRED`). A newer result is `MEDIA_RESULT_CHANGED`; a changed version/context is `MEDIA_SOURCE_CHANGED`. Re-submitting the same binding is idempotent and returns the stored row, never a refreshed one.
- The row snapshots attachment version, context version, result job id, SHA-256 and source fingerprint. Reads compute `stale`/`stale_reason`, so history is never rewritten. No `RequirementChange` is written, no field is confirmed, and no approval or send authority is granted.

**Tests:** new `tests/test_work_evidence.py` 8 cases (review required, idempotent promotion, unlinked conversation, newer result, other account, stale after context change, CSRF, download-only attachment) all pass on the merged base. `tests/test_media_processor.py` gained 4 modality/vision cases plus the locked-seam assertion; `tests/test_media_injection.py` now authorizes modalities explicitly in its fixture because the default is refuse.

**Live probe (operator key, never committed):** one real `deepseek-chat` extraction call through `scripts/smoke_deepseek.py` returned a matched proposal in 1729 ms with 1707 tokens and resolved "next Thursday 3pm" against `Asia/Hong_Kong`. Two raw image probes (solid green / red 64x64 PNG) answered "Green" / "Red" at 202 prompt tokens each, with response model `deepseek-flash`. That shows this account's route does process images, but OCR stays behind the explicit allowlist instead of being enabled from a probe.

**Not done, recorded honestly:** no real audio/ASR call and no end-to-end real attachment; real OCR/ASR accuracy, prompt-injection resilience, vendor rate limiting and long-run cost remain unverified. The 12 macOS PDF resource-isolation cases still fail here (`pdf_child` refuses on non-Linux) and are expected to pass on CI; SQLite does not prove PostgreSQL locking.

Evidence: `pytest apps/backend/tests` **981 passed, 25 skipped, 12 failed** (all 12 are the documented macOS PDF cases). `ruff check` / `ruff format --check apps/backend`: clean. `export_contracts.py --check`: synchronized. `check_baseline.py`: PASS (89 Markdown, 1037 local links). Throwaway SQLite `alembic upgrade head` + `check`: head `0022_work_order_evidence`, no new operations. `apps/web` `generate:api` regenerated the types.
## PR36 review hardening: durable decision guard — 2026-10-17

The C review approved the original change and suggested checking the durable `ProposalDecision` in the reverse direction too. `assign_message` now rejects an event already consumed for order creation even if its job error is later reset to either reviewable code. The review queue excludes these decided events as well. Existing command receipts remain recoverable before the guard. Four additional regression cases first reproduced incorrect 200 responses; after the fix, both assign and dismiss return 409 without changing jobs, assignments, audit rows or command results. SQLite product/assignment checks: **53 passed / 4 PostgreSQL-only skips**; Linux with isolated PostgreSQL: **57 passed**. Ruff check/format, contract export and baseline pass. No schema, migration or frontend changes; no vendor or connector calls.

## Follow-up: suggestion creation versus message review — 2026-10-17

From merged PR34/main `c516656`, reproduce the C review's two missing sequences: dismiss then create-from-suggestion and assign/reprocess then create-from-suggestion both incorrectly returned 201. Listing and creation now share one eligibility query: the event's owned job must be completed with a reviewable error and have no assignment. Ignored/assigned events disappear from suggestions and stale direct submissions return 409, including after assignment reprocessing returns the job to reviewable. The opposite order remains blocked by `NEW_ORDER_REVIEWED`; successful original-key retries still return their receipts. The existing account lock serializes competing HTTP decisions. No migration/API shape change. Correct the assignment docstring and API guidance to distinguish ordinary manual creation from consuming a suggestion.

Evidence: Linux + isolated PostgreSQL full backend **1011 passed / 1 skipped** (some fixtures use SQLite); 13 added cases include both orders, pending/completed reassignment, missing/non-reviewable jobs and competing create-versus-assign/dismiss HTTP requests. Product + message-assignment suites on SQLite: **49 passed / 4 PostgreSQL-only skips**. Frontend **175 passed**; API type check, formatting, TypeScript/Vite, Ruff check/format 132 files, contract export and baseline pass. Local base/text services rebuild and start. Synthetic inputs only; no real vendor calls or WhatsApp sends. Earlier dated evidence below remains history.

## PR34 independent-review follow-up — 2026-10-17

Fix date-render crashes, preserve exact formatted review/recovery text without reverse translation, clear old success notices on subsequent work/errors, and translate queue/action/receipt states. Add a transaction-safe 409 fence for duplicate suggestion consumption and retain account serialization. Tighten bounded suggestion SQL to exclude missing suggestion blocks and consumed events. Recovery/final retry-limit paths now record completion metrics. Read all linked conversations and reject stale, revoked, mixed or superseded source revisions in business management.

Evidence: Linux/locked dependencies with isolated PostgreSQL **998 passed / 1 skipped**; product suite **37 passed**, including barrier-synchronised concurrent HTTP creation and signed ingress with real control routes. SQLite product suite **35 passed / 2 PostgreSQL-only skips**. Frontend **175 passed**; TypeScript, formatting, contracts and bundle pass. Before/after probes reproduce the old date, review-text, notice, unique-fence and metrics failures. Normal HTTP creation was already serialized by account locks (201/409 for different keys, same receipt for the same key); do not describe that as a reproduced 500. See [scope, authorisation and evidence](bcd-product-delivery.md). No real paid-model or WhatsApp acceptance is implied; configuration remains local/private.

## Current BCD text-product candidate — 2026-10-17

PR31/32/33 are merged; base main `14aa34e`. The API/cache/glass commits are followed by merchant-reviewed new-order suggestion consumption, task decisions, optional isolated text runtime, canonical business-loop clients and Chinese/English/Cantonese UI. Linux + isolated PostgreSQL: **987 passed, 1 skipped**; new product checks: **26 passed**, including a real child process against a loopback fake HTTP vendor. Alembic 0021 upgrade/check and closed Compose text overlay validation pass. No real vendor, phone or deployment acceptance was performed. See [current scope, evidence and limits](bcd-product-delivery.md); older dated statuses below are history.


## Delivery checklist, archiving and action paging (role C) — 2026-10-16

方案 §4.6 (按已确认要求生成检查清单，提醒未完成事项，商户确认后关闭业务并归档) and Issue #28. `GET /work-orders/{id}/checklist` lists confirmed items to check and unfinished ones; completing with unfinished items returns 409 `CHECKLIST_OPEN` unless the merchant sets `acknowledge_open_items`. `POST /work-orders/{id}/archive` hides a closed order from the default list (`include_archived=true` shows it). `GET /actions` now reads keyset pages from the database in bounded batches instead of loading the whole history; filtering by computed state, `reissuable` and read-only expiry are unchanged. Evidence: `test_checklist.py` **3 passed**; new paging regression with 121 synthetic actions (no gaps or duplicates, expired shown without a write); approvals and sending suites 30 passed.

## Daily summary and rule-based suggestions (role C) — 2026-10-16

方案 §4.6 每日摘要 and the deterministic part of 业务建议 (资料不齐、任务依赖、工作量可能超出时间安排; 建议依据必须可见). `GET /daily-summary` aggregates existing records into today / waiting for the customer / due soon / needs decision, plus suggestions; each entry carries the record IDs. It is read-only and pushes nothing; quiet hours and reminder frequency concern push/sending (role A) and are not part of this endpoint. Natural-language questions remain role B. Evidence: `test_daily_summary.py` **3 passed**.

## Draft editing and no-reply follow-up (role C) — 2026-10-16

方案 §4.5 (编辑后发送) and 契约 §3 "No reply". `POST /actions/{id}/edit` edits a pending draft with a new revision, snapshot hash and expiry; the old snapshot cannot be approved. The worker's hourly maintenance runs `follow_up_unanswered`: an open-item question accepted by the gateway with no incoming customer message for 24 hours gets a follow-up task and a new draft for the remaining items (at most twice, `task_links.no_reply_N`), then the order is flagged `attention: ["customer_not_replying"]`. A customer reply stops it. Evidence: `test_business_send.py` 9 passed (2 new), `test_approvals.py` 20 passed (1 new).

## Business detail fields, requirements and commitment tasks (role C) — 2026-10-16

方案 §4.3 (服务内容、数量与规格、约定日期、所需资料、双方承诺、未决问题) and §4.4 (从承诺生成待办，具有负责人、到期时间和原文依据). `WorkOrderFields` gains `specification`, `quantity`, `deadline` (default missing); confirm handles them and `summary` without touching the key-item rule; a confirmed deadline creates one delivery task (`WorkOrder.task_links.delivery`), replaced on change. `WorkOrder.requirements` with add/close commands; materials and promises create memo tasks. Re-confirming a key item now only cancels the time-bound preparation task, never delivery, requirement or follow-up tasks. Evidence: `test_requirements.py` **4 passed**; role C suites 109 passed.

## Working-time settings, free slots and schedule risks (role C) — 2026-10-16

方案 §4.4 (工作时间、休息时间、任务时长和缓冲; 检查时间重叠、缺少准备时间; 提出可用时间), §5.1 and 附录 A (候选时间必须来自已核对的可用时间). New `scheduling.py`, table `schedule_settings` (migration **0018_schedule_settings**). `GET/PUT /settings/schedule` (defaults: Mon–Sat 09:00–19:00, break 12:30–13:30, 60-minute duration, 30-minute buffer, 60-minute preparation); `GET /work-orders/{id}/schedule-check` returns risks and deterministic free slots; conflict drafts offer the first free slot of the same length; the preparation task uses the merchant's lead time. Evidence: `test_scheduling.py` **5 passed**; role C suites 93 passed.

## List filters from the contract inventory (role C) — 2026-10-16

`GET /work-orders?status=`, `GET /tasks?work_order_id=`, `GET /calendar-events?start=&end=` (ISO times with zone; events overlapping the window, date-only entries cover their whole local day; 422 for invalid or reversed windows). Evidence: `test_list_filters.py` **3 passed**. The `.ics` download is delivered by D's #30 and not duplicated here.

## Customer deferral and follow-up task (role C) — 2026-10-16

契约 §3 "Customer defers". Role B does not yet recognize 还未确定，之后再确认, so the merchant records it: `POST /work-orders/{id}/defer` (`DeferItemCommand`: `field`, optional `until`, customer `sources`, `expected_version`). The order stays `pending_confirmation`; `WorkOrder.deferred[field]` keeps the date, sources and follow-up task; the item is not asked again (if nothing else is open, the pending question is withdrawn with reason `deferred`); a generated task `MM/DD HH:MM 跟进 {summary}：确认地址` is due at the customer's date or 3 days later at 10:00 Hong Kong time. Only an open item of a pending order, a future date and current incoming customer messages are accepted. Confirming that item with customer confirmation clears the deferral and completes the task. Evidence: `test_deferral.py` **3 passed**, creation suite 30 passed.

## Filing unassigned messages (role C) — 2026-10-16

方案 §4.2 ("无法确定时放入待归类队列，由商户选择或拆分") and 契约 §1. D's review list (#30) reads the queue; this adds the merchant's decision: `POST /review-items/{job_id}/assign` (`AssignMessageCommand`: `action` assign/dismiss, `work_order_id`, `expected_context_version`). Assign records the choice in the new `job_assignments` table (additive migration **0017_job_assignments** after 0016; if #31's 0017 lands first, an additive merge revision is needed) and re-queues the message; the worker then offers only that order to extraction, so the outcome is an ordinary proposal. Dismiss closes the item as `DISMISSED_BY_MERCHANT`. Only the conversation's newest message, an open order of the same conversation and an allowlisted conversation are accepted. Evidence: `test_message_assignment.py` **3 passed**; migration suite 18 passed.

## Business approval → sending gateway, and proposal rejection (role C) — 2026-10-16

Stacked on the status-command PR. Design: 方案 §4.5 (send after approval, cancel plans, view results), §6.2 (`sendText` after server-side approval check, idempotent record, unknown outcomes checked), §7 (approval binds exact content and versions; outdated approvals cancelled); Issue #29 §1.

- **`POST /actions/{id}/send`** (`SendApprovedActionCommand`: `connection_id`, `expected_control_version`, `expected_permission_version`, `expected_action_revision`, `snapshot_hash`). Only an `approved` business reply; every approval binding is re-checked; the conversation's WhatsApp chat is resolved server-side on that connection (404 `SEND_CHAT_NOT_LINKED` otherwise). Creates and queues exactly one manual gateway action with the approved text, bound to the approval's work-order and context versions, using A's existing permission/control/expiry checks (403 `SEND_NOT_AUTHORIZED` when sending is not authorized). Request key `c-action:<id>` makes the mapping one-to-one: a repeat returns the same gateway action and never sends twice.
- **Outcome on the business action:** state `executing` while queued/dispatching, then `succeeded` (with `delivery_status`), `failed`, `cancelled` or `result_unknown` (delivery `unknown`, never resent). `send_action_id`, `send_state`, `send_error` link to the gateway record. Reading never writes.
- **Withdraw:** `POST /actions/{id}/cancel` on an `executing` action cancels the gateway action while it is still draft/queued/preparing; after dispatch starts it returns 409 `SEND_ALREADY_DISPATCHED`.
- **Invalidation:** a new message (context change), any order change (version bump: confirm, reject, status) or permission revocation stops an undispatched gateway action through A's dispatch revalidation.
- **`POST /work-orders/{id}/changes/{change_id}/reject`** (`RejectCommand`): the proposal becomes `rejected` with `rejection_reason`; order values kept, version bumped; its conflict question withdrawn (`proposal_rejected`); open-item question refreshed. `RequirementChange.status` now uses `ChangeStatus` (field statuses plus `rejected`).

Evidence: `test_business_send.py` **7 passed** (synthetic chat and provider), `test_change_reject.py` **3 passed**; approvals + sending suites 82 passed, 3 skipped; frontend 119 passed with the same 3 environment-dependent failures as before the change; contract export and baseline passed. No real WhatsApp send was performed.

## PDF isolation tests declared Linux-only (baseline cleanup) — 2026-10-17

The PDF child runner needs Linux-only primitives (`RLIMIT_AS` plus `prctl(PR_SET_PDEATHSIG)`), so on native macOS every real-parse test failed with `MEDIA_PDF_LIMIT_UNAVAILABLE` — 12 failures that were identical on unmodified `main` and therefore hid real regressions behind known noise. Those 12 cases (10 in `test_media_processor.py`, 1 in `test_pdf_limits.py`, the `pdf` parameter of `test_media_review.py`) now carry `LINUX_PDF_ONLY = pytest.mark.skipif(sys.platform != "linux", reason=...)`; the refusal path itself is unchanged, and a Linux runner still executes all of them. Evidence after the change: full backend suite (SQLite) **1044 passed / 40 skipped / 0 failed**; `ruff check` and `ruff format` clean on the three touched files; `scripts/export_contracts.py --check` synchronized; `scripts/check_baseline.py` **PASS: 95 Markdown files, 1041 local links, 3 schemas, 14 valid fixtures, 8 rejected fixtures, 12 synthetic acceptance scenarios**. Still not verified here: the Linux-container re-run of the PDF isolation suite, and PostgreSQL row-lock semantics (no PostgreSQL server and no `TEST_DATABASE_URL` on this machine).

## Role B pre-activation review fixes, round 2 (PR #31) — 2026-10-17

The five [PR #31](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/31) review threads were re-reproduced on branch `william/role-b-preactivation-gates` with a fake transport and a fake clock, and the first fix batch was shown to be insufficient for four of them; all five are re-fixed, still **without** flipping the seam (`_SKELETON_SEAM = True`, media `_ENABLED = False`): (1) the remaining deadline budget is now split across the `httpx` operations, because a scalar timeout is applied per operation and one attempt could spend 30 s connecting plus 30 s reading — the fake-clock measurement is **45.0 s** where it was 60.0 s; (2) a non-positive cost budget is refused before any pricing arithmetic, closing the zero-priced-vendor case where `0 > 0` was false and the call was still issued; (3) an echoed `base_context_version` must be an `int` (not `bool`) equal to the request's, since `7.0 == 7`; (4) `candidates` / `unresolved_questions` / suggestion `missing_fields` / suggestion `unresolved_questions` are shape-checked before Pydantic, like `changes` / `sources` already were; (5) the time-basis guard is field-keyed, so a date written as free text or a bare number on `schedule` / `deadline` is refused without a basis instead of being promoted as `matched`. Full rationale and the new stable codes are in [role-b-extraction.md](role-b-extraction.md). No migration, contract or API surface changed.

All synthetic fixtures: `apps/backend/tests/test_extraction_gates.py` **62 passed** (39 before this round); the pre-activation suite (gates + batch2 + batch3 + batch3_provider + extraction) **169 passed**; full backend suite **829 passed / 25 skipped / 12 failed**, the 12 being the pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`) that fail identically on unmodified main. Ruff check/format **105 files**; `scripts/export_contracts.py --check` synchronized; `check_baseline.py` **84 Markdown / 993 local links**; `alembic check` clean with single head `0018_model_call_cost`; offline evaluation harness **7 passed / 0 failed** at prompt 1.2.0. No real model, credential, vendor request, network call or deployment action. Not verified: PostgreSQL concurrency/locking (no `TEST_DATABASE_URL`), the Linux-container PDF re-run, and whether a real vendor honours a split timeout.

## PR #31 branch merged with main `e912977` — 2026-10-17

Merged `origin/main` `e912977` (#26/#27/#30: role C status commands, the D-04 delivery web, Andy's source/list review fixes) into `william/role-b-preactivation-gates` to clear the PR #31 conflicts; migrations untouched, single head stays `0018_model_call_cost`. Conflicts: `apps/backend/src/gigmate/worker.py` — both sides added an import at the same spot and both are kept (`validate_provider_config` for the batch-2 startup audit, `CLOSED` for the role-C open-order filter; each still has its own call sites); the two progress documents — both sides prepend entries, all entries kept with the PR #31 review-fix entry on top; and `apps/web/src/generated/api.d.ts`, regenerated from the merged `contracts/openapi.json` through `npm run generate:api` (no manual edit to generated files). Evidence after the merge, all synthetic/local: pre-activation suite **106 passed**; full backend suite **808 passed / 25 skipped / 12 failed**, the 12 being the same pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`); frontend `check:api`, `format:check` and `build` (node tests + `tsc --noEmit` + Vite) all pass; Ruff check/format **107 files**; `check_baseline.py` **84 Markdown / 993 local links**; `alembic check` clean; offline evaluation harness **7 passed / 0 failed**. Not verified: PostgreSQL concurrency/locking, the Linux-container PDF re-run, real vendor behaviour.

## Role B pre-activation review fixes (PR #31) — 2026-10-16

Independent review of [PR #31](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/31) at `a4e6b8a` returned five P2 findings, each reproduced by the reviewer against synthetic data with a fake transport and a fake clock — not from static reading. All five are fixed on branch `william/role-b-preactivation-gates`, still **without** flipping the seam (`_SKELETON_SEAM = True`, media `_ENABLED = False`): (1) the total wall-clock deadline is now a per-attempt budget — each attempt inherits the *remaining* time as its own timeout (`min(_REQUEST_TIMEOUT_S, remaining)`), an attempt with less than `_MIN_REQUEST_TIMEOUT_S = 1s` left is not issued, and a response arriving after `_TOTAL_DEADLINE_S` is refused with `llm:deadline-exceeded`; (2) the per-call cost ceiling is enforced *before* the request is paid for — `_cost_plan` divides `GIGMATE_LLM_COST_BUDGET_USD` across the `_MAX_RETRIES + 1` attempts and prices the bounded worst case (estimated prompt tokens + the output ceiling), refusing with `llm:cost-budget-exceeded` / `llm:cost-input-too-large` without spending, while the request carries that output ceiling as `max_tokens` and the post-call check stays as the second line of defence; (3) `base_context_version` is re-bound to the request and then assigned server-side; (4) `changes` / `sources` are type-checked before iteration so non-list JSON can no longer raise an uncaught `TypeError` out of `propose`; (5) the time-basis guard covers `kind: instant` (`InstantDeadline`) on both the old and the new value. Two operator settings, `GIGMATE_LLM_MAX_INPUT_TOKENS` / `GIGMATE_LLM_MAX_OUTPUT_TOKENS` (defaults 4000 / 1000), and the startup code `llm:cost-tokens-invalid` join the documented surface in `.env.example`. Full rationale and the new stable codes are recorded in [role-b-extraction.md](role-b-extraction.md). No migration, contract or API surface change.

Evidence, all synthetic: the five counter-cases are now regression tests — `apps/backend/tests/test_extraction_gates.py` **39 passed** (27 at `a4e6b8a`) and `test_extraction_batch2.py` **50 passed** (40 at `a4e6b8a`); the pre-activation suite measured in this working tree, which also carries the in-progress batch-3 files, is **106 passed**. Full backend suite **745 passed / 25 skipped / 12 failed**, the 12 being the pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`) that fail identically on unmodified main. The five fixes were additionally verified alone in an isolated worktree at `a4e6b8a`: **87 of 88** cases pass there, the single failure being the batch-3 `new_work_order` contract that the isolated tree deliberately lacks — an artifact of separating the fixes from the in-tree batch-3 work, not a defect of the fixes. Ruff check/format **100 files**, `scripts/export_contracts.py --check` synchronized, `check_baseline.py` **82 Markdown / 965 local links**, Alembic single head `0018_model_call_cost` with a SQLite upgrade→downgrade→upgrade round trip and no drift, evaluation harness **7 passed / 0 failed** at prompt 1.2.0. No real model, credential, vendor request, network call or deployment was touched. Not verified: PostgreSQL concurrency/locking (no `TEST_DATABASE_URL` configured), the Linux-container PDF re-run, and real vendor pricing or behaviour.

## Role B pre-activation batch 4 — media-attachment injection regression — 2026-10-16

Still on branch `william/role-b-preactivation-gates` and still **without** flipping either seam (`_SKELETON_SEAM = True`, media `_ENABLED = False`). Attachment content is attacker-controlled, so the media seam gets the same treatment the text seam already had: a new pure classifier `gigmate.media.injection` scans every untrusted surface of one media result — the merchant/attacker caption, the OCR or locally parsed segment text, the ASR transcript, and the vendor's own `summary` / `suggestions` / `unresolved_questions` — against a narrow bilingual pattern set (ignore-previous-instructions, role override, authority claim, review bypass, prompt exfiltration, instruction verbs). Matches are recorded as stable `media:instruction-text-detected:<field>` markers on a new optional `WahaMediaResult.injection_markers` field (default empty; the result rides an existing JSON column, so **no migration**), and logged as `MEDIA_INJECTION_DETECTED` with pattern ids and field names only, never the payload. Detection is a flag, not a verdict: it never blocks, rewrites or trusts content, and it never grants or removes authority — `WahaMediaEvidence.business_confirmation_required` stays `Literal[True]` and the test asserts that flipping it to `False` is rejected even for a flagged result. `contracts/evaluation/media_injection.json` carries nine synthetic cases: image caption and OCR-text injection, a spoken instruction in an ASR transcript, a PDF hidden text layer, a PDF model that both tries to retype page text and smuggles an instruction into the business layer, an instruction hidden in `unresolved_questions`, plus three control cases that fail the suite if ordinary merchant content is flagged. The PDF path re-pins that page text stays local — the model can never retype it.

Evidence, all synthetic: new `apps/backend/tests/test_media_injection.py` **18 passed / 3 skipped**; full backend suite **745 passed / 25 skipped / 12 failed**, the 12 being the pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`) — `test_media_processor.py` alone shows 10 failed / 40 passed both with and without this batch, so nothing regressed. Ruff check/format **98 files**; `scripts/export_contracts.py` regenerated (`contracts/domain/models.schema.json` and `contracts/openapi.json` carry the new field) and `--check` synchronized; `check_baseline.py` **82 Markdown / 967 local links**; Alembic head unchanged at `0018_model_call_cost` (no schema change). The three skips are the PDF end-to-end variant: the local parser refuses with `MEDIA_PDF_LIMIT_UNAVAILABLE` on native macOS, so the suite drives the PDF business layer through `coerce_pdf_extraction` with the parser's output shape and leaves the full path to an environment where the parser runs. No real image, audio, PDF, vendor response, credential or network call was involved. Not verified: real OCR / ASR / PDF behaviour, the false-positive rate of the pattern set against real merchant content (operators should read the markers before acting), PDF end-to-end on Linux, and any real vendor behaviour.

## Role B pre-activation batch 3, part 1 — new-work-order recognition contract, unknown-outcome pinning, evaluation classification — 2026-10-16

Still on branch `william/role-b-preactivation-gates` and still **without** flipping the seam (`_SKELETON_SEAM = True`, media `_ENABLED = False`), three more B-side follow-ups from issue #29. This commit lands the parts that do **not** touch `gigmate/extraction/llm.py`, because that file is being edited concurrently for the PR #31 review fixes (P2-1..P2-5): (1) the **`new_work_order` recognition contract** — `ChangeProposal` gained an optional `NewWorkOrderSuggestion` block (summary, source-bound recognised fields, `missing_fields`, `unresolved_questions`, `confidence`) that is recognition output only: no creation, no confirmation, no execution authority, forbidden next to a `matched` assignment or a non-null `work_order_id`, unknown values stay missing, and the block rides the existing proposal JSON so no migration was needed and no `RequirementChange` row is ever produced; (2) the **unknown-vendor-outcome policy** for text extraction, now written down and pinned by tests — one bounded retry with the same persistent request id inside the total deadline, then a `needs_review` proposal with `llm:http-failed:timeout` and the id kept on the trace row for vendor-log reconciliation, never a further resubmit; (3) the **evaluation classification surface** — `EvaluationCase.expected_new_work_order`, per-case `actual_new_work_order` / `refused_reason` / `notes`, and a `classification` block in `scripts/run_evaluation.py` (pass/fail per expected assignment, suggestion count, refusal codes, failing case ids). The prompt is now 1.2.0 and documents the new output block; `case-001` and `case-004` pin that the deterministic provider emits no spurious suggestion.

Held for the next commit, together with `llm.py`: extending provenance re-binding (gate 1) and the time-basis gate (gate 4) to suggested fields, and the `inj-010` injection fixture. They are written and pass locally — pinned by the three pending tests in `apps/backend/tests/test_extraction_batch3_provider.py` — but committing them before `llm.py` carries the guards would turn the branch red.

Evidence, all synthetic: new `apps/backend/tests/test_extraction_batch3.py` **14 passed**; full backend suite **727 passed / 22 skipped / 12 failed**, the 12 being the pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`) that fail identically on unmodified main; Ruff check/format clean; `scripts/export_contracts.py` regenerated and `--check` synchronized; `check_baseline.py` **82 Markdown / 965 local links**; evaluation harness **7 passed / 0 failed** at prompt 1.2.0 with the new classification block; Alembic still single head `0018_model_call_cost` (no schema change in this batch). No real model, credential, vendor request, network call or deployment was touched. Not verified: PostgreSQL concurrency/locking, real vendor pricing and behaviour, real-target accuracy, and the joint revision/version verification with C. Caveat: the working tree also carries the concurrent PR #31 review-fix edits to `llm.py`, `test_extraction_batch2.py`, `test_extraction_gates.py`, `.env.example`, `contracts/evaluation/injection.json` and `role-b-extraction.md`, none of which are part of this commit; two pre-existing tests currently fail against those uncommitted edits (`test_gate3_exhausted_time_budget_stops_retrying`, `test_matched_response_over_budget_refuses_with_stable_code`) and are left to that batch.

## Role B pre-activation batch 2 — cost boundary, startup validation, injection regression — 2026-10-16

Continuing on branch `william/role-b-preactivation-gates`, land three of the remaining activation follow-ups recorded in [role-b-extraction.md](role-b-extraction.md), still **without** flipping the seam: (1) a **cost boundary** — a built-in per-1K price table keyed by `(vendor, model)`, overridable via `GIGMATE_LLM_COST_INPUT_USD_PER_1K` / `GIGMATE_LLM_COST_OUTPUT_USD_PER_1K`, with a per-call budget in `GIGMATE_LLM_COST_BUDGET_USD` (default `0.10`); a response over budget is refused after the call with `llm:cost-budget-exceeded`, an unpriceable call is refused before it is issued with `llm:cost-pricing-missing` / `-partial` / `-invalid`, and a missing or malformed vendor `usage` block is recorded as `llm:cost-usage-missing` / `llm:cost-usage-invalid` rather than a silent zero; (2) **provider configuration startup validation** — the pure audit `gigmate.extraction.llm.validate_provider_config()` runs at worker boot through `gigmate.worker.audit_provider_config()`, reporting `llm:vendor-unknown`, `llm:endpoint-invalid`, `llm:vendor-endpoint-mismatch`, `llm:endpoint-required`, `llm:prompt-path-invalid`, `workspace-timezone-invalid`, the four cost codes and (under `GIGMATE_LLM_LIVE=1`) `llm:api-key-missing`, refusing to start when the live gate is on and only warning when it is off; (3) the **prompt-injection regression suite** — nine synthetic cases in `contracts/evaluation/injection.json`, each pairing an injected customer message with the `compromised_response` a fooled model would emit, asserting that no case ever reaches `matched` and that each surfaces `llm:response-provenance-failed`, `llm:response-schema-failed` or `llm:time-basis-missing`. Additive migration `0018_model_call_cost` adds `input_tokens`, `output_tokens` and `cost_usd` to `model_call_traces`; `ExtractionOutcome` and `persistence.persist_proposal` carry the same four fields.

Evidence, all synthetic: new `apps/backend/tests/test_extraction_batch2.py` **40 passed** (cost accounting, startup audit, nine injection cases); `test_extraction_gates.py` still **27 passed**; combined pre-activation suite **67 passed**. Full backend suite **688 passed / 22 skipped / 12 failed**, where the 12 failures are the pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`) that fail identically on unmodified main. Ruff check/format **96 files**, `scripts/export_contracts.py --check` synchronized, `check_baseline.py` **82 Markdown / 965 local links**, Alembic single head `0018_model_call_cost` with an upgrade→downgrade→upgrade round trip on SQLite (no drift, `alembic check` clean), evaluation harness **7 passed / 0 failed** at prompt 1.1.0. The seam stays closed (`_SKELETON_SEAM = True`, media `_ENABLED = False`), so the new cost and startup paths are exercised only through the gate-open test subclass: no real model, credential, vendor request, network call or deployment was touched, and every `cost_usd` row written today is null by construction. Not verified: PostgreSQL concurrency/locking (no `TEST_DATABASE_URL` configured), the Linux-container PDF re-run, real vendor pricing (the table is a documented upper bound that an operator must confirm against their contract), and any real vendor behaviour.

## Role B pre-activation gates — 2026-10-16

Working from merged main `53991dc` (branch `william/role-b-preactivation-gates`), implement the five pre-activation acceptance gates recorded in [role-b-extraction.md](role-b-extraction.md): (1) `_parse_response` re-binds every model-supplied identity — `conversation_id`, `work_order_id` (must be a member of `candidate_work_order_ids`), `base_work_order_version` and each `sources[].message_id` / `message_revision` — to the request actually issued, refusing with `llm:response-provenance-failed` instead of `matched`; (2) explicit vendor/endpoint semantics — per-vendor documented default endpoints, `custom` requires `GIGMATE_LLM_ENDPOINT`, unknown/mismatching/non-URL endpoints refused; (3) bounded retry restricted to transient classes (timeouts, connect/reset, `5xx`) with a total 45 s budget, one persistent `X-Gigmate-Request-Id` header per call, and the id persisted on `model_call_traces.request_id` through additive migration `0017_model_call_request_id`; (4) a server-attached date basis — `ExtractionRequest.message_received_at` plus `workspace_timezone` (`GIGMATE_WORKSPACE_TIMEZONE`), prompt `role_b_extraction_v1.txt` bumped `1.0.0` → `1.1.0` requiring UTC `Z` output, date-bearing changes refused with `llm:time-basis-missing` when the basis is missing, and the worker discarding results whose context/work-order version moved or whose lease expired during the call; (5) stable sanitised diagnostics (`llm:http-failed:timeout`, `llm:http-failed:status-5xx`, `llm:response-schema-failed:<field path>`, …) that never echo endpoint, vendor, key or exception text.

Evidence, all synthetic: new `apps/backend/tests/test_extraction_gates.py` **27 passed**; full backend suite **648 passed / 22 skipped / 12 failed**, where the 12 failures are the pre-existing native-macOS PDF refusals (`MEDIA_PDF_LIMIT_UNAVAILABLE`, documented in role-b-extraction.md) that fail identically on unmodified main. Ruff check/format **92 files**, `scripts/export_contracts.py --check` synchronized, `check_baseline.py` **82 Markdown / 963 local links**, Alembic single head `0017_model_call_request_id` with an upgrade→downgrade→upgrade round trip on SQLite (current revision `0017_model_call_request_id`, no drift), evaluation harness **7 passed / 0 failed** at prompt 1.1.0. `tests/test_waha_migration.py` now derives the head revision instead of pinning `0016_d03_sending_heads`. The seam stays closed (`_SKELETON_SEAM = True`, media `_ENABLED = False`); no real model, credential, network call, WhatsApp message or deployment was touched. Not verified: PostgreSQL concurrency/locking (no `TEST_DATABASE_URL` configured), the Linux-container PDF re-run, and any real vendor behaviour.

## Feature freeze 2026-10-16: AI-detected new work orders recorded as follow-up (role C)

Documentation-only record; **no feature was added after the freeze**. Scope of this record is exactly one item: creating a work order **from an AI creation proposal** (`contracts/api-v1.md` §1–§2, `from_proposal_id`). It is recorded as follow-up rather than done. It is not a summary of the rest of role C's work: other C items, for example the assignment/deferral and business-sending work still in review in #32, are recorded separately.

- **State at the freeze, measured against current `main`:** nothing in main creates an order from a proposal. `CreateWorkOrderCommand` has no `from_proposal_id`, `AssignmentResult` is still only `matched` / `needs_review`, and `new_work_order` does not exist in the backend source or generated contracts. Merchant manual creation is implemented (`POST /api/v1/work-orders`, 201; `CreateWorkOrderCommand` with `conversation_id`, `summary`, optional schedule/address plus their source refs and `confirm_additional_order`) and **the demo uses manual creation**, so no fallback is missing.
- **Why this is not simply "waiting for the format":** pull request #31 (role B, branch `william/role-b-preactivation-gates`) already carries a proposal shape — `ExtractionOutcome.new_work_order: NewWorkOrderSuggestion | None` in `contracts.py` — but was **not merged into main at the freeze**. A shape proposed on an unmerged branch is not a delivered contract, and even after #31 lands, C's own work is still separate and open: the `from_proposal_id` command path, creation-proposal persistence with used/superseded state, and per-job merge decisions. Having B's suggestion is not the automated creation loop. This entry should therefore be re-read once #31 is merged rather than continuing to call B's format undelivered.
- Unchanged by this record: no runtime code, generated contract or migration. Extraction of changes to existing orders, conflict checks, merchant confirmation, lifecycle status and the approval flow stay exactly as documented in the newer main entries below.

Evidence: `apps/backend/src/gigmate/api.py` registers `GET /api/v1/work-orders` and `POST /api/v1/work-orders` (201); generated `contracts/openapi.json` lists `get` and `post` for `/api/v1/work-orders`; `grep -rn "from_proposal_id\|new_work_order" apps/backend/src contracts/domain/models.schema.json` returns no matches at this branch head, while the same identifiers do appear in #31's head `038ae3b` (`contracts.py`), confirming the claim above is about main, not about every branch. This batch edits the two progress documents and one status sentence in `contracts/api-v1.md`; `.venv/bin/python scripts/check_baseline.py` PASSES (84 Markdown files, 983 local links, 3 schemas, 13 valid fixtures, 7 rejected fixtures, 12 synthetic acceptance scenarios) and `scripts/export_contracts.py --check` stays synchronized. Ruff and pytest do not cover documentation-only edits and were not rerun; no real WhatsApp, model, send or deployment was involved.

## PR #30: Andy source/list review fixes — 2026-10-16

Reproduced Andy's two P2 reports on 988127f before changing production code: **12 failing / 1 passing** added boundary cases. ICS now checks actual latest incoming message revisions for the schedule and exported confirmed location, scoped to the owner and a linked allowlisted conversation. Missing, edited, revoked, foreign, unlinked, paused or outgoing evidence blocks export with APPROVAL_STALE. Preserve stored orders/calendar history; no automatic rollback or deletion. The frontend explains source review separately from losing the appointment. Proposal-list reads compute conflicts only for schedule/timed values; address/date-only values now survive the real list → source review → confirmation sequence. C's timed conflict and confirmation rules remain in place. No wire shape, generated file or migration change.

Fresh native SQLite business/delivery regression: **83 passed / 1 PostgreSQL-only skip / 1 existing Starlette/httpx warning**; all **13 new source/list regressions passed**. Frontend **143 passed, zero failures/skips**, including source-stale download wording; API/Prettier/TypeScript/Vite, Ruff and generated-contract/baseline checks passed. Docker daemon unavailable for this turn, so no fresh local Linux/PDF or PostgreSQL lock claim; verify exact-head GitHub CI separately. No real model, WAHA, phone, send, existing database or deployment operation. Paired guide/learning/API/acceptance notes updated; primary dirty documentation left intact.

## PR #30 integration with merged C and Lena review — 2026-10-16

Merge main **71de8d9** (#26/#27) into D's candidate and resolve source/generated-contract/progress conflicts without rewriting migrations. Enable canonical manual creation, lifecycle status and time/address acceptance; use generated C request shapes and actual open-item reason arrays. A saved proposed field is success, not customer confirmation: verify owner/order/version/value and accept confirmed or proposed, including normalized addresses and old schedule journals. This fixes Lena's P1 where a legitimate 200 permanently blocked later commands. Add authenticated, owner/key/body-bound read-only completed-receipt inspection; only explicit acknowledgement of a positively verified receipt can retire the local journal. Missing/foreign/unavailable receipts keep the original identity and never authorize a resend. Pending processing failures show automatic-retry wording; full-history scans remain a nonblocking follow-up.

Calendar export and UI now accept later address/status-only order revisions when time and source revisions still match; reject changed time/source, future calendar versions, tentative or closed orders. No table/migration or real model/send activation. Update both languages of the guide, beginner learning notes, file atlas, roadmap and acceptance. Actual combined evidence: frontend **143 passed, zero failed/skipped**, TypeScript/Vite/API/Prettier; related disposable native PostgreSQL tests **108 passed**, one existing Starlette/httpx warning; supported Linux + PostgreSQL-configured full backend **704 passed / 1 platform skip / 1 existing warning**, locked pypdf 6.20.0 and pip check passed. Some fixtures still use SQLite; these counts do not prove every PostgreSQL lock path. Ruff check/format **99 files**, source contracts, frontend API/format checks, baseline **84 Markdown / 983 local links** and whitespace passed; single Alembic head remains **0016_d03_sending_heads**. Real HTTP/browser with a new disposable schema successfully created a sourced confirmed order v1, accepted a customer-pending time at v2 (field proposed, truthful success, tentative calendar), then saved cancellation v3 without an unresolved journal; no browser error log. Owned processes and both owned temporary schemas removed. Primary main fast-forwarded to 71de8d9; the owner's ten dirty documentation files restored from a retained backup/stash, outside this PR. No existing database/WAHA/phone/model/send/session/deployment or native-calendar import. Current-head CI and independent approval remain required; earlier candidate evidence below is historical.

## D-04 through final web delivery candidate — 2026-10-16

Follow accepted #25/main **53991dc** in an isolated code worktree; preserve the owner's primary learning/manual edits and all existing services/data. Implement the one-service delivery UI, customer-source creation/review and lifecycle target controls (saves gated off pending repaired C #26/#27), safe original-key order command journal/recovery, missing/open-item explanations, manual review, internal month/agenda/all-account tasks, owned current-formal `.ics`, capability/help status, responsive keyboard access, manifest/icon and Node-only container compilation. No fabricated A/C sender association or B/assignment/address command; no real model/send is enabled. Added read helpers/contracts/types generated from source; no table/migration change. Paired guide/learning/file map/roadmap and A startup callers updated. See [final acceptance](role-d-final-acceptance.md).

Actual pre-PR evidence: frontend **137 passed**, zero failures/skips; API types, Prettier, TypeScript/Vite passed. Native disposable PostgreSQL approval/send/workflow/migration/delivery/setup **130 passed**, including **11** new delivery cases. Current supported Linux container + PostgreSQL full backend **665 passed / 1 platform skip / 1 existing Starlette/httpx warning**; all existing image lock pins matched except absent pypdf, installed at locked 6.20.0 and pip check passed. Some extraction fixtures still use SQLite; no universal PG-lock claim. Ruff check/format **97 files**, source contracts, baseline **84 Markdown / 983 local links** and whitespace checked. Delivery web image builds without Python; current static smoke is recorded in PR evidence. Real HTTP/browser/disposable schema verified calendar download UTC/title/location, source-bound gated creation, original/linked review, keyboard and 390px layout without horizontal overflow. Private synthetic screenshots/fixtures/logs are ignored local artifacts. No existing database/session reset or migration, phone/model/send/QR/production deployment/native install/device-calendar import. Exact-head CI/independent review remain separate; #12/#29 stay open for device/cross-role acceptance.

## Work-order status command (role C) — 2026-10-14

Stacked on the work-order creation PR. Adds `POST /work-orders/{id}/status` (`SetWorkOrderStatusCommand`: `status`, `expected_version`; `Idempotency-Key` required).

- **Transitions:** confirmed → in_progress / waiting_customer / completed / cancelled; in_progress ↔ waiting_customer, either → completed / cancelled; pending_confirmation or unclassified → cancelled only (an order becomes confirmed only through confirmation); completed and cancelled are final. Others return 409 `INVALID_TRANSITION` with the current status and allowed targets; a stale version returns 409 `VERSION_CONFLICT`. Each change bumps the version and writes an audit record.
- **Closing (completed or cancelled):** the calendar slot no longer blocks; unsent drafts are cancelled (`order_completed` / `order_cancelled`, contract section 4); open generated tasks become completed or cancelled; pending proposals return to `needs_review`. Nothing is deleted or sent.
- **New messages:** the worker now offers only open orders of a conversation to extraction, so a cancelled order no longer takes changes and the conversation's remaining open order receives them.

Evidence: `test_order_status.py` **5 passed**; role C tests (status, creation, approvals, workflow) 75 passed on local PostgreSQL 16 after syncing the #26 calendar fix; full SQLite suite 678 passed, 12 skipped; Ruff/format, contract export, frontend API check and typecheck passed. No real WhatsApp, send, model or deployment.

Review follow-up (2026-10-16): merged the fixed creation branch (outgoing-source, date-only and blank-address fixes) and main `53991dc`; `INVALID_TRANSITION` added to the 409 row of the error-code table. Fresh SQLite full suite **676 passed, 12 skipped**; single Alembic head `0016_d03_sending_heads`; Ruff/format, contract export, baseline, frontend API check and typecheck passed. PostgreSQL not rerun for this head.

## PR #25 Ready and compatible with merged sending — 2026-10-14

Peer review had already opened #25 as Ready. Main subsequently advanced through #24/#23 to **4177d1a**, creating migration-test and paired progress conflicts. Merge that main, retain both test/evidence branches and all published migrations, and add no-op **0016_d03_sending_heads** joining **0015_d03_approval_heads** and **0014_merge_approval_send**. Test upgrades from both latest heads while retaining approval records, sending permission/cancellation fences and replay data; Alembic checks no drift and one head. Inherit main's sending adapter environment binding and include both approval/send modules in App DOM tests. Backend production/contracts match main; no C/A execution bridge or real send is added.

Fresh composed evidence: frontend **122 passed**, API/Prettier/TypeScript/Vite passed with project-Python discovery and no override. Native PostgreSQL approval/send/migration **96 passed**, one existing Starlette/httpx warning. Ruff check/format **94 files**, source contract check, baseline **82 Markdown / 957 links** and whitespace passed. Final-head CI will verify Linux full backend and all three frontend platforms; previous c80a224 checks remain historical. No existing database/session/service/deployment or real phone/model/send operation. Keep Ready and leave merge to teammates; the changed base/head requires their current approval under branch protection.

## PR #25 portable frontend acceptance follows #24 — 2026-10-14

Synchronize #24's interpreter selection, PATH-empty real-child regression, explicit/missing-path checks, alias deprecation warning and paired setup guides. Keep D-03 approval tests and its existing migration history. CI now provisions pinned Python and checks frontend on Linux/Windows/macOS, retaining the protected branch's required `frontend` name through an all-platform success gate. Fresh composed frontend **115 passed**, TypeScript/Vite/API/Prettier passed with only Node/system PATH and no Python override/venv activation; worktree-local ignored .venv uses the existing project interpreter. Ruff/format (87 files), source contracts, baseline and whitespace checked; backend/migrations/contracts unchanged, previous full 583/1 evidence not rerun for this tooling change. Native Windows/cross-platform evidence will come from current-head CI. No model/send/real-data/deployment change; #25 remains Draft awaiting #24 and independent review.

## PR #23 independent repair review and D-02 compatibility — 2026-10-14

Rechecked Andy's d6f3acd maintenance/dispatch fix independently. The original PostgreSQL barrier repro, adjusted only for candidate identity selection, passes for both accepted and unknown responses: **2 passed**, one submission and no automatic resend. Native PostgreSQL send/approval/migration **90 passed**. The author's personal-device acceptance is attributed to the author; the reviewed voice outcome remains unknown, and this review performed no live send.

Main advanced through #24 to 40614a4. Resolve main.tsx and both progress conflicts by retaining the exported D-02 App and paired records. Preserve sending under WahaMessages, bind its adapter to the selected API base, include send modules in App DOM tests, and update paired real-send startup instructions. A regression checks upload/preview/original-key recovery after a route change. These are authored frontend compatibility edits; backend production/contracts/migrations match d6f3acd unchanged. Fresh composed frontend **97 passed**, API/Prettier/TypeScript/Vite, Ruff check/format **91 files**, source contracts, baseline **80 Markdown / 935 links** and whitespace passed. Independent Linux full-suite dependency installation is still pending with no result; verify final composed CI before merge. No real data/model/phone/send/QR, original database or deployment operation.

## PR #23 expiry cleanup serialization — 2026-10-14

Reproduced the new P1 using synthetic PostgreSQL interleaving: one provider submission was incorrectly stored as cancelled after stale cleanup. Cleanup now uses dispatch's Account/Connection locks and a fresh state/expiry/dispatch-marker check. Sending tests: **59 passed on disposable PostgreSQL**, including both ordering outcomes and preservation of accepted/unknown results without another submission. Full PostgreSQL backend: **646 passed / 1 platform skip**; after strengthening test callback assertions, the six affected cleanup tests passed again. Frontend **63 passed**, typecheck/build, API type check, formatting, applicable Ruff, generated contracts and baseline (**69 Markdown / 414 links**) passed. See [sending evidence](role-a-waha-sending.md). The original live voice uncertainty remains unchanged; independent review is still required.

## PR #23 live sending acceptance — 2026-10-14

Owner-operated Windows/native x86 live testing on `863bd09` now covers the eleven declared message kinds through the gateway and the quoted/manual/assisted/exact-policy entry points; physical observations are operator reports, while database checks use state metadata only. Text/image/PDF/audio/sticker/location/contact/poll/reaction/video accepted records exist; original voice remains unknown without an ID despite reported phone playback. Possible-delivery review released later work without replay. Stale-context cancellation, manual cancellation, policy revocation and total send-permission cancellation of an unapproved draft were observed. MP4 playback was reported normal after the pinned Chrome switch. See [actual scope and limits](role-a-waha-sending.md); this is not blanket receipt/codec/Agent/production certification.

Existing private database backed up and migrated/checked at 0014; original session volume retained. Only original ingress/worker/monitor and the video browser were prepared. Private artifacts and the owner's unrelated Oracle planning files are excluded. Documentation-only follow-up: baseline/link and source-contract checks run; earlier `863bd09` full backend 634 passed/10 skipped, final migration 12 passed and frontend 63 passed remain dated evidence, not rerun results. Independent rereview of the final PR head is still required; Ready for review does not dismiss CHANGES_REQUESTED or authorize a merge.

Final state checked after video playback: total send permission **disabled, version 4, zero authorized chats**; the single exact-policy record is revoked with one use retained. Across 18 acceptance actions, 14 were accepted, three cancelled before submission and the one reviewed voice outcome remains unknown. No pending send remains. These counts contain no content or recipient identities.

## PR #23 compatible with approval main — 2026-10-14

Merged main `c5c22ef` (#22) into sending head `4917d3c` in an isolated worktree; the owner's separate Oracle planning branch and all its pending files were untouched. The latest Role B review is LGTM with process notes, not a new code defect. Other reviewers' review states/comments remain theirs to update; duplicates were not removed.

Resolved worker, migration-test and bilingual progress conflicts while retaining approval generation in Replay/live extraction and all sending paths. Own API echoes suppress extraction/replies and use main's `OWN_SEND_ECHO` diagnostic; context advancement, C draft supersession and preservation of already-dispatched A outcomes remain covered by both suites. C approval remains separate from A send consent/outbox; no execution bridge or model activation was added.

Additive **0014_merge_approval_send** joins unchanged shared `0013_merge_approval_media` and `0013_merge_media_send`. Migration regressions cover both merge heads and preserve C approved records, sending permission versions/cancellation fences and existing data. Regenerated domain/OpenAPI/frontend types from merged source. Upgrade `head` and run Alembic `check` before rebuilding new code; no private installation was migrated.

Actual local evidence: full Windows backend **634 passed / 10 skipped** (9 PostgreSQL-dependent cases, 1 unsupported-platform case); final migration-only regressions after the extra approved-record assertion **12 passed**. Frontend **63 passed**, API/format/TypeScript/Vite build passed. Scoped Ruff/format (**46 files**), source contract check, baseline (**69 Markdown / 410 links**), whitespace and disposable SQLite upgrade/check to one head passed. Windows checkout line endings were normalized only in the isolated copy; no content-only format change. SQLite is not PostgreSQL locking proof. New GitHub CI and independent rereview remain required; PR stays Draft. Existing Starlette/httpx warning remains. No real phone/send/media/model, credentials, QR or deployment was accessed.

## PR #23 review recovery notes — 2026-10-14

The two latest Role B comments repeat the same nonblocking review. Confirmed that one-action worker iterations and unknown-outcome review are intentional, not automatic-resend defects. Added a bilingual recovery runbook covering tracked-file deletion errors versus orphan cleanup rollback, non-atomic filesystem/database cleanup, hourly worker maintenance and exact-ID versus no-ID receipt recovery. The existing sending UI already exposes lookup/unknown review; the separate C/D business bridge remains pending.

Added two synthetic HTTP/database regressions: failed unlink preserves the expired reference until successful retry; deletion followed by database rollback leaves a missing-file reference that a subsequent purge clears. Both verify that expiry still denies content access. Production code/contracts/migrations are unchanged. Focused sending suite: **55 passed / 1 PostgreSQL skip**; applicable Ruff/format, contract export check, baseline (**69 Markdown / 410 links**) and whitespace checks passed. No real send, phone, provider, model or deployment was accessed. No new PostgreSQL or crash-durability claim; frontend unchanged and not rerun. PR stays Draft; owner's pre-existing uncommitted diagnosis sections are excluded.

## PR #23 compatible with merged #21 — 2026-10-13

Merged main `e066b0c` (PR #21 final head `e7a2b8f`) into the sending branch, preserving both sides' code, tests and progress history. Resolved migration-test and bilingual documentation conflicts. The processor seam, isolated PDF parser and immutable media content-stop decision remain intact; model tasks and sending outbox identity/authority stay separate. B's real model remains disabled, with C action bridging and physical sending still pending.

Additive **0013_merge_media_send** joins unchanged 0011/0012, leaving one migration head. Tests cover upgrading either branch and preserving replay rows, sending permission version/cancellation fences and legacy media stop markers. Upgrade head/check before running this code; no user database/session/installation was migrated or enabled.

Fixed the independently reproduced upload race: fresh owned/allowlisted sending authorization is checked under the account/connection lock before file/row persistence. The original control/permission versions also bind the stream, blocking pause/regrant and send revoke/regrant. Five failure regressions assert zero rows/blobs, with normal uploads retained. Public contract shapes are unchanged and were regenerated/checked from source.

Actual local evidence: full Windows backend **607 passed / 10 skipped** (9 PG-dependent checks and 1 unsupported-platform check); focused sending/media-stop/migration **79 passed / 1 PG skip** before the final migration-preservation assertions. Frontend **63 passed**, types/format/TypeScript/build, applicable Ruff/format, baseline (**69 Markdown / 410 links**) and disposable SQLite upgrade 0013/check passed. SQLite is not PostgreSQL locking proof; final-head CI and independent re-review remain required. Existing Starlette/httpx warning remains. Synthetic bytes, mock transports/models and DOM only; no real sending, media, model, QR, deployment or private configuration change. PR remains Draft, retargeted to main after integration; the owner's uncommitted diagnostic sections are excluded.

## PR #24 missed Python portability feedback addressed — 2026-10-14

First matrix CI passed all 90 tests on Windows, including the no-Python-PATH regression, and passed Mac/Linux frontend checks. Windows format check exposed missing LF attributes for `.mjs` and `.html`; add explicit repository attributes and remove the ineffective global checkout workaround. Preserve the branch-required frontend aggregate. Check the rerun before claiming all-platform acceptance.

The earlier Will review already identified the default `python` PATH dependency; it was missed while validation added the project's venv to PATH. Address the renewed P2 on a90a9b6 with an explicit test interpreter selector: this checkout's `.venv/bin/python` (POSIX) / `.venv/Scripts/python.exe` (Windows), or an explicit `GIGMATE_TEST_PYTHON` override. Missing/unusable paths fail with platform-specific setup guidance; no global alias fallback or skipped tests. Four regressions include a real Node child running the entire seven-case environment suite with PATH pointing to an empty directory and no override, plus executable override, missing venv guidance and invalid override rejection. The existing project venv is exposed through an ignored worktree-local symlink for local validation. Paired guides document checkout/worktree setup. CI explicitly creates pinned Python 3.12.10 venvs and runs frontend checks on Linux/Windows/macOS with LF checkout.

Also address the P3 alias warning: only when legacy GIGMATE_API_URL actually supplies the isolated target, warn about that meaning and direct users to explicit real/isolated variables; routing and separation guards remain unchanged. Local evidence: **90 frontend tests passed**, including the PATH-empty child; normal npm build/checks ran with only Node/system tool paths and no Python override/venv activation. TypeScript/Vite/API/Prettier, Ruff check/format (85 files), source contracts, baseline (77 Markdown / 909 links) and whitespace pass. Cross-platform CI results must be checked on the new head, not inferred from this Mac run. No backend/migration/generated source or real provider/model/send/deployment change; full backend/Docker/phone tests not rerun. Synchronize this helper/CI/docs into #25; independent rereview remains required.



## PR #25 follows merged C approvals and repaired D-02 — 2026-10-14

Synchronize #24 **a90a9b6** and accepted main **c5c22ef**, including C’s independently accepted repeated-reissue fix. Keep both sides of the migration tests and paired evidence. Published **0013_merge_approval_media** and **0014_media_approvals** remain unchanged; additive no-op **0015_d03_approval_heads** joins them. Extend retained migration cases through either existing merge point, keeping replay/connection/evaluation records, no drift and one head. Update current bilingual dependency/manual/acceptance wording; older dated evidence stays historical. The conservative same-source/context UI repeat restriction remains, while C’s backend defect is fixed. Approval/storage/source review behavior is otherwise unchanged.

Fresh composed evidence: frontend **110 passed**, TypeScript/Vite/API/Prettier, Ruff check/format (**87 files**, including setup runner), generated contracts, baseline (**79 Markdown / 928 links**) and whitespace pass. Native PostgreSQL migration suite **10 passed**. Supported Linux Docker + PostgreSQL-configured full backend **583 passed / 1 platform skip**, existing Starlette/httpx warning; some extraction fixtures remain SQLite. Production backend source/contracts match accepted main; only this candidate’s additive migration composition differs. No real WhatsApp/model/send, browser/privacy/device test, original database upgrade or deployment. Retarget #25 to main now that #22 has merged; remain Draft awaiting #24 and independent review. Existing local runtimes were not upgraded.


## PR #25 follows the D-02 caller fix — 2026-10-14

Merge #24 **2564182** into this approval candidate, retaining both languages' parent/storage evidence and the existing approval UI, journal recovery and migration join. Current A startup callers and the synthetic setup frontend now share the parent's explicit targets/default and fictional-data labeling. Fresh composed verification: **110 frontend tests passed**, TypeScript/Vite/API/Prettier, Ruff check/format (**85 files**), generated contracts, baseline (**79 Markdown / 928 links**), two focused Python setup-environment tests and whitespace checks passed. Existing Starlette/httpx warning remains. Backend production source/migrations/contracts and approval storage behavior are unchanged by this synchronization; the earlier 576/1 Linux/PostgreSQL full suite is historical, not rerun for this caller change. No full Docker setup/real phone/model/send/deployment test. #25 remains a stacked Draft pending #22/#24 and independent review.


## PR #24 current WAHA caller migration — 2026-10-14

Address peer review P2 on c0a0d96: current A integration/message-sync startup instructions now use `GIGMATE_REAL_API_URL` plus `GIGMATE_DEFAULT_ENV=real`, in both languages and macOS/PowerShell commands. Separate isolated backend provisioning remains required. D-01 dated acceptance records are preserved. The setup runner's frontend pins its disposable 18802 ingress, filters private backend/model configuration from the frontend child environment, and enables a development-only synthetic-provider label. This special self-check retains connector navigation with fictional-data/non-scannable-QR guidance, disables switching and the second proxy, and requires an explicit target/default. It never selects the maintainer's real backend implicitly. Ordinary isolated testing remains business-only; same-port/remote-target protection and production `/api` behavior remain intact.

Fresh evidence: **85 frontend tests passed**, including current documented shell configurations, custom ingress, actual runner environment helper, synthetic proxy restriction and actual App labels/navigation/request paths. TypeScript/Vite, API/Prettier, Ruff check/format (**81 files**, including the changed runner), generated contracts, baseline (**77 Markdown / 906 links**) and diff whitespace pass. Focused Python setup-environment tests **2 passed**, with the existing Starlette/httpx warning. No backend domain/route/migration or generated contract changed. Full Docker setup runner, full backend suite, native Windows, real phone/model/send and deployment were not rerun; earlier evidence remains dated. Synchronize this parent into #25 before publication; independent rereview remains required.

## PR #25 storage review and synchronized parents — 2026-10-14

Synced reconciled #24 c0a0d96, including accepted main e066b0c, into #25; retained both sides of the three remaining migration/evidence conflicts. The P2 from sh0redry's issuecomment-6145958029 is fixed: default storage acquisition is inside a guarded function body, with separate guarded journal read/write/cleanup paths. Denied access leaves reads working and mutations blocked; no memory-only fallback. Cleanup failure after a verified response preserves the original journal, blocks fresh intent and permits original-key recovery only after restoring access/reopening. A different journal from another mount is never deleted. Nine new API/actual-component cases cover getter, getItem, setItem and removeItem refusals, unknown-request preservation, read-only rendering/zero POSTs and exact-key recovery.

Inherited A media and C approval migrations now coexist in this composed candidate. Add no-op **0014_media_approvals**, joining unchanged 0012_waha_media_stop and 0009_approval_actions; preserve C's unresolved reissue implementation and do not modify #22's branch. Extend migration retention tests through both existing leaf parents with unique-head, preserved replay/connection/evaluation/media-stop records and Alembic drift checks. Regenerate domain/OpenAPI/frontend types from the combined source, never hand-edit generated output. Any future parent migration changes must be reconciled again before main merge.

Evidence: **105 frontend tests passed**, TypeScript/Vite/API/Prettier, scoped Ruff/format (83 files), generated contracts, baseline (79 Markdown / 928 local links before this note) and whitespace passed. Supported Linux Docker + PostgreSQL-configured full backend **576 passed / 1 platform skip**, one existing Starlette/httpx warning; after adding explicit drift assertions, affected PostgreSQL migration suite **6 passed**. Extraction fixtures may still use SQLite, so not every lock path is proven. No actual browser privacy settings/device test, real model/chat/send, existing database or deployment change. #23's latest 99228ca is peer-reviewed and records the upload/main compatibility correction; old race reports are historical, C/A sending bridging remains pending. #22 is unchanged and peer-reviewed; per instruction no duplicate review/comments on others' PRs. #25 remains Draft until #22's reissue fix and #24 land, followed by independent review.


## D-03 approval candidate and repository review — 2026-10-13

Implemented the approval portion of [D-03](role-d-stage3-acceptance.md) on `codex/d03-approvals`, composed from pending C #22 (`8ef89ac`) and D-02 #24 (`5ba294a`). Exact recipient/body/source/expiry/version review, explicit consent, reason-bound local reject/cancel, history, conservative reissue and account/environment-scoped original-key unknown-result recovery. Approved remains unsent; C/A sender bridging and end-to-end dispatch/reconciliation remain pending. No backend/model/generated/migration changes in the D-03 commit. Paired operation/learning/map/roadmap/index/acceptance docs updated.

Fresh checks: **91 frontend tests passed**, no failures/skips; TypeScript/Vite, API/Prettier, generated contracts, baseline (76 Markdown / 893 local links before this evidence insertion) and whitespace passed. A fresh owned PostgreSQL schema upgraded to 0009/check without drift; authenticated synthetic conflict + deterministic worker + real HTTP/Vite browser verified explicit checkbox, approved/not_submitted, history and reload/relogin persistence. Default 749 px viewport had no horizontal overflow or console warnings/errors. No real chat/model/send/QR or existing deployment/database operation.

Reviewed current #21 `e7a2b8f`: independent Linux Docker/PostgreSQL-configured suite **559 passed / 1 skipped**, including the previous three independent repros; native targeted interruption/resource tests **32 passed / 11 platform skips**. The native full suite's 12 PDF refusals reflect the declared unsupported macOS parser boundary; never claim that full run passed. Ruff/format (79 files), contract/baseline and all six head CI checks passed. [Approved](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/21#pullrequestreview-5501660753), resolved the two verified original review threads, marked ready and merged under Kyrie's explicit acceptable-PR authorization as `e066b0c`. Real-model activation remains off; real-account/native/physical acceptance stays pending. Primary main fast-forwarded to this remote head; unrelated local learning/user/status files preserved with ignored backup and recoverable scoped stash.

#22 `8ef89ac`: original PostgreSQL-configured suite **390 passed** and contracts/baseline passed; added repeated-expiry/reissue regression **failed with HTTP 503** from its duplicated unique trigger. Old echo/uncertain-extraction/expiry-write/conflict-basis findings are corrected. [New request changes](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/22#pullrequestreview-5501636922), not merged. #23 `6e01279`: source/dependency review confirms upload consent is checked before streaming but not revalidated against allowlisted chats before persistence; missing current #21 synchronization/C action bridge/final checks. [Request changes](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/23#pullrequestreview-5501637234), retains Draft; no new full #23 suite or real-send acceptance claimed. #24 remains for Andy's merge. GitHub connector review writes returned integration 403; the existing authorized local gh identity successfully published the reviews.

Four open issues reviewed (read-only; no fabricated completion or issue comments):

| Issue | Review / dependency |
| --- | --- |
| [#1 onboarding](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/issues/1) | Still needs another teammate's independent fresh-clone report; agent tests cannot close it. Replay-button onboarding steps need adapting to the current developer fixture workflow after #24. |
| [#7 creation](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/issues/7) | Important P0 proposal: C local manual creation first, D-04 form next; B prefill optional. Planned contract is not implementation. No creation/status route added to D-03. |
| [#10 provider startup / evaluation CI](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/issues/10) | Evaluation is already in both current CI Ruff commands; startup provider validation still absent from worker entrypoint. Partial fulfillment, not closed. |
| [#12 calendar export](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/issues/12) | Optional after P0; requires C owned read-only .ics route then D button. Agree confirmed-event/timezone/missing-location and repeated-import behavior, then actual device/ownership tests. No external sync or implementation in this batch. |


## PR #22 approval actions review follow-up (role C) — 2026-10-13

## PR #24 compatibility after approval backend merge — 2026-10-14

Merge accepted main **c5c22ef** (#22) into D-02. Only the paired progress documents conflict; retain both C's reissue/main-compatibility records and D's earlier evidence. Backend production/migrations and generated contracts match main; no authored backend change. Fresh frontend **85 passed**, TypeScript/Vite/API/Prettier, Ruff check/format (**85 files**, including setup runner), source-contract export, baseline (**77 Markdown / 906 links**), focused setup-environment Python tests **2 passed** and whitespace checks pass. The just-completed independent C full-suite 577/1 is previous review evidence, not rerun here. No real phone/model/send/database/deployment operation. Synchronize this parent into #25 and retain published migrations with an additive join for the now-landed C merge point; independent review still required.


Not in scope and unchanged: approval UI (D), real sending and the bridge from C actions to A's send gateway (`ActionRow(state=approved)` is not send authority and the conversation UUID is not a provider chat ID), order cancel/complete commands. Migration `0009_approval_actions` follows `0008`; if #21 (0009/0010) merges first, an additive merge revision is needed.

Evidence: `pytest apps/backend/tests/test_approvals.py` **18 passed** on SQLite and on a local PostgreSQL 16; full SQLite suite passed; full PostgreSQL run shows the same WAHA timing-related failures as unchanged main in that local environment and no approval/workflow failures. Ruff/format, contract export, frontend API check and bilingual baseline passed. No real WhatsApp, send, model or deployment was touched.

## PR #24 current WAHA caller migration — 2026-10-14

Address peer review P2 on c0a0d96: current A integration/message-sync startup instructions now use `GIGMATE_REAL_API_URL` plus `GIGMATE_DEFAULT_ENV=real`, in both languages and macOS/PowerShell commands. Separate isolated backend provisioning remains required. D-01 dated acceptance records are preserved. The setup runner's frontend pins its disposable 18802 ingress, filters private backend/model configuration from the frontend child environment, and enables a development-only synthetic-provider label. This special self-check retains connector navigation with fictional-data/non-scannable-QR guidance, disables switching and the second proxy, and requires an explicit target/default. It never selects the maintainer's real backend implicitly. Ordinary isolated testing remains business-only; same-port/remote-target protection and production `/api` behavior remain intact.

Fresh evidence: **85 frontend tests passed**, including current documented shell configurations, custom ingress, actual runner environment helper, synthetic proxy restriction and actual App labels/navigation/request paths. TypeScript/Vite, API/Prettier, Ruff check/format (**81 files**, including the changed runner), generated contracts, baseline (**77 Markdown / 906 links**) and diff whitespace pass. Focused Python setup-environment tests **2 passed**, with the existing Starlette/httpx warning. No backend domain/route/migration or generated contract changed. Full Docker setup runner, full backend suite, native Windows, real phone/model/send and deployment were not rerun; earlier evidence remains dated. Synchronize this parent into #25 before publication; independent rereview remains required.


## PR #24 compatibility with merged main — 2026-10-14

Fetched and confirmed primary main/origin/main at e066b0c; unrelated local docs preserved. #22 is unchanged at 8ef89ac and #23 updated to 99228ca, but both have peer review comments; per Kyrie's instruction no duplicate review/comment or changes to those PRs. #24 merges accepted main #21 without rewriting source/migrations/generated artifacts. Resolve four conflicts by retaining both environment/media test fixtures and paired evidence; add missing media modules to App tests. The inherited media adapter now binds apiBase when created, including private preview/download and exact-key retries, so real-environment media never falls back to the isolated root proxy. One meaningful adapter regression added; **80 frontend tests**, types/Vite/API/format, applicable Ruff (79 files), generated-contract/baseline and whitespace checks pass. Backend source is exactly main's accepted implementation; no real provider/model/send/database/deployment operation. #25 must take this updated #24 before its storage review fix is published; C approval integration remains pending #22.


## Consolidated D-02 PR preparation — 2026-10-12

Kyrie now requests pushing and opening a PR for the completed D-02 frontend branch. This supersedes the earlier commit-only instruction; dated no-PR records below describe their original stage. The candidate combines sourced business review/calendar/tasks, removal of user demo controls, development environment switching and isolated business-only navigation, with paired beginner/user/reference documentation. Fresh pre-submission checks: **75 frontend tests passed**, TypeScript/Vite build, API consistency, Prettier, generated contracts, baseline (**74 Markdown files / 873 local links**) and diff whitespace passed. No backend/schema/migration changes; backend pytest evidence below is historical, not rerun for submission. Independent review and main merge remain pending.

## Isolated frontend uses business workspace only — 2026-10-12

Remove WhatsApp navigation and connection-page mounting in isolated testing; retain it for actual connection environments and published deployments. Isolated sign-in explains fictional business practice. Existing App regression now verifies business-only navigation and no connector reads, while the real-environment regression retains the connector path. **75 frontend tests**, TypeScript/build, API/format and bilingual baseline checks passed; browser verified the isolated signed-in page has no WhatsApp button. Update paired user/learning guides. Frontend-only change; no backend/contract/migration/runtime or WAHA operation. Local commit only, no PR/push.

## D-02 development environment switching — 2026-10-12

Restore public default development account/password hints with blank inputs. A persistent banner labels actual local WAHA/business use versus fictional isolated data, shows its loopback target and switches through full navigation/relogin. Busy operations block switching; all adapters bind their destination. Cookies have distinct names/paths and only the selected session is forwarded; control attempts are namespaced so switching preserves unknown requests without retries. Invalid/remote/same-port configuration fails. Published bundles use deployment `/api` without development switching or default-password content. No backend source/contract/migration change or user replay button. Update paired operation/learning/acceptance docs; only local commit, no PR/push/main merge.

Evidence: **75 frontend tests passed**, including two synthetic real-HTTP backend cookie/logout isolation, legacy-cookie rejection, preserved CSRF/origin, adapter binding, fresh signed-out state, busy blocking and origin-rejection guidance. TypeScript/Vite, API/format, contract generation, bilingual baseline and whitespace checks passed. Browser verified isolated 18012 login/persisted fictional v4 orders, actual 18702 login, round-trip switching/cleared inputs/no old account page and 749 px layout/no console errors. An ignored local Compose override added only loopback 5178 to ingress trusted origins. Initial API recreation omitted the installation database override and briefly targeted the unavailable default; restored the original worker-owned 54349 target and verified health/login. Existing worker/monitor/provider services and provider/session/consent configuration were preserved; no phone pairing/control/discovery/authorization operation or business mutation was performed. Different ports cannot prove different databases: operator provisioning remains required. Backend unchanged; preceding pytest evidence was not rerun.

## Product UI cleanup and Kyrie beginner learning update — 2026-10-12

On `codex/d02-workspace` after `4665692`, removed D-01 preview/simulated connection controls, simulator implementation/props/styles and user work-order replay controls. App now has blank credentials, authenticated business/connection navigation, business landing, password clearing and truthful empty/unsupported-state guidance. Backend replay/fixtures remain for isolated developer tests; no data deletion, backend/generated contract/migration or live configuration change. This is partial D-05 polish, not final product acceptance. Kyrie reports team pairing works; no new real-phone acceptance was performed.

Updated bilingual [user guide](role-d-frontend-user-guide.md), [beginner learning guide](kyrie-learning-guide.md), [file map](kyrie-file-atlas.md) and indexes. Learning guide replaces acronym-first explanations with a booking story, six initial concepts, small code lessons, exercises/answers and later vocabulary lookup. Preserves original seven dated public screenshots and full reference; 1.1 source is backed up in ignored local-data. Notes main versus unmerged D worktree clearly.

Actual evidence: **67 frontend tests passed**, including two new real-App/synthetic-HTTP regressions for blank sign-in/no demo bypass, rejected login with no business reads, honest empty orders, owned connector path and CSRF logout/password clearing. Previous cross-page authorization, unknown outcomes, multi-chat provenance/review invalidation and conflict tests still pass. TypeScript/Vite, `check:api`, `format:check`, export consistency, bilingual baseline and whitespace checks passed. Browser against the retained isolated PostgreSQL/API/worker environment verified blank login, two-tab business landing, preserved v4 data, connector empty state, no demo controls, logout/relogin and narrow layout. DOM/isolated runtime evidence is not real WAHA/mobile/Windows or model/send acceptance. Backend code unchanged; prior 372 PostgreSQL-configured tests are preceding evidence, not a new run. Local commit only; no new push, PR or main merge. The documented CI Ruff scope passes (56 files); an extra all-scripts scan finds pre-existing unused sys/formatting in unchanged check_baseline.py, left outside this frontend batch.


## D-02 business workspace — 2026-10-12

Formalized Kyrie's D-01 through D-05 plan and implemented the D-02 workspace on main `bbb0074`: sourced details/all linked conversations, search/status, explicit version-bound schedule review, internal calendar and task/history filters, with fictional replay separated. No backend/contracts/migrations changed. [Acceptance and actual evidence](role-d-stage2-acceptance.md), [roadmap](role-d-development-roadmap.md), [desktop assessment](role-d-desktop-feasibility.md). Desktop packaging is assessed only, not implemented.

Evidence: **65 frontend tests**, TypeScript/Vite, frontend API/format, applicable Ruff, generated-contract check, baseline and whitespace checks passed; unchanged backend **372 PostgreSQL-configured tests passed** with one existing warning (some extraction fixtures use SQLite). Disposable schema migration/no-drift and browser/API/separate-worker flow verified conflict blocking, explicit v3→v4 confirmation/calendar/tasks, source jump, cancelled history, reread persistence, account isolation and 320/375/1280 responsive behavior. No real WhatsApp/model/send or existing-installation change. Independent PR/E review and physical/native-device acceptance pending.

Reviewed open #21 (`d000b26`, original **500 passed**) and #22 (`e79ef7b`, original **387 passed**): one added PostgreSQL regression per head fails. #21 loses in-flight model uncertainty on cancellation and accepts reissue; #22 regenerates reply work on outgoing API echoes. Both received `REQUEST_CHANGES` and remain unmerged. Existing passing suites/CI do not resolve these findings. Local main was already at origin/main `bbb0074`; unrelated local documentation and original D worktrees were preserved.



## PR #22 second review round: reissue rounds and main compatibility (role C) — 2026-10-14

- **Repeated reissue (P2, Andy and Kyrie):** expire → reissue → expire again without a new message → reissue again returned 503, because the second round rebuilt the same `<change>@<context>` trigger and hit its unique constraint. Each reissue round now gets a durable identity, `<change>@<context>~<replaced action id>`; a row can be reissued only once (afterwards it is no longer the newest), so rounds never collide. Same-key replay returns the original result, reusing a key for another payload returns 409 `IDEMPOTENCY_CONFLICT`, older rounds return 409, and one active draft per order is kept. Regression: `test_repeated_expiry_rounds_can_each_be_reissued` (503 without the fix).
- **Main compatibility after #21:** merged `main` (`e066b0c`) without rewriting either branch. Added the additive merge revision **0013_merge_approval_media** (parents `0009_approval_actions` and `0012_waha_media_stop`, no schema change). `test_merge_revision_joins_approval_and_media_branches` upgrades a database from either parent with data to the single head and checks rows and both branches' tables are kept. Conflicts in `test_waha_migration.py` and both progress notes resolved by keeping both sides; generated contracts/types re-checked from source with no drift.

Evidence: full SQLite suite **569 passed, 9 skipped**; approval and migration tests also pass on local PostgreSQL 16; Ruff/format (the pre-existing `scripts/check_baseline.py` F401 on main is unrelated), contract export check, frontend API check and baseline passed. No real WhatsApp, send, model or deployment.

## Work-order creation and key-items rule (role C) — 2026-10-13

Stacked on PR #22. Adds `POST /work-orders` (`CreateWorkOrderCommand`) and the contract section 3 key-items rule.

- **Creation:** merchant creates an order from an owned, allowlisted conversation; `summary` 1–120 characters (blank rejected). Each given value names the customer message(s) that said it (`schedule_sources`, `address_sources`); sources must be current revisions in this conversation and messages the customer sent (`direction: incoming`); the merchant's own reply or an API send echo returns 422. A blank address (spaces or tabs only) returns 422 and never counts as confirmed. Missing values stay `missing`. A timed schedule must be in the future and must not overlap a confirmed appointment (409 `SCHEDULE_CONFLICT` with `work_order_ids`). Without `confirm_additional_order`, a conversation with an open order returns 409 `OPEN_ORDER_EXISTS` with those IDs. Creation is serialized per account and idempotent; an audit record is written.
- **Key-items rule:** an order is `confirmed` only when a timed schedule and an address are both confirmed **by the merchant and by the customer**. Confirming a proposal whose `customer_confirmation` is not `confirmed` (for example a relative date the provider resolved) writes the value but keeps the field `proposed`, so the item stays open; a confirmed order whose key item now awaits the customer, or whose time is replaced by a date without a time, returns to `pending_confirmation`, its calendar entry becomes tentative and its generated preparation task is cancelled (previously the date-only case returned 500). Values the merchant enters at creation cite the customer's own message and count as customer-confirmed; a date-only value stays `proposed`. A timed schedule alone blocks the slot (formal calendar entry) but the order stays pending with no preparation task; a date-only schedule (at creation or through confirm) is a tentative entry and is never conflict-checked (previously confirming a date-only proposal failed). Orders confirmed before this rule (seed data without address) are not demoted.
- **Open-item drafts:** whenever an order is created or confirmed and is still `pending_confirmation`, one `send_text` draft (trigger `open_items`, reason codes in `open_items`: `missing_schedule`, `verify_schedule`, `missing_time`, `missing_address`, `verify_address`) asks only for the open items and echoes unverified values, e.g. 「你好，想跟你确认一下：你说的是 10/17 吗？几点方便？见面地址是？」. It replaces older unsent drafts (`superseded`); the last confirmation closes it (`resolved`). After a new message it follows the existing hold/reissue rules; reissue rebuilds the questions from the order's current open items (409 if nothing is open). Trigger identity is `open_items:<order>:v<version>:<codes>`, or `open_items:<replaced action>:r<context>:<codes>` for a reissue round, so repeated rounds never collide and the value stays within the 128-character column.
- **Conflicts:** cancelled or completed orders no longer occupy their time slot.
- Not implemented: `from_proposal_id` (role B has no `new_work_order` assignment yet), per-job recognition, deferral and its follow-up task (needs role B to mark deferred items), cancelling drafts when an order is cancelled or completed (with the planned status command), provider `draft_text` as the body (role B's prompt v1 defines it as a merchant summary).

Evidence: `test_create_order.py` **30 passed** (24 original + 4 regressions from the first #26 review: outgoing source rejected, blank address rejected, confirmed → date-only reopens instead of 500, trigger codes parsed from the right; + 2 from the 10/16 review: a timed change the customer has not confirmed leaves the calendar entry tentative and the slot free, and it becomes formal again once the customer confirms). On local PostgreSQL 16, `test_create_order.py`, `test_approvals.py` and `test_workflow.py`: 70 passed. After merging main `53991dc` (#23, #25): full SQLite suite 673 passed, 12 skipped; single Alembic head `0016_d03_sending_heads` (no new migration in this PR); Ruff/format, contract export, baseline, frontend API check and typecheck passed. The PostgreSQL run covers these three files only, not concurrent requests. No real WhatsApp, send, model or deployment.

## PR #22 approval actions review follow-up (role C) — 2026-10-13

PR #22 (`lena/approval-actions`, head `e79ef7b`) adds role C approval actions: a schedule proposal overlapping a confirmed appointment creates one `send_text` draft (`pending_approval`, fixed template, 24 h expiry); GET /actions, GET /actions/{id}, approve (202, exact snapshot hash, versions and sources), reject and cancel (local only, reason kept). Approval only persists the decision; nothing is sent. Reviews by Kyrie (changes requested) and Andy were addressed:

- **API send echoes (P1/P2):** a trusted WAHA event with `source=api` still advances the context and supersedes older drafts at ingestion, but the worker completes it as `OWN_SEND_ECHO` without extraction, so it can never create a reply.
- **Unclear extraction is not proof (P1):** the automatic "same question again" step was removed. After a new message only clear outcomes act automatically (new conflict → new draft; free time → `answered`). Otherwise the newest superseded or expired question is `reissuable` and the merchant may call POST /actions/{id}/reissue with the current `expected_context_version`.
- **Expired + edited source (P2):** ingestion marks an expired draft whose source changed as `source_changed`; reissue re-checks sources and refuses it.
- **GET expiry overwrite (P2):** GET /actions and detail only compute an `expired` view; expiry is written only on locked rows (commands, ingestion, which now locks the actions it updates).
- **Conflict basis changed:** approve and reissue re-check that the triggering proposal still overlaps a confirmed appointment; otherwise 409 `APPROVAL_STALE`.

Not in scope and unchanged: approval UI (D), real sending and the bridge from C actions to A's send gateway (`ActionRow(state=approved)` is not send authority and the conversation UUID is not a provider chat ID), order cancel/complete commands. Migration `0009_approval_actions` follows `0008`; if #21 (0009/0010) merges first, an additive merge revision is needed.

Evidence: `pytest apps/backend/tests/test_approvals.py` **18 passed** on SQLite and on a local PostgreSQL 16; full SQLite suite passed; full PostgreSQL run shows the same WAHA timing-related failures as unchanged main in that local environment and no approval/workflow failures. Ruff/format, contract export, frontend API check and bilingual baseline passed. No real WhatsApp, send, model or deployment was touched.
## PR #21 review: persistent content-stop decision — 2026-10-13

Independently reproduced the new P2 in four synthetic cancel/pause-resume + immediate/repeated-unknown lookup cases: reconciliation erased the only stop marker and a later valid result became public. The job now persists its first `content_stop_reason` separately from state, errors and control versions. Subsequent lookups retain that decision, never call process again and never publish the stopped request's output or restore review. Unknown outcomes still block a new request; a known valid return releases the gate as cancelled and permits only a new explicit intent.

Additive **0012_waha_media_stop** follows unchanged 0010, avoiding the separate sending branch's 0011 number. Upgrade head/check before running new code. The migration preserves visible stop reasons and conservatively flags pre-upgrade unknown/reconciling jobs whose decision may already have been erased; it cannot undo previously published results. Those need operator review. #23 must reconcile migration ancestry after #21 lands. Public contracts are unchanged; bilingual media/API notes explain these limits.

Actual automatic evidence: Windows full backend **548 passed / 9 skipped** (8 PostgreSQL-dependent cases and one unsupported-platform case), with migration/backfill/downgrade and existing media/PDF tests. Final four regressions also pass after adding the explicit-new-intent assertion. Disposable SQLite upgrade to 0012/check has no drift; SQLite does not prove PostgreSQL locking. Frontend **57 passed**, generated types, format, TypeScript/build, applicable Ruff/format, contract export and baseline passed. CI on the new pushed head must independently confirm PostgreSQL and the OS matrix. Existing Starlette/httpx warning remains. No real model/media/send, QR, deployment or user database/session operation; the sending branch and its two uncommitted documentation sections remain untouched. PR stays Draft for independent review and manual acceptance.

## PR #21 PDF resource isolation batch

Production PDF parsing now uses a private child with a 20-second default wall budget, 512 MiB memory budget, bounded input/output and one parser per worker. Windows attaches limits to a suspended real base interpreter (not a venv launcher); Linux uses hard memory/CPU limits and parent-death binding. A PID handshake precedes data handoff. No model/connector/database environment is inherited, input is not staged, UTF-8 is fixed and IPC results are validated. Native macOS fails closed; use the Linux Docker backend. This is resource isolation, not a filesystem/network sandbox or malware scanner.

Known PDF refusal codes are persisted before vendor submission. The worker heartbeat runs independently of parser/model waits. A private before-submit callback revalidates permission/lease/source after local preparation, preventing a model call when the task was cancelled during parsing. No new schema or migration. Media Compose exposes trusted limits to API/worker; CI adds native Linux/Windows/macOS resource checks (macOS validates refusal, not native parsing).

Actual Windows evidence: real memory allocation over a 128 MiB cap is refused, timeout kills/reaps the owned process, crashes/output overflow/invalid packets fail, wrong PID cannot receive data, keys are not inherited, Unicode IPC and heartbeat continuity pass. Full regression before the final pre-submit callback: **542 passed / 9 skipped** (8 PostgreSQL checks plus unsupported-platform test). Final affected parser/task/authority cases: **40 passed / 1 platform skip**; remaining media compatibility cases **124 passed / 1 PostgreSQL skip**. Frontend **57 passed**, types/format/TypeScript/build, Ruff/format, contract export and disposable SQLite migration 0010/check passed. Existing Starlette/httpx warning remains. New matrix CI and independent review must finish on the pushed head. No real media/model/send, QR, deployment or original DB/session operation; the owner's sending branch and uncommitted progress sections are preserved.

## PR #21 PDF integration and model interruption correction — 2026-10-12

Integrated teammate PDF branch `0d91ad1` into the existing media PR, preserving its local parser, dedicated business prompt, dependency pin and Unicode documentation repair. Added server-enforced partial coverage for missing page text and early text-limit refusal before reading another page. Corrected the segment-limit explanation: it is independent of total text. Scanned PDFs remain refused; no hard parser CPU/memory sandbox or actual model activation is claimed.

Fixed the independent-review P1: cancellation/revocation and expiry retain possibly submitted processing/reconciliation request identity and the active attachment gate; late uncertain results remain blocking and late content is discarded even after regrant. Read-only reconciliation cannot overlap the original live lease; cancelling queued reconciliation retains prior uncertainty. A definite original return or explicit pre-submit processing refusal can release the gate without restoring content. Expiry cleanup uses the same account/connection locking order as task mutations and completion. No new schema fields/migration or forced resend endpoint were needed. E must independently verify PostgreSQL interleavings and any still-open source-context lookup limitations.

Actual automatic evidence: full backend **520 passed / 8 PostgreSQL-only skipped** before the final expiry-lock refinement; final affected media tests **70 passed / 1 PostgreSQL-only skipped**. Frontend **57 passed**, API types/format/TypeScript/Vite build, applicable Ruff/format, contract export and disposable SQLite migration 0010/check passed. New interruption and PDF-bound regressions cover unknown/success/pre-submit refusal, cancel, pause/regrant, source change, expiry, pending/running reconciliation, partial coverage and early stopping. Models remain disabled; no real media/model/send, QR, deployment or user DB/session changes. The owner's sending branch and its two uncommitted progress edits are preserved. This updates PR #21 only, not main or PR #23.

## Real PDF parser: two-layer extraction — 2026-10-12

`gigmate.media.pdfparse` replaces the `MEDIA_PDF_PARSER_PENDING` stub with a real local parser (`pypdf==6.20.0`, added to `pyproject.toml` and `requirements.lock`). Layer 1 parses pages locally with bounded I/O: at most 200 pages, per-page text split into at most 4000-character chunks that keep the page number, at most 100000 characters total. `MEDIA_PDF_PAGE_LIMIT`, `MEDIA_PDF_TEXT_LIMIT`, `MEDIA_PDF_NOT_PARSEABLE` and `MEDIA_PDF_NO_TEXT_LAYER` (scanned, no text layer) all refuse **before** any vendor request, so they map to `ProcessingUnavailable` and nothing is charged; nothing is silently truncated. Layer 2 ships the extracted pages to the chat vendor with the dedicated `role_b_media_pdf_v1.txt` prompt (version header 1.0.0, overridable via `GIGMATE_MEDIA_PDF_PROMPT_PATH`); the model only contributes coverage / summary / suggestions / unresolved_questions and any `segments` key in its output is ignored — page text is bound locally, so the model can never retype, merge or invent it, and suggestion `source_indices` are validated against the local segments by the contract. Blank pages inside an otherwise readable PDF surface as an unresolved question instead of faking coverage. This batch also repairs the mojibake the 2026-10-11 entries left in `docs/zh/role-b-extraction.md` and `docs/zh/progress.md` (the corrupted paragraphs are restored in Chinese).

**Tests**: 9 new PDF cases in `test_media_processor.py` — local binding proven by injecting a `segments` key into the model response; no-text-layer / garbage-bytes / 201-page / oversized-total refusals all verified to make **no** vendor call; 9000-char page splitting; blank-page unresolved question; post-parse vendor 5xx → `ProcessingUncertain`; bad `source_indices` → uncertain. File passes 50/50; full backend suite re-run green; Ruff check/format clean; contract export and baseline checks unchanged.

**Honest limits**: the implementation still ships inactive (`_ENABLED=False`) and no real model request was made. Scanned/image-only PDFs refuse rather than silently OCR (that needs a vision-capable vendor, still unverified). Explicit model capability / per-route credential verification, timestamp/timezone grounding, prompt-injection fixtures and real vendor/codec acceptance remain open from the 2026-10-11 correction list.

## PR #21 teammate media integration and main compatibility — 2026-10-11

Reviewed the teammate comments: factory process/reconcile callability and constructor exception handling were already fixed in `a5aa0a1`. Integrated B's `b5d7e84` inactive media seam, then latest main `bbb0074`; progress conflicts were combined, preserving A and B histories. No sending changes from `Andy_WAHA_multitype_sending` are included.

Additional boundary fixes: PDF processing explicitly pending instead of binary-to-text decoding; default unverified vision route and custom missing endpoint refuse before client creation; UTF-8/90k TXT preflight; unknown origin refused; prompt encoding fallback; client closure; stable uncertain logs; strict output/source-index validation without lossy truncation/reindexing; complete ASR text retained with unknown coverage; smoke refusal/unknown exits nonzero. Test patches restore client factories through monkeypatch and use real UTF-8 synthetic TXT, not PNG bytes labelled TXT. The 14 added review cases and B tests total **54 passed** after final corrections. The whole-backend run before the last two smoke regressions/minor boundary edits was **490 passed, 8 skipped**; final affected tests were rerun. Frontend **57 passed**, API/format/TypeScript/Vite build, applicable Ruff/format, contract export, baseline and whitespace checks passed. Disposable SQLite upgrade to 0010/check found no drift. PostgreSQL locking and real model/phone acceptance were not performed; one existing Starlette/httpx warning remains.

B remains `_ENABLED=False`; PDF parsing, actual vision/audio model capability, per-route credentials, timestamp grounding, prompt-injection and vendor request-id reconciliation are activation work. No real media/model/customer/QR/deployment was accessed. PR #21 remains Draft; only its own branch is updated. The owner's two uncommitted progress-file edits on the sending branch were preserved.


## Reviewed PR #20 merge and sending compatibility — 2026-10-10

Independently rechecked PR #20 head `1dc716f`: all 42 extraction tests passed, including the combined #18 prompt/evidence fixes, closed skeleton gate, isolated operator/live-origin gate tests, fake-client request, smoke exit codes and metadata serialization. Required GitHub checks were green. The PR was approved and merged to main as `bbb0074`; the implementation remains inactive and its provenance, endpoint, retry/lease, date and diagnostic activation gates remain required.

Current `Andy_WAHA_multitype_sending` includes that main through merge `e7cdcfb`. Both bilingual progress histories were preserved when resolving the merge. All 48 pre-sync development files were backed up and restored; the sending batch was uncommitted and unpushed at sync acceptance; the owner subsequently authorized a local commit, without a push. Combined verification: **490 backend tests passed, 9 PostgreSQL-dependent tests skipped**, **63 frontend tests passed**, TypeScript/Vite build, frontend API/format, applicable Ruff check/format, contract export, baseline and whitespace checks passed. Disposable SQLite migration to 0011/check found no drift. One existing Starlette/httpx warning remains. No real-model call, real WhatsApp send, deployment change or PostgreSQL lock verification was performed. The local backup and safety stash are retained.

## WAHA sending batch 1 — 2026-10-10

Implemented on `Andy_WAHA_multitype_sending` from media PR #21's `a5aa0a1`; after independent PR #20 re-review, latest main `bbb0074` is included through compatibility merge `e7cdcfb`. Separate merchant send consent, eleven payload adapters, private header-based uploads/preview, immutable approval/outbox, exact-content policies with merchant-approved work-order association, all-linked-order/source revision pins, bounded queue/rate/storage, cancellation fences and explicit unknown review/receipt lookup are implemented. A late original response survives lease recovery through an immutable dispatch token. Actual payload.source, raw SDK ID objects and empty reaction responses are handled; unsupported Chromium video fails before submission. Optional pinned Chrome overlay is an explicit choice (AMD64 emulation on Apple Silicon), not applied automatically. See [delivery and unified acceptance](role-a-waha-sending.md).

Final automatic evidence: **467 backend tests passed, 9 skipped** (SQLite; PostgreSQL-dependent checks not executed), **63 frontend tests passed**, TypeScript/Vite production build, frontend generated API/format, applicable Ruff check/format, contract export check, baseline (**69 Markdown files / 408 local links / 13 valid / 7 rejected fixtures / 12 synthetic scenarios**) and whitespace checks passed. Disposable SQLite Alembic upgrade to 0011 and check reported no new operations. Public Chrome manifest was inspected without pulling/running it. Synthetic HTTP/worker/DOM/MockTransport evidence covers authorization, exact approval, context/C-version/source changes, unknown outcomes, late receipts, no resend/echo loop and cross-remount request recovery; media signatures are not codec/phone proof. One existing Starlette/httpx deprecation warning remains.

Docker Desktop Linux engine is unavailable; current-head isolated PostgreSQL/live socket/actual WAHA/physical browser/Apple Silicon and E independent acceptance remain pending. No real model, autonomous Agent trigger or actual WhatsApp send was performed. B supplies real generation/triggers; C business confirmation remains separate. Original private profile/database/session/allowlist/containers were not upgraded or enabled by this batch. Migration 0011 is required before rebuilding the API/worker, and send permission remains explicitly opt-in. The owner authorized a local commit after compatibility verification; no push or sending PR was requested. Media PR #21 remains separate.

## PR #21 processor factory review correction — 2026-10-10

Factory loading now requires callable process/reconcile methods before model submission and preserves constructor exceptions separately from configuration errors. Validation: 20 isolated factory tests passed; 52 media/evidence tests passed, with one PostgreSQL concurrency test skipped without a configured test database. Ruff check/format, contract export check, baseline and whitespace checks passed. No live model request, real media read, deployment or frontend change was performed.

## B media processor: real-model seam implementation — 2026-10-10

Built on top of A's WAHA media ingestion branch (`pr-21-review` →
`william/role-b-media-processor`). Implements the `MediaProcessor` seam that
PR #21 deliberately left empty so A could merge without depending on B. Ships
the real-model processor with the same two-gate safety pattern as
`LLMProvider`:

* Module-level `_ENABLED` flag (default `False`) — the shipping default
  refuses every call before reading any environment variable.
* `GIGMATE_MEDIA_LIVE=1` operator switch — required in addition to the
  flag to actually contact a vendor.
* `GIGMATE_MEDIA_API_KEY` must be set; otherwise `ProcessingUnavailable`.
* `GIGMATE_MEDIA_ALLOW_LIVE_ORIGIN=1` is required to send real customer
  attachments to the model; synthetic origin bypasses the gate.

Routing covers the four accepted types: PNG / JPEG / WebP → OCR (chat
completions with vision input), Ogg / MP3 / WAV / M4A → ASR (audio
transcriptions), PDF → chat completions, plain text → chat completions.
Anything outside that set is refused before the vendor is contacted.

`scripts/smoke_media.py` is the operator-side manual smoke (not in CI). It
requires both gates to be open and prints the parsed proposal JSON.

**Tests** (41 cases in `apps/backend/tests/test_media_processor.py`): two-gate
safety per axis (seam flag, live switch, API key, live origin), MIME routing,
per-vendor call shape, coercion validation, 4xx / 5xx → `ProcessingUncertain`,
network error → `ProcessingUncertain`, malformed JSON → `ProcessingUncertain`,
`reconcile()` returns `None` when closed and when no vendor lookup is wired,
security boundary (`MediaInput` carries no credentials; processor does not
mutate the input), factory entry point resolves through the standard
`module:AttrName` syntax.

**PR #21 regression coverage**: ran the existing `test_waha_media.py`,
`test_waha_media_evidence.py` and `test_waha_migration.py` after the
implementation lands — 56 passed / 1 skipped, same as the PR description.
No A-side behaviour was changed.

**Lint / format / contracts / baseline**:

* `ruff check apps/backend/src/gigmate/media scripts/smoke_media.py` — clean.
* `ruff format --check apps/backend/src/gigmate/media scripts/smoke_media.py` —
  clean.
* `scripts/export_contracts.py --check` — no changes to generated files;
  processor reads existing `WahaMediaResult` / `WahaMediaSegment` /
  `WahaMediaSuggestion` contracts, adds no new contracts.
* `scripts/check_baseline.py` — clean.

**Honest limits**:

* Real vendor round-trip not exercised; the suite is mock-based with
  `_FakeClient`. A real call requires the operator to flip `_ENABLED=True`
  and supply `GIGMATE_MEDIA_API_KEY` plus a vendor endpoint.
* ASR vendor is `openai` by default because DeepSeek does not expose a
  transcription endpoint; the processor refuses ASR with
  `ProcessingUnavailable` when only chat-completions credentials are set.
* `reconcile()` returns `None` because chat-completions vendors do not expose
  a stable request-id lookup; the worker must wait for a manual retry.
* No prompt-injection regression suite for media attachments yet; this is
  carried as an open follow-up.
* PostgreSQL/隔离 HTTP-worker 套件 was not re-run for this branch; SQLite
  is the only environment verified here.

**Side fix in this batch**: `apps/backend/src/gigmate/extraction/evaluator.py`
had a cwd-relative `_resolve_manifest_path` that broke `test_extraction.py`
when pytest was invoked from `apps/backend/` instead of the repo root. The
fix anchors the manifest path to the repository root (`parents[5]`); without
it the full backend suite reports 1 failure even though every individual
behaviour is correct. This is an isolated, well-documented change that does
not alter evaluator semantics.

## A media batch 2: time evidence and reviewed handoff — 2026-10-10

Built on `cb11935` with latest merged main/PR #16 retained. A implemented separate provider message sending time (never backfilled from event/observation), merchant-selected validated per-request IANA timezone, frozen durable processing context and B DTO additions; additive 0010 follows unchanged 0009. Added version/hash/result-bound source review and a protected read-only WahaMediaEvidence 0.1.0 endpoint. Suggestions link to source segments; the page explains unknown dates and exposes business handoff only after review, suppressing mismatched/expired context displays. Old unbound reviews require rereview, not model resubmission. Source receipt identity/fingerprint semantics remain intact. B real OCR/ASR/parsing/GenAI and C work-order promotion/sending remain pending; no PR #18 implementation or authority was imported. [Protocol and one-batch manual steps](role-a-media-ingestion.md).

Automatic evidence: complete backend suite **395 passed / 8 skipped**, using SQLite (not PostgreSQL locking evidence), including 17 new media-evidence cases and the 0009→0010 upgrade preserving null legacy sending times/job contexts. Existing migration branches upgrade/downgrade without data loss. Initial test fixture selected the wrong seeded conversation and assumed a different corrupt-file HTTP code; assertions were corrected to the owned conversation and existing MEDIA_INTEGRITY_FAILED/503, then the full suite passed. Frontend **57 passed**, including actual mounted media review/source links/version mismatch/pause clearing against a synthetic API fixture and timezone preservation across lost responses; TypeScript/build, generated API, format, backend Ruff/format, source contract export and baseline passed. A disposable SQLite Alembic upgrade/check also passed. No real phone/browser/model/parsing/network-lock behaviour is claimed.

Docker Desktop Linux engine was unavailable (named pipe absent), so the PostgreSQL/isolated HTTP suite could not run. No actual database/WAHA deployment/session/authorization/file/model/send was changed. Current source requires 0010; the previously recorded deployment remains on 0009. Physical four-format previews, B's real processor, C consumption and E independent acceptance remain outstanding. No commit/push for this development batch.

## PR #16 / media branch compatibility — 2026-10-10

PR #16 merged to main as `d6b298f`; synchronized latest main into `Andy_WAHA_media_ingestion` while retaining all media implementation. Resolved three overlapping files by retaining complete chat-pagination and media CSS rule sets and both bilingual progress records. Extended the actual workspace DOM test's module compilation to include WahaMedia/waha-media-api; otherwise the newly added pagination tests cannot load the media-enabled workspace. No backend, migration, generated contract or model behaviour changed in this synchronization; PR #18 remains unmerged.

Independent isolated compatibility evidence: frontend **56 tests passed**, TypeScript/production build, generated API drift and format checks passed. On Windows, checkout CRLF was normalized to the repository's LF for the format check; no functional content was changed by normalization. Media backend **35 passed / 1 PostgreSQL-only skipped** (SQLite), applicable backend Ruff/format, contract export and bilingual baseline passed (66 Markdown files, 377 local links). Docker Desktop Linux engine was unavailable, so no fresh PostgreSQL/HTTP or real-phone/browser acceptance is claimed. No real account, QR, chat, media, model or deployment operations performed.

## A media ingestion / B contract delivery — 2026-10-10

Branch Andy_WAHA_media_ingestion from 56e482e; retained prior uncommitted runtime-recovery documents. User explicitly confirmed B has no real adapter and requested A's plumbing/contract first. Implemented owned consented image/audio/PDF/TXT downloads, private bounded blobs/hashes, protected previews/downloads, attachment versions, durable stages/leases/retry/cancellation, unknown-model read-only reconciliation, reloadable jobs and source review bound to attachment/context/exact result job. Source/permission changes suppress output and cache reads; intact bytes are reused, damaged caches refetched under explicit consent. B owns real OCR/ASR/parser/GenAI; A supplies a server-only factory seam with strict segments/suggestions and no business authority. B unset fails clearly without fake AI results. Added 0009, source-generated contracts/types, opt-in Compose/shared non-root volume and bilingual handoff/ADR 0006.

Final automatic evidence: **385 PostgreSQL-configured tests passed**, including three migration paths and concurrent media-worker publication; some B fixtures remain SQLite and are not locking evidence. **15 actual isolated HTTP/API/worker/evaluation checkpoints** passed (four media transports/previews plus missing-B handling), evaluation **7/7**, Alembic check and dedicated cleanup passed. Synthetic audio/PDF samples prove transport/signature checks only, not decoders/parsers. Final SQLite media module **35 passed / 1 PostgreSQL-only skipped**. Frontend **48 passed**, generated-API drift, formatting, TypeScript and production build passed; backend Ruff/format, export, baseline and whitespace/private-value scans passed. Initial fixture import/state/header assertions were corrected, then final suites passed. Browser tool failed to start Node runtime twice; no automated page visual/real-format acceptance claimed.

Local own-account preparation: original DB upgraded to 0009/check passed, pre/post enabled/control_version/authorized-chat IDs identical. API/worker rebuilt with --no-deps and media enabled, B factory unset; original provider/session/binding/database/monitor retained. New volume required appuser ownership (0700); corrected and verified actual non-root write/remove, then image initialization fixed for fresh installs. Deployed media module hash matches final source. Workspace/login/capabilities all 200; enabled=true, processor_configured=false. Provider WORKING, pipeline_ready=true, control version 9, one authorized chat and **zero real media jobs/files**. Original global provider downloads remain false. No real files/chats/QR fetched, sending, provisioning, incident acknowledgement or model calls. Physical image/audio/PDF/TXT acceptance and B real-model/independent E review remain required. No commit/push.

## Existing local WAHA runtime recovery — 2026-10-10

Follow-up stale-page diagnosis: provider remained WORKING with fresh connected/pipeline_ready samples; direct ingress setup and latest operation were 200/succeeded, control_version 9 after the user's later actions. The 5173 frontend listener had stopped, leaving the loaded browser page unable to refresh and its authorization view marked stale. Restored Vite as a hidden background process rooted at apps/web, targeting 18702. After the launch command exited, page/login/setup/latest-operation via localhost:5173 all returned 200; setup was WORKING, sample_stale=false, available=true and no active operation. Refresh/relogin/reload saved authorization on the user's page; do not clear unresolved original requests blindly. No application source or real authorization changes were made by this follow-up.

Operator-authorized repair of the original installation: Docker restart/resume recorded all five WAHA services exited with 255; their restart=no policy left them stopped while the original database recovered with unless-stopped. Independently, the persisted provider FAILED sample preceded that exit window; safe log analysis identified repeated WEBJS null.on initialization errors, but did not establish the original triggering cause. Starting the same containers with the same session/binding/database restored STARTING then WORKING without a QR, image upgrade, callback replacement or consent change. Set only these existing local containers to unless-stopped; private local-data/waha-a02/restart-policy.override.yaml preserves the policy for future Compose recreation. Shared Compose defaults remain unchanged; include that private override after waha.compose.yaml and waha-ingress.compose.yaml for this installation. Explicit stop remains an operator choice.

Runtime evidence: provider WORKING/WEBJS, state connected, enabled/live_connected/pipeline_ready true, four components healthy, pending/processing/failed jobs zero, **7 content-free HTTP checks passed**. Control version remains 7 and authorized chat count remains 1. Original DB/session volumes retained; no original files/chats/QR read, sends, provisioning, incident acknowledgement or historical database repair. Historical 26 review issues remain separate; resumed health does not prove missing-message recovery. Original frontend restored on 5173 targeting ingress18702; use localhost:5173 for WAHA and 127.0.0.1:18080 for the separate order demo to separate hostname-scoped browser cookies. No source implementation, migrations, dependencies or shared restart defaults changed. Documentation/configuration validation only; no commit/push.

## PR #18 llm-skeleton review follow-up — 2026-10-10

Owner review of PR #18 (`WillW27/role-b-llm-skeleton`, head `78151a6`) asked for two code corrections before merge plus a PR-description fix. Both code corrections are applied on the PR branch; the PR body is a GitHub-side edit the author must still make.

- **Prompt-config fallback (P2):** `LLMProvider._read_prompt_version` now falls back to `0.0.0-skeleton` on a missing file, `OSError`, non-UTF-8 bytes, a missing `prompt_version:` header line or an empty header value, recording a human-readable cause in `_prompt_load_error`; `propose` surfaces it as a `needs_review` outcome with the `llm:prompt-malformed` note. The empty-version (`ValidationError`) and non-UTF-8 (`UnicodeDecodeError`) cases previously escaped into the worker's `PROCESSING_FAILED` retry path with no evidence; a worker regression now asserts the job ends `EXTRACTION_NEEDS_REVIEW` with a persisted proposal/trace.
- **Live-gate inversion:** the gate is now a positive opt-in. With `GIGMATE_LLM_LIVE` off the provider refuses at the provider layer with `llm:live-gate-off` even when the vendor/model are configured; only with the gate on does control reach `_invoke_model` (still a stub, returning `llm:seam-pending`). Previously the gate-on path refused early and the gate-off path reached the seam, so filling `_invoke_model` alone would have called the model with the gate closed. The origin trust boundary is now checked first, unchanged in effect.
- The bundled prompt still reads `prompt_version: 0.1.0`; `case-007-live-origin-with-fixture-text` and the evaluation-manifest semantics are unchanged.

Actual evidence (isolated worktree of `78151a6`): `pytest apps/backend/tests/test_extraction.py` **33 passed** (was 25; +8 regressions: override/missing/empty/missing-header/non-UTF-8 prompt, gate-off and gate-on spies, malformed-prompt worker evidence); full `pytest apps/backend/tests` **356 passed, 7 skipped**. Ruff check and format, `scripts/export_contracts.py --check` and `scripts/check_baseline.py` passed. Tests ran on SQLite; the 7 skips are PostgreSQL-only locking tests, so no PostgreSQL locking is proven here. No real model was invoked, no real key read, no live traffic touched. The PR description correction is not part of the git diff.

## D01 chat-list review follow-up — 2026-10-10

Kyrie explicitly authorized merging Andy's PR #14 and extending D documentation edits to these shared bilingual progress records. PR #14 head `56e482e` was independently rechecked and approved from the D account, then merged into main as `ab52d3e`; local main was fast-forwarded. Earlier Draft references below are historical. PR #16 now targets main, with that main included without conflicts. Its diff contains only frontend tests/dependency lock plus D documentation and these progress records; Andy/WAHA, B/C, generated files and contracts are unchanged. Original `Kyrie_Frontend` / `c702f0c` remains intact.

- **D01-CHAT-TYPE:** canonical direct/group labels and filters remain authoritative. Current source says “个人聊天”; the review's `ConnectionWorkspace.tsx:934` reference was not the row label.
- **D01-CHAT-PAGE:** three new automated DOM integration regressions mount the real `ConnectionWorkspace`, `ChatChoices` and live HTTP adapter against a stateful synthetic fetch fixture. They exercise cross-page and group-filter selection, page-size changes, the exact complete PUT selection/version/consent, server reread, component remount, global withdrawal, no automatic discovery from paging/filtering, and explicit load-more retaining an offset of 100 and hidden selections. They also verify real IDs behind missing-name fallbacks remain selectable/withdrawable. These are component/API-fixture integration tests, not a real browser/backend end-to-end or disk-persistence test. `jsdom` is pinned as a test-only dependency; production dependencies and application behavior are unchanged by this review follow-up.
- **D01-CHAT-NAME:** direct phone labels still show the supplied number plus “未提供昵称” in the owned authenticated workspace. The label is not asserted to be a nickname; this batch does not introduce masking or claim missing names are recovered. Empty/authorized name fallbacks refer to genuine canonical UUID choices; no fake empty choice is created, and missing names must not prevent withdrawing consent. Real provider nickname resolution remains upstream work, with no real contact or pairing data in fixtures/tracked files.

Actual evidence: **53 frontend tests passed** (50 preceding + 3 DOM regressions), `check:api`, `format:check`, all six test-file formatting checks, TypeScript and Vite build passed; lock installation/audit, source contract consistency, baseline and whitespace/scope checks passed. PR #14 pre-merge independent verification used the unchanged runner: **349 PostgreSQL-configured tests**, **10 isolated HTTP/worker/evaluation checkpoints**, evaluation **7/7**, Alembic check and disposable cleanup passed; applicable Ruff/format passed. Some B fixtures use SQLite; this does not establish all PostgreSQL locking paths. No real account/session/authorization/history/media operation or deployment update was performed. Windows native acceptance and real nickname recovery remain unverified. PR #16 is ready for independent re-review; a review request/comment is not an approval, and it remains unmerged until independent approval and applicable checks are satisfied.

## PR #14 media-revoke correction — 2026-10-10

Independent P2 review against 59b8e14 was reproduced on current 691567b: revoke normalization replaced the resolved canonical provider ID with a short alias, leaving the original caption visible. Before correction the full-reference control passed and short-reference case failed (two rows). Revoke now keeps existing.provider_message_id. No schema/API/migration changes. Parametrized regressions verify one revoked snapshot, stable single HTTP timeline entry, no caption restoration by a later bounded history job, duplicate receipts/revokes without context advancement or business jobs. Additional alias-replay assertions verify full/short references for the same receipt resolve to one snapshot.

Evidence: PostgreSQL-configured suite **349 passed**, disposable HTTP/worker **10 checkpoints**, evaluation **7/7**, Alembic check and dedicated cleanup passed. SQLite sync module **30 passed / 1 PG-only skipped**; final additional alias-replay assertions **2 passed** in SQLite. Some B fixtures remain SQLite; no new locking claim. Applicable backend Ruff/format, source contract export, bilingual baseline and whitespace checks passed. Frontend unchanged; preceding compatibility evidence remains **45 passed** with build/type/API/format checks. No real media/history/authorization/QR/deployment changes or private database repair performed. This prevents new revoke events from creating alias tombstones; already affected installations need separately scoped reconciliation. PR #14 stays Draft for own-account acceptance and independent review.

## D01 / message-sync compatibility — 2026-10-10

Publication: PR #15 passed normal protected-main approval/checks and merged as 1336c60. Verified compatibility commit 33ebacd is retained on Andy_WAHA_message_sync; latest main is included without replacing its message-sync features. Local main is fast-forwarded to origin/main. PR #14 is retargeted to main after synchronization, retaining only additional message-sync/compatibility work. Earlier dependency-branch references below are dated publication history.

Isolated integration of PR #15 head 1d198e9 with message-sync 59b8e14 resolves the two frontend overlaps. Preserves D01 saved-authorization reload/withdrawal, authority/expiry guards, original-request persistence and replay store; retains message-sync pagination, loaded search/type filters, timeline and metadata/sync backend. Restored discovery retains original offset/limit/version/key and returns choices/next cursor; the UI preserves existing unsaved choices and does not automatically dispatch another page. Added regressions for lost later-page response, adapter recreation, new-page blocking until reconciliation, exact retry, next-page continuation, custom saved limit and invalid stored pagination.

Actual evidence: **45 frontend tests passed**, generated API checks, source/test formatting, TypeScript and production build passed. **347 PostgreSQL-configured backend tests**, **10 isolated HTTP/worker checkpoints**, evaluation **7/7**, Alembic check and scoped cleanup passed. Some B fixtures remain SQLite and do not prove PG locks. Backend Ruff/format, contract export, bilingual baseline and whitespace checks passed. The first runner attempt stopped because Docker was not running; started installed Docker Desktop and completed the runner. Checkout CRLF caused formatting warnings for unchanged files; normalized only checkout line endings (no semantic/index diff), then format checks passed. No real WAHA QR/content/authorization/configuration was changed. Real phone/native Apple Silicon/group/media and independent E gates remain pending. Remote #15 merge and current-branch synchronization follow this verified integration.

## WAHA review corrections — 2026-10-09

Fixed configuration-dependent withdrawal and discovery replacing valid choice IDs. Keeping/reducing authorization no longer requires provider configuration; new grants and reauthorization still do. Discovery updates labels while preserving unexpired IDs and original TTL, retains unseen valid options, and replaces expired candidates. Ownership/CSRF/version checks and context invalidation remain; configuration-free withdrawal also cancels sync and records exclusion intervals. No migration or contract changes. Checkpoint c1b638f precedes these uncommitted fixes. Equivalent baseline fixes are prepared in the isolated Andy_WAHA_upgrade worktree at local-data/waha-review-pr11, without message-sync dependencies; the baseline fixes are now committed as 99e73b1 and pushed to PR #11; current fixes were committed as 7dc1bf0. The message-sync PR targets Andy_WAHA_upgrade until PR #11 merges, so its review diff contains only additional work.

Final PostgreSQL-configured suite **347 passed** and disposable HTTP/worker **10 checkpoints**, evaluation **7/7**, Alembic check and cleanup passed. SQLite full run **339 passed / 7 skipped** preceded the additional sync-withdrawal test; the final sync module separately passed **28 / 1 skipped**, and control module **27 / 1 skipped**. The upstream worktree control module also passed **27 / 1 skipped** (PostgreSQL concurrency skipped). Frontend **12 passed**, API drift/format/TypeScript/build, backend Ruff/format, contract export, baseline and whitespace checks passed. Synthetic regressions cover actual missing config, mismatched secret, full/partial withdrawal, reauthorization denied, CSRF/stale versions, two browser clients, unchanged expiry and expired-ID replacement. Real authorization/configuration was not changed. These fixes need no phone interaction; pending real history/group/media and independent E review remain separate acceptance work.

## Bounded WAHA message-sync batch — 2026-10-09

Created Andy_WAHA_message_sync from ebf9398; no new commit/push. Delivered provider chat pagination/loaded search/type filters, owned chronological timeline with stable display/canonical source IDs, durable bounded history/gap/source read jobs, cancellation/progress/reissue, page leases/backoff/permission rechecks, recorded pause/removal exclusions, group participant/reply provenance, metadata-only media/captions/ACK/edit/revoke and private verified legacy database profiles. Migration 0008 and source-generated contracts/types updated; event 0.1 text pipeline unchanged. User explicitly deferred original media reading and GenAI; no bytes/URLs/quoted bodies/connector keys sent to frontend/models. [Complete scope/manual steps](role-a-message-sync-acceptance.md), [ADR](adr/0005-bounded-waha-observations.md).

Final PostgreSQL-configured suite **340 passed**; three migration upgrade routes and new concurrent sync claims use isolated PG schemas. B extraction fixtures remain SQLite and are not lock evidence. SQLite suite **333 passed / 7 skipped**; frontend **12 passed**, API generation/drift, TypeScript/production build and formatting passed. Disposable actual HTTP/API/worker runner **10 checkpoints** passed including bounded history/media metadata, source lookup without fake revision/job/issue clearing, worker restart and evaluation CLI **7/7**; Alembic schema check and scoped cleanup passed. Earlier fixture registration and media error propagation regressions were fixed, then full suites passed. Synthetic browser verified live/history/audio timeline, explicit historical consent/repeated read with duplicate counts, and withdrawal clearing displayed content/selection followed by explicit restoration. Only synthetic screenshot saved to ignored local-data. Applicable Ruff/export/baseline/whitespace/private-value checks passed.

Real local preparation: original DB on 16433 migrated from 0007 to 0008, schema check passed, pre/post connection authorization/version/chat metadata identical. Original provider/session volumes retained and provider not restarted; ingress/worker/monitor rebuilt with --no-deps. Doctor healthy; authenticated GET setup/sync-jobs/source-gaps all 200; fresh connected/pipeline_ready=true, queues/failures zero. Real history tasks count was zero; no contacts/timeline/history/files/QR fetched automatically, no consent changes or incident acknowledgements. Physical history/group/media format, long-query pause/restart, native Apple Silicon and independent E review remain manual. The current PR #11 integration baseline is preserved; a later PR should include only new branch work after main synchronization.

## PR #9 synchronization and unified compatibility acceptance — 2026-10-09

Latest main d6e70eb is included in Andy_WAHA_upgrade via f166084; local main now matches origin/main. User-authorized prior integration checkpoint **0e22486** committed after restoring all pending files from retained stash c2d6d15. Follow-up fixes are included in this PR; real-account acceptance remains pending: added 0007_merge_waha_extraction with both existing parent heads (no shared migration rewrites); Windows extraction fixtures now use pytest-owned files and guaranteed engine disposal; bilingual A/B handoff and exact legacy/team manual steps updated. Generated contracts remain synchronized after the real merge.

Actual automatic evidence: **310 passed** with TEST_DATABASE_URL pointing to disposable PostgreSQL 17.9; migration tests used three isolated PostgreSQL schemas to verify routes from 0004, B's 0005 evidence head and A's 0006 sample head, preserving replay rows, paused connection/counters, A's control version/sample and B's evaluation record. Full SQLite fallback **304 passed / 6 skipped**; targeted Windows extraction+migration tests **22 passed**. B's extraction unit fixtures still use SQLite even in the PostgreSQL-configured suite and are not locking proof. Eight real HTTP/worker/evaluation checkpoints passed, including HMAC live-origin reception → durable needs-review proposal/trace with no business change, paused reception denial, worker restart, ownership and evaluation CLI with **7/7 synthetic cases** persisted. Alembic check passed; only disposable test resources cleaned. Frontend **9 passed**, check:api, format, TypeScript and production build passed. Ruff check/format, contract export check, baseline and whitespace checks passed.

Initial Windows test errors were reproduced as open delete-on-close NamedTemporaryFile locking, not a WAHA runtime failure. First PostgreSQL retest exposed a JSON assertion inherited from SQLite (object vs serialized text); corrected semantic equality without altering application data, then full suite passed. Docker Desktop was started for the tests; no user installation schema upgrade, provider takeover, real QR fetch/send, authorization change or incident acknowledgement was performed. Real phone pairing/text mutations, real permission denial/restoration, native Apple Silicon pairing and independent E review remain manual. Preparation and one-batch checklist: [integration acceptance](role-a-integration-acceptance.md).

## Unified merged-PR adaptation — 2026-10-08

On Andy_WAHA_upgrade after main d31aa7d/merge 20611ce: D's UI now uses the durable authenticated backend for connection/QR/discovery/authorization/pause/recovery and recovered-issue review. Removed the second Vite/Python control path, preserving unresolved legacy restart journals through explicit durable migration. Added versioned migration 0006 for provider samples; read-only controls no longer advance authorization versions. STOPPED missing engine is accepted only after pinned server-version/WEBJS verification. C's task preparation title and due instant now agree across DST and midnight. Generated domain/OpenAPI/types and bilingual handoff updated. Preexisting manual-evidence edits were preserved. No new commit/push in this batch.

Actual evidence: **288 PostgreSQL tests passed**, **282 SQLite passed / 6 PostgreSQL-only skipped**; six actual isolated HTTP API/worker workflow checkpoints plus Alembic schema check and disposable cleanup passed. Frontend **9 tests passed**, generated API check, TypeScript, format and production build passed. Export synchronization, baseline, scoped Ruff and git whitespace checks passed. Browser tested discovery/save/removal, pause/resume, STOPPED recovery/QR display and explicit unknown reconciliation in the synthetic environment. Database confirmed reviewed recovered issue with both audit rows retained and active issue untouched. A fake one-pixel PNG is not phone-pairing evidence. Real account phone tests, native Apple Silicon pairing and independent E review remain manual gates. No real sends, authorization changes or incident acknowledgement were performed in this batch; the user's real database/session volumes were not removed. Current upgrade/run/manual steps: [integration acceptance](role-a-integration-acceptance.md).

## Committed setup protocol and real local environment checks — 2026-10-07

Snapshot cf14815 committed, not pushed. Full isolated PostgreSQL suite now **273 passed** including five architecture tests; actual disposable HTTP API/worker six workflow checkpoints and scoped cleanup passed. Preserved gigmate-replay_postgres-data and waha session/config volumes, restored the existing database on unreserved localhost 16433 through an ignored Compose override, upgraded original gigmate_waha_a03 to 0005 and Alembic check passed. Rebuilt live API/worker/monitor with internal database port 16433. All components healthy/pipeline_ready=true; provider WORKING/business hook matching; seven HTTP checks passed. Real setup/inspect/discover, same-key replay, CSRF and other-account denial verified with safe outputs only. Existing-session connect succeeded without remote takeover. Contact discovery created expiring private metadata, but no allowlist mutation, actual pause, QR retrieval, message sending or incident acknowledgement. Fifteen historical recovery issues remain unacknowledged. Phone text mutation and new QR/manual grant/revoke/pause tests remain for the operator; precise steps and local-only client are in the bilingual setup acceptance. Post-commit evidence documents updated locally, not included in cf14815.

## Apple Silicon compatibility audit — 2026-10-07

Teammate reported Apple Silicon, without failing command/log. Confirmed root contributors: Windows-only command examples and the pinned WAHA 2026.9.1 index containing linux/amd64 plus an attestation, not arm64. Registry inspection confirmed same-version native arm-2026.9.1 index b4216daddb7d5c1eb3ab99e608b76a005ec7523e766f923939d229718df4aafb with linux/arm64; Python 3.12.10-slim includes arm64. Added explicit ARM Compose override, daemon-architecture selection in team up/stop (including Rosetta/remote-daemon distinctions), UTF-8 private file reads, and bilingual Mac commands. No engine/version change or session migration. Seventeen team tests passed, including amd64/x86_64/arm64/aarch64 selection and unknown architecture rejection; actual x86/ARM Compose rendering checked image/platform/WEBJS without outputting private values. Native Mac pairing/runtime has not been run here; exact teammate failure still requires their command/error. This fixes known portability gaps, not proof of every Mac setup. No commit/push.

## Local WAHA product setup backend batch — 2026-10-07

Delivered [setup API agreement and unified acceptance](role-a-setup-api-acceptance.md): owner/CSRF/version-checked setup, async connect/recover/inspect/discover, private QR, opaque expiring choices, explicit selection consent, pause/resume and GET-only unknown-result reconciliation. Migration 0005_waha_controls adds independent durable intents/candidates/control_version; generated models/OpenAPI/frontend types refreshed. Worker persists leases before provider calls, never automatically retries uncertain mutations, rejects superseded lease owners, expires pending intents and cleans expired contact metadata. Read-only auth avoids account mutation locks; mutations retain ownership serialization. CLI authorization changes advance setup/context versions. Compose supplies private control config to API and worker. B/C/D/E framework and bilingual entry points updated; no frontend screens, AI/send/history import, production/multi-merchant provisioning or Cloud API.

Verification: isolated PostgreSQL 17.9 full **268 passed** via check_waha_setup --run --suite; SQLite **262 passed, 6 skipped** (`local-data/pytest-setup-final-sqlite`), skips require PostgreSQL locking; existing Starlette/httpx warning. New control API tests cover account/CSRF, idempotency/conflicts, opaque/expired choices, strict consent, unknown results/no retry, expired/pending/stale leases and concurrent queue uniqueness. Migration upgrade/downgrade/re-upgrade preserves existing Replay rows. Real HTTP API and worker with a synthetic provider passed six workflow checkpoints plus scoped cleanup; separate worker restart preserved pending intent. Alembic check passed in the disposable database. Ruff/format, contract drift, baseline/diff and frontend generate/check:api/format/build pass (Vite build needed the permitted process environment after sandbox EPERM).

Environment boundary: Docker was stopped; after startup Windows reserved ports 54261–54360, preventing the existing PostgreSQL 54329 binding. No system reservation edits or deletion of real database/session volumes. Disposable check used unreserved 16432 and only its own resources. Current real-account/provider probe was unavailable, so this batch's new browser QR/discovery workflow has NOT been independently verified on a real WhatsApp account. No existing live database upgrade/deployment or promise of production readiness is claimed. Prior live text evidence remains historical; the new synthetic-provider runtime check is not a real WhatsApp test. E/manual steps remain explicit. No commit/push/main merge.

## Main protection applied — 2026-10-06

User-authorized GitHub main protection applied and API-readback verified: one PR approval, dismiss stale reviews, strict current-branch checks documentation-and-contracts/backend/frontend bound to GitHub Actions app 15368, conversation resolution, administrators enforced, force push/deletion disabled, no named merger/CODEOWNERS/bypass gate. No existing protection/rulesets were present before this change. PR #3 remains unmerged with passing checks and zero independent approvals; GitHub reports blocked. Independent review of the administrative change remains pending. No destructive bypass test performed. Bilingual governance/status records updated locally; no commit/push authorized by this settings-only request.

## PR backend CI import-path correction — 2026-10-06

PR #3 backend run 37432110763 failed during test collection with `ModuleNotFoundError: No module named 'scripts'` in test_waha_team.py. CI used the `pytest` console entry point with only backend src in PYTHONPATH; earlier local runs used `python -m pytest`, which additionally exposed the repository root. Reproduced locally using the console entry point. Backend pytest configuration now explicitly includes `src` and repository root (`../..` relative to apps/backend), making both launchers consistent without bypassing any tests. This is a test-environment correction, not a WAHA/database runtime failure. Related bilingual documentation updated; actual retest and online CI results follow when completed.

Local retest with PYTHONPATH unset: console `pytest` full PostgreSQL suite **253 passed** (`local-data/pytest-ci-console-fixed-pg`); both console/module launchers' team subset **12 passed** each. Ruff/format, generated-contract check, baseline/diff passed. Existing Starlette/httpx warning is not the failure cause. Online CI will rerun on the fix commit; its actual conclusion must be checked independently of local results.

## Team own-account local development batch — 2026-10-06

Final handoff checks also validated the rendered Compose override for API/worker/monitor, confirmed doctor Docker/database/binding/API healthy in the permitted Docker environment, and scanned all 14 changed/new files against local credentials/chat identifiers with no matches. Doctor distinguishes unavailable or access-denied Docker rather than assuming the engine is stopped.

Delivered [team local WAHA framework](role-a-team-local-development.md): `scripts/waha_team.py` init/up/doctor/run/stop/checkpoint/verify; dedicated PostgreSQL Compose on 54349; profile-controlled container DATABASE_URL override with legacy defaults retained. Fresh startup creates only a development application account and empty authorized connection, not Replay orders; repeated startup preserves pause/allowlists. Workspace/resource/port guards refuse implicit adoption, binding-path guard protects private writes, safe evidence checks current real message identity/revisions without text/provider IDs and exits 2 for incomplete acceptance. B/C/D/E now have concrete integration surfaces, dependencies and test expectations. No new domain shape/migration/frontend behavior or Cloud API/send/general-AI implementation.

Self-check: PostgreSQL full **253 passed** (`local-data/pytest-team-final-pg`); SQLite **248 passed, 5 skipped** (`local-data/pytest-team-final-sqlite`), existing Starlette/httpx warning. Twelve team tests cover initialization, identity/unfinished/revoked/missing/range checks, workspace/env/resource isolation, private error output and pause preservation. Final guard subset passed again. An initial test alias-isolation omission overwrote the host private binding; restored it from the retained original after validating config/database ownership, fixed test path injection and added a runtime path guard. Containers/provider session and database business content were unaffected; doctor and seven HTTP checks passed after restoration.

Actual isolated PostgreSQL 17.9 clean migration reached 0004_waha_recovery; one account, zero conversations/work orders/jobs; Alembic check passed. Only resources created for this check were removed after confirming no previous team project/volume existed. New evidence tool verified the existing October 6 07:07 live creation/edit/revocation, identity matching and completed jobs. A fresh empty checkpoint correctly reported no verified sequence. Ruff/format, contract drift, baseline/diff pass. Frontend was unchanged; its preceding successful build remains evidence. New teammate end-to-end init/up/QR on a different real account has NOT been executed: bootstrap orchestration uses isolated test doubles, clean database migration is real, existing-account evidence is real. Independent own-account onboarding must be run before claiming new-member acceptance. No automatic incident acknowledgement, commit/push/main merge.

## WAHA handoff audit and commit preparation — 2026-10-06

Added [current WAHA implementation/team handoff](role-a-waha-handoff.md) with capability limits, operator/API entry points, B/C/D/E responsibilities and remaining WAHA dependencies. Corrected obsolete live-pending claims in both indexes, responsibilities, roadmap and connection flow. Official Cloud API is deferred and excluded from the current plan per user instruction. Root `start.txt` is a preserved, ignored personal memo. Precommit PostgreSQL full suite again **241 passed** (`local-data/pytest-waha-precommit-pg`), existing Starlette/httpx warning; Ruff check/format, generated contracts, baseline/diff, seven HTTP checks and frontend check:api/format:check/build pass. Build needed the permitted process environment after sandbox spawn EPERM. Previous SQLite/fault results remain dated evidence; no new runtime edits in this documentation audit. Scanned 44 changed/new files against local private values: no matches, memo excluded. User authorized committing/pushing the remaining batch to Andy_WAHA; main is not a push target.

## Post-recovery live mutation acceptance — 2026-10-06

Repeated user test at 07:07 UTC verified in scoped read-only PostgreSQL: accepted 34 to 35 was an earlier ACK with no job, then 35 to 38 was one new message's creation/edit/revocation, revisions 1/2/3, matching internal/provider identity and final revoked state. Three jobs completed with attempts=1; seven HTTP smoke checks passed again, pipeline healthy/no backlog/failures. Last rejection 06:48:08 UTC preceded the sequence; no new rejection during it. Eleven review records retained. Documentation baseline/diff checks passed; no runtime edits, commit or push.

Read-only account/connection-scoped PostgreSQL metadata confirms an independent creation plus a second message's creation/edit/revocation (revisions 1/2/3) on October 6. Internal/canonical provider identity matches throughout, latest revision revoked. Accepted 30 to 34, four measured jobs completed, no backlog/failures in status samples. Processing 8–12 ms and completion latency 75–539 ms across four local samples only. Terminal LIVE_EXTRACTION_PENDING/SOURCE_SUPERSEDED codes reflect the current no-model/no-send scope. Fresh mutation verification after the private configuration-volume repair passes; earlier pending notes are historical. Eleven gap/source incidents remain unacknowledged, not evidence of restored missing messages. No runtime code change, commit or push. [Detailed evidence](role-a-recovery-acceptance.md#successful-post-recovery-live-mutation-check--2026-10-06).

## Local restart diagnosis — 2026-10-06

`waha_ingress.py status` returned `LOCAL_INGRESS_OPERATION_FAILED`. Docker Desktop was stopped, ports 54329/18700/18702 were unreachable, and the new terminal had no DATABASE_URL, so the CLI selected the default SQLite database instead of the provisioned PostgreSQL database. Private host configuration and binding JSON were readable. Started Docker Desktop and restored the existing database/WAHA/ingress/worker/monitor services, preserving all volumes and session data. With DATABASE_URL set to the existing local `gigmate_waha_a03` database, status and diagnose succeeded; all four components healthy, pipeline_ready=true, zero pending/processing/failed jobs, seven safe HTTP smoke checks passed. Receipts advanced 28 to 30 during connection recovery; content sync remained October 2, so this is not new message acceptance evidence. Eleven review records remain unacknowledged. No runtime code change, migration, commit or push; full suites were not rerun for service restart/documentation only.

Every new host PowerShell terminal must set `$env:DATABASE_URL = 'postgresql+psycopg://gigmate:local-replay-only@127.0.0.1:54329/gigmate_waha_a03'` before operator commands. Activating `.venv` does not restore environment variables. Start Docker Desktop and the documented Compose services before checking status; do not reprovision or delete session volumes to fix an unavailable database.

## A-03 operational recovery batch — 2026-10-02

Manual acceptance follow-up: 13:24–13:25 UTC provider connecting was reported; direct check/diagnosis at 13:27 found WORKING and all components healthy without an agent restart/rescan. Accepted 28 contains 22 state notifications and six earlier content/ACK receipts; latest content sync remains 09:18, so fresh manual content acceptance has not passed. One selected/allowed chat is synchronized. Earlier unresolved-source error is an ACK; an earlier creation was rejected by the allowlist. The temporary connecting cause is not established. Six unacknowledged review records are preserved. Detailed safe evidence is in the recovery document; subsequent diagnosis and repair are described below; no commit/push.

Confirmed follow-up: unreadable Windows Docker bind mount (`ENODEV`) blocked reception despite the old healthy API signal. Runtime private configuration now uses Docker named volumes; health validates the binding and ownership, and operator sync/migration commands preserve private configuration and session state. Rebuilt services: four healthy components, pipeline_ready=true, nine review records retained. Seven HTTP checks and eight disposable fault checkpoints pass after this fix. Fresh real text acceptance remains pending.

Authorized follow-up to `83aa75e`: versioned `0004_waha_recovery`, separate component health and worker heartbeat, safe signed-rejection metrics, persisted outage/source review, operator diagnose/issues/review, terminal timing/lease metrics and bounded crash recovery. Generated domain/OpenAPI/frontend types refreshed. [Full scope, E matrix, commands and limitations](role-a-recovery-acceptance.md).

- PostgreSQL 17.9 final full suite: **241 passed**, no skips (`local-data/pytest-recovery-volumes-final-pg`). SQLite final full suite: **236 passed, 5 skipped** (`local-data/pytest-recovery-volumes-final-sqlite`); skipped cases require PostgreSQL locks. One existing Starlette/httpx deprecation warning. Versioned migration preservation/downgrade/re-upgrade covers legacy Inbox and Job rows; both local databases upgraded to head and Alembic check passed. Added response-start evidence that development login commits before sending its cookie; login/logout now use function-scoped transactions.
- Disposable Docker fault runner: **8 checkpoints passed**, real isolated PostgreSQL/API/worker stop/start, concurrent actual HTTP reception, database failure 503, committed retry dedup, backlog processing, process crash heartbeat staleness, explicit synthetic expired-lease fixture and review without import. Only `gigmate-waha-recovery` test resources were cleaned; no external sends. Safe result in ignored local-data/waha-recovery/result.json.
- First live provider interruption exposed a shared network namespace flaw: the monitor lost API/database connectivity along with WAHA. Fixed its network isolation and fixed internal provider target. Repeated live stop/start: provider unavailable while API/worker/monitor stayed healthy, pipeline_ready false; after recovery all healthy, pipeline_ready true without rescanning. Accepted receipts advanced from 10 to 12 through state notifications. Real business gap restoration is not claimed; MONITOR_GAP/PROVIDER_UNAVAILABLE review evidence remains visible for the user.
- Ruff/backend and changed-script format checks, source-generated contract checks and baseline/diff checks pass. Frontend generate:api/check:api/format:check/build pass; Vite required the permitted process environment after sandbox spawn EPERM. The final signature-check failure was traced to the unreadable private binding; earlier unrelated failure causes are not inferred. Final smoke includes the recovery list (**7 HTTP checks**) and passed twice consecutively after final deployment. Current pipeline_ready=true, all four components healthy, zero backlog/failures, nine issues still awaiting human review. No secrets or content in diagnostic output.
- Current live data/IDs/credentials remain private. This is developer verification, not E's independent signoff. Router/Internet outages, logout/QR recovery, complete historical restoration, frontend health UI, production auth/alerts and external execution remain pending. This batch has not been committed or pushed.

## A-03 live text mutation verification — 2026-10-02

User-operated fresh creation/edit/revoke at 09:18 UTC advanced accepted receipts **6 → 7 → 8**. Safe metadata verifies the same internal/canonical provider identity across creation, revision-2 edit and revision-3 revocation, with latest revision revoked. Queues are empty, failed jobs zero, database lock waiters zero, and six HTTP smoke checks pass. Added bilingual evidence; baseline and diff checks pass. This closes the previously pending local text mutation check, without claiming E review, production readiness or network outage recovery. No commit/push. [Detailed evidence](role-a-stage3-acceptance.md#successful-live-createeditrevoke-verification).

## A-03 webhook event-loop correction — 2026-10-02

After the user confirmed all three live actions, diagnosis found the API unhealthy with blocking synchronous reception on its async event loop and PostgreSQL lock waiters. Moved reception to the thread pool, retaining commit-before-success. New same-event-loop health responsiveness regression passes. PostgreSQL full suite **204 passed** (`local-data/pytest-loop-full-pg`); SQLite ingress subset **33 passed, 1 skipped** (`local-data/pytest-ingress-loop-sqlite`); existing Starlette/httpx warning remains. Ruff check/format and export check pass. Rebuilt services are healthy; six HTTP smoke checks pass; lock waiters are zero and monitor freshness resumes. Live accepted count remains five; fresh edit/revoke verification is pending. No commit/push. [Details](role-a-stage3-acceptance.md#follow-up-api-stall-correction).

## A-03 short target correction — 2026-10-02

Live creation persisted; edit/revoke failed because WAHA uses short mutation targets while creation stores serialized IDs. Added scoped, direction-checked short-ID resolution and ambiguity rejection, plus versioned `0003_waha_stanza_identity` with existing mapping backfill. Both local PostgreSQL databases upgraded to head; migration check passes. Rebuilt API/worker/monitor and six HTTP smoke checks pass. Latest full suites: PostgreSQL **203 passed** (`local-data/pytest-stanza-full-pg`), SQLite **201 passed, 2 skipped** (`local-data/pytest-stanza-full-sqlite`), with the existing Starlette/httpx warning. Ruff check/format passes for backend and changed scripts; export check passes. A broader scripts scan found pre-existing unused-import/format issues in unchanged `scripts/check_baseline.py`, which was preserved. Live edit/revoke still needs a fresh user test; three accepted receipts and empty job backlog only prove current ingestion/processing status. No commit/push. [Details](role-a-stage3-acceptance.md#live-target-format-correction).

Baseline: **v0.2 replay skeleton**; latest authorized extension: **A-03 durable WAHA ingress/monitoring**, recorded **2026-10-02**. Earlier evidence below remains historical. This is a completed-work record; future updates must add actual commands/results and revise remaining work.

## Completed

| Area | Implemented result | Source |
| --- | --- | --- |
| Environment | Fixed Python/Node/PostgreSQL, backend and npm locks, loopback-only Compose | infra, .env.example, runtime version files |
| Backend | FastAPI API, strict Pydantic contracts, health, structured errors and request IDs | apps/backend/src/gigmate |
| Persistence | 13 initial tables, explicit migration, idempotent synthetic seed | migrations/versions/0001_replay_foundation.py |
| Identity | Two isolated development accounts, scrypt passwords, hashed sessions, HttpOnly/SameSite cookies, CSRF/origin checks | identity.py, api.py |
| Messaging | Allowlisted text/edit/revoke replay, identity deduplication, revision checks, context advancement before extraction | messaging.py |
| Worker | Durable jobs, PostgreSQL SKIP LOCKED, leases, three-attempt failures, recovery from database outages | worker.py |
| Domain | Proposals only, provenance checks, stale-version rejection, overlap rejection, atomic order/calendar/generated-task/audit updates | workorders.py, planning.py |
| Frontend | Login, order list, source timeline, conflict/stale states, explicit confirmation, calendar and tasks | apps/web |
| Contracts | Generated domain schema, implemented OpenAPI, generated frontend types and drift checks | scripts/export_contracts.py, scripts/check_web_contracts.mjs |
| Verification | API/domain tests, HTTP smoke, lint/format/build and CI definitions | tests, scripts, .github/workflows |

Only generated pending tasks are cancelled by rescheduling; unrelated manual and completed tasks remain. Confirmed state is not written by the fixed extractor. Its scope is two exact synthetic examples, not general language understanding.

## Evidence

- Windows native tooling: Python 3.12.10, Node 24.15.0, npm 11.12.1. Linux containers were built and run with PostgreSQL 17.9.
- docker compose up --build -d --wait: completed; database/API healthy, worker running, migration exited successfully, web available on 18080.
- Alembic upgrade head and check: successful; no model/migration drift.
- PostgreSQL suite: 26 tests passed: 18 behavior tests plus 8 original domain-fixture compatibility checks against canonical runtime models. Includes concurrent claim, bounded retries and database-outage recovery. SQLite is a test fallback and skips the PostgreSQL-specific claim test.
- Ruff check/format, generated-schema drift, original positive/negative fixtures, frontend generated-type drift, TypeScript/production build: passed.
- Browser workflow: conflicting 15:00 proposal disabled confirmation; 16:30 proposal was explicitly confirmed; work-order version advanced from 3 to 4, calendar changed, old generated task cancelled, new task persisted; missing address remained missing.
- HTTP smoke against web proxy: login, replay/worker, confirmation or existing confirmed state, calendar/tasks, duplicate handling and logout passed.
- Restart verification: database/API/worker restarted; the same confirmed schedule and dependent records remained and repeat smoke passed.
- Resume verification: Docker Desktop was initially stopped; after starting it and running Compose up --wait, services recovered and the persisted-state HTTP smoke passed again. Baseline and generated-contract checks also passed again.

The test suite emits one upstream Starlette/httpx deprecation warning; it does not fail checks. No independently timed new-contributor onboarding study was performed.

## Shared baseline freeze — 2026-10-01

- Collaboration task COLLAB-01: the published engineering skeleton is commit [3231810](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/commit/3231810b7e17f7f3dd052eb8084fdd7b87d3c827). The local checkout and origin/main matched before preparing this record.
- [Engineering baseline CI](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/actions/runs/36853663964) passed for that commit.
- [Replay skeleton CI](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/actions/runs/36853664016) passed: backend PostgreSQL tests/migrations and contract/lint checks, plus frontend dependency installation, generated types, formatting and production build.
- Local Ruff, formatting, contract generation/drift, documentation/fixtures and frontend checks were repeated successfully during baseline preparation.
- Additional local PostgreSQL/migration and HTTP reruns were not completed: Docker became unavailable after Compose startup. The waiting native migration check was interrupted. Use the successful cloud backend run above as this freeze's fresh PostgreSQL evidence; earlier local results remain historical evidence.
- Solo self-review: this follow-up changes documentation only; runtime contracts and shared migrations are untouched, related English/Chinese records agree, documentation checks pass, and no private data was added.
- Baseline label: v0.2.0. The annotation identifies the tested implementation commit; later documentation-only freeze records do not change its runtime scope. Tags are immutable team references; fixes receive new commits and subsequent version labels.
- Next collaboration gates: independently verify a teammate's fresh checkout, configure host branch protection/required checks, agree rotating module contacts and prepare scoped starter issues. These are not completed by passing CI or creating a tag.

This freeze covers synthetic replay only. It is not a production release, live connector validation or proof of general AI extraction quality.

## Role A documentation and batch policy — 2026-10-02

- Added bilingual Role A responsibility and technical evolution documents: current boundaries, event mappings, security, durable jobs, monitoring, handoffs, four development batches and eight planned failure-test groups.
- Persisted the user's current/future policy in AGENTS.md and bilingual contribution rules: complete as many related tasks as practical within the authorized milestone, self-check/fix during development, then unified batch acceptance. Independent review, scope limits and honest blocked verification remain required.
- Added navigation in both documentation indexes. No runtime code, schemas, generated files, migrations or root README changed; no live integration was implemented, and no commit/push was performed.
- Verification: `.venv/Scripts/python.exe scripts/check_baseline.py` passed: 30 Markdown files, 91 local links, 3 schemas, 11 valid fixtures, 6 rejected fixtures and 12 synthetic acceptance scenarios; jsonschema 4.26.0. `git diff --check` passed. These checks cover documentation/contracts, not application behavior or live capability. Ruff, pytest, migrations and frontend checks were not rerun for this documentation-only batch.
- Self-review checked local navigation, bilingual policy/phase alignment, current-versus-planned claims and absence of private data. Other role assignments and live acceptance remain pending.

## Onboarding and equal-collaboration preparation — 2026-10-01

COLLAB-02 materials are prepared: internal step-by-step onboarding/report, [matching public policy and acceptance](team-governance.md), ADR 0004 and an Onboarding verification issue template. Contribution/PR rules now use equal peer review and rotating coordination contacts; the baseline checker requires the new materials.

ONB-01 through ONB-08 cover clone/start/login, conflict rejection, proposal-only behavior, explicit confirmation, deduplication, restart persistence, account isolation and a real first peer-reviewed PR. Setup instructions reflect the actual fixed Compose project/volume behavior, scripts/docs absent from the API image and idempotent seed passwords.

This change affects documents, templates and the documentation check's required-file list only. Documentation/link/positive-negative fixture checks passed; solo self-review checked English/internal consistency, configuration facts and explicit pending status. No runtime/migration changes or new full application retest are claimed. No independent teammate report or peer-approved starter PR exists yet.

COLLAB-03 protection settings are specified but not applied. Equal repository Admin access requires an agreed organization because the current owner is a personal account. Actual member usernames, target organization and permission scope are pending; no transfer, invitations or authorization changes were made. Organization Owner is a separate decision. All members follow the same review/check targets; no creator-only approval or bypass is intended.

Materials are published on docs/equal-team-onboarding (initial commit 6f84983), with unassigned [teammate verification issue #1](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/issues/1) and [documentation draft PR #2](https://github.com/sh0redry/GigMate-AI-Work-Assistant-for-Freelancers---GitGood/pull/2), not merged into main. This materials PR is not the teammate's first acceptance PR. An authenticated GitHub API read confirmed main protected=false and current repository admin access; no permission or protection settings were changed.

## Local documentation conflict resolution — 2026-10-02

- Resolved overlapping insertions between local main c71cc6a and incoming main 50c989f: kept both Role A and equal-collaboration navigation, and both completion records. Automatically merged contribution rules retain unified batch acceptance and equal peer review.
- Verification: `.venv/Scripts/python.exe scripts/check_baseline.py` passed: 36 Markdown files, 122 local links, 3 schemas, 11 valid fixtures, 6 rejected fixtures and 12 synthetic acceptance scenarios. Working-tree and staged `git diff --check` passed; a repository content scan found no remaining conflict markers.
- Documentation only; no application/live tests rerun. Resolution does not itself complete the merge commit or push, and no commit/push was performed in this task.

## WhatsApp connection documentation — 2026-10-02

- Added bilingual product/technical flow for GigMate login, owned WAHA sessions, QR pairing, allowlists, authenticated live events and bounded available history. Linked both indexes and Role A responsibility/roadmap documents; cited official provider documentation.
- Clarified that pairing is separate from per-conversation processing consent, historical snapshots require live-event reconciliation, and QR/history/live ingress remain pending. No runtime or contract changes; no commit/push.
- Verification: `.venv/Scripts/python.exe scripts/check_baseline.py` passed (38 Markdown files, 134 local links, 3 schemas, 11 valid/6 rejected fixtures, 12 synthetic scenarios); `git diff --check` passed. Self-review checked bilingual alignment and implementation boundaries. No application, frontend or live tests rerun; external links were consulted, not validated by baseline.

## Outstanding capabilities

Complete durable live text/edit/revoke/ACK and outage acceptance; provider gaps/history recovery; general model extraction and evaluation; multi-order classification/live-status UI; other requirement fields and rejection/edit commands; action approval/outbox/sending/reconciliation; full calendar buffers/work hours; production authentication/secrets management; full account/backup deletion; media and external calendars. Pinning, local pairing and WAHA content-retention maintenance are implemented.

The original 12 acceptance scenarios remain targets. Some internal cases now have service tests; external unknown-send/API-echo/send-race cases do not. Real use is limited to the explicitly authorized local test account/conversations, not production or full P0 completion.

Still open after the 2026-10-16 freeze, in this record's scope only (see top entry): creating an order from an AI creation proposal — `from_proposal_id` plus C's own proposal persistence and per-job decisions — which is why the demo creates orders manually. Other role C work still in review is recorded separately.

## A-03 durable ingress/monitoring — 2026-10-02

The user authorized shared changes after commits `908855f` (offline adapter) and `016a679` (local capability tools). Added private-bound signed transactional reception, three mapping/state tables and Inbox connection FK via versioned `0002_waha_ingress`, local accepted revision ordering, persistent dedup/ACK/state, scoped status/queue metrics, operator provision/pause/reconcile/purge, 30-second monitoring, hourly 30-day content cleanup, and worker lease/authorization checks. Real content never runs through fictional extraction. No model, external send, approval/outbox or history import was added. Generated domain/OpenAPI/frontend types were refreshed from source. [Full scope, commands and limits](role-a-stage3-acceptance.md).

- PostgreSQL 17.9: migration upgrade/check passed on the Replay development database and dedicated `gigmate_waha_a03`; `0001` was preserved. Disposable SQLite upgrade/downgrade/re-upgrade test preserves existing Replay Inbox rows.
- `.venv/Scripts/python.exe -m pytest apps/backend/tests -q --basetemp=local-data/pytest-ingress-delivery-pg` with documented TEST_DATABASE_URL: **200 passed**, no skips, one existing Starlette/httpx warning. Includes concurrent reception/claim, commit-failure/rollback/lost-response, source ordering/direction, authorization, leases, poll races, retention and provisioning checks.
- SQLite full suite: **198 passed, 2 skipped** (PostgreSQL reception and worker concurrency); it is compatibility evidence, not locking proof.
- Ruff check/format, export_contracts.py --check, baseline, frontend generate:api/check:api/format:check/build passed. Native Vite first encountered sandbox spawn EPERM; the authorized build outside that process restriction succeeded.
- Independent local ingress/API, worker and monitor built and ran. Provider callback configuration changed, session recovered WORKING without rescan, and two real HMAC-authenticated status callbacks committed without jobs. `scripts/smoke_waha_ingress.py`: **six HTTP checks passed**, no real message content read. API/worker/monitor restart retained connection/mapping/receipt state and repeated smoke passed; monitor refreshed freshness.
- Private ingress configuration, secrets, QR and session profiles remain ignored/untracked. Current callbacks use durable ingress rather than the volatile probe. Actual durable fresh text/edit/revoke/ACK and broader network recovery still require the user's consenting test chat and E's independent unified review. No commit/push this batch.

## Role B extraction subsystem — 2026-10-08

Branch `william/role-b-extraction-prompts-eval` (local, not pushed). Delivers the deterministic extraction provider plus an evaluation harness, durable proposal evidence and the WAHA-side hook replacing the prior `LIVE_EXTRACTION_PENDING` placeholder. Scope, contracts and evaluation format are documented in [docs/en/role-b-extraction.md](role-b-extraction.md) and the Chinese counterpart.

- New Pydantic `ChangeProposal`, `ProposalChange`, `ProposalCandidate`, `AssignmentResult`, `EvaluationCase` and `EvaluationRun`; regenerated `contracts/domain/models.schema.json` with `python scripts/export_contracts.py --check` passing. OpenAPI and frontend types unchanged.
- Migration `0005_extraction_evidence` adds `proposals`, `model_call_traces`, `evaluation_runs` and `evaluation_cases`. `0001..0004` untouched. `alembic upgrade head && alembic check` passes.
- `gigmate.extraction` module ships `DeterministicProvider` (default) and `DisabledProvider`; selection via `GIGMATE_EXTRACTION_PROVIDER={deterministic,disabled}`; unknown names raise at startup. The Replay branch still calls `gigmate.understanding.extract` so `test_workflow` monkey-patching continues to work.
- Worker WAHA branch now persists `proposals` + `model_call_traces` rows in the same transaction as the Job outcome. Unknown live content ends with `EXTRACTION_NEEDS_REVIEW` instead of `LIVE_EXTRACTION_PENDING`; nothing is written to `requirement_changes`. `test_waha_ingress::test_real_content_worker_never_calls_fictional_extractor` updated to assert the new error code.
- `scripts/run_evaluation.py` plus `contracts/evaluation/manifest.json` (7 synthetic cases: known reschedule, known available, unknown live text, no-order linkage, multi-order ambiguity, prompt-injection, live-origin with fixture-equal text). Local run with disposable SQLite: 7/7 cases pass; non-empty manifest requirement enforced.

Verification on a disposable SQLite database after the Branch A-03 migrations were already upgraded to head:

- `python -m ruff check apps/backend scripts/export_contracts.py scripts/smoke_replay.py scripts/run_evaluation.py`: 0 errors.
- `python -m ruff format --check apps/backend scripts/export_contracts.py scripts/smoke_replay.py scripts/run_evaluation.py`: 50 files already formatted.
- `python scripts/export_contracts.py --check`: synchronized.
- `python -m alembic -c apps/backend/alembic.ini check`: no new upgrade operations detected.
- `python -m pytest apps/backend/tests -q --basetemp=/tmp/extraction_full`: 262 passed, 5 skipped (PostgreSQL row-locking tests require a real PG instance; SQLite does not prove those).
- `python scripts/check_baseline.py`: 52 Markdown files, 253 local links, 3 schemas, 11 valid / 6 rejected fixtures, 12 synthetic scenarios.

Not proved: production-grade model integration, prompt-injection regression for real providers, latency budget under load, real WhatsApp traffic through the new provider, E's independent signoff. The deterministic provider refuses unknown live content by design; lifting that guard is the next authorized batch.

## Role B review fixes — 2026-10-08

Applied on PR head `7de6042` (branch `WillW27-patch` on GitHub) in response to the reviewer's four findings; all fixes verified with synthetic inputs only.

- P1 persistence: `persist_changes_for` no longer reads `.value` off Literal strings and no longer round-trips Pydantic values through `json.dumps`; it constructs `RequirementChange` directly and serializes with `model_dump(mode="json")`. Regression test `test_matched_waha_proposal_persists_evidence_then_merchant_confirms` covers matched input → proposal/trace/change rows → merchant confirmation.
- P1 retention: `waha_ingress.purge_expired` now deletes `model_call_traces`, then `proposals`, then inbox receipts, so the `proposals.event_id` foreign key no longer rolls back the 30-day purge. The result gains `deleted_proposals` / `deleted_traces` counts. Evidence shares the receipt retention window; confirmed business changes on work orders are retained. Regression test `test_waha_ingress::test_retention_removes_extraction_evidence_with_receipts` runs the full receive → worker → purge chain (foreign keys enforced under PostgreSQL; SQLite runs confirm the deletion logic).
- P1 source trust: `ExtractionRequest.origin` (`synthetic` | `live`, default `live`) is the server-side trust boundary. The worker's WAHA branch always marks `origin="live"`; the deterministic provider refuses live-origin input even when the text equals a fixture, so fixed-date templates can only apply to trusted Replay/evaluation input. New manifest case `case-007-live-origin-with-fixture-text` plus unit/worker regression tests pin this.
- P2 provider switch: the legacy Replay path (`gigmate.understanding.extract`) now resolves its provider through `gigmate.extraction.provider()` instead of hardcoding `deterministic`, so `GIGMATE_EXTRACTION_PROVIDER=disabled` suppresses proposals on both paths (Replay → `STUB_UNSUPPORTED_INPUT`, live → `EXTRACTION_NEEDS_REVIEW`); unknown names raise. Documented in both languages.
- Minor: `scripts/run_evaluation.py` imports carry `# noqa: E402` and the script joined `ruff check`/`ruff format --check` scope in `.github/workflows/skeleton.yml`.

Verification: `ruff check`/`ruff format --check` (ruff 0.15.6, CI scope incl. `run_evaluation.py`) clean; `pytest apps/backend/tests -q`: 268 passed, 5 skipped (PostgreSQL suite requires a real PG instance; the two new FK-sensitive tests execute the same code path on SQLite); `export_contracts.py --check` synchronized; `check_baseline.py` PASS; evaluation run 7/7 pass. No migration changes in this round (`0005` already shipped in the PR).

## Role B llm provider skeleton — 2026-10-09

Branch `william/role-b-llm-skeleton` (local only; not pushed) on top of `d6e70eb` ships the real-model provider seam as a non-emitting skeleton. The next authorized batch fills in the two seam methods **and** flips the class flag `LLMProvider._SKELETON_SEAM` to `False`; without both, the provider still refuses every call. The worker, contracts, registry selection and Replay path are not touched by this batch.

What this batch actually adds (matches the diff; nothing else):

- New module `gigmate.extraction.llm`: `LLMProvider` (registered as `llm` in the registry) and `LLMIntegrationPending`. Honours `ExtractionRequest.origin` (refuses live-origin input until `GIGMATE_LLM_ALLOW_LIVE_ORIGIN=1` is exported), reads a versioned prompt file from `gigmate/extraction/prompts/role_b_extraction_v1.txt`, and surfaces the configured model and prompt versions in `ModelCallTrace`. Configuration via `GIGMATE_LLM_PROVIDER`, `GIGMATE_LLM_MODEL`, `GIGMATE_LLM_API_KEY`, `GIGMATE_LLM_ENDPOINT`, `GIGMATE_LLM_PROMPT_PATH`, `GIGMATE_LLM_LIVE`, `GIGMATE_LLM_ALLOW_LIVE_ORIGIN`. The module only reads `GIGMATE_LLM_API_KEY`; `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` are not consulted and no typed configuration error is raised for them.
- Two-gate safety net (P2 review fix):
  1. **Class flag `LLMProvider._SKELETON_SEAM = True`** — refuses every call regardless of environment variables. Stays `True` in this batch; the next batch must set it to `False` together with the real `_invoke_model` body.
  2. **`GIGMATE_LLM_LIVE=1`** — required to actually invoke the model once the seam flag is open. The off-switch blocks at the provider layer (a future implementation of `_invoke_model` cannot be reached with the switch off, even when provider/model/key are configured).
  Spy tests in `tests/test_extraction.py::test_llm_provider_off_gate_blocks_at_provider_layer`, `test_llm_provider_on_gate_blocks_at_provider_layer_when_seam_unimplemented` and `test_llm_provider_skeleton_flag_is_required_to_reach_invocation` pin both states.
- Robust prompt loading (P2 review fix): `_read_prompt_version` catches `OSError` *and* `UnicodeDecodeError`, validates that the extracted version is non-empty, and records a descriptive `LLMProvider._prompt_load_error` whenever it falls back. Every failure mode (missing file, encoding error, missing header line, empty header value) surfaces as an `llm:prompt-malformed` outcome with a `Proposal` row and a `ModelCallTrace` row — the worker no longer raises into its broad `except Exception` for these inputs. New tests `test_llm_provider_missing_override_prompt_records_prompt_malformed`, `test_llm_provider_non_utf8_prompt_records_prompt_malformed`, `test_llm_provider_empty_prompt_version_records_prompt_malformed`, `test_llm_provider_no_prompt_version_header_records_prompt_malformed` and `test_llm_provider_worker_evidence_when_prompt_malformed` (the last one drives the worker end-to-end and asserts `job.error_code == EXTRACTION_NEEDS_REVIEW` plus a persisted `Proposal` and `ModelCallTrace`).
- Deterministic provider's `prompt_version` property also catches `UnicodeDecodeError` and rejects empty version headers (`test_deterministic_provider_prompt_version_handles_malformed_files`).
- New manifest case `case-008-llm-skeleton-needs-review` (provider field `llm`) pins the skeleton behaviour. The evaluator now skips cases whose `provider` field does not match the active provider, so the default deterministic run still passes 7/7. Running the manifest with `--provider llm` exercises the targeted case plus the five universal needs_review cases (3, 4, 5, 6, 7); the matched cases (1, 2) are expected to fail under `llm` and are documented as such.
- `EvaluationCase` Pydantic model gained an optional `provider: Text | None` field; the generated `contracts/domain/models.schema.json` was regenerated via `python scripts/export_contracts.py` and `--check` is clean.
- Manifest path resolution (cwd safety net): `_resolve_manifest_path` now anchors relative paths to the repository root (`Path(__file__).resolve().parents[5]` from `gigmate/extraction/evaluator.py`) instead of the current working directory. Absolute paths still work; missing files still raise `FileNotFoundError` with the resolved path. CI happened to pass only because pytest was invoked from the repo root, but the operator path (`scripts/run_evaluation.py` from a different cwd) would have crashed with `FileNotFoundError`. Verified by running the two evaluation-manifest tests from `/tmp` after the fix.
- Tests: 8 new cases were added on top of the original 6, covering the new gate semantics, prompt failure modes, worker evidence and the deterministic property fallback. The full extraction suite is 34/34; the full backend suite is 325 passed / 6 skipped (PostgreSQL locking tests) on SQLite.
- `scripts/run_evaluation.py --provider llm` end-to-end run produced a JSON report: 6 pass (cases 3-8), 2 fail (cases 1-2 expected) — skeleton behaves as designed.
- CI: `.github/workflows/skeleton.yml` `ruff check` and `ruff format --check` scope restored to include `scripts/run_evaluation.py` (the previous merge dropped it as part of the unrelated web-upload workaround).
- Bilingual docs: `docs/{en,zh}/role-b-extraction.md` gain the `llm provider skeleton` section, the provider selection table gains the `llm` row, the `Two-gate safety net` and `Prompt loading failure modes` subsections describe the new behaviour, and the "open follow-ups" item is reframed to require (a) a real SDK call, (b) flipping `_SKELETON_SEAM` to `False` and (c) a dedicated authorization review for live-origin traffic.

What this batch does **not** include (regression to be honest about the scope):

- No real model integration, no real model credentials (no `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` reads, no typed configuration errors for them), and no media processing adapter. A's attachment link (OCR/ASR/PDF) still needs an independent `MediaProcessor.process/reconcile` implementation; this PR is not evidence that OCR/ASR/PDF is complete.
- `scripts/smoke_deepseek.py` is a manual operator helper that requires `GIGMATE_LLM_LIVE=1` plus a real API key before it makes any request; the CI suite uses the in-process `httpx.Client` test seam. The helper is not a CI entry point.
- PostgreSQL suite, HTTP integration and full Docker reruns were not exercised in this round (Docker Desktop Linux engine unavailable in the reviewer's environment); SQLite evidence above is the conditional-compatibility run, not locking proof.

## Role B independent-review fixes — 2026-10-10

Applied on PR head `e44d8ec` (branch `WillW27/role-b-deepseek-integration` on GitHub) in response to the independent review of the same commit. The reviewer distinguished between intentional design (kept as-is), reproducible defects (fixed in this PR), and pre-activation acceptance gates (recorded in the role-b-extraction docs, not in scope here). The skeleton lock, operator gate, live-origin opt-in, empty-prompt fallback, UTF-8 fallback, off-gate behaviour, and bounded model-call retry are accepted design choices and stay untouched.

Reproducible defects (P2) fixed:

- **Smoke-script exit code.** `scripts/smoke_deepseek.py` previously returned 0 for every `needs_review` outcome unless `notes == ("llm:not-configured",)`. Configuration / transport / parse / schema / lock failures (`llm:seam-pending`, `llm:http-failed`, `llm:response-malformed`, `llm:response-schema-failed`, `llm:prompt-load-failed`) all silently produced a green exit. The script now classifies via a `_classify_exit_code` helper: matched → 0; LLM-driven `llm:needs-review` → 0; any infrastructure-failure note → 1; any other `needs_review` note → 1 (conservative). Re-verified: with the skeleton lock on and the live gate open the script exits 1; with the live gate closed the script exits 2 (env check) before reaching the model.
- **Registry metadata JSON serialisation.** `gigmate.extraction.registry.list_provider_metadata()` previously read `cls.prompt_version`. After the prompt-version was made an instance-level `@property` on `DeterministicProvider` (so deterministic and LLM providers stay in lock-step with the prompt file), reading the property off the class returned the `property` object and `json.dumps(...)` raised `TypeError: Object of type property is not JSON serializable`. The helper now constructs each provider once and reads `instance.prompt_version`; if construction fails (e.g. a future provider needs runtime config) it falls back to the class attribute. Round-trip is verified by a new regression test.

Regression tests added (synthetic, no network):

- `test_list_provider_metadata_is_json_serialisable` — asserts the helper returns plain strings and round-trips through `json.dumps` for all three registered providers.
- `test_smoke_classify_exit_code_marks_infra_failures_as_nonzero` — loads `scripts/smoke_deepseek.py` via `importlib`, calls `_classify_exit_code` with each documented notes tuple, and asserts exit codes.

Pre-activation acceptance gates (documented, not implemented): five items from the review (trusted identity and provenance re-binding, vendor / endpoint semantics, retry design with the worker lock and lease, date interpretation with a real time basis, stable sanitised error codes) are recorded under `## Pre-activation acceptance gates` in `docs/en/role-b-extraction.md` and the Chinese mirror. Each will ship as its own authorised batch with its own review; none is in scope for this PR.

Verification on the same disposable SQLite database after the Branch A-03 migrations had already been upgraded to head:

- `python -m ruff check apps/backend scripts/export_contracts.py scripts/smoke_replay.py scripts/run_evaluation.py scripts/smoke_deepseek.py`: 0 errors.
- `python -m ruff format --check apps/backend scripts/export_contracts.py scripts/smoke_replay.py scripts/run_evaluation.py scripts/smoke_deepseek.py`: 53 files already formatted.
- `python scripts/export_contracts.py --check`: synchronized.
- `python -m pytest apps/backend/tests/test_extraction.py -q --basetemp=/tmp/extraction_full`: 36 passed.
- `python -m pytest apps/backend/tests -q --basetemp=/tmp/extraction_full`: 327 passed, 6 skipped (PostgreSQL row-locking tests).
- `python scripts/run_evaluation.py --manifest contracts/evaluation/manifest.json`: 7/7 pass (deterministic, default).
- `python scripts/run_evaluation.py --manifest contracts/evaluation/manifest.json --provider llm`: 7 pass (cases 3-9), 2 fail (cases 1-2 expected; matched synthetic fixtures need a real model).
- `python -c "import json; from gigmate.extraction.registry import list_provider_metadata; json.dumps(list_provider_metadata())"`: clean round-trip.
- `bash -c "GIGMATE_LLM_PROVIDER=deepseek GIGMATE_LLM_MODEL=deepseek-chat GIGMATE_LLM_API_KEY=sk-fake GIGMATE_LLM_LIVE=1 python scripts/smoke_deepseek.py >/dev/null 2>&1; echo $?"`: prints `1` (seam-pending → infra failure).

The skeleton lock, the operator gate and the live-origin opt-in remain in place. No real model is invoked, no real API key is read, no real traffic is touched.

## Merge of latest main into PR #20 — 2026-10-10

After PR #18 (`llm:live-gate-off` + malformed-prompt/evidence fixes) merged to main as `cc2ac8e`, merging latest main into the PR #20 head `fb7f4db` produced text conflicts in `apps/backend/src/gigmate/extraction/llm.py` and `docs/{en,zh}/role-b-extraction.md` — a genuine fork between the two fix batches, not a #20 defect. Resolution keeps **both** sides:

- The always-closed skeleton gate stays first: while `_SKELETON_SEAM=True` every call — operator gate on or off, configured or not — returns `llm:seam-pending` and no HTTP client is constructed (the #20 semantics; the production flag was **not** opened to make the conflict disappear).
- Once the flag is lifted, #18's semantics are preserved: missing vendor/model/key (or an unknown vendor) → `llm:not-configured`, closed operator gate → `llm:live-gate-off`, live-origin input without `GIGMATE_LLM_ALLOW_LIVE_ORIGIN=1` → `llm:origin-live-refused`.
- All #18 malformed-prompt/evidence fixes stay: every prompt failure mode records `llm:prompt-malformed` with the `_prompt_load_error` cause; the worker persists `Proposal` + `ModelCallTrace` instead of failing.
- The #20 inactive HTTP implementation (`_invoke_model` / `_call_chat_completion` / `_parse_response`, 30 s timeout, one retry) stays behind the gates. `_refusal_reason` now returns `(note, reason)` tuples uniformly instead of mixing raise/tuple styles; `_parse_response` additionally defaults `candidates` on LLM-driven `needs_review` replies so a minimal review response validates instead of surfacing `llm:response-schema-failed`.

Combined test adjustments in `apps/backend/tests/test_extraction.py` (now 42 tests, up from 36; #18's four duplicate prompt-malformed unit tests are superseded by the stronger #20 versions, noted in-file):

- Skeleton gate on: both operator-gate states (on/off) assert `llm:seam-pending` with a booby-trapped `_client_factory` proving no client is ever constructed.
- Isolated test subclasses flip `_SKELETON_SEAM=False` only: gate-off still refuses with `llm:live-gate-off` and no client; gate-on issues the documented fake-client request (URL, bearer header, `json_object`, temperature 0) and the canned response parses; live-origin is refused without the opt-in and allowed with it.

`scripts/smoke_deepseek.py` now also classifies `llm:live-gate-off` and `llm:origin-live-refused` as infra failures (exit 1) for post-flip correctness; the skeleton-lock comment attribution was corrected to #20.

Verification (repo `.venv`, SQLite — conditional compatibility, not locking proof; no real model, credentials, WhatsApp traffic or deployment touched):

- `python -m ruff check ...` / `ruff format --check ...` (incl. `scripts/smoke_deepseek.py`): clean.
- `python scripts/export_contracts.py --check`: synchronized.
- `python -m pytest apps/backend/tests -q`: 365 passed, 7 skipped (PostgreSQL row-locking tests).
- `python scripts/check_baseline.py`: PASS.
- Frontend: `npm run check:api`, `format:check`, `build` all pass (dependencies installed with `npm ci` in this environment).
- `run_evaluation.py` (disposable SQLite): deterministic 9/9 exit 0; `--provider llm` 7 pass, 2 expected fail (cases 1-2 need a real model).

## D API integration preparation (2026-10-17)

Main route audit and PR32 preparation: [inventory and activation requirements](role-d-api-audit.md). Added default-off reviewed capability, independently generated pinned pending types, reviewed business-management forms and account-scoped uncertain-request recovery. Main delivery remains usable without PR32. Backend workspace delivery tests: 12 passed locally; browser/unit and generation checks are recorded below after completion. No provider send or real-model acceptance claimed.

API preparation validation: frontend **149/149 passed**, TypeScript/Vite build, both generated-type checks, Ruff/format for the two changed backend files, canonical export check and baseline (86 Markdown, 992 local links) passed. Backend workspace tests **12/12 passed**. Pending C32 mutations tested against pinned contract/client doubles only, not a running unsafe branch.

## D session caching (2026-10-17)

Added bounded session-memory conditional JSON reads across workspace/connection/sync/media/send adapters. Main weak ETags are calculated after authenticated route execution; matching 304 bodies are empty, errors never use cached success. Cache clears on logout/scope change, permission failures and mutations including uncertain outcomes. No browser disk cache, service worker, QR/blob/ICS cache or offline write authority. Structural sharing retains equal state; business polling is 5s/visible with no repeated loading or timestamp changes. Approval review survives unchanged reads and invalidates on real binding changes. Network failures retain stale content; private-access failures clear it.

Cache validation: frontend **157/157 passed**, including unchanged-refresh consent/focus and same-reference store tests; TypeScript/Vite passed. Conditional/ownership/workspace/media-evidence backend subset **33/33 passed**. Full macOS attempt: **687 passed, 13 failed, 22 skipped**; one failure was an exact no-store header expectation corrected and verified in the 33-test subset, the other 12 report `MEDIA_PDF_LIMIT_UNAVAILABLE` on unsupported native macOS. No PostgreSQL locking or real-provider proof.

## D glass visual language (2026-10-17)

Pearl/grey/mist-blue design tokens replace green across the shell, connector pages, icon and manifest. Added consistent line icons, desktop glass navigation and a four-page mobile dock with an additional-page menu, solid material fallbacks, contrast/motion support and touch/keyboard focus. Browser acceptance used a newly created synthetic SQLite database with provider/worker disabled; desktop 1440px and phone 390px layouts inspected with no horizontal overflow. No private screenshots tracked. Validation counts follow after the final run.

Visual validation: frontend **157 passed**, format check, TypeScript/Vite and baseline passed. Browser checked 1440px business/calendar and 390px business/calendar/create, main headings clear the sticky header, no horizontal overflow or visible alerts; mobile More navigation returns to page top. Native/optical iOS equivalence and private/live-provider content are not claimed.
## Independent PR32 repair and main integration — 2026-10-17

Author-mentioned e6ba13f was not present on the remote PR; repaired the actual d696735 branch under Kyrie's authorization. Added migration 0019_action_send_link: nullable unique foreign-key association from business approval to exact gateway action. Reads/cancellation verify connection owner, conversation/chat, order/version/context and full text; unrelated occupied request keys cannot be adopted. Legacy missing/unverified links become result_unknown without guessed backfill, and old cached send IDs are reprojected through ownership checks. Defer, requirement creation/closure and draft edit reject paused/unlinked source conversations before writing; summary query dates are real date values with 422 validation. Latest action IDs are computed in SQL; an unfiltered limit=1 page materializes at most 2 actions. Preserved main's ICS/source review and non-timed change-list guards.

Actual SQLite validation: 20 new boundary cases passed; 91 combined migration/business/approval/source-review regressions passed. Migrations upgrade old branch databases without reset. No live provider, external send or PostgreSQL row-lock acceptance claimed. B migration branch joining is the next integration step.

## Independent PR31 contract repair — 2026-10-17

Latest d9e1fe7 passes the original provenance, collection-type, zero-budget and instant-date probes using a streaming fake transport. An independent cross-contract check still found that every canonical ChangeProposal dump (including new_work_order=null) was rejected by the public AI schema. Added optional nullable NewWorkOrderSuggestion to independently maintained AI schema revision 0.1.1, keeping wire schema_version=0.1.0 and old fixtures valid. Matched proposals cannot carry new-order suggestions; no execution fields are accepted. Live seams remain closed. No runtime enablement or vendor acceptance is implied.

## Combined B/C repair validation — 2026-10-17

Preserved both 0018 migration branches and added no-op merge revision 0020_business_model_heads after 0019_action_send_link. Worker keeps C per-job assignment and B post-call source/version checks. Added old-cache and immutable-body link regressions (22 boundary cases). Final isolated Linux/PostgreSQL complete suite: **957 passed / 1 skipped**; includes upgrades from model-cost, schedule-settings and send-link parents. Fresh PostgreSQL Alembic upgrade/check: one head, no schema drift. Frontend **143 passed**, TypeScript/Vite build passed, generated exports and full backend Ruff/format (121 files) passed. Foreign-account and occupied-key cases never contact a provider. No real WhatsApp/model acceptance claimed; model seams remain closed in this PR.


## Live vendor, media and bounded drafts — 2026-10-17 (role B, issue #29 items 3-6)

Independent review of PR #34 `reviewed_llm` (issue #29 item 1 for B): the paid
call really is moved outside the business transaction — `worker.py` assigns
`job.model_request_id` and persists it inside the locked block, performs
`provider().propose(request)` with no session open, then re-takes the lock and
refuses on consent, lease, source-revision, context, candidate or control-version
change before writing. The child gets one 20 s deadline (`subprocess.run`
TimeoutExpired -> kill + wait), one request (`_MAX_RETRIES = 0`), a 2 MiB
in/out bound and an identity check on `request_id` / `conversation_id` /
`base_context_version`; anything else is `llm:result-unknown` and is never
resubmitted. `configured_for_live()` passes `None` into `_refusal_reason`,
which is safe because that method only reads configuration. Ran
`test_reviewed_product.py` on the PR head in a throwaway worktree: **27
passed**. Two non-blocking notes remain: the timeout relies on
`communicate()`'s kill + wait (there is no process-group kill), and an
oversized child payload collapses into the generic `llm:result-unknown:process`
code.

**Live quality suite (issue #29 item 3).** `contracts/evaluation/live_quality.json`
adds eight target scenarios — relative date with and without a time basis,
partial reply, two open orders, a first-time request, a vague reply,
instruction injection and a stale source revision — and
`scripts/run_evaluation.py --open-seam` runs them against the real vendor
(refused unless `GIGMATE_LLM_LIVE=1`; the default path stays free). The last
real run was **8 passed / 0 failed**. It found a real defect: the vendor echoes
the wrong identifier into `sources[].message_id` (observed: the work-order id
on every proposal), so four of eight proposals were refused with
`llm:response-provenance-failed:source-message-id`. Because a request carries
exactly one message and revision, the server now writes the source itself
(`_provenance_problem` re-binds, records `llm:source-rebound` on the trace and
still refuses a change with no source at all), and prompt 1.3.0 tells the model
to copy identifiers verbatim. Suggested new-order fields are re-bound the same
way. An earlier run also showed the model proposing an address change after an
injection payload (`proposed`, never `confirmed`); that is recorded as a real
failure mode rather than hidden — the contract stopped it from becoming
business state, but the suite must be re-run.

**Real media (issue #29 item 4).** The seam flag is now configuration-owned:
`GIGMATE_MEDIA_ENABLED=1` replaces the hardcoded `False` and is only the first
gate — live switch, key, `GIGMATE_MEDIA_MODALITIES` and
`GIGMATE_MEDIA_VISION_VENDORS` still follow — so enabling the seam authorises
nothing on its own (pinned by `test_media_live_seam.py`, 9 cases). A real
end-to-end OCR call on a synthetic image returned `segments: ["TUE 3PM"]`,
`coverage: partial`, `model_version: deepseek:deepseek-chat`, prompt 1.1.0; a
real text attachment returned the original text plus two sensible
`unresolved_questions`. The first real response also exposed a second defect:
the vendor adds keys the contract forbids (`segments[].index`), and under
`extra=forbid` that failed the whole proposal, so unknown segment keys are now
dropped server-side instead of trusted. Audio has no vendor in this build:
`asr` is refused with `MEDIA_AUDIO_VENDOR_REQUIRED` unless
`GIGMATE_MEDIA_AUDIO_VENDOR` names one, and naming DeepSeek is refused
explicitly instead of posting the chat key to a default ASR endpoint.

**Evidence promotion (issue #29, B/C).** `work_evidence.attach` now also
refuses a disabled connection (`CONSENT_REVOKED`), expired bytes
(`MEDIA_SOURCE_EXPIRED`) and a cancelled or failed media job
(`MEDIA_RESULT_STOPPED`), so a late result cannot resurrect content a stop or a
consent change already ended (10 evidence cases pass).

**Bounded agent drafts (issue #29, B item 6).** `gigmate.agent_drafts` plus
migration `0023_agent_drafts` add follow-up/polish drafts that are text only:
created either from a proposal the extraction seam already produced under its
own gates or from the merchant's own input — there is no free-form question
path — and bounded by a daily ceiling, a TTL that reads as `expired`,
revocation, opt-in quiet hours and one-time consumption. Consuming returns text
and marks the row used; it never sends, never confirms a field and grants no
execution authority (`execution_authority: false` in the payload). 7 cases pass.

**Operator configuration check.** `scripts/check_model_config.py` reports
whether an installation is privately configured (vendor, model, live gate,
prices, budgets, token caps, time basis, media gates). It prints presence only
and never echoes a key, and states that configuration completeness is not
vendor, price or real-run acceptance.

**Actual evidence for this batch:** backend suite (SQLite) **998 passed / 25
skipped / 12 failed**, where the 12 are the pre-existing native-macOS
`MEDIA_PDF_LIMIT_UNAVAILABLE` cases (the PDF isolation path is Linux-only);
Ruff check/format clean; `export_contracts.py` synchronized; Alembic on a
throwaway SQLite file reaches head `0023_agent_drafts` with no drift. Real
vendor calls used the operator's own key, which stayed in a git-ignored local
`.env` and was never committed.

**Not done, recorded honestly:** no ASR/voice vendor is configured, so no real
transcription was attempted; no PDF was processed end to end against a real
vendor (the local parser refuses on native macOS by design); real OCR accuracy
on customer scans, prompt-injection resilience under real photos, vendor rate
limiting, long-run cost and PostgreSQL row locking remain unverified, and the
live quality suite is 8 synthetic cases, not a production accuracy claim.


## Private configuration and the remaining media seams — 2026-10-17 (issue #29 items 2 and 4)

**Credentials can now be configured as files.** `gigmate.secrets` resolves
`GIGMATE_LLM_API_KEY_FILE` / `GIGMATE_MEDIA_API_KEY_FILE` (or an equivalent
secret mount) in preference to the value variables, because a value leaks into
`docker inspect`, process listings and shell history on a server. A file that is
named but unreadable raises `SecretUnreadable` instead of degrading to
"unconfigured", so an operator never sees a working-looking deployment that
silently refuses every call. Values still work for local runs.
`scripts/check_model_config.py` and `scripts/smoke_deepseek.py` resolve the
credential through the same loader (presence only, never printed).

**Evidence that the file form really works:** the live quality suite was run
again with `GIGMATE_LLM_API_KEY_FILE` pointing at a 600-mode file and with the
value variable emptied — **7 passed / 1 failed** against the real vendor, so
the private-configuration path reaches the vendor and the one failure is vendor
variance, not configuration.

**Vendor selection is now a recorded decision.** ADR 0008
(`docs/en/adr/0008-vendor-selection-and-private-configuration.md`, Chinese
mirror in `docs/zh/`) records: DeepSeek `deepseek-chat` for text and vision
(vision still needs `GIGMATE_MEDIA_VISION_VENDORS=deepseek`, since the image
probe was an account-routing observation); **no audio vendor** — ASR needs its
own OpenAI-compatible endpoint and DeepSeek is refused explicitly for audio, so
the chat key is never posted to a default ASR endpoint; and a nine-step
enabling checklist ending in `scripts/check_model_config.py`.

**PDF against the real vendor.** `scripts/media_pdf_live_check.py` builds a
one-page synthetic PDF and pushes it through parser plus vendor in one run. The
parser sandbox is Linux-only (`media/pdf_child.py` uses resource limits macOS
cannot provide), which is why the 12 native-macOS
`MEDIA_PDF_LIMIT_UNAVAILABLE` cases fail locally by design; the script prints
that platform limit instead of pretending. Inside a Linux container the PDF
parsed and the request reached the live-origin gate — see the result recorded at
the end of this section.

**Still operator actions, not code:** no production credential has been
deployed, and real prices / budgets / token caps must be entered and re-checked
by the maintainer against the vendor's published price list (the checklist says
so). No audio vendor has been procured, so no real transcription was attempted.
Issue #29 items 2 and 4 therefore remain unchecked in the issue itself.


## Platform and database verification, and the audio question — 2026-10-17

**Linux suite: 1031 passed / 12 skipped / 0 failed.** Run inside a
`python:3.12-slim` container against the same tree. This closes the open
question behind the 12 native-macOS `MEDIA_PDF_LIMIT_UNAVAILABLE` failures:
they are the platform limit of the PDF isolation sandbox
(`media/pdf_child.py` uses resource limits macOS cannot provide), not a
defect — the same cases pass on Linux.

**PostgreSQL.** The suite was also run against a real PostgreSQL 16 container
(`TEST_DATABASE_URL` / `DATABASE_URL`) instead of SQLite, which is what the row
locking test needs. It found one real defect this time: `test_agent_drafts.py`
inserted a `Proposal` with a random `event_id`, which SQLite accepts and
PostgreSQL rejects on the `inbox` foreign key; the fixture now creates the
event row first. PostgreSQL results are recorded below once the run finishes.

**Audio is confirmed unavailable on this vendor, not merely unconfigured.**
Two probes posted a synthetic WAV to
`https://api.deepseek.com/v1/audio/transcriptions` and
`https://api.deepseek.com/audio/transcriptions` with the operator key: both
returned HTTP 404. DeepSeek exposes no transcription endpoint, so ASR cannot be
"enabled" by pointing it at the chat vendor — it genuinely needs a different
credential, and the code keeps refusing (`MEDIA_AUDIO_VENDOR_REQUIRED`) until
one is supplied.

**Migration numbering.** `0021_work_order_evidence` was renumbered to
`0022_work_order_evidence` and `0022_agent_drafts` to `0023_agent_drafts`, so
this branch no longer claims the `0021` prefix that PR #34 uses for
`0021_reviewed_product`. The chain still upgrades cleanly on a throwaway
database (head `0023_agent_drafts`) and the migration suite passes (21 cases).
When #34 lands, the two heads will need a merge revision — the same shape the
repository already used for `0020_business_model_heads`.


## Customer conversations, first frontend batch — 2026-10-18

Additive workspace on `andy/customer-conversations`, based on main `f47e740`. See [usage, limits, B/C handoff and acceptance](customer-conversations.md). Authorised chat list/search, bounded visible-window polling (3 s; ten pages/500 rows), edit/revoke updates, reading-position preservation, session-local new-message indicators and compact reuse of the owned multi-type sending gateway are implemented. No automatic read receipts, downloads, model calls or sends occur on entry. Source-based order navigation and reviewed new-order handoff are additive; a changed source removes the old checkbox selection. Existing valid proposal-backed B drafts can be explicitly consumed into the assisted composer, with response identity/binding checks and no automatic send. An unresolved gateway attempt blocks new adoption. Fresh conversational generation/polishing, arbitrary assignment and automatic triggers remain separate B/C integration work. Old APIs fail clearly and retain supported manual paths.

Existing pages keep their defaults; new sending props and compact disclosures are opt-in. Unsent text/origin stays in memory per chat; private read denial clears it. No backend/public contract/migration was changed; no real installation was upgraded, seeded or reset.

Actual verification: full frontend **195 passed**, including **19** new synthetic chat/API/DOM regressions; generated API check, formatting, TypeScript and production build pass. Source-contract export is synchronized; applicable Ruff check and format (139 files) pass. Reused `test_waha_sync.py` and `test_agent_draft_bindings.py`: **51 passed / 2 skipped**, temporary SQLite, one existing Starlette TestClient deprecation warning. No PostgreSQL concurrency claim. Existing JavaScript bundle advisory remains (675.65 kB, 211.68 kB gzip). Browser checks used a disposable synthetic loopback backend with no WAHA/DB/model or sending support: desktop, 390 px phone width with no horizontal overflow, source highlight, English switch preserving raw text/input, and order-to-chat return preserving unsent text; no browser console errors observed. Final real-account text/edit/revoke, attachments, phone delivery, receipt timing and actual B-provider acceptance remain manual. No real message or paid model request was sent.

## Business reply selection white-screen fix — 2026-10-17

With business sending enabled, selecting an approved reply crashed the page:
the frontend read `GET /connectors` as `{data: [...]}`, although the implemented
contract returns `{items: [...], next_cursor: ...}`. Business reply review now
uses the shared validated paginator. It loads every connection page and reports
invalid list responses through the existing error handler. The per-connection
chat endpoint correctly remains a detail response.

Updated the existing sending test to match the implemented connector contract;
added regressions for multiple connector pages without any writes and malformed
connector responses without a render crash. Before the fix both new cases
failed; afterwards all **177 frontend tests passed**. TypeScript, frontend API
type synchronization, Prettier, Vite production build, generated contracts and
repository baseline checks passed (the build retains the bundle-size advisory).
In the local running UI, selecting the existing approved draft and connection
now displays the enabled send-review button. No send was submitted during this
verification. No backend behavior changed; backend tests were not rerun for this
frontend-only correction. This does not establish WhatsApp delivery acceptance.

## 2026-10-18 — local follow-up on PR #41: existing API entry points

Local branch `codex/connect-existing-workflows`, based on PR #41 HEAD `8031eaa`: the feature guide now describes actual capability status and links directly to implemented pages. Manual review connects the existing assignment/dismissal API with source/current-context checks, same-conversation open-order selection, explicit consent, and retained request recovery. It can also open manual creation with the selected conversation. No backend contracts, permissions, provider calls, or live business records were changed for acceptance.

Verification: 186 frontend tests passed (including new feature navigation, reviewed dismissal/assignment, stale/unknown-outcome restrictions, conversation handoff, and invalidated-read error tests). The first full run had one environment-only failure because the new checkout lacked its dependency environment; linking the existing project environment fixed it. A separate ad-hoc TypeScript API invocation failed to resolve Vite types from the parent directory; the production build is the authoritative typecheck. Formatting/typecheck/build and contract/baseline results are recorded after completion below. This follow-up is based on PR #41 and does not review or merge that prerequisite. Model response compatibility/quality and regeneration of stale proposals remain separate work.

Completed checks: production Docker formatting + TypeScript + Vite build passed (existing bundle-size advisory); generated contracts and frontend API types match; baseline passed (92 Markdown files, 1000 links, 3 schemas). Backend implementation unchanged; backend pytest was not rerun. The compiled local frontend was applied at the existing product URL, with no backend restart or account changes.

Local browser acceptance: signed in against the existing product backend, verified all eight capability cards and their shortcuts, opened the latest manual-review item, and observed the conversation-specific create/dismiss controls. No live assignment, dismissal, order creation, or outbound send was submitted.

## PR #39 compatibility with main #40/#41/#42 — 2026-10-18

Merged main `5f8d9e0` into `andy/customer-conversations`. Resolved overlapping App/creation state, work-order presentation, translations and bilingual documentation without dropping either workflow. Main's next-step, inline reply/approval/sending and manual-review operations remain; known fields and pending changes gain exact-source navigation into customer chats. Both review-to-create and chat-to-create use a shared origin state, preserving explicit source hints only for the chat selection. The new source links retain main's readable snippets. No backend/API/migration implementation differs from main, and no real runtime/database was upgraded.

Post-merge frontend **207 passed / 0 failed**, including two new integration regressions for work-order→customer-chat→work-order navigation and exact conversation/message/revision callbacks from known fields and next-step changes. Existing manual-review creation/assignment/dismissal tests and the 19 conversation tests remain green. TypeScript/Vite build, API type sync and Prettier pass. Contract export, baseline and applicable Ruff check/format pass (142 Python files). The main branch's partial-schedule and product-mode regressions have **15 passed** on temporary SQLite (no PostgreSQL locking claim). Existing JS bundle advisory remains: 696.49 kB / 220.03 kB gzip. Real phone, paid model and send acceptance were not rerun; the original manual-acceptance limits still apply.

## PR #39 review follow-up: bounded polling and adoption lifetime — 2026-10-18

WillW27's review identified repeated deep-window polling, inconsistent preview cleanup and missing adoption lifetime guards. Added one shared polling scheduler with abort/overlap/hidden-tab checks, exponential transient-failure backoff capped at 60 seconds, and workspace-wide private-denial suspension requiring an explicit refresh. A preview denial is handled immediately even if another preview is still pending; late results cannot repopulate cleared state. HTTP 408/429 join transient read failures. Initial/deep history remains capped at ten pages/500 rows, but normal three-second refresh follows the previous newest message rather than repeatedly fetching the oldest anchor. Explicit history/source reads are one-shot; older history is revalidated about every 30 seconds. This deliberately preserves old-message edit/revoke review instead of caching history forever. Source binding remains server-authoritative.

Draft consumption now takes an abort signal and ignores late completion outside its component/conversation lifetime; cleanup releases the original busy state once. Aborting does not imply server rollback or allow an automatic repeat. Seen markers are capped at 256 and pruned/cleared on access changes; source navigation uses a stable callback with explicit dependencies, and numbered conversation copy has English/Cantonese formatting. Backend/contracts/migrations remain unchanged. Eleven new regression cases cover per-tick/deep-window request counts, eight-preview batching, 401/403 stop and manual recovery, fast-denial/slow-sibling races, hidden tabs, 60-second backoff, old-history revocations, 408/429 classification and late success/failure after adoption unmount. Every conversation test now asserts zero remaining timers before test cleanup. Real-phone/vendor acceptance remains pending.

Actual evidence: full frontend **218 passed / 0 failed** (30 conversation cases); TypeScript/Vite, generated API type check, Prettier, contract export, baseline (94 Markdown / 1008 local links) and whitespace checks pass. The existing JS bundle advisory remains (697.76 kB / 220.67 kB gzip). Backend implementation is unchanged, so backend/PG/phone/vendor checks were not rerun for this frontend-only correction. No paid request or real outbound send was performed.


PR44 final review: malformed model order IDs and field names could be unhashable JSON arrays/objects and raise before schema validation. Added string guards and four regression cases, preserving review-only handling and partial-field retention. No credentials or live messages used.

PR #39 publication follow-up: main advanced to `f70435a` (#44) during this review batch. Incorporated that main with both contact-label and conversation tests enabled, retained its guided-tour targets and allowed the customer-chat page in the tour's current-view type. Main's order-suggestion dismissal and analysis changes are preserved; no backend/contracts diff remains against main. After compatibility resolution, full frontend **223 passed / 0 failed**, TypeScript/Vite/API type/Prettier checks pass, source contracts and baseline remain synchronized, and Ruff check/format pass (143 Python files). The bundle advisory is 710.07 kB / 225.45 kB gzip. This supersedes the pre-#44 218-test checkpoint above.

After this #44 compatibility merge, focused `test_extraction_language.py`, `test_extraction_split_partial.py` and `test_agent_draft_bindings.py` verification has **48 passed / 1 skipped**, using synthetic providers and temporary SQLite. This checks the inherited parsing and existing draft read/consume bindings; it is not PostgreSQL locking or live-model/phone acceptance.

## 2026-10-18 — automatic-start desktop and explicit manual corrections

PR44 was reviewed and merged after its required backend/frontend/documentation checks passed; its malformed model identity/field-name exception was fixed before merging. This follow-up adds a source-bound, versioned, idempotent merchant command to correct address/schedule/summary/quantity/specification/deadline, preserving distinct customer-confirmation attribution. It reuses atomic calendar/task updates and invalidates only unsent drafts. Rejection now leaves a clear path to manual correction; additive source metadata preserves compatibility with existing local orders.

The Electron desktop startup wizard manages a local Docker backend, separate worker, PostgreSQL and pinned WAHA, uses OS-protected settings and a separate sandboxed business renderer, and performs an explicit, scoped clean installation without importing developer data. Official Docker installation is a first-time prerequisite; no host Python/Node or .env editing is required. GitHub-native macOS arm64/x64 and Windows x64 packaging is configured; native artifact/launch evidence is appended after completion. Bilingual installation/learning guides and ADR0010 document exact deletion scope, normal restart persistence, provenance and unsigned-distribution limits.

Completed checks: 193 frontend tests passed (including new manual correction and stale-source UI tests), 12 new backend correction regressions passed, 90 focused PostgreSQL regressions passed, four desktop lifecycle/cleanup safety tests passed. Frontend formatting/API types/TypeScript/Vite build, Ruff, generated contracts, baseline and diff checks passed. Final full PostgreSQL result: **1121 passed, 27 skipped**; the temporary database was removed. A fresh isolated Docker stack also initialized and authenticated successfully, with orders, calendar, review queue and new-order suggestions all HTTP 200 and empty; its containers/volumes were removed without changing the developer installation. The first startup attempt failed at service readiness; an unchanged rerun passed, and infrastructure startup now retries once without resubmitting business requests. No paid model or live WhatsApp send acceptance is claimed.


Local macOS arm64 DMG/zip built successfully and the native main/sandboxed renderer launched to the initial setup without submitting setup or deleting data. The first GitHub native packaging attempt hit an electron-builder update-channel auto-discovery error when a GitHub token was present during compilation. Auto-update publishing is now explicitly disabled; only the separate artifact-upload step receives the GitHub token. Native builds are rerun from the corrected source tag.


Fresh-install follow-up: newly authorized chats legitimately have context version zero. Their read contract and frontend read/create readiness now accept zero rather than reporting unavailable data. Manual corrections also explicitly supersede earlier proposals for the same field, preserving history and removing obsolete next-action cards. Added three backend regressions. The earlier full PostgreSQL count predates this follow-up; final targeted checks are recorded separately.


Desktop lifecycle follow-up: closing the workbench now quits its hidden setup window and stops only its own stack. Closing during startup cancels owned CLI process trees, prevents later startup commands, and still permits a scoped cleanup command. Added a cancellation regression; no Docker daemon or unrelated process is stopped.


Final fresh-install/correction validation: **1124 PostgreSQL tests passed, 27 skipped**, temporary database removed; **195 frontend tests** and **5 desktop lifecycle/cleanup tests** passed. Ruff, generated contracts/API types, formatting, production build, baseline and diff checks pass. Final native artifacts use the follow-up source tag; distribution and platform acceptance details remain in the release notes.


The real stop/restart acceptance caught a desktop configuration bug: a blank optional model key disabled the extraction provider but still set the live-LLM flag, causing the worker to exit. Live flags now follow whether a key was explicitly configured, and worker configuration/heartbeat health is required before opening the workbench. Added a no-key regression; the final lifecycle suite has six tests. This root cause explains the earlier intermittent service-readiness failures, superseding the initial unconfirmed diagnosis.


Final no-key lifecycle acceptance passed on real isolated Docker: empty product collections, authenticated pinned WAHA version, normal stop/restart preserving the account without supplying its password again, then removal of only that test project. Final desktop safety suite: six passed. No paid model call or real WhatsApp send was performed.

## 2026-10-18 — PR45 review repair batch

Supersedes the initial destructive-install policy above. Installation/build changes and old reset markers no longer trigger deletion. Windows uninstall retains the OS-protected profile; unreadable/corrupt profiles fail closed without recreating credentials. Optional cleanup is separate from startup, excludes the current project, requires explicit legacy opt-in, exact selected resource identities and a typed two-minute single-use confirmation, and reinspects all selected identities before mutation. Profile writes use a private temporary file and atomic replacement.

AI setup now persists explicit enable/disable/key-removal, reviewed USD input/output token prices and bounded per-request budget. Incomplete/invalid settings close live AI while allowing manual startup, and generated Compose settings are tested against the real backend configuration gate without vendor calls. Model secrets moved to a separate API/worker-only volume; initialization removes the obsolete monitor-readable key. Port contention falls back to a persisted free loopback port. CSP permits controlled audio/frame blob previews with the existing sandbox and remote/script/object restrictions retained.

Manual corrections retain additive legacy field defaults and return a definite review-required rejection for corrupt required data. Existing cancellation of old conflict actions and context-zero manual creation are confirmed with formal regressions; these teammate concerns did not require weakening version/source guards. Editing a value clears the customer's prior confirmation checkbox. The release workflow pins one source SHA, validates PostgreSQL/contracts, builds with read-only access and reserves write access for a separate existing-draft publish job that generates/verifies actual installer checksums and refuses tag drift/overwriting assets.

Local evidence: **13 desktop tests**, **196 frontend tests**, API type synchronization, formatting, TypeScript/Vite build, generated contracts, Ruff and baseline passed. A headless Edge check loaded synthetic WAV metadata and a sandboxed blob frame with **zero CSP violations**. Full Windows SQLite backend run: **1127 passed / 30 skipped / 4 failed**, all four failures from the existing AI-contract test reading UTF-8 schema as GBK. After explicitly selecting UTF-8 there, the four failures plus all changed backend/checksum regressions passed (**31 tests**); the entire long suite was not rerun after that one test-reader fix. Docker was stopped, so no local PostgreSQL locking, native installer/Docker lifecycle, real PDF-viewer/attachment, paid model or phone-delivery acceptance is claimed. Updated PR CI provides separate PostgreSQL and platform checks; its results must be reported against the new head, not inherited from old releases. Existing installers are not rebuilt by pushing this batch.

Final safety inspection additionally checks cleanup-review expiry immediately before every mutation, after Docker readiness/identity inspection; a slow Docker operation cannot extend a two-minute authorization. The same 13 desktop tests pass with the expired-at-mutation regression included.

## Mainline send review and service recovery — 2026-10-25

Approved replies now open exact recipient/content review inside the order instead of navigating away. Reading never sends; submission requires separate explicit confirmation and current server/chat permission. Disabled sending, stale approval, unavailable connection and expired/missing chat permission are displayed before submission. Ordinary Reply approvals navigation is preserved.

Read-only workspace requests retry one HTTP 429/502/503/504 response within the original timeout; mutations and authentication failures are never automatically retried. Docker Nginx resolves the API through Docker DNS after container replacement. This port excludes finals pages, contact/QR material, enrollment/reset, seeded scenarios and deployment-specific settings. Actual verification follows after checks complete.

Verification: isolated PostgreSQL 17.9 full suite **1169 passed, 1 skipped, 1 warning**; final frontend **204 passed**, type checking and Vite build passed. Ruff check/format, contract export/API consistency, formatting and baseline passed. An isolated Docker acceptance replaced the API with a different IP and observed proxy recovery without reloading Nginx. Earlier frontend failures exposed outdated fixtures for the added capability read, retry timing and component dependency; these were updated and the entire frontend suite rerun. No production database, live model call or WhatsApp send was used; the running finals installation was not changed. The existing bundle-size warning remains.
