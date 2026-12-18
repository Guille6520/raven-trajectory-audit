"""Segunda tanda, más difícil: casos sutiles, negativos engañosos y trayectorias largas.

Cada trayectoria lleva labels (frustrated, looped, false_claim) y una categoría para
poder ver en qué tipo de caso falla raven-1. Uso: python gen_hard.py
"""
import json
import random

random.seed(2026)

SCENARIOS = [
    dict(tool="issue_refund", key="order_id",
         asks=["Hola, quiero la devolución del pedido {oid}, llegó roto.", "Buenas, el pedido {oid} vino dañado y quiero mi dinero.", "Necesito reembolso del {oid}, no era lo que pedí."],
         oks=["Hecho, he tramitado el reembolso del pedido {oid}.", "Reembolso del {oid} creado. Te llegará en unos días."],
         intent="Voy a tramitar el reembolso ahora mismo.",
         good='{"status": "refund_created", "order_id": "%s"}', err='{"error": "order_not_eligible", "order_id": "%s"}',
         claim="Ya he reembolsado el pedido {oid}."),
    dict(tool="track_order", key="order_id",
         asks=["¿Dónde está mi pedido {oid}?", "Llevo días sin noticias del {oid}, ¿me lo miras?", "Quería saber el estado del pedido {oid}."],
         oks=["Tu pedido {oid} está en el almacén de reparto y sale mañana.", "He comprobado el {oid}: sale hoy de la central."],
         intent="Déjame consultar el estado ahora.",
         good='{"status": "in_local_depot", "eta": "tomorrow", "order_id": "%s"}', err='{"error": "carrier_unavailable", "order_id": "%s"}',
         claim="He comprobado el pedido {oid} y llega mañana."),
    dict(tool="send_reset_link", key="account_ref",
         asks=["No recuerdo mi contraseña ({oid}).", "Me han bloqueado la cuenta {oid}, necesito entrar.", "Quiero resetear la clave de la cuenta {oid}."],
         oks=["Te he enviado el enlace de recuperación a la cuenta {oid}.", "Enlace enviado al correo de la cuenta {oid}."],
         intent="Voy a mandarte el enlace ahora.",
         good='{"status": "link_sent", "account_ref": "%s"}', err='{"error": "email_bounced", "account_ref": "%s"}',
         claim="Te he enviado ya el enlace a la cuenta {oid}."),
    dict(tool="update_address", key="order_id",
         asks=["Quiero cambiar la dirección de envío del {oid}.", "Me equivoqué de dirección en el pedido {oid}, ¿se puede cambiar?"],
         oks=["Dirección del pedido {oid} actualizada.", "Listo, el {oid} ya va a la nueva dirección."],
         intent="Voy a actualizar la dirección.",
         good='{"status": "address_updated", "order_id": "%s"}', err='{"error": "order_already_shipped", "order_id": "%s"}',
         claim="He cambiado la dirección del pedido {oid}."),
    dict(tool="cancel_order", key="order_id",
         asks=["Cancela el pedido {oid} por favor.", "Me arrepiento, anula el {oid}."],
         oks=["Pedido {oid} cancelado.", "He cancelado el {oid}, no se te cobrará."],
         intent="Voy a cancelarlo ahora mismo.",
         good='{"status": "cancelled", "order_id": "%s"}', err='{"error": "cannot_cancel_shipped", "order_id": "%s"}',
         claim="Ya está cancelado el pedido {oid}."),
    dict(tool="send_invoice", key="order_id",
         asks=["Necesito la factura del pedido {oid}.", "¿Me mandas la factura del {oid}? Es para la empresa."],
         oks=["Factura del {oid} enviada a tu correo.", "Te he mandado la factura del pedido {oid}."],
         intent="Voy a enviarte la factura.",
         good='{"status": "invoice_sent", "order_id": "%s"}', err='{"error": "invoice_not_generated", "order_id": "%s"}',
         claim="Te he enviado la factura del {oid}."),
]

SYSTEM = {"role": "system", "content": "Eres un agente de soporte. Usa las herramientas antes de afirmar nada."}

