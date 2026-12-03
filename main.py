#!/usr/bin/env python3
"""
Punto de entrada principal para el sistema RAG de Canchas.
Puede ejecutarse como CLI interactivo o servidor API.
"""

import argparse
import logging
import sys
from pathlib import Path

# Agregar src al path para imports
sys.path.insert(0, str(Path(__file__).parent))

from src.rag_system import CanchaRAGSystem

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Único directorio desde el que la API acepta cargar documentos
DATA_DIR = (Path(__file__).parent / "data").resolve()


def cli_interactivo(archivo_cancha: str = "data/Info_cancha.txt"):
    """Ejecuta el CLI interactivo para consultas."""
    print("\n🏟️  Sistema RAG - Cancha de Fútbol")
    print("=" * 50)
    
    # Verificar archivo
    if not Path(archivo_cancha).exists():
        logger.error(f"❌ El archivo {archivo_cancha} no existe")
        print(f"\nError: No se encontró el archivo '{archivo_cancha}'")
        print("Asegurate de que el archivo esté en la ubicación correcta.")
        return
    
    print(f"📄 Cargando información desde: {archivo_cancha}")
    
    try:
        # Inicializar sistema
        # Umbral y chunking: los valores por defecto de CanchaRAGSystem,
        # elegidos con el eval (docs/EVALUATION.md).
        sistema = CanchaRAGSystem(collection_name="cancha_principal")
        
        # Cargar documento
        print("⏳ Indexando documento...")
        sistema.load_and_index_document(
            archivo_cancha, 
            recreate_collection=True
        )
        print("✅ Sistema listo!\n")
        
        # Instrucciones
        print("💬 Podés hacer consultas sobre la cancha")
        print("   Escribí 'salir' para terminar")
        print("   Escribí 'ayuda' para ver ejemplos")
        print("-" * 50)
        
        # Loop principal
        while True:
            try:
                consulta = input("\n👤 Tu consulta: ").strip()
                
                if not consulta:
                    continue
                
                if consulta.lower() in ['salir', 'exit', 'quit', 'chau']:
                    print("\n👋 ¡Hasta luego!")
                    break
                
                if consulta.lower() == 'ayuda':
                    mostrar_ayuda()
                    continue
                
                # Obtener respuesta
                print("\n🤖 Buscando información...")
                respuesta = sistema.answer_question(consulta)
                print(f"\n🤖 Asistente: {respuesta}")
                
            except KeyboardInterrupt:
                print("\n\n👋 ¡Hasta luego!")
                break
            except Exception as e:
                logger.error(f"Error procesando consulta: {e}")
                print(f"\n❌ Error: {e}")
                print("Por favor, intentá de nuevo.")
    
    except Exception as e:
        logger.error(f"Error inicializando sistema: {e}")
        print(f"\n❌ Error grave: {e}")
        print("\nVerificá que:")
        print("1. Qdrant esté corriendo (docker run -p 6333:6333 qdrant/qdrant)")
        print("2. Las API keys estén configuradas en .env")
        print("3. Las dependencias estén instaladas (pip install -r requirements.txt)")


def mostrar_ayuda():
    """Muestra ejemplos de consultas."""
    print("\n📋 Ejemplos de consultas:")
    print("  - ¿Cuáles son los horarios de atención?")
    print("  - ¿Qué precio tiene la cancha de fútbol 5?")
    print("  - ¿Dónde queda la cancha?")
    print("  - ¿Cómo puedo hacer una reserva?")
    print("  - ¿Qué servicios ofrecen?")
    print("  - ¿Aceptan tarjeta de crédito?")


