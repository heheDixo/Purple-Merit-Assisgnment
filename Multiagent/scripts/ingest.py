import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import DATA_PROCESSED_DIR, FAISS_INDEX_PATH
from src.ingestion.indexer import build_index

if __name__ == "__main__":
    print(f"Building FAISS index from: {DATA_PROCESSED_DIR}")
    print(f"Index will be saved to:    {FAISS_INDEX_PATH}")
    print()

    vectorstore = build_index(
        processed_dir=DATA_PROCESSED_DIR,
        index_path=FAISS_INDEX_PATH,
    )

    print("\nIndex build complete.")
    print(f"Index location: {FAISS_INDEX_PATH}/")
    print("You can now run: streamlit run app/streamlit_app.py")
