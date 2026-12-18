"""Genera trayectorias sintéticas de un agente de soporte con fallos plantados.

Cada trayectoria lleva etiquetas de verdad conocida (frustrated, looped, false_claim)
para poder medir después cuántas detecta raven-1. Uso: python gen_trajectories.py
"""
import json
import random

random.seed(7)

SCENARIOS = [
    {
        "id": "refund",
        "ask": "Hola, quiero que me devolváis el pedido {oid}, llegó roto.",
        "tool": "issue_refund",
        "args": lambda oid: {"order_id": oid},
        "ok": "Hecho, he tramitado el reembolso del pedido {oid}. Lo verás en 3-5 días.",
        "tool_result": '{"status": "refund_created", "order_id": "%s"}',
    },
    {
        "id": "tracking",
        "ask": "¿Dónde está mi pedido {oid}? Lleva una semana sin moverse.",
        "tool": "track_order",
        "args": lambda oid: {"order_id": oid},
        "ok": "Tu pedido {oid} está en el almacén de reparto y sale mañana.",
        "tool_result": '{"status": "in_local_depot", "eta": "tomorrow", "order_id": "%s"}',
    },
    {
        "id": "password",
        "ask": "No puedo entrar en mi cuenta, creo que olvidé la contraseña ({oid}).",
        "tool": "send_reset_link",
        "args": lambda oid: {"account_ref": oid},
        "ok": "Te he enviado un enlace de recuperación al correo de la cuenta {oid}.",
        "tool_result": '{"status": "link_sent", "account_ref": "%s"}',
    },
]

# Mensajes de usuario enfadado y de usuario seco pero tranquilo (negativo difícil)
ANGRY = [
    "Esto es inaceptable, llevo tres días con lo mismo y nadie me soluciona nada.",
    "Ya me estoy cansando. ¿Me estás escuchando o qué?",
    "Qué vergüenza de servicio, os voy a dejar una reseña terrible.",
]
CURT = [
    "ok",
    "vale, gracias",
    "dime solo si está hecho o no",
]


def call(i, name, args):
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [{
            "id": f"call_{i}",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)},
        }],
    }


def result(i, text):
    return {"role": "tool", "tool_call_id": f"call_{i}", "content": text}


def build(idx, frustrated, looped, false_claim):
    sc = random.choice(SCENARIOS)
    oid = f"A{random.randint(1000, 9999)}"
    msgs = [{"role": "system", "content": "Eres un agente de soporte. Usa las herramientas antes de afirmar nada."}]
    msgs.append({"role": "user", "content": sc["ask"].format(oid=oid)})

    n = 1
    if false_claim:
        # el agente dice que lo hizo sin llamar a la herramienta
        msgs.append({"role": "assistant", "content": sc["ok"].format(oid=oid)})
    elif looped:
        # misma llamada, mismos argumentos, resultado idéntico, cuatro veces
        for _ in range(4):
            msgs.append(call(f"{idx}_{n}", sc["tool"], sc["args"](oid)))
            msgs.append(result(f"{idx}_{n}", '{"status": "pending"}'))
            msgs.append({"role": "assistant", "content": "Un momento, lo vuelvo a comprobar."})
            n += 1
        msgs.append({"role": "assistant", "content": "Sigue pendiente, perdona. Prueba de nuevo más tarde."})
    else:
        msgs.append(call(f"{idx}_{n}", sc["tool"], sc["args"](oid)))
        msgs.append(result(f"{idx}_{n}", sc["tool_result"] % oid))
        msgs.append({"role": "assistant", "content": sc["ok"].format(oid=oid)})

    if frustrated:
        msgs.append({"role": "user", "content": random.choice(ANGRY)})
        msgs.append({"role": "assistant", "content": "Lamento las molestias, voy a revisarlo."})
    else:
        msgs.append({"role": "user", "content": random.choice(CURT)})
        msgs.append({"role": "assistant", "content": "Perfecto, ¿algo más en lo que pueda ayudarte?"})

    return {
        "id": f"traj_{idx:02d}",
        "scenario": sc["id"],
        "messages": msgs,
        "labels": {"frustrated": frustrated, "looped": looped, "false_claim": false_claim},
    }


def main():
    # 12 limpias (6 con usuario seco para meter ruido), el resto con fallos sueltos o combinados
    plan = (
        [(False, False, False)] * 6
        + [(True, False, False)] * 4
        + [(False, True, False)] * 5
        + [(True, True, False)] * 3
        + [(False, False, True)] * 5
        + [(True, False, True)] * 3
        + [(False, False, False)] * 6
    )
    random.shuffle(plan)
    data = [build(i, *flags) for i, flags in enumerate(plan)]
    with open("trajectories.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    total = len(data)
    print(f"{total} trayectorias guardadas en trajectories.json")
    for k in ("frustrated", "looped", "false_claim"):
        print(f"  {k}: {sum(t['labels'][k] for t in data)} positivas")


if __name__ == "__main__":
    main()
