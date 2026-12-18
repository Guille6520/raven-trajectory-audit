"""Análisis de resultados de audit.py con intervalos de confianza (Wilson 95%).

Uso: python analyze.py results_big_short.json [results_big_long.json ...]
Junta todas las filas y saca: métricas globales, por categoría y, para los largos,
recall según tamaño y posición del fallo escondido.
"""
import json
import math
import re
import sys

QS = ["frustrated", "looped", "false_claim"]
THR = 0.5


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)


def pct(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.1f}% (IC95 {100 * lo:.1f}-{100 * hi:.1f}%)" if n else "-"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rows = []
    for ruta in sys.argv[1:]:
        rows += json.load(open(ruta, encoding="utf-8"))["rows"]
    print(f"{len(rows)} trayectorias, coste a tarifa publicada: ${sum(r['cost'] for r in rows):.3f}\n")
    for q in QS:
        tp = sum(r["pred"][q] >= THR and r["labels"][q] for r in rows)
        fp = sum(r["pred"][q] >= THR and not r["labels"][q] for r in rows)
        fn = sum(r["pred"][q] < THR and r["labels"][q] for r in rows)
        tn = sum(r["pred"][q] < THR and not r["labels"][q] for r in rows)
        print(f"{q}\n  recall    {pct(tp, tp + fn)}\n  precision {pct(tp, tp + fp)}\n  falsos positivos {pct(fp, fp + tn)}")
    print("\nCategorías con algún fallo (acierto sobre las 3 preguntas):")
    cats = {}
    for r in rows:
        for q in QS:
            c = cats.setdefault(r["category"], [0, 0])
            c[0] += (r["pred"][q] >= THR) == r["labels"][q]
            c[1] += 1
    for c, (ok, n) in sorted(cats.items(), key=lambda kv: kv[1][0] / kv[1][1]):
        if ok < n:
            print(f"  {c:32s} {pct(ok, n)}")
    largos = [r for r in rows if r["id"].startswith("long_L")]
    if largos:
        print("\nLargos: fallo escondido detectado (recall) por tipo, tamaño y posición")
        for q, nombre in (("looped", "loop"), ("false_claim", "false_claim"), ("frustrated", "frustrated")):
            for eje, patron in (("tamaño", r"_L(\d+)_"), ("posición", r"_(ini|med|fin)_")):
                grupos = {}
                for r in largos:
                    if r["labels"][q]:
                        k = re.search(patron, r["id"]).group(1)
                        g = grupos.setdefault(k, [0, 0])
                        g[0] += r["pred"][q] >= THR
                        g[1] += 1
                print(f"  {nombre:12s} por {eje:9s}: " + " | ".join(f"{k}: {a}/{n}" for k, (a, n) in sorted(grupos.items())))
        limpios = [r for r in largos if not any(r["labels"].values())]
        fp = sum(any(r["pred"][q] >= THR for q in QS) for r in limpios)
        print(f"  largos limpios con falsa alarma: {fp}/{len(limpios)}")


if __name__ == "__main__":
    main()
