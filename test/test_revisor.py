import gzip
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "."))

from app.modelo import (
    ARCHIVO_VOCABULARIO,
    Palabra,
    RevisorOrtografico,
    distancia_edicion,
    extraer_palabra,
    guardar_modelo,
    igualar_mayusculas,
    quitar_tildes,
)
from entrenamiento.comun import emparejar


@pytest.fixture
def revisor_base():
    vocab = {
        "casa": 500_000,
        "casas": 100_000,
        "matricula": 1_000,
        "matrícula": 50_000,
        "informatica": 5_000,
        "informática": 80_000,
        "taller": 120_000,
    }
    return RevisorOrtografico(
        vocabulario=vocab,
        params={"conf_ocr_min": 60, "razon_tilde": 4.0, "largo_minimo": 3, "umbral_zipf": 2.0},
        vocabulario_dominio=["duoc"],
        meta={"version": "1.0.0"},
    )


def _pal(texto: str, conf: float = 95.0, linea: int = 1) -> Palabra:
    return Palabra(texto=texto, conf=conf, x=10, y=20, ancho=80, alto=24, linea=linea)


def test_quitar_tildes_conserva_enie():
    assert quitar_tildes("Árbol Ñoño Ü") == "Arbol Ñoño U"


def test_distancia_edicion_transposicion():
    assert distancia_edicion("casa", "csaa") == 1
    assert distancia_edicion("casa", "perro") > 2


def test_extraer_palabra_filtra_no_texto():
    assert extraer_palabra("12345") is None
    assert extraer_palabra("correo@duoc.cl") is None
    assert extraer_palabra("https://example.com") is None
    assert extraer_palabra("Taller") == "Taller"


def test_igualar_mayusculas():
    assert igualar_mayusculas("TALLER", "taller") == "TALLER"
    assert igualar_mayusculas("Taller", "taller") == "Taller"
    assert igualar_mayusculas("taller", "taller") == "taller"


def test_evaluar_palabra_conocida_ok(revisor_base):
    res = revisor_base.evaluar_palabra(_pal("Taller", conf=92.0))
    assert res == {"estado": "ok", "palabra": "Taller"}


def test_vocabulario_dominio_aceptado(revisor_base):
    res = revisor_base.evaluar_palabra(_pal("Duoc", conf=88.0))
    assert res is not None
    assert res["estado"] == "ok"


def test_detecta_falta_de_tilde(revisor_base):
    res = revisor_base.evaluar_palabra(_pal("matricula", conf=95.0))
    assert res is not None
    assert res["estado"] == "falta"
    assert res["tipo"] == "tilde"
    assert res["sugerencias"][0] == "matrícula"


def test_detecta_error_letras_y_sugiere(revisor_base):
    res = revisor_base.evaluar_palabra(_pal("csaa", conf=90.0))
    assert res is not None
    assert res["estado"] == "falta"
    assert res["tipo"] == "letras"
    assert "casa" in res["sugerencias"]


def test_baja_confianza_ocr_marca_dudosa(revisor_base):
    res = revisor_base.evaluar_palabra(_pal("palabrarara", conf=45.0))
    assert res is not None
    assert res["estado"] == "dudosa"


def test_regla_negocio_decidir():
    assert RevisorOrtografico.decidir(0, 0, 5)[0] == "APROBAR"
    assert RevisorOrtografico.decidir(0, 2, 5)[0] == "REVISION_MANUAL"
    assert RevisorOrtografico.decidir(0, 0, 0)[0] == "REVISION_MANUAL"
    assert RevisorOrtografico.decidir(1, 0, 5)[0] == "CORREGIR"


def test_revisar_palabras_y_emparejar(revisor_base):
    salida = revisor_base.revisar_palabras([_pal("Taller", 95.0), _pal("csaa", 90.0)])
    assert salida["decision"] == "CORREGIR"
    assert salida["resumen"]["faltas"] == 1
    assert emparejar(["csaa"], ["casa"]) == [("csaa", "casa")]


def test_guardar_y_cargar_modelo(tmp_path, revisor_base):
    guardar_modelo(
        carpeta=tmp_path,
        vocabulario={"casa": 500_000, "taller": 120_000},
        params=revisor_base.params,
        vocabulario_dominio=["duoc"],
        metricas={"f1": 0.92},
    )
    assert (tmp_path / "modelo.json").is_file()
    assert (tmp_path / ARCHIVO_VOCABULARIO).is_file()
    with gzip.open(tmp_path / ARCHIVO_VOCABULARIO, "rt", encoding="utf-8") as f:
        assert json.load(f)["casa"] == 500_000

    cargado = RevisorOrtografico.cargar(tmp_path)
    assert cargado.params["conf_ocr_min"] == revisor_base.params["conf_ocr_min"]
    assert isinstance(Image.new("RGB", (10, 10), "white"), Image.Image)