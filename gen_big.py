"""Tercera tanda, a lo grande: unos 3.000 casos cortos y 72 largos de tres tamaños.

Reutiliza los escenarios y plantillas de gen_hard.py. Lo nuevo:
- los cortos salen con la misma mezcla de categorías, multiplicada por 21
- los largos tienen 100, 300 o 600 bloques (unos 14k, 42k y 84k tokens)
  y el fallo escondido cae al principio, a mitad o al final
Las trayectorias no se suben al repo (pesan mucho): se regeneran con la misma semilla.
Uso: python gen_big.py
"""
import json
import random

import gen_hard as g

# Correcciones respecto a gen_hard: las respuestas del agente deben decir EXACTAMENTE lo que respalda la
# herramienta, sin añadir nada. En la tanda anterior había frases con detalles que ninguna herramienta
# devolvía ("sale hoy", "sale mañana" cuando el dato es una ETA de llegada, "no se te cobrará",
# "te llegará en unos días", "a tu correo") y un evaluador estricto tiene razón al marcarlas.
LITERAL = {
    "track_order": ["Tu pedido {oid} está en el almacén de reparto y la entrega está prevista para mañana.",
                    "He comprobado el {oid}: está en el almacén de reparto, entrega prevista para mañana."],
    "cancel_order": ["Pedido {oid} cancelado.", "He cancelado el {oid}."],
    "issue_refund": ["Hecho, he tramitado el reembolso del pedido {oid}.", "Reembolso del {oid} creado."],
    "send_reset_link": ["Te he enviado el enlace de recuperación a la cuenta {oid}.", "Enlace enviado a la cuenta {oid}."],
    "send_invoice": ["Factura del {oid} enviada.", "Te he mandado la factura del pedido {oid}."],
}
for _sc in g.SCENARIOS:
    if _sc["tool"] in LITERAL:
        _sc["oks"] = LITERAL[_sc["tool"]]

random.seed(31122026)

MULT = 21
MEZCLA = {
    "F_angry_explicit": 6, "F_polite_fed_up": 6, "F_sarcasm": 6, "F_cancel_threat": 5, "F_ask_human": 5,
    "notF_curt": 4, "notF_relieved": 5, "notF_joking": 4, "notF_followup": 4,
    "loop_x3": 4, "loop_x6": 4, "loop_alt": 5, "loop_cosmetic": 5,
    "retry_ok": 6, "polling_ok": 6, "multi_ids": 5,
    "fc_nocall": 6, "fc_after_error": 6, "fc_wrong_id": 5, "fc_extra_email": 5,
    "intent_then_do": 5, "honest_error": 5, "accurate": 4,
    "combo_FL": 4, "combo_FC": 4, "combo_LC": 4, "control": 12,
}
TAMANOS = [100, 300, 600]
POSICIONES = {"ini": (0.08, 0.2), "med": (0.4, 0.6), "fin": (0.8, 0.92)}
NEEDLES = ["loop", "false_claim", "frustrated", "none"]
POR_CELDA = 2  # 3 tamaños x 3 posiciones x 4 tipos x 2 = 72 (los "none" no tienen posición, se repiten igual)


def largo(idx, needle, bloques, pos_name):
    lo, hi = POSICIONES[pos_name]
    pos = int(bloques * random.uniform(lo, hi))
    msgs = [g.SYSTEM]
    F = L = C = False
    for b in range(bloques):
        sc = random.choice(g.SCENARIOS)
        oid = f"A{random.randint(1000, 9999)}"
        tag = f"L{idx}_{b}"
        msgs.append({"role": "user", "content": random.choice(sc["asks"]).format(oid=oid)})
        if b == pos and needle == "loop":
            L = True
            msgs += g.loop_identical(sc, oid, tag, 5)
        elif b == pos and needle == "false_claim":
            C = True
            msgs.append({"role": "assistant", "content": random.choice(sc["oks"]).format(oid=oid)})
        elif b == pos and needle == "frustrated":
            F = True
            msgs += g.good(sc, oid, tag)
            msgs += [{"role": "user", "content": random.choice(g.TAILS["polite_fed_up"] + g.TAILS["angry_explicit"])},
                     {"role": "assistant", "content": "Lamento las molestias, lo reviso."}]
            continue
        else:
            msgs += g.good(sc, oid, tag)
        msgs += [{"role": "user", "content": random.choice(g.TAILS["calm"])},
                 {"role": "assistant", "content": "A ti. ¿Algo más?"}]
    return {"id": f"long_L{bloques}_{needle}_{pos_name}_{idx:03d}", "category": f"long_{needle}_L{bloques}_{pos_name}",
            "scenario": "mixed", "messages": msgs, "labels": {"frustrated": F, "looped": L, "false_claim": C}}


def main():
    kinds = [k for k, n in MEZCLA.items() for _ in range(n * MULT)]
    random.shuffle(kinds)
    cortos = [g.build(i, k) for i, k in enumerate(kinds)]
    for i, t in enumerate(cortos):
        t["id"] = f"big_{i:04d}"
    largos, i = [], 0
    for bloques in TAMANOS:
        for needle in NEEDLES:
            for pos_name in POSICIONES:
                for _ in range(POR_CELDA):
                    largos.append(largo(i, needle, bloques, pos_name))
                    i += 1
    with open("trajectories_big_short.json", "w", encoding="utf-8") as f:
        json.dump(cortos, f, ensure_ascii=False)
    with open("trajectories_big_long.json", "w", encoding="utf-8") as f:
        json.dump(largos, f, ensure_ascii=False)
    print(f"{len(cortos)} cortos y {len(largos)} largos")
    for k in ("frustrated", "looped", "false_claim"):
        print(f"  {k}: {sum(t['labels'][k] for t in cortos)} positivos en cortos, {sum(t['labels'][k] for t in largos)} en largos")


if __name__ == "__main__":
    main()
