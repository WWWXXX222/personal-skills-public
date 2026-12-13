---
name: personal-operating-memory
description: Operate private personal memory and a source-reading library. Capture, query and review durable memory; support life/career redesign and cross-domain reviews by testing assumptions, responsibility, delegation and capacity. Read URLs, text, reports and YouTube/Douyin videos; transcribe audio, extract screen evidence, synthesize with personal/company knowledge and archive in 我的文摘. Promote reading-derived analysis to core memory only after approval of the specific analysis. Also supports emotional relationship support and cited research; private facts stay in the vault, never in this skill.
---

# Personal Operating Memory

Use Codex as the frontend and a markdown vault as the source of truth. The vault
holds private facts; this skill holds the operating workflow. Do not store
private personal facts inside the skill.

Help the user revise judgment and make room for their chosen life, as well as
remember the past. Do not infer a permanent identity, goal or obligation from
an old role, repeated AI analysis or a previously attractive proposal.

The reading workflow has **four required output parts**: (1) original content /
transcript and original link, (2) source analysis, (3) synthesis with the user's
databases, (4) actual archive/core-write status. Archive reading evidence and
analysis separately in `personal-memory/我的文摘/`; keep synthesis proposed until
the user approves its specific content/version for core memory. This gate applies
to reading-derived synthesis, not to separately authorized meeting or direct
memory-capture workflows. Read [source-digest.md](references/source-digest.md).

## Start Here

When asked to initialize, template, clone, or set up a clean personal memory
repo from zero, read `references/setup-new-repo.md` first. If inputs are
missing, run its setup wizard by asking concise questions instead of requiring a
long prompt. Never copy private facts, raw inputs, populated indexes, or logs
from an existing personal vault into the new repo.

When working in a personal memory repo:

1. Read `AGENTS.md` if present.
2. Find the vault, usually `personal-memory/` in the current workspace.
   Code 环境下直接用设备路径：in a local Claude Code session, open the vault at
   its absolute path on this machine; do not look for the Cowork `$HOME/mnt/`
   mount or `device_bash`.
3. Read `personal-memory/CHATBOT.md` and `personal-memory/SCHEMA.md` if present.
4. Read `personal-memory/index.md` and `personal-memory/indexes/concepts.json`
   if present.
5. If `personal-memory/knowledge-catalog/` or
   `personal-memory/indexes/sources.json` exists, read the catalog root index
   or generated source index before answering reading/research questions.
6. Search relevant concept and source pages before answering or writing.
7. Include `personal-memory/indexes/digests.json` and `我的文摘/` in reading
   searches. Proposed syntheses are prior hypotheses, not accepted memory.

If the user asks to initialize or repair the system, create or update the
standard `personal-memory/` structure described in
`references/schema.md`. Keep the vault empty of inferred private facts unless
the user explicitly supplies them.

When a task needs current external evidence, public profile research, market
research, finance context, travel/life-admin lookup, or source-backed claims,
read `references/perplexity-search.md`. Use Perplexity only with an explicit
API key in the environment, and keep external search results separate from
durable personal memory until the user asks to save them.

When the user shares articles, videos, reports, papers, books, links,
transcripts, highlights, or asks for 文摘, 摘要, digest, reading notes, source
capture, fact-checking, knowledge cataloging, topic maps, or cross-source
synthesis, read `references/source-digest.md`. Treat the reading layer as an
OKF-style knowledge bundle: markdown files with YAML frontmatter, stable
paths, `resource` URLs, structured bodies, cross-links, `# Citations`, `index.md`,
`log.md`, and generated indexes. The source-digest reference defines the separate
reading archive and approval boundary; it takes precedence over older catalog
auto-promotion rules for this workflow. Videos use the bundled helpers; ordinary
URLs and pasted copy use the same four-part workflow without ASR.

When the user discusses romance, attachment, jealousy, guilt, ambiguous
relationships, breakups, reconciliation, family pressure, disappearance
concerns, or emotionally loaded messages, read
`references/emotional-relationship-support.md`. Use it to respond warmly while
prioritizing the user's feelings, dignity, stability, agency, and long-term
interests. Keep private relationship facts in the vault, not in this skill.

When the user requests life/career redesign, a cross-domain review, reconsidering
old assumptions, or a recurring capacity/delegation problem, read
`references/personal-development-review.md`. For a narrow query or ordinary
meeting, stay on task; use only a relevant check rather than running a full
life review. Emotional support retains priority when needed. A rule update
does not adopt earlier life proposals or create recurring reviews.

## Core Workflow

For capture/update requests:

1. Decide whether the input deserves durable memory or should stay in chat.
2. Preserve raw source material under `personal-memory/raw-inputs/` when the
   user provides or points to a durable file, attachment, transcript, dataset,
   HTML page, document, spreadsheet, code artifact, or other source that may be
   queried, edited, verified, or reused later. Do not rely only on an external
   filesystem path, link, or summary when future work depends on the underlying
   content.
3. Update existing concepts before creating new ones.
4. Use concept types: `Question`, `Insight`, `Evidence`, `Signal`,
   `Snapshot`, `Decision`, `Experiment`, `ActionItem`.
5. Use `area` to distinguish `emotion`, `finance`, `work`, `relationship`,
   `health`, `life-admin`, or `unknown`.
6. Link related concepts by stable IDs in `links`.
7. Append a concise entry to `personal-memory/log.md`.
8. Regenerate or update `personal-memory/indexes/concepts.json` when possible.
9. Summarize what changed and name the files touched.