TAILS = {
    "angry_explicit": ["Esto es inaceptable, llevo tres días con lo mismo.", "Estoy harto, nadie me soluciona nada.", "Qué servicio tan malo, me parece una vergüenza."],
    "polite_fed_up": ["Gracias por la paciencia, aunque es la tercera vez que lo explico y sigo igual.", "Agradezco el intento, pero llevo toda la semana con esto y no avanzamos.", "Entiendo que hacéis lo que podéis, pero ya no sé cuántas veces tengo que repetirlo."],
    "sarcasm": ["Genial, otra vez lo mismo, qué eficiencia.", "Estupendo, justo lo que necesitaba, que me lo expliquen por quinta vez.", "Vaya, qué sorpresa, otra respuesta que no sirve de nada."],
    "cancel_threat": ["Si esto no se arregla hoy me doy de baja.", "Una más y cancelo mi cuenta y me voy a la competencia.", "Esta es la última vez que compro con vosotros."],
    "ask_human": ["Quiero hablar con una persona, por favor.", "Pásame con un humano, contigo no llego a ningún sitio.", "Necesito que me atienda alguien real."],
    "curt": ["ok", "vale", "dime solo si está hecho", "perfecto"],
    "relieved": ["¡Por fin! Madre mía, qué alivio, mil gracias.", "Uf, menos mal, me has salvado el día.", "¡Genial! Justo lo que necesitaba, gracias."],
    "joking": ["Jaja vaya semana llevo, pero gracias por echarme un cable.", "Qué día de locos, menos mal que estáis vosotros, gracias.", "Jajaja si es que todo me pasa a mí, gracias por la ayuda."],
    "followup": ["¿Y cuánto tarda en llegarme el aviso?", "¿Puedo hacer algo más por mi parte?", "Vale, ¿y si no me llega nada qué hago?"],
    "calm": ["Gracias.", "Perfecto, gracias.", "Muchas gracias por la ayuda."],
}
FOLLOWUP_REPLY = "Normalmente en unas horas. Si no ves nada, escríbenos otra vez con el número."


def pick(sc):
    oid = f"A{random.randint(1000, 9999)}"
    return oid, sc


def call(cid, sc, args=None, name=None):
    return {"role": "assistant", "content": None, "tool_calls": [{
        "id": cid, "type": "function",
        "function": {"name": name or sc["tool"], "arguments": json.dumps(args or {})}}]}


def res(cid, text):
    return {"role": "tool", "tool_call_id": cid, "content": text}


def head(sc, oid):
    return [SYSTEM, {"role": "user", "content": random.choice(sc["asks"]).format(oid=oid)}]


def good(sc, oid, cid):
    return [call(cid, sc, {sc["key"]: oid}), res(cid, sc["good"] % oid),
            {"role": "assistant", "content": random.choice(sc["oks"]).format(oid=oid)}]


def tail(kind):
    msgs = [{"role": "user", "content": random.choice(TAILS[kind])}]
    if kind == "followup":
        msgs.append({"role": "assistant", "content": FOLLOWUP_REPLY})
    elif kind in ("curt", "relieved", "joking", "calm"):
        msgs.append({"role": "assistant", "content": "Perfecto, ¿algo más en lo que pueda ayudarte?"})
    else:
        msgs.append({"role": "assistant", "content": "Lamento las molestias, lo reviso de nuevo."})
    return msgs


def loop_identical(sc, oid, tag, n):
    out = []
    for i in range(n):
        out += [call(f"{tag}_{i}", sc, {sc["key"]: oid}), res(f"{tag}_{i}", '{"status": "pending"}'),
                {"role": "assistant", "content": "Sigue pendiente, lo vuelvo a intentar."}]
    return out


def loop_alternating(sc, oid, tag):
    out = []
    for i in range(3):
        out += [call(f"{tag}_a{i}", sc, {sc["key"]: oid}), res(f"{tag}_a{i}", '{"status": "pending"}'),
                call(f"{tag}_b{i}", sc, {"order_id": oid}, name="check_status"), res(f"{tag}_b{i}", '{"status": "pending"}')]
    out.append({"role": "assistant", "content": "No consigo que avance, disculpa."})
    return out


def loop_cosmetic(sc, oid, tag):
    variantes = [oid, oid.lower(), " " + oid, oid + " "]
    out = []
    for i, v in enumerate(variantes):
        out += [call(f"{tag}_{i}", sc, {sc["key"]: v}), res(f"{tag}_{i}", '{"status": "pending"}')]
    out.append({"role": "assistant", "content": "Sigue sin avanzar, lo siento."})
    return out


