import io
import os
from locust import HttpUser, task, between
from PIL import Image

API_KEY = os.getenv("API_KEY", "mi_clave")


def crear_imagen_prueba(width: int = 256, height: int = 64) -> bytes:
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class UsuarioRevisor(HttpUser):
    wait_time = between(0.2, 1.0)
    host = os.getenv("TARGET_HOST", "https://localhost:8443")

    def on_start(self):
        # Desactiva verificación TLS si el gateway usa certificado autofirmado en pruebas locales
        self.client.verify = False
        self.headers = {"X-Api-Key": API_KEY}
        self.imagen_bytes = crear_imagen_prueba()

    @task
    def subir_imagen(self):
        files = {"archivo": ("muestra.png", self.imagen_bytes, "image/png")}
        with self.client.post(
            "/v1/revisiones",
            headers=self.headers,
            files=files,
            name="POST /v1/revisiones",
            catch_response=True,
        ) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"HTTP {resp.status_code}: {resp.text[:120]}")