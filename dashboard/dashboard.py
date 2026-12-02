import os
from io import BytesIO

import requests
import streamlit as st
from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError


def dibujar_cajas(imagen, resultado):
    imagen_marcada = imagen.copy()
    dibujo = ImageDraw.Draw(imagen_marcada)
    cajas_invalidas = 0

    for campo, color in (("faltas", "#e03131"), ("dudosas", "#f08c00")):
        elementos = resultado.get(campo, [])
        if not isinstance(elementos, list):
            cajas_invalidas += 1
            continue

        for elemento in elementos:
            try:
                caja = elemento["caja"]
                x = int(caja["x"])
                y = int(caja["y"])
                ancho = int(caja["ancho"])
                alto = int(caja["alto"])
            except (KeyError, TypeError, ValueError):
                cajas_invalidas += 1
                continue

            if ancho <= 0 or alto <= 0:
                cajas_invalidas += 1
                continue

            dibujo.rectangle(
                (x, y, x + ancho, y + alto),
                outline=color,
                width=max(2, min(imagen.width, imagen.height) // 300),
            )

    return imagen_marcada, cajas_invalidas


def mostrar_resultado(imagen, resultado):
    decision = resultado.get("decision")
    if decision == "APROBAR":
        st.success("🟢 APROBAR")
    elif decision == "CORREGIR":
        st.error("🔴 CORREGIR")
    elif decision == "REVISION_MANUAL":
        st.warning("🟡 REVISION_MANUAL")
    else:
        st.error("La API no devolvió una decisión reconocida.")
        return

    motivo = resultado.get("motivo_decision")
    if motivo:
        st.write(motivo)

    imagen_marcada, cajas_invalidas = dibujar_cajas(imagen, resultado)
    original, marcada = st.columns(2)
    with original:
        st.image(imagen, caption="Imagen original", use_container_width=True)
    with marcada:
        st.image(imagen_marcada, caption="Faltas en rojo · dudosas en naranja", use_container_width=True)
    if cajas_invalidas:
        st.warning(f"No se pudieron dibujar {cajas_invalidas} caja(s) de la respuesta de la API.")

    resumen = resultado.get("resumen")
    if isinstance(resumen, dict):
        st.caption(
            "Palabras leídas: {palabras_leidas} · Revisadas: {palabras_revisadas} · "
            "Faltas: {faltas} · Dudosas: {dudosas}".format(
                palabras_leidas=resumen.get("palabras_leidas", 0),
                palabras_revisadas=resumen.get("palabras_revisadas", 0),
                faltas=resumen.get("faltas", 0),
                dudosas=resumen.get("dudosas", 0),
            )
        )

    filas = []
    for campo in ("faltas", "dudosas"):
        elementos = resultado.get(campo, [])
        if not isinstance(elementos, list):
            continue
        for elemento in elementos:
            if not isinstance(elemento, dict):
                continue
            sugerencias = elemento.get("sugerencias") or []
            if not isinstance(sugerencias, list):
                sugerencias = [str(sugerencias)]
            filas.append(
                {
                    "Palabra": elemento.get("palabra", ""),
                    "Sugerencia": ", ".join(str(item) for item in sugerencias)
                    if sugerencias
                    else ("Revisión manual" if campo == "dudosas" else "—"),
                    "Motivo": elemento.get("motivo", ""),
                }
            )

    st.subheader("Palabras marcadas")
    if filas:
        st.dataframe(filas, hide_index=True, use_container_width=True)
    else:
        st.info("No se encontraron palabras para marcar.")

    texto_detectado = resultado.get("texto_detectado")
    if texto_detectado:
        with st.expander("Texto detectado"):
            st.write(texto_detectado)


st.set_page_config(page_title="Revisión de afiches", page_icon="📝")
st.title("Sistema de revisión de afiches")
st.write("Sube una imagen para revisar su contenido con la API del equipo.")

with st.sidebar:
    st.header("Conexión con la API")
    api_url = st.text_input(
        "URL base de la API",
        value=os.getenv("API_URL", "https://localhost:8443"),
        help="El dashboard llama a /v1/revisiones en esta URL.",
    )
    api_key = st.text_input(
        "Clave API",
        value=os.getenv("API_KEY", ""),
        type="password",
    )
    verificar_tls = st.checkbox(
        "Verificar certificado TLS",
        value=True,
        help="Desmárcalo solo para el certificado autofirmado local del hito 3.",
    )

archivo = st.file_uploader(
    "Selecciona una imagen",
    type=["png", "jpg", "jpeg"],
)

if archivo is not None:
    contenido = archivo.getvalue()
    try:
        imagen = ImageOps.exif_transpose(Image.open(BytesIO(contenido))).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError):
        st.error("El archivo seleccionado no es una imagen válida.")
    else:
        st.image(imagen, caption="Imagen seleccionada", use_container_width=True)

        if st.button("Revisar imagen", type="primary"):
            if not api_key:
                st.error("Introduce la clave API en el panel de conexión.")
            elif not api_url.strip():
                st.error("Introduce la URL base de la API.")
            else:
                try:
                    respuesta = requests.post(
                        f"{api_url.rstrip('/')}/v1/revisiones",
                        headers={"X-API-Key": api_key},
                        files={
                            "archivo": (
                                archivo.name,
                                contenido,
                                archivo.type or "application/octet-stream",
                            )
                        },
                        timeout=90,
                        verify=verificar_tls,
                    )
                except requests.exceptions.SSLError as error:
                    st.error(
                        "No se pudo verificar el certificado TLS. Para el certificado "
                        "autofirmado local, desmarca esa opción en el panel. "
                        f"Detalle: {error}"
                    )
                except requests.RequestException as error:
                    st.error(f"No se pudo conectar con la API: {error}")
                else:
                    if respuesta.status_code != 200:
                        try:
                            cuerpo = respuesta.json()
                            detalle = (
                                cuerpo.get("detail", respuesta.text)
                                if isinstance(cuerpo, dict)
                                else respuesta.text
                            )
                        except ValueError:
                            detalle = respuesta.text or respuesta.reason
                        st.error(f"Error de la API (HTTP {respuesta.status_code}): {detalle}")
                    else:
                        try:
                            resultado = respuesta.json()
                        except ValueError:
                            st.error("La API devolvió una respuesta que no es JSON válido.")
                        else:
                            if not isinstance(resultado, dict):
                                st.error("La API devolvió un formato de respuesta inesperado.")
                            else:
                                mostrar_resultado(imagen, resultado)
