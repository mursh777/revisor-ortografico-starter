# Revisor Ortográfico — Evaluación, Mejora, Pruebas y Docker

Guía práctica para levantar el proyecto con Docker Compose, probar imágenes desde el navegador o la terminal, evaluar el modelo base (`1.0.0`), ejecutar el experimento de ajuste de parámetros (**Antes vs. Después**) y correr la suite de pruebas automatizadas con `pytest`[cite: 1, 2]. Empieza revisando **ENUNCIADO.md** si necesitas consultar los requisitos del encargo.

## 1. Levantar el proyecto con Docker

Desde la raíz del repositorio (`revisor-ortografico-starter`), construye y levanta los servicios en segundo plano con Docker Compose (o usa `docker compose up --build` si prefieres ver los logs en primer plano):

```bash
docker compose up -d --build
```
para revisar el estado de los contenedores y los logs;
```bash
docker compose ps
docker compose logs -f
```

si deseas detener y eliminar el contenedor ejecuta el siguiente codigo en la termina
```bash
docker compose down
```
## 2. Puerto y Accesos para probar Imágenes
Una vez que los servicios se encuentren arriba, ejecuta en tu navegador los siguiente enlaces.
- Dashboard streamlit http://localhost:8501
- Swagger web debes (aceptar el certificado local si aparece la advertencia), https://localhost:8443/docs
- Servicio de modelo http://localhost:8080

Tambien puedes probar desde tu terminal la siguiente linea de comandos
```bash 
curl -i http://localhots:8501
curl -i http://localhost:8080/ping
curl -ik https://localhost:8443/docs
```

## 3. Entrenamiento
Si necesitas generar los artefactos del modelo (modelo/modelo.json) y modelo vocabulario (modelo/vocabulario.json.gz).
ejecuta el siguiente comando desde tu terminal.
```bash
python entrenamiento/entrenar.py --datos datos --salida modelo
```

## 4. Evaluación inicial('Antes')
evalúa al inicio para obtener las primeras métricas, los registros se almacenarán en la ruta (resultados/antes.json)
ejecuta el siguiente comando en tu terminal,
```bash
mkdir -p resultados
python entrenamiento/evaluar.py --datos datos --modelo modelo --particion test --salida resultados/antes.json
```
para visualizar los casos concretos de diferencias entre etiqueta real y predicho por el modelo, como falsos positivos o falsos negativos.
ejecuta el siguiente comando en tu terminal
```bash
python scripts/ver_errores.py
```
## 5. Experimento de mejora('Después)
Para probar ajustes de hiperparámetros sin alterar el modelo original ni los resultados/antes.json, procede a clonar el modelo/ en model_exp y modifica
conf_ocr_min por ejemplo (60, 75) y evalúa nuevamente en test.
ejecuta la siguiente linea de comando en tu terminal,
```bash
rm -rf modelo_exp
cp -r modelo modelo_exp
python -c "import json; p='modelo_exp/modelo.json'; d=json.load(open(p, encoding='utf-8')); d['params']['conf_ocr_min']=75; json.dump(d, open(p, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)"
python entrenamiento/evaluar.py --datos datos --modelo modelo_exp --particion test --salida resultados/despues.json
```
## 6. Ejecutar pruebas con pytest (automatizadas)
ejecuta el siguiente comando desde tu terminal, considerando que estas en la raiz del proyecto o repositorio.
```bash
pytest -v
```
Verifica y verifica que todas las salidas finalicen con estado PASSED con pruebas/test_modelo.py y test/test_revisor.py

## 7. Pruebas de cargar con Locus
Con tus contenedores levantados, puedes ejecutar pruebas de rendimiento contra el gateway (https://localhost:8443) escalando réplicas del modelo.
desde tu terminal ejecuta las siguientes lineas de comandos.
```bash
docker compose up -d --scale modelo=2
locust -f locustfile.py --host http://localhost:8443
```