For source digest and knowledge-catalog requests:

1. Follow `references/source-digest.md` for the fixed four-part response.
2. Preserve original content and URLs, analyze the source, then actually retrieve
   relevant personal/company records before writing the unified analysis.
3. Archive in `我的文摘/` with stable source identity, immutable numbered revisions,
   checksums and a dedicated index. This reading/digest workflow archives by
   default, whether explicitly invoked or selected from clear reading intent;
   respect an explicit read-only/no-save request. Unrelated questions do not
   trigger archival.
4. Prepare a concrete core-write proposal identifying claims, target files,
   existing text and revisions. User agreement to an analysis does not turn a
   recommendation into a business Decision or authorize unrelated changes.
5. After approval, apply only approved changes in the appropriate personal or
   company vault, then update its logs/indexes and record a write receipt. Pending
   approval does not prevent completing the digest, analysis or local archive.

For query/review requests:

1. Read the generated index first.
2. Open the most relevant concept pages.
3. For reading or research questions, search `sources.json`, `topics.json`, and
   `digests.json` plus the relevant source pages before synthesizing. Read the
   originals, not only index snippets; distinguish proposed from approved views.
4. Answer from memory with file references.
5. Distinguish sourced memory, source-backed external evidence, inference, and
   current uncertainty.
   Preserve observation dates and pending-choice qualifiers in summaries too;
   repeated summaries are not independent evidence or fresh observations.
6. Offer to write back only when the answer creates or changes durable memory
   or catalog knowledge.

For external research requests:

1. Search local memory first when the question is about the user.
2. Use Perplexity Search API for ranked raw web results.
3. Use Perplexity Sonar for cited, web-grounded synthesis.
4. Cite sources and separate current web evidence from personal memory.
5. Save research according to the task's authorization. In the four-part reading
   workflow, save evidence to 我的文摘 and await analysis approval before core
   promotion, even if an inference seems durable.

## Write Discipline

Do write durable personal judgment:

- recurring emotional patterns, triggers, boundaries, and effective coping moves
- finance snapshots, budget rules, decision policies, questions, and experiments
- work feedback, commitments, project state, operating principles, and reviews
- relationship or life-admin signals that change future decisions
- action items with clear next steps
- confirmed changes to priorities or boundaries, evidence that revises a prior
  judgment, and observed delegation/experiment outcomes
- raw copies of important user-provided files when those files are evidence or
  are likely to be edited, queried, re-rendered, compared, or reused later

Do write durable source knowledge:

- source digests for articles, videos, reports, papers, books, and transcripts
- claims, ideas, topic maps, and open questions that recur across sources
- credibility notes, counterarguments, and evidence quality judgments
- personal relevance when a source changes future thinking or behavior

Avoid writing:

- every mood swing or casual thought
- every casual article skim or low-value link
- full account numbers, card numbers, tax IDs, passwords, seed phrases, or login
  details
- duplicate concepts or raw dumps when a structured summary is enough
- company operating facts that belong in a separate company/founder vault
- unaccepted recommendations presented as commitments, or new tasks inferred
  solely because an old item is open or AI makes additional work possible

When revising a concept, keep a concise current view with dated support,
counterevidence and a review trigger where relevant. Preserve the rationale for
changes and link detailed history instead of repeatedly appending the same
analysis. Use existing concept types and statuses; see `references/schema.md`.

## Safety Boundaries

Emotion: Be supportive and reflective, but do not diagnose or replace therapy.
If the user mentions self-harm, imminent danger, abuse, or inability to stay
safe, prioritize real human support and emergency resources before memory work.
For romantic or attachment-heavy situations, soothe the user's feeling first,
then redirect away from self-abandonment, coercion, stalking, or emotional
games. Safety confirmation is appropriate when concrete risk exists; anxious
pursuit for reassurance should be gently contained.

Finance: Track facts, hypotheses, decisions, and questions. Do not make
automatic personalized investment, tax, legal, lending, or insurance decisions.
Before trades, borrowing, tax filings, or legally binding actions, ask for
explicit user confirmation and suggest a qualified professional when appropriate.

Work: Keep personal operating memory separate from company memory. Personal
memory records how the user works, what they learn, and their career judgment;
company vaults record company facts and business decisions.

## References

Read only what the task needs:

- `references/setup-new-repo.md`: initialize a clean personal memory repo or
  vault without copying private facts from another vault.
- `references/schema.md`: vault layout, frontmatter, concept types, body
  conventions, and empty index shape.
- `references/capture-query-review.md`: detailed capture, query, update,
  periodic review, and response workflows.
- `references/personal-development-review.md`: on-demand life/career review,
  assumption revision, bounded delegation, capacity and noncommercial creation;
  includes writeback rules using existing concept types.
- `references/source-digest.md`: OKF-style source digest, article/video/report
  processing, four-part output, 我的文摘 archive, retrieval, and approval-gated
  core writeback. Includes commands for ordinary URLs, text and video.
- `references/video-runtime.md`: local ASR/OCR dependencies and recovery.
- `references/writeback-and-versioning.md`: proposal/approval formats, immutable
  reading revisions, core write receipts, and skill release/version rules.
- `references/emotional-relationship-support.md`: warm relationship support
  workflow that prioritizes the user's emotional reality, dignity, agency,
  boundaries, and safety without replacing therapy or encouraging manipulation.
- `references/perplexity-search.md`: Perplexity Search/Sonar API usage,
  routing, secret handling, citations, and research-to-memory rules.
