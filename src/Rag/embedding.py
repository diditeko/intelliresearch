from langchain_qdrant import Qdrant
from langchain_community.embeddings import FastEmbedEmbeddings
from src.Rag.chunking import chunking_document
import os, atexit
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

_THIS_DIR = Path(__file__).parent.resolve()
DATA_PATH = str(_THIS_DIR.parent.parent / "data" / "processed" / "*")
DB_PATH = str(_THIS_DIR / "db_qdrant")
COLLECTION_NAME = "vector_collect"
MODEL_NAME = os.getenv("model_embedding")

def build_qdrant():
    print(" Building new Qdrant database...")

    doc_chunk = chunking_document(DATA_PATH)
    embedding = FastEmbedEmbeddings(model_name=MODEL_NAME)

    qdrant =Qdrant.from_documents(
        doc_chunk,
        embedding,
        path = DB_PATH,
        collection_name = COLLECTION_NAME
    )

    print(f"embedding berhasil disimpan ke Qdrant")

    return qdrant

def load_qdrant():
    print("Loading existing Qdrant database...")

    embedding = FastEmbedEmbeddings(model_name=MODEL_NAME)

    qdrant = Qdrant.from_existing_collection(
        embedding,
        path = DB_PATH,
        collection_name= COLLECTION_NAME
    )

    def _cleanup():
        try:
            if hasattr(qdrant, "client") and qdrant.client:
                qdrant.client.close()
                print("🔒 Qdrant client closed safely.")
        except Exception as e:
            print(f"⚠️ Cleanup error: {e}")

    atexit.register(_cleanup)
    
    print(f"Qdrant database loaded successfully from {DB_PATH}")
    return qdrant

def get_or_create_qdrant():
    if os.path.exists(DB_PATH):
        try:
            return load_qdrant()
        except Exception as e:
            print(f"⚠️ Failed to load existing DB: {e}")
            print("🔁 Rebuilding database...")
            return build_qdrant()
    else:
        return build_qdrant()
    
if __name__ == "__main__":
    qdrant = get_or_create_qdrant()
    # results = qdrant.similarity_search(
    #     "What is Tesla business model?",
    #     k=3
    # )

    # for i, doc in enumerate(results, 1):
    #     print(f"\nResult {i}")
    #     print("Source:", doc.metadata["source"])
    #     print(doc.page_content[:300])