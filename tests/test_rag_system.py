"""
Tests unitarios para el sistema RAG de canchas.
Ejecutar desde la raíz del proyecto con: pytest
"""

import pytest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from langchain_core.messages import HumanMessage

# Importaciones ajustadas para el paquete src
from src.rag_system import CanchaRAGSystem, DEFAULT_SIMILARITY_THRESHOLD


# Fixtures
@pytest.fixture
def archivo_test():
    """Crea un archivo temporal con información de prueba."""
    contenido = """
    INFORMACIÓN DE LA CANCHA TEST
    
    HORARIOS:
    Lunes a Viernes: 14:00 a 23:00
    Sábados y Domingos: 10:00 a 22:00
    
    PRECIOS:
    Cancha de 5: $5000 por hora
    Cancha de 7: $7000 por hora
    
    DIRECCIÓN:
    Calle Falsa 123, Buenos Aires
    
    CONTACTO:
    WhatsApp: +54 11 1234-5678
    """
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
        f.write(contenido)
        temp_path = f.name
    
    yield temp_path
    
    # Cleanup
    Path(temp_path).unlink()


@pytest.fixture
def mock_qdrant_client():
    """Mock del cliente Qdrant."""
    with patch('src.rag_system.QdrantClient') as mock:
        client = MagicMock()
        client.get_collections.return_value.collections = []
        # langchain-qdrant >= 1.x valida la colección existente al construir el
        # vector store: el mock tiene que describir una colección compatible.
        from qdrant_client.models import Distance
        vectors = client.get_collection.return_value.config.params.vectors
        vectors.size = 768
        vectors.distance = Distance.COSINE
        mock.return_value = client
        yield client


@pytest.fixture
def sistema_rag(mock_qdrant_client):
    """Crea una instancia del sistema RAG con mocks."""
    with patch.dict('os.environ', {'SECRET_KEY_COHERE': 'test_key'}):
        sistema = CanchaRAGSystem(collection_name="test_collection")
    # ChatCohere es un modelo pydantic: langchain-cohere >= 0.4 no deja
    # parchear `invoke` en la instancia. Se reemplaza por un mock.
    sistema.model = MagicMock()
    return sistema


