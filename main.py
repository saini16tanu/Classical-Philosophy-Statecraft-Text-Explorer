"""Ingest (or load) the DB, answer the test questions, save outputs.json."""
import json

from ingest import ingest
from rag import answer

QUESTIONS = [
    "According to the Saptanga theory section of the provided text, what are the seven constituent limbs (Prakritis) of a sovereign state?",
    "In which year was the Battle of Plassey fought between the British East India Company and the Nawab of Bengal?",
    "How many categories of envoys (Dutas) are identified in the text according to their level of authority, and what are their designations?",
    "What metaphor does Chapter 2 of the provided text use to explain how a person of steady wisdom (Sthitaprajna) withdraws their senses from sense objects?",
    "Which political coalition won the 2024 Indian General Election?",
]


def main():
    ingest()
    results = []
    for i, q in enumerate(QUESTIONS, start=1):
        r = answer(q)
        results.append({"id": f"Q{i}", "question": q, **r})
        print("=" * 80)
        print(f"Q{i}: {q}")
        print(f"Answer : {r['answer']}")
        print(f"Sources: {', '.join(r['sources']) if r['sources'] else '[]'}")
    print("=" * 80)
    with open("outputs.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("Saved results to outputs.json")


if __name__ == "__main__":
    main()
