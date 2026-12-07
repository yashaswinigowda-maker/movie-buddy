# Movie Buddy — Implementation Plan

This implementation plan breaks down **Movie Buddy** into **Phases 0–9**, derived from [problemStatement.md](file:///c:/Users/Yashaswini/movie%20buddy/docs/problemStatement.md) and [architecture.md](file:///c:/Users/Yashaswini/movie%20buddy/docs/architecture.md). Every phase strictly uses **free models, free tools, and free hosting limits** (Python 3.11, FastEmbed ONNX, local persistent ChromaDB, Groq free-tier API, and Render 512 MB RAM free web service).

---

## Free-Tier Stack & Resource Guardrails

| Layer | Choice | Free-Tier / Resource Limit |
| :--- | :--- | :--- |
| **Runtime** | Python 3.11 | Open-source only; no paid SDKs |
| **Embeddings** | FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX) | No PyTorch or `sentence-transformers` (keeps RAM & image size small) |
| **Vector DB** | ChromaDB (local persistent) | Stored on disk; zero external DB cost |
| **LLM** | Groq free-tier API | Secrets in `.env` (never committed); stay within free RPM/TPM limits |
| **Hosting** | Render free web service | **512 MB RAM limit**; **< 5 seconds** warm response latency |
| **Data & Scope** | `data/data/movie_buddy_starter_3000.xlsx` only | 3,000 titles; no scraping, no other APIs, no user accounts/watch history |

---

## Phase 0: Setup

- **Goal:** Establish a clean, reproducible Python 3.11 project structure with free dependencies and secure environment configuration.
- **Tasks:**
  1. Initialize the repository structure (`src/`, `tests/`, `data/`, `docs/`, `chroma_db/`).
  2. Pin **Python 3.11** (`runtime.txt` or `.python-version`) and create `requirements.txt` using only lightweight, free packages (e.g., `openpyxl`, `fastembed`, `chromadb`, `groq`, `python-dotenv`, `streamlit` or lightweight web UI framework, `pytest`). Exclude PyTorch and `sentence-transformers`.
  3. Create `.env.example` with `GROQ_API_KEY=` and add `.env` (plus local caches/artifacts) to `.gitignore` so secrets are never committed.
  4. Verify local virtual environment creation and dependency installation within a minimal memory footprint.
- **Exit Criteria:**
  - `python --version` reports `3.11.x` and all packages in `requirements.txt` install cleanly without PyTorch.
  - `.env` is gitignored and `.env.example` documents required variables.
  - Groq API connectivity test succeeds using the free-tier key from `.env`.

---

## Phase 1: Load and Clean the Data

- **Goal:** Load and validate the fixed 3,000-title Excel dataset (`Titles` and `Where to watch` sheets) into clean, normalized in-memory records.
- **Tasks:**
  1. Load `data/data/movie_buddy_starter_3000.xlsx` (`Titles` and `Where to watch` sheets) using `openpyxl` / `pandas` without any external APIs or scraping.
  2. Validate expected columns against the `Data dictionary` sheet.
  3. Clean missing and duplicate values:
     - Deduplicate title rows.
     - Map empty `certificate` values to `"Unknown"`.
     - Use `platform_group` as the canonical platform name.
     - Normalize language, movie/series type, release year/era, runtime (or seasons), rating, access type (`subscription`, `free`, `rent`, `buy`), and availability check date.
  4. Join India streaming availability rows from `Where to watch` onto each corresponding title.
- **Exit Criteria:**
  - All 3,000 titles load with zero unhandled schema or type errors.
  - Every record has a valid `certificate` (non-empty or `"Unknown"`), canonical `platform_group` entries, and attached India watch options.
  - Automated data-validation script/tests pass on the cleaned dataset.

---

## Phase 2: Chunking (Document Construction)

- **Chosen Strategy:** **1 Document (Chunk) per Title + Structured ChromaDB Metadata** (entity-level chunking instead of fixed-size token splitting).
  - *Why:* Preserves mood/theme/plot cohesion in one vector, maps 1-to-1 to recommendation cards without duplicate-title hits, fits `BAAI/bge-small-en-v1.5`'s 512-token window, separates exact filters (`platform_group`, `certificate`, `language`, `year`, `access_type`) into metadata for cleaner embeddings, and keeps the index at 3,000 vectors for Render's 512 MB RAM limit and `< 5s` warm latency.
