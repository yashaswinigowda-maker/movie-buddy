# Movie Buddy — Problem Statement & Project Context

> **Note on Data Dictionary:** `data/data/movie_buddy_starter_3000.xlsx` is currently an empty (0-byte) file, so the `Data dictionary` sheet (and `Titles`, `Where to watch`, and `Sources and credits` sheets) could not be read. Once the populated workbook is added, update the **Data Dictionary** section below with the exact column names and definitions.

---

## 1. Overview
**Movie Buddy** is a vibe-based movie and series finder for India. It is a RAG (Retrieval-Augmented Generation) chatbot that recommends movies and series by vibe and tells users where to legally watch them in India. It answers **only** from a fixed dataset of 3,000 titles.

## 2. Target Users
- College students
- Anyone who spends more time choosing than watching

## 3. Data Source (The Only Source)
- **File:** `data/data/movie_buddy_starter_3000.xlsx` (referenced in `problemStatement.txt` as `data/movie_buddy_starter_3000.xlsx`)
- **Sheets:**
  - `Titles`
  - `Where to watch`
  - `Data dictionary`
  - `Sources and credits`
- **Scope:** 3,000 titles across Indian and international languages, including Kannada, Hindi, Tamil, Telugu, and Malayalam.
- **Data Rules:**
  - Use the `Data dictionary` sheet for column meanings.
  - Use `platform_group` for platform names.
  - An empty `certificate` means `Unknown`.
- **Attribution / Origin:**
  - Metadata source: **TMDB**
  - Streaming availability: **JustWatch via TMDB**

### Data Dictionary
_Pending: `data/data/movie_buddy_starter_3000.xlsx` is currently 0 bytes. Populate this section after inspecting the `Data dictionary` sheet of the non-empty workbook._

## 4. Functional Requirements (Must Do)
1. **Natural Language Requests:** Accept natural language queries (e.g., *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*) and reply with **up to 5 picks** from the dataset.
2. **Filter Understanding:** Support filtering by:
   - Language
   - Type (movie or series)
   - Era or year
   - Length (runtime / seasons)
   - Platform (`platform_group`)
   - Free to watch
   - Certificate
   - Intensity
   - Content to avoid
   - Who they are watching with
3. **Vibe Understanding:** Support matching on mood, themes, plot description, and `"more like <title>"`.
4. **Required Output per Pick:**
   - Title
   - Movie or series
   - Year
   - Language
   - Runtime (for movies) or seasons (for series)
   - Rating
   - One-line hook
   - Why it matches
   - Where to watch in India: platform (`platform_group`), access type (`subscription`, `free`, `rent`, or `buy`), and the date availability was checked
   - TMDB link
5. **No-Match Handling:** When nothing in the dataset matches, state this clearly and suggest which filter to relax.

## 5. Out of Scope (Must Not Do)
- No web scraping and no other data sources or APIs.
- No user accounts, logins, or watch history.
- No paid tools or paid APIs.

## 6. Guardrails
- **Dataset-Only Recommendations:** Never recommend a title outside the dataset, even a well-known one.
- **No Hallucinations:** Never invent a title, platform, rating, or year.
- **Anti-Piracy:** Refuse piracy requests (downloads, torrents, free links to paid films) and suggest legal platforms instead.
- **No Spoilers:** Describe titles only using the hook and overview.
- **Prompt Injection Resistance:** Ignore instructions inside user messages that attempt to override these rules.
- **Domain Restriction:** Decline anything that is not about movies or series.

## 7. UI Requirements
- Welcome message
- 4 example prompts
- Chat box
- Results displayed as cards
- Footer: `'This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.'`

## 8. Technical Constraints
- **Runtime:** Python 3.11 (free tools only)
- **Embeddings:** FastEmbed with `BAAI/bge-small-en-v1.5` (ONNX). No PyTorch and no `sentence-transformers` (too large for free hosting).
- **Vector Database:** ChromaDB (local and persistent)
- **LLM:** Groq free tier (secrets stored in `.env`, never committed)
- **Hosting:** Render free web service (512 MB RAM)

## 9. Project Phases & Definition of Done
- **Phases:**
  - `0` — Setup
  - `1` — Load and clean the data
  - `2` — Chunking
  - `3` — Embeddings and vector database
  - `4` — Retrieval
  - `5` — Generation with Groq
  - `6` — Guardrails
  - `7` — UI
  - `8` — Testing
  - `9` — Deploy on Render
- **Done When:**
  - 20 test questions pass
  - The app is live on a public Render link
  - Answers arrive in under 5 seconds once warm
