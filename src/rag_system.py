import os
import re
import logging
from typing import List, Tuple, Optional
from pathlib import Path

from langchain_cohere import ChatCohere
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from langchain_community.document_loaders import TextLoader, PDFPlumberLoader
from langchain_experimental.text_splitter import SemanticChunker
from langchain_core.messages import HumanMessage, SystemMessage
# langchain_core, no langchain.prompts: langchain 1.x eliminó ese módulo y
# requirements.txt no fija versión (verificado 2026-12-02 con langchain 1.5.2).
from langchain_core.prompts import ChatPromptTemplate
from dotenv import load_dotenv

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Cargar variables de entorno
load_dotenv()

# Modelo de embeddings. Necesita trust_remote_code: sin eso, transformers carga
# un BertModel genérico con capas inicializadas al azar y los scores no sirven
# (ver docs/evidence/QDRANT_SCORE_CHECK.md). Las dos revisiones quedan fijadas
# porque trust_remote_code ejecuta código del repo del modelo.
EMBEDDING_MODEL = "jinaai/jina-embeddings-v2-base-es"
JINA_MODEL_REVISION = "8e2d780d8fd38f81ca9123ee28e4c5a968aaf21e"  # jinaai/jina-embeddings-v2-base-es
JINA_CODE_REVISION = "d7eb81eb85ad2ef05cf3954e614c4fb6c9a898ce"   # jinaai/jina-bert-v2-qk-devlin-norm-1e-2
EMBEDDING_DIM = 768

# Configuración por defecto, elegida en el split dev de evals/questions.jsonl
# con scripts/eval_gate.py (criterio y resultados en docs/EVALUATION.md). Es el
# único lugar donde se define: main.py y MultiCanchaManager usan estos valores.
DEFAULT_SIMILARITY_THRESHOLD = 0.55
DEFAULT_CHUNKING = "line"
CHUNKINGS = ("line", "semantic")

# Respuestas fijas: el sistema nunca improvisa cuando no puede responder con
# fundamento en el contexto recuperado.
NO_INFO_MESSAGE = (
    "Disculpá, esa información no la tengo disponible en este momento. "
    "¿Te puedo ayudar con algo más sobre la cancha?"
)
ERROR_MESSAGE = "Disculpá, hubo un error procesando tu consulta. Por favor, intentá de nuevo."
LANGUAGE_GUARD_MESSAGE = "Disculpá, hubo un error procesando tu consulta. ¿Podrías reformularla?"

# Marcadores de inglés. Se comparan como palabras completas (\b) y se exige más
# de una coincidencia distinta: buscarlos como substring produce falsos positivos
# con palabras españolas muy comunes ("hasta" contiene "has", "disponible"
# contiene "is", "parece" contiene "are").
_ENGLISH_MARKERS = re.compile(
    r"\b(the|is|are|was|were|have|has|of|and|for|with|you|this|that|it)\b",
    re.IGNORECASE,
)
_MIN_ENGLISH_MARKERS = 2


def _looks_like_english(text: str) -> bool:
    """Heurística barata para detectar que el modelo respondió en inglés."""
    matches = {m.lower() for m in _ENGLISH_MARKERS.findall(text)}
    return len(matches) >= _MIN_ENGLISH_MARKERS


def split_documents(docs: list, chunking: str, embeddings=None) -> list:
    """
    Divide los documentos cargados en chunks.

    line:     un chunk por línea no vacía. Es la estrategia que mejor separó
              preguntas contestables de fuera de dominio en el eval (ver
              docs/EVALUATION.md). Contra: un título ("Formas de pago:") queda
              separado de los ítems que lo siguen.
    semantic: SemanticChunker por distancia entre oraciones (la estrategia
              original del proyecto); produce pocos chunks largos.
    """
    from langchain_core.documents import Document

    if chunking == "line":
        return [
            Document(page_content=line.strip(), metadata=dict(doc.metadata))
            for doc in docs
            for line in doc.page_content.splitlines()
            if line.strip()
        ]
    if chunking == "semantic":
        splitter = SemanticChunker(
            embeddings,
            breakpoint_threshold_amount=70,
            breakpoint_threshold_type="percentile",
        )
        return splitter.split_documents(docs)
    raise ValueError(f"chunking desconocido: {chunking!r}; opciones: {CHUNKINGS}")