- **Goal:** Transform each cleaned title record into one cohesive, retrieval-ready document paired with structured metadata for hybrid filtering, and persist the chunks to `data/processed/`.
- **Tasks:**
  1. Design a deterministic document template (**1 document per title**, 3,000 documents total) so plot/vibe context is never split across chunks.
  2. Include vibe-rich fields in the document text: title, movie/series type, language, year/era, mood, themes, plot overview, and hook (soft-truncating only unusually long overviews to stay within 512 tokens).
  3. Attach structured metadata fields to each document for exact pre-filtering: `title_id`, `title`, `type` (movie/series), `language`, `year`, `runtime_mins` / `seasons`, `rating`, `certificate`, `platform_group` list, `is_free` flag, `access_types`, `checked_date`, and `tmdb_url`.
  4. Save all generated chunks (text + metadata) to `data/processed/` and inspect sample chunks.
- **Exit Criteria:**
  - Exactly 1 document + metadata dict is generated per unique title (up to 3,000 documents) and saved in `data/processed/`.
  - No document exceeds FastEmbed's token window (`BAAI/bge-small-en-v1.5` 512-token max sequence length) without clean truncation/formatting.
  - Spot-check of sample chunks confirms all required display and filter fields are preserved in metadata.

---

## Phase 3: Embeddings and Vector Database

- **Chosen Stack:** **FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX, CPU-only, no PyTorch)** + **ChromaDB (`PersistentClient` at `data/chroma/`)**.
  - *Why:* Zero PyTorch, no API key required, fits Render's 512 MB RAM limit, and provides native metadata filtering alongside cosine similarity.
- **Goal:** Embed all title documents using FastEmbed ONNX and persist them in a local ChromaDB collection inside `data/chroma/` ready for fast online queries.
- **Tasks:**
  1. Initialize **FastEmbed** with `BAAI/bge-small-en-v1.5` (ONNX Runtime).
  2. Batch-embed all 3,000 title documents from `data/processed/chunks.json` offline to keep runtime memory low.
  3. Initialize a local persistent **ChromaDB** client (`PersistentClient(path="data/chroma")`) with cosine similarity configured.
  4. Upsert all document IDs, embeddings, text documents, and metadata into the ChromaDB collection and persist to disk.
- **Exit Criteria:**
  - Persistent ChromaDB directory `data/chroma/` exists on disk with all 3,000 title vectors indexed (`collection.count() == 3000`).
  - Sample similarity queries (e.g., `"family thriller"`) return relevant titles with complete metadata in milliseconds without re-embedding the corpus.

---

## Phase 4: Retrieval

- **Chosen Strategy:** **Rule-Based Metadata Filter Extraction + ChromaDB `where` Pre-Filtering + Cosine Similarity** (no LLM in Phase 4).
  - *Why:* Keeps retrieval deterministic, fast, and free of LLM rate-limit overhead while enforcing exact constraints for facts (`language`, `type`, `release_year`, `platforms`), `is_free`, and `runtime_mins`, and explicitly reporting when nothing matches.
- **Goal:** Implement accurate hybrid retrieval (structured filters + semantic vibe search + `"more like <title>"` mode) with explicit no-match reporting.
- **Tasks:**
  1. Build a deterministic rule-based query & filter parser (`src/retrieve.py`) to extract `language`, `type` (`movie`/`series`), `is_free`, `max_runtime_mins`, `platform`, and `"more like <title>"`.
  2. Implement `"more like <title>"` branching: look up the reference title in ChromaDB, reuse its document text/embedding for similarity search, and exclude the reference title's ID from candidates.
  3. For standard queries, embed the query using FastEmbed ONNX (`BAAI/bge-small-en-v1.5`) and execute ChromaDB cosine similarity + `where` metadata filtering.
  4. Implement **explicit no-match handling**: if 0 results return, do not pad or invent results; return `status="no_match"` with a clear message suggesting which filter to relax.
- **Exit Criteria:**
  - Hybrid retrieval returns up to 5 relevant candidates with similarity scores for multi-filter queries.
  - `"More like <title>"` excludes the anchor title and returns similar dataset titles.
  - Zero-match queries return `status="no_match"` with a clear filter-relaxation suggestion.

---

## Phase 5: Generation with Groq

- **Chosen Model & Params:** `openai/gpt-oss-20b` (Groq free-tier API, zero local RAM), `temperature=0.2`, `max_tokens=500`, configured via `.env` (`GROQ_MODEL`, `GROQ_TEMPERATURE`, `GROQ_MAX_TOKENS`, `TOP_K_RESULTS`).
- **Goal:** Generate concise, grounded, spoiler-free recommendations (up to 5 picks) from retrieved dataset candidates using Groq's free-tier LLM.
- **Tasks:**
  1. Design a strict system prompt instructing Groq to use **only** the retrieved dataset records provided in context.
  2. Format each pick with every required field:
     - Title, movie/series, year, language, runtime (or seasons), rating
     - One-line hook and why it matches the user's request
     - Where to watch in India: `platform_group`, access type (`subscription`, `free`, `rent`, or `buy`), and availability check date
     - TMDB link
  3. Handle no-match responses clearly by explaining nothing matched and suggesting which filter to relax.
  4. Tune model choice (fast Groq free-tier model) and token budgets (`max_tokens`) to stay within free-tier rate limits and achieve `< 5s` warm latency.
