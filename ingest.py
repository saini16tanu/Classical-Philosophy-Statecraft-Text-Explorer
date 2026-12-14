"""PDF ingestion: read, clean, chunk per page, embed into a persistent ChromaDB."""
import re

import chromadb
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

PDF_PATH = "data/arthashastra_and_gita_compendium_50p.pdf"
DB_PATH = "chroma_db"
COLLECTION = "compendium"

HEADER_TITLE = re.compile(r"^\s*Compendium of Classical Statecraft.*Official Reference Corpus\s*$", re.I)
HEADER_PAGE = re.compile(r"^\s*Document Page \d+ of \d+\s*$", re.I)
FOOTER = re.compile(r"^\s*Page \d+ of \d+\s*\|\s*Confidential Assessment Corpus.*$", re.I)


def clean_page(text: str) -> str:
    lines = [
        ln for ln in text.splitlines()
        if not (HEADER_TITLE.match(ln) or HEADER_PAGE.match(ln) or FOOTER.match(ln))
    ]
    return "\n".join(lines).strip()


def load_pages(pdf_path: str = PDF_PATH) -> list[tuple[int, str]]:
    reader = PdfReader(pdf_path)
    return [(i, clean_page(p.extract_text() or "")) for i, p in enumerate(reader.pages, start=1)]


def chunk_pages(pages):
    splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)
    ids, docs, metas = [], [], []
    for page, text in pages:
        if not text:
            continue
        for i, chunk in enumerate(splitter.split_text(text)):  # one page at a time
            cid = f"p{page}_c{i}"
            ids.append(cid)
            docs.append(chunk)
            metas.append({"page": page, "chunk_id": cid})
    return ids, docs, metas


def get_collection():
    client = chromadb.PersistentClient(path=DB_PATH)
    return client.get_or_create_collection(name=COLLECTION, embedding_function=DefaultEmbeddingFunction())


def ingest():
    col = get_collection()
    if col.count() > 0:
        print("Loaded existing ChromaDB, no re-embedding")
        return col
    pages = load_pages()
    ids, docs, metas = chunk_pages(pages)
    col.add(ids=ids, documents=docs, metadatas=metas)
    print(f"Ingested {len(pages)} pages -> {len(ids)} chunks into ChromaDB")
    return col


if __name__ == "__main__":
    ingest()
