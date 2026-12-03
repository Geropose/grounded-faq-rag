"""
Construye CanchaRAGSystem para los evals y reindexa el documento con una
estrategia de chunking dada.

Hasta la Fase 4 este módulo parcheaba la carga de embeddings de src/ (que no
pasaba trust_remote_code y terminaba con un BertModel con capas al azar, ver
docs/evidence/QDRANT_SCORE_CHECK.md). Ahora src/rag_system.py carga el modelo
con trust_remote_code y las revisiones fijadas, con los mismos argumentos que
usaba el parche; acá solo se verifica que la clase cargada sea la correcta.

No llama al LLM. Si no hay SECRET_KEY_COHERE se usa un valor de relleno:
construir ChatCohere no hace llamadas de red.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DOC_PATH = ROOT / "data" / "Info_cancha.txt"


# Estrategias de chunking candidatas, fijadas antes de mirar resultados. El
# orden importa: ante empate en el criterio de selección gana la primera
# (la más cercana al sistema original).
CHUNKINGS = ("semantic", "recursive_400", "recursive_200", "line")


def split_document(text: str, chunking: str, embeddings=None) -> list:
    """Devuelve una lista de langchain Documents según la estrategia."""
    from langchain_core.documents import Document

    if chunking.startswith("recursive_"):
        # Solo existe en el eval: no ganó y no se llevó a src/.
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        size = int(chunking.split("_")[1])
        splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=size // 5)
        return splitter.split_documents([Document(page_content=text)])
    # line y semantic: la misma función que usa el sistema.
    from src.rag_system import split_documents
    return split_documents([Document(page_content=text)], chunking, embeddings)


def index_document(rag, chunking: str) -> int:
    """Recrea la colección e indexa el documento con la estrategia dada. Devuelve n de chunks."""
    if rag.client.collection_exists(rag.collection_name):
        rag.client.delete_collection(rag.collection_name)
    rag._create_collection()
    rag._setup_vector_store()
    chunks = split_document(DOC_PATH.read_text(encoding="utf-8"), chunking, rag.embeddings)
    rag.vector_store.add_documents(chunks)
    return len(chunks)


def build_rag(collection_name: str, qdrant_url: str = "http://localhost:6333",
              index: bool = True, need_llm: bool = False, chunking: str = "semantic"):
    """Devuelve un CanchaRAGSystem; opcionalmente reindexa el documento."""
    if not need_llm:
        os.environ.setdefault("SECRET_KEY_COHERE", "placeholder-not-used")

    from src.rag_system import CanchaRAGSystem

    rag = CanchaRAGSystem(collection_name=collection_name, qdrant_url=qdrant_url)

    model_cls = type(rag.embeddings.client[0].auto_model).__name__
    if model_cls != "JinaBertModel":
        raise RuntimeError(f"Se cargó {model_cls}, no JinaBertModel: los scores no servirían")

    if index:
        index_document(rag, chunking)
    return rag