class CanchaRAGSystem:
    """
    Sistema RAG para gestionar información de canchas de fútbol.
    Utiliza Cohere como LLM y Qdrant para almacenamiento vectorial.
    """

    def __init__(self,
                 collection_name: str = "cancha_info",
                 qdrant_url: str = "http://localhost:6333",
                 similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
                 chunking: str = DEFAULT_CHUNKING):
        """
        Inicializa el sistema RAG.

        Args:
            collection_name: Nombre de la colección en Qdrant
            qdrant_url: URL del servidor Qdrant
            similarity_threshold: Umbral mínimo de similitud (coseno) para considerar un resultado relevante
            chunking: Estrategia de división del documento ("line" o "semantic")
        """
        if chunking not in CHUNKINGS:
            raise ValueError(f"chunking desconocido: {chunking!r}; opciones: {CHUNKINGS}")
        self.collection_name = collection_name
        self.similarity_threshold = similarity_threshold
        self.chunking = chunking

        # Configurar API keys
        self.api_key_cohere = os.getenv("SECRET_KEY_COHERE", "").strip()
        if not self.api_key_cohere:
            raise ValueError("SECRET_KEY_COHERE no encontrada en las variables de entorno")

        # Inicializar modelo Cohere
        self.model = ChatCohere(
            model="command-r-plus-08-2024",
            cohere_api_key=self.api_key_cohere,
            temperature=0.3  # Reducir temperatura para respuestas más precisas
        )

        # Inicializar embeddings con modelo español
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={
                'device': 'cpu',
                'trust_remote_code': True,
                'revision': JINA_MODEL_REVISION,
                'model_kwargs': {'code_revision': JINA_CODE_REVISION},
                'config_kwargs': {'code_revision': JINA_CODE_REVISION},
            },
            encode_kwargs={'normalize_embeddings': True}
        )

        # Inicializar cliente Qdrant
        self.client = QdrantClient(url=qdrant_url)

        # Inicializar vector store
        self.vector_store = None
        self._setup_vector_store()

        # Configurar prompt del sistema
        self.system_prompt = """Sos un asistente virtual especializado ÚNICAMENTE en brindar información sobre la cancha de fútbol de la que tenés datos.

REGLAS ESTRICTAS:
1. SIEMPRE respondé en español argentino, usando vos, che, etc. de forma natural
2. SOLO usá la información proporcionada en el contexto. NO INVENTES NADA
3. Si la información no está en el contexto, respondé EXACTAMENTE: "Disculpá, esa información no la tengo disponible en este momento. ¿Te puedo ayudar con algo más sobre la cancha?"
4. Si te preguntan en otro idioma, traducí mentalmente pero SIEMPRE respondé en español argentino
5. Sé amable, claro y conciso
6. Si te preguntan algo que NO sea sobre la cancha, respondé: "Mi función es brindarte información sobre la cancha. ¿En qué te puedo ayudar respecto a eso?"

CONTEXTO DISPONIBLE:
{context}"""

    def _create_collection(self):
        """Crea la colección en Qdrant con la configuración de vectores del sistema."""
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )

    def _setup_vector_store(self):
        """Configura el vector store en Qdrant."""
        try:
            # Verificar si la colección existe
            collections = self.client.get_collections().collections
            exists = any(col.name == self.collection_name for col in collections)

            if not exists:
                logger.info(f"Creando nueva colección: {self.collection_name}")
                self._create_collection()

            self.vector_store = QdrantVectorStore(
                client=self.client,
                collection_name=self.collection_name,
                embedding=self.embeddings,
                distance=Distance.COSINE,
            )
            logger.info("Vector store configurado exitosamente")

        except Exception as e:
            logger.error(f"Error configurando vector store: {e}")
            raise

    def load_and_index_document(self, file_path: str, recreate_collection: bool = False):
        """
        Carga un documento y lo indexa en Qdrant.

        Args:
            file_path: Ruta al archivo (txt o pdf)
            recreate_collection: Si True, elimina la colección existente y crea una nueva
        """
        if recreate_collection:
            logger.info(f"Recreando colección {self.collection_name}")
            # client.recreate_collection() está deprecado desde qdrant-client 1.11
            if self.client.collection_exists(self.collection_name):
                self.client.delete_collection(self.collection_name)
            self._create_collection()
            self._setup_vector_store()

        # Verificar que el archivo existe
        if not Path(file_path).exists():
            raise FileNotFoundError(f"El archivo {file_path} no existe")

        logger.info(f"Cargando documento: {file_path}")

        # Determinar el loader según la extensión
        if file_path.lower().endswith('.pdf'):
            loader = PDFPlumberLoader(file_path)
        else:
            loader = TextLoader(file_path, encoding="utf-8")

        # Cargar documento
        docs = loader.load()

        chunks = split_documents(docs, self.chunking, self.embeddings)

        logger.info(f"Documento dividido en {len(chunks)} chunks")

        # Indexar chunks
        self.vector_store.add_documents(documents=chunks)
        logger.info("Documento indexado exitosamente")

    def _search_relevant_context(self, query: str, k: int = 5) -> Tuple[str, float]:
        """
        Busca contexto relevante en la base de datos vectorial.

        Returns:
            Tuple de (contexto combinado, score máximo de relevancia)
        """
        try:
            # langchain-qdrant devuelve el score nativo de Qdrant. Con
            # Distance.COSINE ese score YA es una similitud (mayor = mejor),
            # no una distancia: se usa tal cual, sin convertir.
            results = self.vector_store.similarity_search_with_score(query, k=k)

            if not results:
                return "", 0.0

            max_score = max(score for _, score in results)

            # Filtrar por umbral de similitud
            relevant_docs = [
                doc for doc, score in results
                if score >= self.similarity_threshold
            ]

            if not relevant_docs:
                return "", max_score

            # Combinar contexto relevante
            context_parts = []
            for i, doc in enumerate(relevant_docs):
                context_parts.append(f"[Fragmento {i+1}]\n{doc.page_content}")

            context = "\n\n".join(context_parts)
            return context, max_score

        except Exception as e:
            logger.error(f"Error buscando contexto: {e}")
            return "", 0.0

    def answer_question(self, question: str) -> str:
        """
        Responde una pregunta basándose únicamente en el contexto disponible.

        Args:
            question: Pregunta del usuario

        Returns:
            Respuesta del sistema
        """
        try:
            # Buscar contexto relevante
            context, relevance_score = self._search_relevant_context(question)

            # Si no hay contexto relevante, devolver mensaje por defecto sin
            # llamar al LLM: evita alucinaciones y ahorra el costo de la llamada.
            if not context or relevance_score < self.similarity_threshold:
                logger.info(f"No se encontró contexto relevante (score: {relevance_score:.2f})")
                return NO_INFO_MESSAGE

            logger.info(f"Contexto encontrado con relevancia: {relevance_score:.2f}")

            # Crear prompt con el contexto y la pregunta
            prompt = ChatPromptTemplate.from_messages([
                ("system", self.system_prompt),
                ("human", "{question}"),
            ])

            # Formatear mensajes
            formatted_prompt = prompt.format_messages(
                context=context,
                question=question
            )

            # Obtener respuesta del modelo
            response = self.model.invoke(formatted_prompt)
            answer = response.content

            # Post-filtros sobre la respuesta del modelo
            if _looks_like_english(answer):
                logger.warning("Posible respuesta en inglés detectada")
                return LANGUAGE_GUARD_MESSAGE

            if not self.validate_response(answer, question):
                return NO_INFO_MESSAGE

            return answer

        except Exception as e:
            logger.error(f"Error procesando pregunta: {e}")
            return ERROR_MESSAGE

    def validate_response(self, response: str, question: str) -> bool:
        """
        Valida que la respuesta sea apropiada y relevante.

        Returns:
            True si la respuesta es válida
        """
        # Verificar que no esté inventando información
        invalid_phrases = [
            "creo que", "posiblemente", "tal vez", "quizás",
            "probablemente", "supongo", "asumo"
        ]

        response_lower = response.lower()
        for phrase in invalid_phrases:
            if phrase in response_lower:
                logger.warning(f"Respuesta contiene frase de incertidumbre: {phrase}")
                return False

        return True
