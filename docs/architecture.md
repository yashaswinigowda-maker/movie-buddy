# Movie Buddy — System Architecture

This document defines the complete system architecture for **Movie Buddy**, derived from [problemStatement.md](file:///c:/Users/Yashaswini/movie%20buddy/docs/problemStatement.md). The architecture separates one-time **Offline Ingestion** from real-time **Online Retrieval and Generation**, sharing a local persistent **ChromaDB** vector store.

---

## 1. High-Level Architecture

The offline pipeline processes the fixed 3,000-title Excel dataset into a local persistent ChromaDB store. At runtime, the online retrieval pipeline connects the user chat interface to ChromaDB and the Groq LLM through input and output guardrails.

```mermaid
flowchart TD
    subgraph OFFLINE["Offline Ingestion Pipeline"]
        A["Excel Dataset<br/>movie_buddy_starter_3000.xlsx"] --> B["Offline Data Ingestion<br/>Load Titles & Where to watch"]
        B --> C["Data Cleaning and Preprocessing<br/>Normalize platform_group & certificate"]
        C --> D["Document Creation<br/>One Document per Movie Title"]
        D --> E["FastEmbed Embedding Model<br/>BAAI/bge-small-en-v1.5 ONNX"]
        E --> F[("Persistent ChromaDB Storage<br/>Vectors + Filterable Metadata")]
    end

    subgraph ONLINE["Online Retrieval Pipeline"]
        G["User Chat Interface<br/>Welcome, 4 Prompts, Chat Box"] --> H["Online Retrieval Pipeline<br/>Input Guardrails & Query Parser"]
        H -->|"Semantic + Metadata Search"| F
        F -->|"Top Matching Candidates"| I["Groq LLM<br/>Grounded Recommendation Generation"]
        I --> J["Response Guardrails<br/>Dataset-Only, No Hallucinations, No Spoilers"]
        J --> K["Final Recommendation Cards<br/>Up to 5 Picks + TMDB/JustWatch Footer"]
        K --> G
    end
```

### How Offline and Online Pipelines Connect
- **Shared Artifact:** The offline pipeline writes embeddings and structured metadata to **Persistent ChromaDB Storage** on disk.
- **Zero Runtime Ingestion:** The online pipeline never reads the raw Excel workbook or calls external scraping/movie APIs; it queries the pre-built ChromaDB collection and formats responses using **Groq LLM**.
- **Shared Embedding Model:** Both pipelines use **FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX)** so query vectors and stored document vectors live in the exact same embedding space.

---

## 2. Offline Ingestion Pipeline

The offline pipeline runs during setup/build to transform the raw Excel workbook into a clean, query-ready local vector database.

```mermaid
flowchart TD
    S1["1. Load Excel Dataset<br/>data/data/movie_buddy_starter_3000.xlsx"] --> S2["2. Validate Columns<br/>Titles and Where to watch Sheets"]
    S2 --> S3["3. Clean Missing & Duplicate Values<br/>Empty certificate -> Unknown<br/>Normalize platform_group"]
    S3 --> S4["4. Create One Document per Title<br/>Vibe, Overview, Hook + Metadata"]
    S4 --> S5["5. Generate Embeddings<br/>FastEmbed BAAI/bge-small-en-v1.5 ONNX"]
    S5 --> S6["6. Store Embeddings & Metadata<br/>Insert into ChromaDB Collection"]
    S6 --> S7[("7. Persist Database Locally<br/>Save ChromaDB to Disk")]
```

### Offline Stage Explanations
1. **Load Excel Dataset:** Read `data/data/movie_buddy_starter_3000.xlsx` locally with no network calls or scraping.
2. **Validate Columns (`Titles` and `Where to watch`):** Verify required schema fields (title, type, year, language, runtime/seasons, rating, overview, `platform_group`, access type, availability check date, TMDB link) before processing.
3. **Clean Missing and Duplicate Values:** Deduplicate title records, map empty `certificate` values to `"Unknown"`, standardize `platform_group` names, and join India streaming availability from `Where to watch` onto each title.
4. **Create One Document per Title:** Build a single cohesive text document per title (3,000 total) combining mood, themes, plot overview, and hook, paired with structured metadata for exact filtering.
5. **Generate Embeddings:** Compute dense vector embeddings using **FastEmbed** (`BAAI/bge-small-en-v1.5` via ONNX Runtime), avoiding PyTorch and `sentence-transformers` to stay lightweight.
6. **Store Embeddings and Metadata in ChromaDB:** Upsert each title's ID, embedding vector, document text, and filterable metadata into ChromaDB.
7. **Persist the Database Locally:** Flush the ChromaDB collection to local persistent storage so the web service can load it directly at startup.

---

## 3. Online Retrieval and Generation Pipeline

The online pipeline processes each user prompt through input guardrails, structured query/filter parsing, `"more like <title>"` or vibe embedding, ChromaDB hybrid search with filter relaxation, grounded Groq generation, and output guardrails.

