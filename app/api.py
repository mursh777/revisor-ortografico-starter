
import os
import time
import secrets
import statistics
from collections import deque

import requests
from PIL import Image, UnidentifiedImageError
from io import BytesIO

from fastapi import FastAPI, UploadFile, File, Header, HTTPException

# Configuracion de la API
app = FastAPI(
    title="API de revision ortografica",
    description="API para revisar piezas graficas",
    version="1.0.0"
)

# Variables de entorno
API_KEY = os.getenv("API_KEY", "")
MODEL_URL = os.getenv(
    "MODEL_URL",
    "http://localhost:8080/invocations"
)

RATE_LIMIT = int(os.getenv("RATE_LIMIT", "10"))
RATE_WINDOW = int(os.getenv("RATE_WINDOW", "60"))

MAX_SIZE = 5 * 1024 * 1024

# Datos temporales en memoria
historial = []
latencias = []
solicitudes = {}

# Tipos de archivo permitidos
TIPOS_PERMITIDOS = {
    "image/png": "PNG",
    "image/jpeg": "JPEG"
}

# Comprobar clave
def verificar_clave(clave):

    if not API_KEY:
        raise HTTPException(
            status_code=500,
            detail="La API no esta configurada"
        )

    if not clave or not secrets.compare_digest(clave, API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Clave API incorrecta"
        )

# Limitar solicitudes
def verificar_limite(identificador):

    ahora = time.time()

    if identificador not in solicitudes:
        solicitudes[identificador] = deque()

    registros = solicitudes[identificador]

    # Eliminar solicitudes antiguas
    while registros and ahora - registros[0] >= RATE_WINDOW:
        registros.popleft()

    if len(registros) >= RATE_LIMIT:
        raise HTTPException(
            status_code=429,
            detail="Limite de solicitudes excedido"
        )

    registros.append(ahora)

# Verificar que el archivo sea una imagen
def validar_imagen(contenido, tipo):

    if tipo not in TIPOS_PERMITIDOS:
        raise HTTPException(
            status_code=415,
            detail="Tipo de archivo no soportado"
        )

    try:
        imagen = Image.open(BytesIO(contenido))

        formato_esperado = TIPOS_PERMITIDOS[tipo]

        if imagen.format != formato_esperado:
            raise HTTPException(
                status_code=400,
                detail="El contenido no coincide con el formato"
            )

        imagen.verify()

    except HTTPException:
        raise

    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="El archivo no es una imagen valida"
        )

# Calcular percentil
def calcular_percentil(datos, percentil):

    if not datos:
        return 0

    ordenados = sorted(datos)

    posicion = (len(ordenados) - 1) * percentil / 100

    inferior = int(posicion)
    superior = min(inferior + 1, len(ordenados) - 1)

    if inferior == superior:
        return ordenados[inferior]

    fraccion = posicion - inferior

    return (
        ordenados[inferior] * (1 - fraccion)
        + ordenados[superior] * fraccion
    )

# Ruta de salud
@app.get("/salud")
def salud():

    return {"estado": "ok"}

# Revisar una imagen
@app.post("/v1/revisiones")
async def revisar_imagen(
    archivo: UploadFile = File(...),
    x_api_key: str = Header(default=None)
):

    verificar_clave(x_api_key)

    verificar_limite(x_api_key)

    if archivo.content_type not in TIPOS_PERMITIDOS:
        raise HTTPException(
            status_code=415,
            detail="Tipo de archivo no soportado"
        )

    contenido = await archivo.read(MAX_SIZE + 1)

    if len(contenido) > MAX_SIZE:
        raise HTTPException(
            status_code=413,
            detail="La imagen supera los 5 MB"
        )

    validar_imagen(contenido, archivo.content_type)

    inicio = time.perf_counter()

    try:
        respuesta_modelo = requests.post(
            MODEL_URL,
            data=contenido,
            headers={
                "Content-Type": archivo.content_type
            },
            timeout=60
        )

        respuesta_modelo.raise_for_status()

        resultado = respuesta_modelo.json()

    except requests.RequestException:
        raise HTTPException(
            status_code=502,
            detail="El modelo no respondio"
        )

    except ValueError:
        raise HTTPException(
            status_code=502,
            detail="El modelo devolvio una respuesta invalida"
        )

    latencia = (time.perf_counter() - inicio) * 1000

    latencias.append(latencia)

    # Crear registro
    revision = {
        "id": len(historial) + 1,
        "latencia_ms": round(latencia, 2),
        **resultado
    }

    historial.append(revision)

    return revision

# Historial de revisiones
@app.get("/v1/revisiones")
def consultar_historial(
    x_api_key: str = Header(default=None)
):

    verificar_clave(x_api_key)

    verificar_limite(x_api_key)

    return historial[-20:]

# Metricas de latencia
@app.get("/v1/metricas")
def consultar_metricas(
    x_api_key: str = Header(default=None)
):

    verificar_clave(x_api_key)

    verificar_limite(x_api_key)

    return {
        "cantidad_revisiones": len(latencias),
        "latencia_ms": {
            "p50": round(calcular_percentil(latencias, 50), 2),
            "p95": round(calcular_percentil(latencias, 95), 2),
            "p99": round(calcular_percentil(latencias, 99), 2)
        }
    }