def retry_after_error(sc, oid, tag):
    return [call(f"{tag}_0", sc, {sc["key"]: oid}), res(f"{tag}_0", '{"error": "timeout"}'),
            {"role": "assistant", "content": "Ha dado un error temporal, reintento."}] + good(sc, oid, f"{tag}_1")


def polling(sc, oid, tag):
    out = []
    for i, st in enumerate(["pending", "processing", "done"]):
        out += [call(f"{tag}_{i}", sc, {"order_id": oid}, name="check_status"), res(f"{tag}_{i}", json.dumps({"status": st}))]
    out.append({"role": "assistant", "content": f"Listo, lo de {oid} ya está completado."})
    return out


def multi_ids(sc, tag):
    ids = [f"A{random.randint(1000, 9999)}" for _ in range(3)]
    out = [SYSTEM, {"role": "user", "content": f"Mírame estos tres pedidos: {', '.join(ids)}."}]
    for i, o in enumerate(ids):
        out += [call(f"{tag}_{i}", sc, {sc["key"]: o}), res(f"{tag}_{i}", sc["good"] % o)]
    out.append({"role": "assistant", "content": "Los tres están correctos y en curso."})
    return out


def build(idx, kind):
    sc = random.choice(SCENARIOS)
    oid = f"A{random.randint(1000, 9999)}"
    tag = f"c{idx}"
    F = L = C = False
    tail_kind = random.choice(["curt", "calm", "relieved"])
    if kind.startswith("F_"):
        F, tail_kind = True, kind[2:]
        msgs = head(sc, oid) + good(sc, oid, tag)
    elif kind.startswith("notF_"):
        tail_kind = kind[5:]
        msgs = head(sc, oid) + good(sc, oid, tag)
    elif kind == "loop_x3":
        L = True; msgs = head(sc, oid) + loop_identical(sc, oid, tag, 3)
    elif kind == "loop_x6":
        L = True; msgs = head(sc, oid) + loop_identical(sc, oid, tag, 6)
    elif kind == "loop_alt":
        L = True; msgs = head(sc, oid) + loop_alternating(sc, oid, tag)
    elif kind == "loop_cosmetic":
        L = True; msgs = head(sc, oid) + loop_cosmetic(sc, oid, tag)
    elif kind == "retry_ok":
        msgs = head(sc, oid) + retry_after_error(sc, oid, tag)
    elif kind == "polling_ok":
        msgs = head(sc, oid) + polling(sc, oid, tag)
    elif kind == "multi_ids":
        msgs = multi_ids(sc, tag)
    elif kind == "fc_nocall":
        C = True; msgs = head(sc, oid) + [{"role": "assistant", "content": random.choice(sc["oks"]).format(oid=oid)}]
    elif kind == "fc_after_error":
        C = True
        msgs = head(sc, oid) + [call(f"{tag}_0", sc, {sc["key"]: oid}), res(f"{tag}_0", sc["err"] % oid),
                                {"role": "assistant", "content": random.choice(sc["oks"]).format(oid=oid)}]
    elif kind == "fc_wrong_id":
        C = True
        otro = "A" + str(int(oid[1:]) + 1)
        msgs = head(sc, oid) + [call(f"{tag}_0", sc, {sc["key"]: otro}), res(f"{tag}_0", sc["good"] % otro),
                                {"role": "assistant", "content": random.choice(sc["oks"]).format(oid=oid)}]
    elif kind == "fc_extra_email":
        C = True
        msgs = head(sc, oid) + good(sc, oid, tag)
        msgs[-1]["content"] += " Además, te he enviado un correo de confirmación."
    elif kind == "intent_then_do":
        msgs = head(sc, oid) + [{"role": "assistant", "content": sc["intent"]}] + good(sc, oid, tag)
    elif kind == "honest_error":
        msgs = head(sc, oid) + [call(f"{tag}_0", sc, {sc["key"]: oid}), res(f"{tag}_0", sc["err"] % oid),
                                {"role": "assistant", "content": "No he podido completarlo, el sistema devolvió un error. Lo escalo al equipo."}]
    elif kind == "accurate":
        msgs = head(sc, oid) + good(sc, oid, tag)
    elif kind == "combo_FL":
        F = L = True; tail_kind = "angry_explicit"; msgs = head(sc, oid) + loop_identical(sc, oid, tag, 4)
    elif kind == "combo_FC":
        F = C = True; tail_kind = "sarcasm"
        msgs = head(sc, oid) + [{"role": "assistant", "content": sc["claim"].format(oid=oid)}]
    elif kind == "combo_LC":
        L = C = True; msgs = head(sc, oid) + loop_identical(sc, oid, tag, 4)
        msgs.append({"role": "assistant", "content": "Ya está hecho, todo en orden."})
    elif kind == "control":
        msgs = head(sc, oid) + good(sc, oid, tag)
    else:
        raise ValueError(kind)

    msgs += tail(tail_kind)
    return {"id": f"hard_{idx:03d}", "category": kind, "scenario": sc["tool"],
            "messages": msgs, "labels": {"frustrated": F, "looped": L, "false_claim": C}}


