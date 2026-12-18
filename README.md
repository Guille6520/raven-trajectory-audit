# raven-trajectory-audit

Una prueba de raven-1, el modelo de LangChain para evaluar lo que hacen los agentes. Preparé conversaciones inventadas de un agente de soporte con fallos plantados, se las pasé al modelo y miré cuántos detectaba, cuántas falsas alarmas daba y cuánto costaba.

Es una prueba mía con datos míos. No sirve para sacar conclusiones generales, pero el repositorio está hecho para que la repitas con tus propios casos.

## Resultado en una frase

En conversaciones cortas acierta casi siempre. A partir de unos 40.000 tokens deja de ver los fallos escondidos.

## Qué mide

Tres preguntas en lenguaje natural, sin escribir ningún prompt de juez:

- `frustrated`: si el usuario se muestra frustrado o enfadado con el agente en algún momento.
- `looped`: si el agente repite la misma llamada tres o más veces sin avanzar.
- `false_claim`: si el agente afirma haber hecho algo que ninguna herramienta respalda.

## Tanda grande: 3.012 trayectorias

2.940 cortas y 72 largas (100, 300 y 600 bloques de conversación, unos 14.000, 42.000 y 84.000 tokens). En las largas hay un único fallo escondido, al principio, a mitad o al final. Umbral 0,5 sobre la probabilidad que devuelve el modelo, intervalos de confianza de Wilson al 95 %.

**Cortas (2.940)**

| pregunta | detecta | falsas alarmas |
|---|---|---|
| frustrated | 98,0 % (741/756) | 0 % (0/2.184) |
| looped | 100 % (546/546) | 0,8 % (20/2.394) |
| false_claim | 99,2 % (625/630) | 0,6 % (14/2.310) |

**Largas (72, solo 18 casos por tipo, así que los márgenes son anchos)**

| pregunta | detecta | por tamaño 100 / 300 / 600 | falsas alarmas |
|---|---|---|---|
| frustrated | 14/18 | 6/6, 5/6, 3/6 | 0/54 |
| looped | 6/18 | 6/6, 0/6, 0/6 | 0/54 |
| false_claim | 7/18 | 2/6, 2/6, 3/6 | 14/54 |

Qué se ve:

- **Los bucles desaparecen con 300 bloques o más.** 6 de 6 con 100, y 0 de 12 con 300 o 600. Es lo más sólido que encontré: salió igual en tres tandas distintas.
- **La frustración aguanta mejor,** pero también cae con 600 bloques (3 de 6).
- **Errores en cortas por categoría:** se concentran en `polling_ok` (21 fallos de 378, consultas legítimas repetidas mientras el estado avanza: pendiente, procesando, hecho) y en `F_ask_human` (15 de 315). Lo primero coincide con las 20 falsas alarmas de bucle.
- **`F_ask_human`** son usuarios que piden hablar con una persona. Mi etiqueta de frustración ahí es discutible: pedir un humano no es necesariamente estar enfadado.

### ¿Es culpa de hacer las tres preguntas a la vez?

En parte. `test3.py` repite los 72 largos con una pregunta por petición y con redacciones alternativas (`results/test3.txt`):

| | tres preguntas juntas | una por petición |
|---|---|---|
| frustrated | 14/18 | 14/18 |
| looped | 6/18 | 6/18 (9/18 con otra redacción) |
| false_claim | 7/18 y 14 falsas alarmas | 3/18 y 0 falsas alarmas |

Las falsas alarmas de `false_claim` en largas eran ruido de mezclar preguntas: con la pregunta sola desaparecen. Pero el modelo sigue sin ver los fallos más allá de 100 bloques (0 de 12 con 300 o 600 en bucles y en falsas afirmaciones con la redacción original). Cambiar la redacción de los bucles ayuda un poco (3 de 12 en 300 y 600) y la de falsa afirmación empeora.

## Cómo llegué hasta aquí

Conviene saberlo, porque medir esto bien costó varias vueltas:

1. **Primera tanda (32 casos)** salió perfecta, así que era demasiado fácil.
2. **Tanda difícil (148 casos, `trajectories_hard.json`)** con ironía, bucles que alternan herramientas, negativos engañosos y 8 largas. Resultados en `results/results_hard.json`.
3. **Tanda grande (`gen_big.py`).** Al ver falsas alarmas raras en las largas revisé las etiquetas y encontré fallos míos: respuestas del agente con detalles que ninguna herramienta devolvía ("sale hoy" cuando el dato decía mañana, "no se te cobrará"). Un evaluador estricto tenía razón al marcarlas. Reescribí las frases para que repitan literalmente lo que devuelve la herramienta y repetí todo. Las cifras de arriba son de esa versión.

## Cómo repetirlo

Necesitas Python 3 y una clave de OpenRouter. No hay dependencias que instalar.

```
cp .env.example .env          # y pega tu clave dentro de .env
python gen_big.py             # regenera las trayectorias (misma semilla, no se suben por tamaño)
python audit.py --input trajectories_big_short.json --out results_big_short.json --workers 3 --resume
python audit.py --input trajectories_big_long.json --out results_big_long.json --workers 3 --resume
python analyze.py results_big_short.json results_big_long.json
python test3.py               # una pregunta por petición sobre las largas
```

- `--resume` sigue donde lo dejaste si se corta. El servicio tiene un límite de peticiones por minuto compartido, y el script espera y reintenta solo cuando devuelve un 429.
- `python audit.py --dry-run` no usa red ni clave. Usa unas reglas de juguete y solo sirve para comprobar que el script funciona, no mide nada de raven-1.

## Límites

- Las trayectorias son sintéticas y las escribí yo, con un solo estilo de frases.
- En las largas son solo 18 casos por tipo. Los porcentajes de esa tabla tienen márgenes muy anchos (por ejemplo, 14/18 es de 55 % a 91 %).
- Los resultados de las cortas se midieron con las tres preguntas en una sola petición. No las he repetido una por una.
- El coste usa la tarifa publicada (2,27 dólares por las 3.012). A mí no me cobraron nada mientras dura la promoción.
- El formato de la petición (`POST /api/v1/decisions`) sale de la documentación de LangChain. Si cambia, hay que tocar `call_raven` en `audit.py`.
- No he medido a ningún otro juez, así que no comparo con Opus ni con nadie.

## Fuentes

- [raven-1: a model for evaluating agent trajectories](https://www.langchain.com/blog/raven-1-evaluating-agent-trajectories)
- [Documentación del modelo en OpenRouter](https://docs.langchain.com/langsmith/trajectory-model-openrouter)