```mermaid
flowchart TD
    U["User Prompt from Chat UI"] --> IG["Input Guardrails<br/>Prompt Injection, Off-Topic,<br/>Piracy & Domain Validation"]

    IG -->|"Piracy"| P_REF["Refuse Piracy Request<br/>Suggest Legal Indian Platforms<br/>if Title Exists in Dataset"]
    IG -->|"Off-Topic"| O_REF["Polite Domain Refusal<br/>Movies & Series Only"]
    IG -->|"Prompt Injection"| I_REF["Ignore Override Attempt<br/>Process Safely or Decline"]
    IG -->|"Valid Query"| PARSE["Groq LLM / Structured Query Parser<br/>Extract Filters & Vibe"]

    PARSE --> ML{"Is Request<br/>More Like Title?"}
    ML -->|"Yes"| REF_T["Find Reference Title<br/>Fetch Search Text/Vector &<br/>Exclude Reference Title ID"]
    ML -->|"No"| EMB["Embed User Query<br/>FastEmbed ONNX"]

    REF_T --> SEARCH["ChromaDB Hybrid Search<br/>Cosine Similarity + Metadata Filters"]
    EMB --> SEARCH

    SEARCH --> RES{"Matching Results<br/>Exist?"}
    RES -->|"No"| RELAX{"Can Relax<br/>Filters?"}
    RELAX -->|"Yes"| RELAX_STEP["Relax Non-Core Filters<br/>e.g. Era, Runtime, Platform"]
    RELAX_STEP --> SEARCH
    RELAX -->|"No"| NOMATCH["Return No-Match Message<br/>Suggest Filter to Relax"]

    RES -->|"Yes"| GEN["Generate Recommendations<br/>Groq Free-Tier LLM<br/>Up to 5 Dataset Picks"]
    GEN --> OG["Output Guardrails<br/>Dataset-Only, No Hallucinations,<br/>No Spoilers"]
    OG --> CARDS["Render Recommendation Cards<br/>TMDB & JustWatch Footer"]
```

### Online Stage Explanations
1. **User Prompt from Chat UI:** Accepts natural language requests from the chat box (alongside a welcome message and 4 example prompts).
2. **Input Guardrails:**
   - **Piracy:** Blocks download, torrent, or free-link requests for paid titles and suggests legal Indian platforms if the title is in the dataset.
   - **Off-Topic:** Politely declines queries unrelated to movies or series.
   - **Prompt Injection:** Ignores instructions attempting to override system rules; processes safely or declines.
   - **Valid Query:** Passes legitimate movie/series requests forward.
3. **Groq LLM / Structured Query Parser:** Extracts structured filters (language, movie/series, era/year, length, `platform_group`, free to watch, certificate, intensity, content to avoid, watching-with context) and semantic vibe cues.
4. **"More Like `<title>`" Branching:**
   - **Yes:** Locates the reference title in the dataset, uses its text/vector for similarity search, and excludes the reference title's own ID from results.
   - **No:** Embeds the user's natural language vibe query using FastEmbed ONNX.
5. **ChromaDB Hybrid Search:** Runs cosine similarity search combined with structured metadata filters against the local persistent ChromaDB store.
6. **No-Result & Filter Relaxation Loop:** If no titles match, relaxes secondary filters and retries; if still empty after relaxation, informs the user and suggests which filter to relax.
7. **Groq Recommendation Generation:** Prompts Groq's free-tier LLM strictly with the retrieved dataset records (up to 5 picks) to write a one-line hook and "why it matches" explanation alongside exact metadata (title, type, year, language, runtime/seasons, rating, India `platform_group`, access type, availability check date, TMDB link).
8. **Output Guardrails:** Verifies that every recommended title and attribute comes strictly from the retrieved dataset records and contains no spoilers.
9. **Render Recommendation Cards:** Displays up to 5 structured cards in the UI with the required footer: `'This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.'`

---

## 4. Technical Constraints & Resource Budget

| Constraint / Component | Specification | Architectural Impact |
| :--- | :--- | :--- |
| **Runtime** | Python 3.11 | Standard, lightweight runtime using free open-source libraries only |
| **Embeddings** | FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX) | Avoids PyTorch and `sentence-transformers` to keep RAM and image size small |
| **Vector Database** | ChromaDB (persistent local storage) | Zero external DB cost; fast local cosine + metadata search |
| **LLM** | Groq free-tier API | Fast inference for query parsing and grounded generation; API key kept in `.env` |
| **Hosting** | Render free web service | Single lightweight web process with pre-built ChromaDB |
| **Memory Limit** | **512 MB RAM** | ONNX runtime + local ChromaDB + stateless request handling fit safely under 512 MB |
| **Latency Target** | **< 5 seconds** (warm) | Local vector lookup + fast Groq inference keeps end-to-end warm latency under 5s |
| **Data & Auth Rules** | Fixed 3,000-title Excel dataset; no scraping, no logins, no watch history | Fully stateless backend; zero external data APIs or paid tools |
