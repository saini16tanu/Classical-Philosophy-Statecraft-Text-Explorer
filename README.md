# Classical Philosophy & Statecraft Text Explorer

A Retrieval-Augmented Generation (RAG) system over a 50-page PDF, *Compendium of Classical Statecraft & Philosophy: Arthashastra & Gita Selections*. It answers questions **only** from the document, cites the exact page and chunk it used, and returns `[not found]` for anything the text does not contain.

## Tech Stack

| Component | Tool |
|-----------|------|
| PDF parsing | `pypdf` |
| Chunking | `langchain-text-splitters` (`RecursiveCharacterTextSplitter`) |
| Embeddings | ChromaDB `DefaultEmbeddingFunction` (local all-MiniLM-L6-v2 ONNX, no API key) |
| Vector store | ChromaDB `PersistentClient` (`chroma_db/`) |
| LLM | Google Gemini via `google-genai` (`gemini-3.8-flash`) |
| Config | `python-dotenv` (`.env`) |

## Architecture

```
 ┌──────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐   ┌───────────────────┐
 │   PDF    │──▶│    Clean     │──▶│    Chunk     │──▶│    Embed     │──▶│     ChromaDB      │
 │ (pypdf,  │   │ strip header │   │ per page,    │   │ Default      │   │ PersistentClient  │
 │ 50 pages)│   │ & footer     │   │ 800 / 150    │   │ Embedding Fn │   │ "compendium"      │
 └──────────┘   └──────────────┘   └──────────────┘   └──────────────┘   └─────────┬─────────┘
                                                                                   │
                                                                                   ▼
 ┌──────────────────────┐   ┌──────────────────────────────┐   ┌──────────────────────────┐
 │ Answer + Sources     │◀──│ Gemini (strict, context-only │◀──│ Retrieve top-5 chunks    │◀── Question
 │ "Page 8 (p8_c0)"     │   │ JSON: answer, used_chunk_ids)│   │ (labelled page+chunk_id) │
 └──────────────────────┘   └──────────────────────────────┘   └──────────────────────────┘
```

## Project Structure

```
├── data/arthashastra_and_gita_compendium_50p.pdf
├── ingest.py          # PDF -> clean -> chunk -> embed -> ChromaDB
├── rag.py             # answer(question) -> {"answer", "sources"}
├── main.py            # runs the 5 test questions, writes outputs.json
├── outputs.json       # real results
├── screenshots/output.png
├── requirements.txt
├── .env.example
└── README.md
```

## PDF Ingestion

- `pypdf.PdfReader` reads the PDF one page at a time, with 1-based page numbers.
- Every page has boilerplate that would pollute retrieval, and a cleaning step removes it with regexes, line by line:
  - Header title: `Compendium of Classical Statecraft & Philosophy ... Official Reference Corpus`
  - Header page marker: `Document Page X of 50`
  - Footer: `Page X of 50 | Confidential Assessment Corpus - Do Not Distribute`

## Chunking

- `RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)`.
- **Each page is chunked separately**, so a chunk never mixes text from two pages and every chunk maps to exactly one page citation.
- Chunk IDs are `p{page}_c{i}` (for example `p8_c0`). Metadata is `{"page": int, "chunk_id": str}`.
- Result: 50 pages produce 142 chunks.

## Embeddings & ChromaDB Persistence

- Embeddings use ChromaDB's `DefaultEmbeddingFunction`, a local ONNX MiniLM model. They need no API key and cost nothing.
- Vectors are stored with `chromadb.PersistentClient(path="chroma_db")` in the collection `compendium`.
- At startup, `ingest()` checks `collection.count()`. If the collection already has documents, it skips embedding and prints:
  `Loaded existing ChromaDB, no re-embedding`

## Retrieval & Generation

- `rag.answer(question)` retrieves the top 5 chunks and labels each one `[Page N | pN_cK]`.
- Gemini receives a strict prompt: use ONLY the context, no outside knowledge, and if the answer is not clearly present, reply exactly `[not found]`. The output must be JSON: `{"answer": ..., "used_chunk_ids": [...]}`.
- If the answer contains "not found", the function returns `{"answer": "[not found]", "sources": []}`.
- Otherwise the sources list only the chunks the model actually used, for example `["Page 8 (p8_c0)"]`.
- The API key is loaded from `.env` and never hardcoded. Transient Gemini errors (429/5xx) are retried with exponential backoff.

## How to Run

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then put your key in GEMINI_API_KEY=
python main.py                # first run embeds; later runs load the existing DB
```

## Results (real output from `main.py`)

**Q1. According to the Saptanga theory section of the provided text, what are the seven constituent limbs (Prakritis) of a sovereign state?**
Answer: The seven limbs are:
1. Swamin (Sovereign Ruler or King)
2. Amatya (Council of Ministers and High Officials)
3. Janapada (Territory and its Settled Population)
4. Durga (Fortified Capital and Defensive Strongholds)
5. Kosha (Royal Treasury and Financial Reserves)
6. Danda or Bala (Standing Army and Coercive Authority)
7. Mitra (Steadfast Foreign Ally)

Sources: `Page 8 (p8_c0)`

**Q2. In which year was the Battle of Plassey fought between the British East India Company and the Nawab of Bengal?**
Answer: `[not found]`
Sources: `[]`

**Q3. How many categories of envoys (Dutas) are identified in the text according to their level of authority, and what are their designations?**
Answer: There are three categories:
1. Nisrishtarthah (Plenipotentiary Ambassador)
2. Parimitarthah (Envoy Extraordinary)
3. Shasanaharah (Royal Messenger or Bearer of Dispatches)

Sources: `Page 19 (p19_c0)`

**Q4. What metaphor does Chapter 2 of the provided text use to explain how a person of steady wisdom (Sthitaprajna) withdraws their senses from sense objects?**
Answer: A tortoise (kurma) drawing its head and limbs entirely inside its protective shell.
Sources: `Page 36 (p36_c0)`

**Q5. Which political coalition won the 2024 Indian General Election?**
Answer: `[not found]`
Sources: `[]`

### Evaluation

| Question | Expected | Generated | Sources | Match |
|----------|----------|-----------|---------|-------|
| Q1 Saptanga limbs | 7 limbs, page 8 | Swamin, Amatya, Janapada, Durga, Kosha, Danda/Bala, Mitra | Page 8 (p8_c0) | ✅ |
| Q2 Battle of Plassey | [not found] | [not found] | [] | ✅ |
| Q3 Envoys (Dutas) | 3 types, page 19 | Nisrishtarthah, Parimitarthah, Shasanaharah | Page 19 (p19_c0) | ✅ |
| Q4 Sthitaprajna metaphor | Tortoise, page 36 | Tortoise (kurma) drawing head and limbs into its shell | Page 36 (p36_c0) | ✅ |
| Q5 2024 Indian election | [not found] | [not found] | [] | ✅ |

**Score: 5/5.** Both out-of-document questions are correctly refused, with no hallucination.

## Screenshot

![Execution Output](screenshots/output.png)