- **Exit Criteria:**
  - Groq responses consistently return structured, grounded recommendations with all required fields populated from retrieved metadata.
  - Warm end-to-end retrieval + generation completes in under 5 seconds.

---

## Phase 6: Guardrails

- **Goal:** Enforce strict safety, dataset-grounding, anti-piracy, no-spoiler, and prompt-injection rules before retrieval and after generation.
- **Tasks:**
  1. **Input Guardrails (Pre-Retrieval):**
     - Detect and refuse piracy requests (downloads, torrents, free links to paid titles), suggesting legal Indian platforms if the title exists in the dataset.
     - Detect and politely decline off-topic requests (anything not about movies or series).
     - Detect and neutralize prompt-injection attempts trying to override system rules.
  2. **Output Guardrails (Post-Generation):**
     - Verify every recommended title ID/name exists in the retrieved dataset context (never recommend outside titles or invent ratings, years, or platforms).
     - Ensure descriptions use only the hook and overview with **no spoilers**.
     - Enforce the maximum of 5 picks per response.
- **Exit Criteria:**
  - Adversarial tests for off-topic queries, piracy requests, prompt injections, external title bait, and spoiler requests all pass.
  - Zero hallucinated titles, platforms, ratings, or years appear in test outputs.

---

## Phase 7: UI

- **Goal:** Build a clean, responsive chat interface with card-based results and required TMDB/JustWatch attribution.
- **Tasks:**
  1. Implement the **Welcome message** explaining what Movie Buddy does.
  2. Add **4 clickable example prompts** covering vibe, language, runtime, free-to-watch, and `"more like <title>"` queries.
  3. Build the **Chat box** for natural language conversation without any login, account, or persistent watch history.
  4. Render recommendation **results as cards** displaying all required fields (title, type, year, language, runtime/seasons, rating, one-line hook, why it matches, India `Where to watch` details, and clickable TMDB link).
  5. Add the mandatory footer verbatim:
     `This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.`
- **Exit Criteria:**
  - Welcome message, 4 example prompts, chat box, card layout, and exact TMDB/JustWatch footer render cleanly on desktop and mobile viewports.
  - Clicking any example prompt triggers the full pipeline and displays formatted cards.

---

## Phase 8: Testing

- **Goal:** Validate end-to-end accuracy, guardrails, edge cases, memory usage, and latency against a 20-question test suite.
- **Tasks:**
  1. Create a 20-question evaluation suite covering:
     - Multi-filter Indian language queries (Kannada, Hindi, Tamil, Telugu, Malayalam)
     - Vibe/mood/theme queries and `"more like <title>"`
     - Content-to-avoid, certificate, intensity, and watching-with queries
     - No-match / filter-relaxation queries
     - Guardrail probes (piracy, off-topic, prompt injection, non-dataset famous movies)
  2. Run automated unit tests (cleaning, chunking, retrieval, guardrails) and the 20-question end-to-end suite.
  3. Profile peak RAM usage locally to ensure it stays comfortably below **512 MB**, and measure warm response latency (**< 5 seconds**).
- **Exit Criteria:**
  - All **20 test questions pass** all functional and guardrail assertions.
  - Peak memory usage fits under 512 MB RAM and warm responses arrive in under 5 seconds.

---

## Phase 9: Deploy on Render

- **Goal:** Deploy Movie Buddy to a public Render free web service and verify live performance and stability.
- **Tasks:**
  1. Configure Render deployment (`render.yaml` or web service settings) with Python 3.11, build command, and start command.
  2. Ensure the pre-built persistent ChromaDB index is included (or built cleanly during the Render build step) so runtime startup stays fast and under 512 MB RAM.
  3. Add `GROQ_API_KEY` in Render's environment variables dashboard (never in git).
  4. Deploy and smoke-test the live public URL (cold start + warm requests, UI cards, footer, and guardrails).
- **Exit Criteria:**
  - App is live on a public Render URL with zero startup or OOM errors.
  - Warm queries on the live Render link return accurate card results in **under 5 seconds**.
  - `.env` and API keys remain excluded from version control.
