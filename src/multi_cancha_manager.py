"""
Script de gestión para múltiples canchas.
Permite administrar fácilmente la información de varias canchas.
"""

import json
from pathlib import Path
from typing import Dict, Optional
import logging
from datetime import datetime

# Importar el sistema RAG desde el paquete src
from src.rag_system import CanchaRAGSystem

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MultiCanchaManager:
    """Gestor para múltiples sistemas RAG de canchas."""
    
    def __init__(self, config_file: str = "canchas_config.json"):
        self.config_file = config_file
        self.sistemas: Dict[str, CanchaRAGSystem] = {}
        self.config = self._load_config()
        
    def _load_config(self) -> dict:
        """Carga la configuración de canchas desde archivo JSON."""
        config_path = Path(self.config_file)
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"canchas": {}}
    
    def _save_config(self):
        """Guarda la configuración actual."""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)
    
    def agregar_cancha(self, 
                      nombre_cancha: str, 
                      archivo_info: str,
                      descripcion: str = "",
                      recrear: bool = True) -> bool:
        """
        Agrega una nueva cancha al sistema.
        
        Args:
            nombre_cancha: Identificador único de la cancha
            archivo_info: Ruta al archivo con información
            descripcion: Descripción opcional
            recrear: Si recrear la colección en Qdrant
        """
        try:
            # Validar que el archivo existe
            if not Path(archivo_info).exists():
                logger.error(f"El archivo {archivo_info} no existe")
                return False
            
            # Crear nombre de colección sanitizado
            collection_name = f"cancha_{nombre_cancha.lower().replace(' ', '_')}"
            
            logger.info(f"Agregando cancha: {nombre_cancha}")
            
            # Crear sistema RAG para esta cancha
            sistema = CanchaRAGSystem(
                collection_name=collection_name,
                similarity_threshold=0.65
            )
            
            # Cargar documento
            sistema.load_and_index_document(archivo_info, recreate_collection=recrear)
            
            # Guardar en memoria
            self.sistemas[nombre_cancha] = sistema
            
            # Actualizar configuración
            self.config["canchas"][nombre_cancha] = {
                "collection_name": collection_name,
                "archivo_info": archivo_info,
                "descripcion": descripcion,
                "fecha_actualizacion": datetime.now().isoformat(),
                "activo": True
            }
            self._save_config()
            
            logger.info(f"Cancha {nombre_cancha} agregada exitosamente")
            return True
            
        except Exception as e:
            logger.error(f"Error agregando cancha {nombre_cancha}: {e}")
            return False
    
    def actualizar_cancha(self, nombre_cancha: str, nuevo_archivo: str) -> bool:
        """Actualiza la información de una cancha existente."""
        if nombre_cancha not in self.config["canchas"]:
            logger.error(f"La cancha {nombre_cancha} no existe")
            return False
        
        try:
            # Obtener o crear sistema
            if nombre_cancha not in self.sistemas:
                self._cargar_cancha(nombre_cancha)
            
            sistema = self.sistemas[nombre_cancha]
            
            # Recargar documento
            logger.info(f"Actualizando información de {nombre_cancha}")
            sistema.load_and_index_document(nuevo_archivo, recreate_collection=True)
            
            # Actualizar config
            self.config["canchas"][nombre_cancha]["archivo_info"] = nuevo_archivo
            self.config["canchas"][nombre_cancha]["fecha_actualizacion"] = datetime.now().isoformat()
            self._save_config()
            
            logger.info(f"Cancha {nombre_cancha} actualizada")
            return True
            
        except Exception as e:
            logger.error(f"Error actualizando cancha: {e}")
            return False
    
    def _cargar_cancha(self, nombre_cancha: str):
        """Carga una cancha desde la configuración."""
        info = self.config["canchas"][nombre_cancha]
        sistema = CanchaRAGSystem(
            collection_name=info["collection_name"],
            similarity_threshold=0.65
        )
        self.sistemas[nombre_cancha] = sistema
    
    def consultar(self, nombre_cancha: str, pregunta: str) -> str:
        """
        Realiza una consulta a una cancha específica.
        
        Args:
            nombre_cancha: Nombre de la cancha
            pregunta: Pregunta del usuario
            
        Returns:
            Respuesta del sistema
        """
        if nombre_cancha not in self.config["canchas"]:
            return f"No tengo información sobre la cancha '{nombre_cancha}'"
        
        # Verificar si está activa
        if not self.config["canchas"][nombre_cancha].get("activo", True):
            return f"La cancha '{nombre_cancha}' no está disponible en este momento"
        
        # Cargar sistema si no está en memoria
        if nombre_cancha not in self.sistemas:
            self._cargar_cancha(nombre_cancha)
        
        # Realizar consulta
        return self.sistemas[nombre_cancha].answer_question(pregunta)
    
    def listar_canchas(self) -> list:
        """Lista todas las canchas registradas."""
        canchas = []
        for nombre, info in self.config["canchas"].items():
            canchas.append({
                "nombre": nombre,
                "descripcion": info.get("descripcion", ""),
                "activo": info.get("activo", True),
                "ultima_actualizacion": info.get("fecha_actualizacion", "No disponible")
            })
        return canchas
    
    def desactivar_cancha(self, nombre_cancha: str):
        """Desactiva temporalmente una cancha."""
        if nombre_cancha in self.config["canchas"]:
            self.config["canchas"][nombre_cancha]["activo"] = False
            self._save_config()
            # Remover de memoria si está cargada
            if nombre_cancha in self.sistemas:
                del self.sistemas[nombre_cancha]
            logger.info(f"Cancha {nombre_cancha} desactivada")
    
    def activar_cancha(self, nombre_cancha: str):
        """Reactiva una cancha desactivada."""
        if nombre_cancha in self.config["canchas"]:
            self.config["canchas"][nombre_cancha]["activo"] = True
            self._save_config()
            logger.info(f"Cancha {nombre_cancha} activada")


def gestor_cli():
    """CLI interactivo para registrar y consultar canchas."""
    gestor = MultiCanchaManager()

    print("🏟️  Gestor Multi-Cancha")
    print("-" * 40)

    canchas = gestor.listar_canchas()
    if canchas:
        print("\nCanchas registradas:")
        for cancha in canchas:
            estado = "✅" if cancha["activo"] else "❌"
            print(f"  {estado} {cancha['nombre']}: {cancha['descripcion']}")
    else:
        print("\nNo hay canchas registradas todavía.")

    print("\nAgregar una nueva cancha (Enter vacío para salir):")
    nombre = input("Nombre de la cancha: ").strip()
    if not nombre:
        return

    archivo = input("Ruta al archivo de información: ").strip()
    descripcion = input("Descripción breve (opcional): ").strip()

    if gestor.agregar_cancha(nombre, archivo, descripcion):
        print(f"✅ Cancha '{nombre}' agregada exitosamente!")
    else:
        print(f"❌ Error al agregar la cancha '{nombre}'")