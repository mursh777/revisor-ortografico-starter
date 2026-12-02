import sys
sys.path.insert(0, '.')

from entrenamiento.comun import cargar_etiquetas, emparejar, ocr_de_todas
from app.modelo import RevisorOrtografico

rev = RevisorOrtografico.cargar("modelo")
filas = cargar_etiquetas("datos", "test")
ocr = ocr_de_todas(filas, "datos", psm=rev.params["psm"], idioma=rev.params["idioma_ocr"])

mostrados = 0
for f in filas:
    res = rev.revisar_palabras(ocr[f["archivo"]], con_sugerencias=True)
    reales = [w for w in f["palabras_con_falta"].lower().split("|") if w]
    marcadas = [x["palabra"].lower() for x in res["faltas"]]
    dudosas = [d["palabra"] for d in res["dudosas"]]
    pares = emparejar(marcadas, reales)
    real_pos = f["tiene_faltas"] == "1"
    pred_pos = res["decision"] != "APROBAR"
    if (real_pos != pred_pos) or (len(marcadas) != len(reales)) or (len(pares) != len(reales)):
        print(f"Archivo: {f['archivo']} | dif={f['dificultad']} | real_pos={real_pos} pred={res['decision']}")
        print(f"  reales={reales} | marcadas={marcadas} | dudosas={dudosas}")
        print(f"  texto_ocr={res['texto_detectado']}")
        mostrados += 1
        if mostrados >= 6:
            break