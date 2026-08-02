#!/usr/bin/env python3
"""
Script para arreglar las dependencias de LangChain y HuggingFace.
Ejecutar: python fix_dependencies.py
"""

import subprocess
import sys


def ejecutar_pip(comando):
    """Ejecuta un comando pip."""
    print(f"📌 Ejecutando: pip {comando}")
    try:
        subprocess.check_call([sys.executable, "-m", "pip"] + comando.split())
        return True
    except subprocess.CalledProcessError:
        return False


def main():
    print("🔧 Arreglando dependencias de LangChain y HuggingFace...")
    print("-" * 60)
    
    # 1. Reinstalar los paquetes base de LangChain
    # (NO desinstalar `langchain`: rag_system.py importa langchain.prompts)
    print("\n1️⃣ Reinstalando paquetes base de LangChain...")

    if not ejecutar_pip("install --upgrade langchain langchain-community"):
        print("❌ Error instalando langchain / langchain-community")
        return
    
    # Instalar langchain-huggingface para embeddings
    print("\n3️⃣ Instalando soporte de HuggingFace...")
    if not ejecutar_pip("install langchain-huggingface"):
        # Si falla, intentar con sentence-transformers directamente
        print("⚠️  Intentando alternativa...")
        ejecutar_pip("install sentence-transformers")
    
    # Instalar transformers si no está
    print("\n4️⃣ Instalando transformers...")
    ejecutar_pip("install transformers")
    
    # Instalar torch CPU version para Windows
    print("\n5️⃣ Instalando PyTorch (versión CPU)...")
    ejecutar_pip("install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu")
    
    # Reinstalar langchain-core y otros componentes
    print("\n6️⃣ Reinstalando componentes de LangChain...")
    ejecutar_pip("install langchain-core")
    ejecutar_pip("install langchain-experimental")
    ejecutar_pip("install langchain-cohere")
    ejecutar_pip("install langchain-qdrant")
    
    # Verificar instalación
    print("\n🔍 Verificando instalación...")
    verificar()
    
    print("\n✅ ¡Proceso completado!")
    print("\n📋 Si aún hay errores, intenta:")
    print("1. Reiniciar la terminal")
    print("2. Ejecutar: python main.py")


def verificar():
    """Verifica las importaciones."""
    errores = []
    
    # Test 1: langchain_community.embeddings
    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        print("✅ HuggingFaceEmbeddings (community)")
    except ImportError:
        try:
            from langchain_huggingface import HuggingFaceEmbeddings
            print("✅ HuggingFaceEmbeddings (huggingface)")
            print("   ⚠️  Necesitarás cambiar la importación en rag_system.py a:")
            print("   from langchain_huggingface import HuggingFaceEmbeddings")
        except ImportError:
            errores.append("HuggingFaceEmbeddings")
    
    # Test 2: Document loaders
    try:
        from langchain_community.document_loaders import TextLoader, PyPDFLoader
        print("✅ Document loaders")
    except ImportError:
        errores.append("Document loaders")
    
    # Test 3: Cohere
    try:
        from langchain_cohere import ChatCohere
        print("✅ ChatCohere")
    except ImportError:
        errores.append("ChatCohere")
    
    # Test 4: Qdrant
    try:
        from langchain_qdrant import QdrantVectorStore
        print("✅ QdrantVectorStore")
    except ImportError:
        errores.append("QdrantVectorStore")
    
    if errores:
        print(f"\n❌ Errores encontrados: {', '.join(errores)}")
    else:
        print("\n🎉 ¡Todas las importaciones funcionan!")


if __name__ == "__main__":
    main()