class TestCanchaRAGSystem:
    """Tests para la clase principal del sistema RAG."""
    
    def test_inicializacion(self, sistema_rag):
        """Test de inicialización correcta del sistema."""
        assert sistema_rag.collection_name == "test_collection"
        assert sistema_rag.similarity_threshold == DEFAULT_SIMILARITY_THRESHOLD
        assert sistema_rag.chunking == "line"
        assert sistema_rag.api_key_cohere == "test_key"
    
    def test_inicializacion_sin_api_key(self, mock_qdrant_client):
        """Test que falla sin API key."""
        with patch.dict('os.environ', {}, clear=True):
            with pytest.raises(ValueError, match="SECRET_KEY_COHERE"):
                CanchaRAGSystem()
    
    def test_cargar_archivo_txt(self, sistema_rag, archivo_test):
        """Test de carga de archivo .txt."""
        with patch.object(sistema_rag.vector_store, 'add_documents') as mock_add:
            sistema_rag.load_and_index_document(archivo_test)
            mock_add.assert_called_once()
            # Verificar que se crearon chunks
            args = mock_add.call_args[1]
            assert 'documents' in args
            assert len(args['documents']) > 0
    
    def test_archivo_no_existe(self, sistema_rag):
        """Test con archivo inexistente."""
        with pytest.raises(FileNotFoundError):
            sistema_rag.load_and_index_document("archivo_inexistente.txt")
    
    def test_busqueda_sin_contexto(self, sistema_rag):
        """Test cuando no hay contexto relevante."""
        with patch.object(sistema_rag.vector_store, 'similarity_search_with_score') as mock_search:
            mock_search.return_value = []
            
            contexto, score = sistema_rag._search_relevant_context("pregunta irrelevante")
            
            assert contexto == ""
            assert score == 0.0
    
    def test_busqueda_con_contexto_relevante(self, sistema_rag):
        """Test con contexto relevante encontrado."""
        from langchain_core.documents import Document
        
        doc_mock = Document(page_content="Los horarios son de 10 a 22hs")
        
        with patch.object(sistema_rag.vector_store, 'similarity_search_with_score') as mock_search:
            # Qdrant con Distance.COSINE devuelve similitud: mayor = mejor
            mock_search.return_value = [(doc_mock, 0.9)]

            contexto, score = sistema_rag._search_relevant_context("horarios")

            assert "Los horarios son de 10 a 22hs" in contexto
            assert score > sistema_rag.similarity_threshold

    def test_filtra_resultados_bajo_umbral(self, sistema_rag):
        """Un resultado con similitud baja no debe entrar al contexto."""
        from langchain_core.documents import Document

        doc_mock = Document(page_content="Contenido poco relacionado")

        with patch.object(sistema_rag.vector_store, 'similarity_search_with_score') as mock_search:
            mock_search.return_value = [(doc_mock, 0.2)]

            contexto, score = sistema_rag._search_relevant_context("horarios")

            assert contexto == ""
            assert score == 0.2
    
    def test_respuesta_sin_contexto(self, sistema_rag):
        """Test de respuesta cuando no hay contexto."""
        with patch.object(sistema_rag, '_search_relevant_context') as mock_search:
            mock_search.return_value = ("", 0.0)
            
            respuesta = sistema_rag.answer_question("¿Tienen piscina?")
            
            assert "no la tengo disponible" in respuesta
            assert "¿Te puedo ayudar con algo más" in respuesta
    
    def test_respuesta_con_contexto(self, sistema_rag):
        """Test de respuesta con contexto relevante."""
        contexto_mock = "Los precios son: Cancha de 5: $5000 por hora"
        
        with patch.object(sistema_rag, '_search_relevant_context') as mock_search:
            mock_search.return_value = (contexto_mock, 0.9)
            
            with patch.object(sistema_rag.model, 'invoke') as mock_model:
                mock_response = MagicMock()
                mock_response.content = "El precio de la cancha de 5 es $5000 por hora, che."
                mock_model.return_value = mock_response
                
                respuesta = sistema_rag.answer_question("¿Cuánto cuesta la cancha de 5?")
                
                assert "$5000" in respuesta
                assert "che" in respuesta  # Verificar español argentino
                llamada = mock_model.call_args[0][0]
                assert isinstance(llamada[-1], HumanMessage)
    
    def test_deteccion_respuesta_ingles(self, sistema_rag):
        """Test de detección de respuestas en inglés."""
        with patch.object(sistema_rag, '_search_relevant_context') as mock_search:
            mock_search.return_value = ("Some context", 0.9)
            
            with patch.object(sistema_rag.model, 'invoke') as mock_model:
                mock_response = MagicMock()
                mock_response.content = "The price is $5000"  # Respuesta en inglés
                mock_model.return_value = mock_response
                
                respuesta = sistema_rag.answer_question("¿Cuánto cuesta?")
                
                assert "hubo un error" in respuesta
                assert "reformularla" in respuesta
    
    @pytest.mark.parametrize("respuesta_es", [
        "Abrimos de 14:00 hasta las 21:00, che.",           # "hasta" contiene "has"
        "Esa info no está disponible ahora.",                # "disponible" contiene "is"
        "Me parece bien, te espero el sábado.",              # "parece" contiene "are"
    ])
    def test_no_marca_espanol_como_ingles(self, sistema_rag, respuesta_es):
        """Regresión: el detector de inglés no debe dispararse con español."""
        with patch.object(sistema_rag, '_search_relevant_context') as mock_search:
            mock_search.return_value = ("Contexto de la cancha", 0.9)

            with patch.object(sistema_rag.model, 'invoke') as mock_model:
                mock_response = MagicMock()
                mock_response.content = respuesta_es
                mock_model.return_value = mock_response

                respuesta = sistema_rag.answer_question("¿Horarios?")

                assert respuesta == respuesta_es

    def test_respuesta_con_incertidumbre_se_descarta(self, sistema_rag):
        """Una respuesta con hedging no llega al usuario: se devuelve el fallback."""
        with patch.object(sistema_rag, '_search_relevant_context') as mock_search:
            mock_search.return_value = ("Contexto de la cancha", 0.9)

            with patch.object(sistema_rag.model, 'invoke') as mock_model:
                mock_response = MagicMock()
                mock_response.content = "Creo que el precio ronda los $8000."
                mock_model.return_value = mock_response

                respuesta = sistema_rag.answer_question("¿Cuánto sale?")

                assert "no la tengo disponible" in respuesta

    def test_validacion_respuesta_con_incertidumbre(self, sistema_rag):
        """Test de validación cuando la respuesta contiene incertidumbre."""
        respuesta_incierta = "Creo que el precio es $5000"
        assert not sistema_rag.validate_response(respuesta_incierta, "precio")
        
        respuesta_segura = "El precio es $5000 por hora"
        assert sistema_rag.validate_response(respuesta_segura, "precio")
    
    def test_manejo_excepciones(self, sistema_rag):
        """Test de manejo de excepciones."""
        with patch.object(sistema_rag, '_search_relevant_context') as mock_search:
            mock_search.side_effect = Exception("Error de conexión")
            
            respuesta = sistema_rag.answer_question("¿Horarios?")
            
            assert "hubo un error" in respuesta
            assert "intentá de nuevo" in respuesta


