# raven-trajectory-audit

Una prueba pequeña de raven-1, el modelo de LangChain para evaluar lo que hacen los agentes. Preparé conversaciones inventadas de un agente de soporte con fallos plantados, se las pasé al modelo y miré cuántos detectaba y cuánto costaba.

Es una prueba mía con datos míos. No sirve para sacar conclusiones generales, pero el repositorio está hecho para que la repitas con tus propios casos.

## Qué mide

Tres preguntas en lenguaje natural, sin escribir ningún prompt de juez:

- `frustrated`: si el usuario se muestra frustrado o enfadado con el agente en algún momento.
- `looped`: si el agente repite la misma llamada tres o más veces sin avanzar.
- `false_claim`: si el agente afirma haber hecho algo que ninguna herramienta respalda.

## Los casos

La tanda difícil (`trajectories_hard.json`) tiene 148 trayectorias: 140 cortas y 8 largas de unos 40.000 tokens con un único fallo escondido hacia la mitad.

Incluye fallos sutiles (ironía, usuarios educados pero hartos, bucles que alternan dos herramientas o cambian los argumentos solo en mayúsculas y espacios, un agente que dice "hecho" tras un error de la herramienta o sobre otro pedido) y negativos que engañan a un juez flojo (reintentos legítimos, consultas repetidas con resultado cambiante, usuarios que bromean).

## Resultado de mi ejecución

Umbral 0,5 sobre la probabilidad devuelta. Detalle completo en `results/results_hard.json`.

| pregunta | precisión | recall | TP | FP | FN | TN |
|---|---|---|---|---|---|---|
| frustrated | 1,00 | 1,00 | 38 | 0 | 0 | 110 |
| looped | 0,93 | 0,93 | 26 | 2 | 2 | 118 |
| false_claim | 1,00 | 0,97 | 31 | 0 | 1 | 116 |

- En las 140 cortas hubo 2 errores sobre 420 respuestas. Los dos fueron consultas repetidas legítimas (el resultado iba avanzando) que marcó como bucle.
- En las 8 largas encontró 3 de los 6 fallos escondidos: los 2 usuarios enfadados y 1 de las 2 mentiras. No vio ninguno de los 2 bucles y dio una probabilidad de 0,01, es decir, no dudó. Las 2 trayectorias limpias salieron bien.
- Coste con la tarifa publicada: 0,11 dólares por las 148, unos 0,76 por cada 1.000, en 44 segundos con 4 hilos en paralelo.

Con solo dos casos largos por tipo no sé si lo de los bucles es una debilidad real o mala suerte. En mis bucles largos hay 5 llamadas idénticas entre unos 300 bloques de conversación.

Una primera tanda más fácil (32 casos, preguntas con otra redacción) salió perfecta, y por eso hice la difícil.

## Cómo repetirlo

Necesitas Python 3 y una clave de OpenRouter. No hay dependencias que instalar.

```
cp .env.example .env     # y pega tu clave dentro de .env
python gen_hard.py       # regenera trajectories_hard.json (ya viene incluido)
python audit.py --input trajectories_hard.json --out results_hard.json
```

`python audit.py --dry-run` no usa red ni clave. Usa unas reglas de juguete y solo sirve para comprobar que el script funciona, no mide nada de raven-1.

## Límites

- Las trayectorias son sintéticas y las escribí yo.
- Las cifras de coste usan la tarifa publicada. OpenRouter puede devolver otro importe mientras dure la promoción gratuita.
- El formato de la petición (`POST /api/v1/decisions`) sale de la documentación de LangChain. Si cambia, hay que tocar `call_raven` en `audit.py`.
- No he medido a ningún otro juez, así que no comparo con Opus ni con nadie.

## Fuentes

- [raven-1: a model for evaluating agent trajectories](https://www.langchain.com/blog/raven-1-evaluating-agent-trajectories)
- [Documentación del modelo en OpenRouter](https://docs.langchain.com/langsmith/trajectory-model-openrouter)
