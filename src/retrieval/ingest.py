import re
from pathlib import Path
from typing import Any, Dict, List
import joblib
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

INFO_PACK_DIR = Path("info_pack")
INDEX_PATH = Path("data/vector_store/pack_index.joblib")


def extract_chunks_from_pdf(pdf_path: Path) -> List[Dict[str, Any]]:
    reader = PdfReader(str(pdf_path))
    chunks: List[Dict[str, Any]] = []

    for page_idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        parts = re.split(r"(?=\n?\b\d{1,2}\.\s+[A-Z\u0900-\u097F])", raw_text)

        for part in parts:
            cleaned = " ".join(part.split()).strip()
            if len(cleaned) < 40:
                continue

            match = re.match(r"^(\d{1,2})\.\s+", cleaned)
            faq_ref = f"Q{match.group(1)}" if match else f"Page {page_idx}"

            chunks.append(
                {
                    "text": cleaned,
                    "source": pdf_path.name,
                    "page": page_idx,
                    "faq_ref": faq_ref,
                }
            )
    return chunks


def build_index(
    info_pack_dir: Path = INFO_PACK_DIR,
    index_path: Path = INDEX_PATH,
) -> int:
    all_chunks: List[Dict[str, Any]] = []
    for pdf_file in sorted(info_pack_dir.glob("*.pdf")):
        all_chunks.extend(extract_chunks_from_pdf(pdf_file))

    if not all_chunks:
        raise FileNotFoundError(f"No PDF text chunks found in {info_pack_dir}")

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
    matrix = vectorizer.fit_transform([c["text"] for c in all_chunks])

    index_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"vectorizer": vectorizer, "matrix": matrix, "chunks": all_chunks}, index_path)
    return len(all_chunks)


if __name__ == "__main__":
    count = build_index()
    print(f"Indexed {count} chunks from info_pack/ into {INDEX_PATH}")