class TestIntegracion:
    """Tests de integración con componentes reales."""
    
    @pytest.mark.integration
    def test_flujo_completo(self, archivo_test):
        """Test del flujo completo con Qdrant local."""
        # Este test requiere Qdrant corriendo localmente
        # Skipear si no está disponible
        try:
            from qdrant_client import QdrantClient
            client = QdrantClient(url="http://localhost:6333")
            client.get_collections()
        except:
            pytest.skip("Qdrant no está disponible")
        
        with patch.dict('os.environ', {'SECRET_KEY_COHERE': 'test_key'}):
            # Usar un modelo mock para no gastar API calls
            with patch('src.rag_system.ChatCohere') as mock_cohere:
                mock_model = MagicMock()
                mock_response = MagicMock()
                mock_response.content = "Los horarios son de lunes a viernes de 14 a 23hs, che."
                mock_model.invoke.return_value = mock_response
                mock_cohere.return_value = mock_model
                
                # Crear sistema
                sistema = CanchaRAGSystem(collection_name="test_integration")
                
                # Cargar documento
                sistema.load_and_index_document(archivo_test, recreate_collection=True)
                
                # Hacer consulta
                respuesta = sistema.answer_question("¿Cuáles son los horarios?")
                
                # Verificar
                assert "horarios" in respuesta.lower()
                assert mock_model.invoke.called


class TestMultiCancha:
    """Tests para el gestor de múltiples canchas."""
    
    @pytest.fixture
    def gestor_mock(self, tmp_path):
        """Crea un gestor con archivo de config temporal."""
        from src.multi_cancha_manager import MultiCanchaManager

        config_file = tmp_path / "test_config.json"
        gestor = MultiCanchaManager(str(config_file))
        return gestor
    
    def test_agregar_cancha(self, gestor_mock, archivo_test):
        """Test de agregar una cancha al gestor."""
        with patch('src.multi_cancha_manager.CanchaRAGSystem') as mock_rag:
            mock_sistema = MagicMock()
            mock_rag.return_value = mock_sistema
            
            resultado = gestor_mock.agregar_cancha(
                "Test Cancha",
                archivo_test,
                "Cancha de prueba"
            )
            
            assert resultado == True
            assert "Test Cancha" in gestor_mock.config["canchas"]
            assert gestor_mock.config["canchas"]["Test Cancha"]["activo"] == True
    
    def test_consultar_cancha_inexistente(self, gestor_mock):
        """Test de consulta a cancha no registrada."""
        respuesta = gestor_mock.consultar("Cancha Fantasma", "horarios")
        assert "No tengo información" in respuesta
    
    def test_listar_canchas(self, gestor_mock, archivo_test):
        """Test de listado de canchas."""
        with patch('src.multi_cancha_manager.CanchaRAGSystem'):
            gestor_mock.agregar_cancha("Cancha 1", archivo_test)
            gestor_mock.agregar_cancha("Cancha 2", archivo_test)
            
            canchas = gestor_mock.listar_canchas()
            
            assert len(canchas) == 2
            assert any(c["nombre"] == "Cancha 1" for c in canchas)
            assert any(c["nombre"] == "Cancha 2" for c in canchas)


# Función para correr tests específicos
def run_specific_test(test_name):
    """Ejecuta un test específico."""
    pytest.main(["-v", "-k", test_name])


if __name__ == "__main__":
    # Ejecutar todos los tests
    pytest.main(["-v", __file__])