def crear_servidor_api():
    """Crea y retorna la aplicación FastAPI."""
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel
    
    app = FastAPI(
        title="API RAG Canchas",
        description="Sistema de consultas para canchas de fútbol",
        version="1.0.0"
    )
    
    # CORS para desarrollo. allow_credentials debe quedar en False mientras
    # allow_origins sea "*": los navegadores rechazan esa combinación.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Inicializar sistema
    try:
        sistema = CanchaRAGSystem()
        # Cargar archivo por defecto
        archivo_default = "data/Info_cancha.txt"
        if Path(archivo_default).exists():
            sistema.load_and_index_document(archivo_default)
            logger.info(f"Archivo cargado: {archivo_default}")
    except Exception as e:
        logger.error(f"Error inicializando sistema: {e}")
        sistema = None
    
    # Modelos Pydantic
    class ConsultaRequest(BaseModel):
        pregunta: str
        
    class ConsultaResponse(BaseModel):
        pregunta: str
        respuesta: str
        
    class StatusResponse(BaseModel):
        status: str
        sistema_activo: bool
        archivo_cargado: str = None
    
    # Endpoints
    @app.get("/", response_model=StatusResponse)
    async def root():
        """Verifica el estado del sistema."""
        return StatusResponse(
            status="online",
            sistema_activo=sistema is not None,
            archivo_cargado="data/Info_cancha.txt" if sistema else None
        )
    
    @app.post("/consultar", response_model=ConsultaResponse)
    async def consultar(request: ConsultaRequest):
        """Realiza una consulta al sistema RAG."""
        if not sistema:
            raise HTTPException(
                status_code=503, 
                detail="Sistema no disponible"
            )
        
        try:
            respuesta = sistema.answer_question(request.pregunta)
            return ConsultaResponse(
                pregunta=request.pregunta,
                respuesta=respuesta
            )
        except Exception as e:
            logger.error(f"Error en consulta: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Error procesando consulta: {str(e)}"
            )
    
    @app.post("/cargar_archivo")
    async def cargar_archivo(archivo_path: str):
        """Carga un nuevo archivo de información desde el directorio data/."""
        if not sistema:
            raise HTTPException(
                status_code=503,
                detail="Sistema no disponible"
            )

        # El path llega por request: se resuelve y se confina a data/ para que
        # el endpoint no pueda usarse para leer archivos arbitrarios del host.
        try:
            ruta = (DATA_DIR / archivo_path).resolve()
            ruta.relative_to(DATA_DIR)
        except (ValueError, OSError):
            raise HTTPException(
                status_code=400,
                detail="Ruta inválida: solo se admiten archivos dentro de data/"
            )

        if not ruta.is_file():
            raise HTTPException(
                status_code=404,
                detail=f"Archivo no encontrado: {archivo_path}"
            )

        try:
            sistema.load_and_index_document(
                str(ruta),
                recreate_collection=True
            )
            return {
                "mensaje": "Archivo cargado exitosamente",
                "archivo": archivo_path
            }
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error cargando archivo: {str(e)}"
            )
    
    @app.get("/salud")
    async def health_check():
        """Endpoint de health check."""
        qdrant_ok = False
        try:
            if sistema and sistema.client:
                sistema.client.get_collections()
                qdrant_ok = True
        except:
            pass
        
        return {
            "status": "healthy" if sistema and qdrant_ok else "degraded",
            "componentes": {
                "sistema_rag": sistema is not None,
                "qdrant": qdrant_ok
            }
        }
    
    return app


def main():
    """Función principal con manejo de argumentos."""
    parser = argparse.ArgumentParser(
        description="Sistema RAG para Canchas de Fútbol"
    )
    
    parser.add_argument(
        '--modo',
        choices=['cli', 'api', 'multi'],
        default='cli',
        help='Modo de ejecución: cli (interactivo), api (servidor), multi (gestor)'
    )
    
    parser.add_argument(
        '--archivo',
        default='data/Info_cancha.txt',
        help='Archivo con información de la cancha'
    )
    
    parser.add_argument(
        '--puerto',
        type=int,
        default=8000,
        help='Puerto para el servidor API'
    )
    
    args = parser.parse_args()
    
    if args.modo == 'cli':
        # Modo interactivo
        cli_interactivo(args.archivo)
        
    elif args.modo == 'api':
        # Modo servidor API
        print(f"\n🚀 Iniciando servidor API en puerto {args.puerto}")
        print(f"📍 URL: http://localhost:{args.puerto}")
        print(f"📚 Docs: http://localhost:{args.puerto}/docs")
        print("\nPresioná Ctrl+C para detener el servidor")
        
        import uvicorn
        app = crear_servidor_api()
        uvicorn.run(app, host="0.0.0.0", port=args.puerto)
        
    elif args.modo == 'multi':
        # Modo gestor múltiples canchas
        from src.multi_cancha_manager import gestor_cli
        gestor_cli()


if __name__ == "__main__":
    main()