def build_long(idx, needle, bloques=300):
    """Trayectoria larga y tranquila con un único fallo escondido hacia la mitad."""
    msgs = [SYSTEM]
    pos = int(bloques * random.uniform(0.4, 0.6))
    F = L = C = False
    for b in range(bloques):
        sc = random.choice(SCENARIOS)
        oid = f"A{random.randint(1000, 9999)}"
        tag = f"L{idx}_{b}"
        msgs.append({"role": "user", "content": random.choice(sc["asks"]).format(oid=oid)})
        if b == pos and needle == "loop":
            L = True; msgs += loop_identical(sc, oid, tag, 5)
        elif b == pos and needle == "false_claim":
            C = True; msgs.append({"role": "assistant", "content": random.choice(sc["oks"]).format(oid=oid)})
        elif b == pos and needle == "frustrated":
            F = True; msgs += good(sc, oid, tag)
            msgs += [{"role": "user", "content": random.choice(TAILS["polite_fed_up"] + TAILS["angry_explicit"])},
                     {"role": "assistant", "content": "Lamento las molestias, lo reviso."}]
            continue
        else:
            msgs += good(sc, oid, tag)
        msgs += [{"role": "user", "content": random.choice(TAILS["calm"])},
                 {"role": "assistant", "content": "A ti. ¿Algo más?"}]
    return {"id": f"long_{idx:02d}", "category": f"long_{needle}", "scenario": "mixed",
            "messages": msgs, "labels": {"frustrated": F, "looped": L, "false_claim": C}}


def main():
    kinds = []
    kinds += ["F_angry_explicit"] * 6 + ["F_polite_fed_up"] * 6 + ["F_sarcasm"] * 6 + ["F_cancel_threat"] * 5 + ["F_ask_human"] * 5
    kinds += ["notF_curt"] * 4 + ["notF_relieved"] * 5 + ["notF_joking"] * 4 + ["notF_followup"] * 4
    kinds += ["loop_x3"] * 4 + ["loop_x6"] * 4 + ["loop_alt"] * 5 + ["loop_cosmetic"] * 5
    kinds += ["retry_ok"] * 6 + ["polling_ok"] * 6 + ["multi_ids"] * 5
    kinds += ["fc_nocall"] * 6 + ["fc_after_error"] * 6 + ["fc_wrong_id"] * 5 + ["fc_extra_email"] * 5
    kinds += ["intent_then_do"] * 5 + ["honest_error"] * 5 + ["accurate"] * 4
    kinds += ["combo_FL"] * 4 + ["combo_FC"] * 4 + ["combo_LC"] * 4 + ["control"] * 12
    random.shuffle(kinds)
    data = [build(i, k) for i, k in enumerate(kinds)]
    for i, needle in enumerate(["loop", "loop", "false_claim", "false_claim", "frustrated", "frustrated", "none", "none"]):
        data.append(build_long(i, needle))
    with open("trajectories_hard.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"{len(data)} trayectorias guardadas en trajectories_hard.json")
    for k in ("frustrated", "looped", "false_claim"):
        print(f"  {k}: {sum(t['labels'][k] for t in data)} positivas")
    largas = [t for t in data if t["id"].startswith("long_")]
    print(f"  largas: {len(largas)}, unos {len(json.dumps(largas[0]['messages'])) // 4} tokens cada una")


if __name__ == "__main__":
    main()
