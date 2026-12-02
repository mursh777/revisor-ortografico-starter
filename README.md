# Starter EP3: modelo de revision ortografica
Empiecen leyendo **ENUNCIADO.md**. Comando inicial (PowerShell, dentro de esta carpeta): `docker compose up --build`
Instalar solo si lo necesitan en su PC: Docker Desktop, Python 3.11+, Git.

# Revisor Ortográfico — Evaluación, Mejora, Pruebas y Docker

Guía práctica para levantar el proyecto con Docker Compose, preparar el entorno local, evaluar el modelo base (`1.0.0`), ejecutar el experimento de ajuste de parámetros (**Antes vs. Después**) y correr la suite de pruebas automatizadas con `pytest`.

## 1. Levantar el proyecto con Docker

Desde la raíz del repositorio (`revisor-ortografico-starter`), construye y levanta los servicios en segundo plano con Docker Compose:

```bash
docker compose up -d --build

```
- para revisar el estado de los contenedores y logs
docker compose ps
docker compose logs -f

## 2. Puertos y Accesos para probar 