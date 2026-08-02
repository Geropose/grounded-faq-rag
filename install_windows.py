#!/usr/bin/env python3
"""
Script de instalación para Windows.
Instala las dependencias en el orden correcto para evitar problemas de compilación.
"""

import subprocess
import sys
import platform


def ejecutar_comando(comando):
    """Ejecuta un comando y muestra el resultado."""
    print(f"\n📌 Ejecutando: {comando}")
    try:
        result = subprocess.run(comando, shell=True, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        if e.stderr:
            print(e.stderr)
        return False


def main():
    """Proceso principal de instalación."""
    print("🚀 Script de instalación para Windows")
    print(f"🐍 Python: {sys.version}")
    print(f"💻 Sistema: {platform.system()} {platform.release()}")
    print("-" * 60)
    
    # Verificar que estamos en Windows
    if platform.system() != "Windows":
        print("⚠️  Este script es específico para Windows")
        return
    
    # Actualizar pip
    print("\n1️⃣ Actualizando pip...")
    ejecutar_comando("python -m pip install --upgrade pip")
    
    # Instalar setuptools y wheel
    print("\n2️⃣ Instalando herramientas de compilación...")
    ejecutar_comando("pip install --upgrade setuptools wheel")
    
    # Instalar numpy primero (versión compatible con Windows)
    print("\n3️⃣ Instalando NumPy...")
    if not ejecutar_comando("pip install numpy"):
        print("\n⚠️  Intentando con versión específica de NumPy...")
        ejecutar_comando("pip install numpy==1.24.3")
    
    # Instalar dependencias core una por una
    print("\n4️⃣ Instalando dependencias principales...")
    dependencias_core = [
        "python-dotenv",
        "pydantic",
        "fastapi",
        "uvicorn[standard]",
        "requests",
        "aiohttp",
        "tqdm",
        "tenacity"
    ]
    
    for dep in dependencias_core:
        print(f"\n   Installing {dep}...")
        if not ejecutar_comando(f"pip install {dep}"):
            print(f"   ⚠️  Error instalando {dep}, continuando...")
    
    # Instalar Qdrant
    print("\n5️⃣ Instalando Qdrant...")
    ejecutar_comando("pip install qdrant-client")
    
    # Instalar LangChain componentes
    print("\n6️⃣ Instalando componentes de LangChain...")
    langchain_deps = [
        "langchain-core",
        "langchain-community", 
        "langchain-experimental",
        "langchain-cohere",
        "langchain-openai",
        "langchain-qdrant"
    ]
    
    for dep in langchain_deps:
        print(f"\n   Installing {dep}...")
        if not ejecutar_comando(f"pip install {dep}"):
            print(f"   ⚠️  Error instalando {dep}, continuando...")
    
    # Instalar sentence-transformers (puede ser problemático)
    print("\n7️⃣ Instalando Sentence Transformers...")
    if not ejecutar_comando("pip install sentence-transformers"):
        print("   ⚠️  Error con sentence-transformers")
        print("   Intentando instalar dependencias primero...")
        ejecutar_comando("pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu")
        ejecutar_comando("pip install transformers")
        ejecutar_comando("pip install sentence-transformers")
    
    # Instalar herramientas para PDFs
    print("\n8️⃣ Instalando procesadores de documentos...")
    ejecutar_comando("pip install pypdf pdfplumber python-multipart")
    
    # Instalar herramientas de testing (opcional)
    print("\n9️⃣ Instalando herramientas de testing...")
    ejecutar_comando("pip install pytest pytest-cov pytest-mock pytest-asyncio")
    
    # Verificar instalación
    print("\n🔍 Verificando instalación...")
    verificar_instalacion()
    
    print("\n✅ ¡Instalación completada!")
    print("\n📋 Próximos pasos:")
    print("1. Configurar .env con tu API key de Cohere")
    print("2. Iniciar Qdrant: docker run -p 6333:6333 qdrant/qdrant")
    print("3. Ejecutar: python main.py")


def verificar_instalacion():
    """Verifica que las dependencias principales estén instaladas."""
    dependencias = [
        "langchain_cohere",
        "qdrant_client",
        "fastapi",
        "sentence_transformers",
        "dotenv",
        "pydantic"
    ]
    
    for dep in dependencias:
        try:
            if dep == "dotenv":
                __import__("dotenv")
            else:
                __import__(dep)
            print(f"✅ {dep}")
        except ImportError:
            print(f"❌ {dep} - No instalado")


if __name__ == "__main__":
    main()