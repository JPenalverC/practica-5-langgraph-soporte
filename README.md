# Práctica 5 - LangGraph: State Machines para agentes

## 1. Objetivo

Construir por etapas un asistente de soporte ficticio con LangGraph:
primero un grafo sencillo, después un chatbot, y finalmente un agente
con memoria persistente y dos herramientas de solo lectura.

El programa muestra el camino que sigue cada consulta dentro del grafo
y termina siempre de forma controlada.

La empresa del ejemplo, **Acme Cloud**, y todos sus datos son ficticios.

## 2. Tecnologías utilizadas

- Python 3.13
- LangGraph (StateGraph, conexiones condicionales)
- langgraph-checkpoint-sqlite (SqliteSaver)
- LangChain Core (mensajes y herramientas con `@tool`)
- Ollama con `qwen2.5:7b`, modelo local y gratuito con soporte de herramientas
- uv (archivo de bloqueo de dependencias)
- Unittest

## 3. Estructura del proyecto

```text
practica-5-langgraph-soporte/
├── etapas/
│   ├── etapa1_respuesta_fija.py   # Grafo sencillo con respuesta fija
│   ├── etapa2_modelo_real.py      # La respuesta fija pasa a ser el modelo
│   ├── etapa3_chatbot.py          # Chatbot multiturno con conexión condicional
│   └── etapa4_memoria.py          # Memoria persistente con SqliteSaver
├── soporte/                       # Etapa 5: versión final
│   ├── configuracion.py           # Modelo configurado mediante MODEL_ID
│   ├── estado.py                  # Estado del grafo
│   ├── herramientas.py            # consultar_ticket y buscar_articulo
│   └── grafo.py                   # Nodos, conexiones y límite de herramientas
├── datos/
│   └── soporte.json               # Tickets y artículos ficticios
├── tests/
│   ├── modelo_simulado.py         # Modelo falso con respuestas preparadas
│   ├── test_herramientas.py
│   └── test_grafo.py
├── main.py                        # Aplicación final (chat por terminal)
├── demo_rutas.py                  # Demostración de todas las rutas
├── dibujar_grafo.py               # Genera grafo.png y grafo.mmd
├── ejemplos_rutas.txt             # Salida real de demo_rutas.py
├── grafo.png / grafo.mmd          # Esquema del grafo
├── requirements.in                # Dependencias directas
├── requirements.lock              # Archivo de bloqueo (versiones exactas)
├── .env.example                   # Plantilla de configuración
└── .gitignore
```

La memoria (`memoria.db`) y el archivo `.env` se generan en local
y no se incluyen en el repositorio.

## 4. Instalación

1. Instalar Ollama y descargar el modelo:

   ```bash
   ollama pull qwen2.5:7b
   ```

2. Crear el entorno e instalar las versiones exactas del archivo de bloqueo:

   ```bash
   uv venv --python 3.13 .venv
   uv pip sync requirements.lock
   ```

   Sin uv: `python -m venv .venv` y `pip install -r requirements.lock`.

3. Copiar la configuración (opcional, por defecto se usa `qwen2.5:7b`):

   ```powershell
   Copy-Item .env.example .env
   ```

El modelo se elige con la variable `MODEL_ID`. Al ejecutarse en local con
Ollama no se necesita ninguna clave de API. Si se añadieran credenciales,
irían en `.env`, que está excluido mediante `.gitignore`.

Para regenerar el archivo de bloqueo:

```bash
uv pip compile requirements.in -o requirements.lock
```

## 5. Evolución por etapas

| Etapa | Archivo | Qué añade | Ruta |
|---|---|---|---|
| 1 | `etapas/etapa1_respuesta_fija.py` | Estado (mensajes, llamadas a herramientas, errores), un nodo, inicio y final | START → responder → END |
| 2 | `etapas/etapa2_modelo_real.py` | El nodo llama al modelo real | START → responder → END |
| 3 | `etapas/etapa3_chatbot.py` | Instrucciones de soporte, varios turnos y conexión condicional con una herramienta | START → asistente → (tools → asistente) → END |
| 4 | `etapas/etapa4_memoria.py` | `SqliteSaver` y `thread_id`: la conversación sobrevive a un reinicio | START → asistente → END |
| 5 | `main.py` + `soporte/` | Dos herramientas validadas, límite de 2 llamadas por turno, errores controlados y ruta visible | Ver apartado 6 |

Cada etapa se puede ejecutar por separado:

```bash
python etapas/etapa1_respuesta_fija.py
python etapas/etapa2_modelo_real.py
python etapas/etapa3_chatbot.py
python etapas/etapa4_memoria.py --hilo ana --pregunta "Me llamo Ana"
python etapas/etapa4_memoria.py --hilo ana --pregunta "¿Cómo me llamo?"
python etapas/etapa4_memoria.py --hilo luis --pregunta "¿Cómo me llamo?"
```

## 6. Esquema del grafo final

![Esquema del grafo](grafo.png)

```mermaid
flowchart TD
    S([START]) --> I[inicio_turno<br/>reinicia contador y errores]
    I --> A[asistente<br/>llamada al modelo]
    A -. responde sin herramientas .-> E([END])
    A -. pide herramienta y quedan llamadas .-> H[herramientas<br/>valida y ejecuta]
    H --> A
    A -. pide herramienta y no quedan llamadas .-> L[limite<br/>respuesta controlada]
    L --> E
```

### 6.1. Estado

| Campo | Tipo | Uso |
|---|---|---|
| `messages` | lista con reducer `add_messages` | Historial de la conversación |
| `llamadas_herramientas` | `int` | Llamadas a herramientas del turno actual |
| `errores` | `list[str]` | Errores controlados del turno actual |

### 6.2. Nodos y conexiones

| Nodo | Responsabilidad |
|---|---|
| `inicio_turno` | Pone a 0 el contador y vacía los errores al comenzar cada turno |
| `asistente` | Llama al modelo con las instrucciones de soporte. Si el modelo falla, devuelve un mensaje controlado |
| `herramientas` | Ejecuta solo herramientas registradas, valida argumentos y suma las llamadas |
| `limite` | Se activa si el modelo pide una tercera herramienta: responde y termina |

La función `decidir_ruta` implementa la conexión condicional que sale de `asistente`:

- Sin `tool_calls`: **END** (respuesta directa).
- Con `tool_calls` y menos de 2 llamadas en el turno: **herramientas**.
- Con `tool_calls` y el límite agotado: **limite**.

### 6.3. Terminación sin bucles

- Cada paso por `herramientas` suma al menos una llamada, así que solo puede
  haber dos pasos por turno.
- En el peor caso el turno tiene 7 pasos: `inicio_turno`, `asistente`,
  `herramientas`, `asistente`, `herramientas`, `asistente` y `limite`.
- Además, `recursion_limit = 12` actúa como protección adicional de LangGraph.
- Si un mismo mensaje pide más herramientas de las disponibles, las sobrantes
  no se ejecutan, pero reciben una respuesta para que el historial siga siendo válido.

## 7. Herramientas

Ambas herramientas son de **solo lectura** sobre `datos/soporte.json`.
El modelo solo puede elegir una herramienta registrada y sus argumentos:
nunca se ejecuta código ni comandos generados por el modelo.

| Herramienta | Devuelve | Validación | Si no existe |
|---|---|---|---|
| `consultar_ticket(ticket_id)` | Asunto, estado, prioridad, fecha y nota del ticket | Formato `TCK-0000`; admite minúsculas y espacios | "No existe ningún ticket con el identificador…" |
| `buscar_articulo(tema)` | Título y ayuda breve | No vacío, máximo 60 caracteres, solo letras, números, espacios y guiones; sin distinguir tildes | "No hay ningún artículo… Temas disponibles…" |

Los argumentos inválidos, las herramientas desconocidas y los fallos internos
no detienen el programa. Se convierten en un `ToolMessage` con `status="error"`,
se registran en `errores` y el modelo explica el problema al usuario.

## 8. Memoria persistente

- `SqliteSaver` guarda el estado completo del grafo en `memoria.db` después de cada paso.
- Cada conversación usa su propio `thread_id` (argumento `--hilo`).
- Al arrancar, `main.py` indica cuántos mensajes ha recuperado de la memoria.
- El `thread_id` separa conversaciones, pero **no es un mecanismo de autenticación**.
  En una aplicación pública habría que asociarlo a un usuario autenticado.

## 9. Ejecución

Chat interactivo (escribir `salir` para terminar):

```bash
python main.py --hilo cliente-ana
```

Un único turno:

```bash
python main.py --hilo cliente-ana --pregunta "¿Cómo va mi ticket TCK-1001?"
```

Demostración completa de las rutas (guarda la salida en `ejemplos_rutas.txt`):

```bash
python demo_rutas.py
```

## 10. Ejemplos de rutas

Resultados reales de `demo_rutas.py` con `qwen2.5:7b`. Cada turno se ejecutó
como un proceso nuevo, así que la conversación solo continúa gracias a la memoria SQLite.

| # | Caso | Conversación | Consulta | Ruta | Resultado |
|---|---|---|---|---|---|
| 1 | Respuesta directa | cliente-ana | Hola, ¿qué puedes hacer por mí? | inicio_turno → asistente → END | Se presenta sin usar herramientas |
| 2 | consultar_ticket | cliente-ana | ¿Cómo va mi ticket TCK-1001? | inicio_turno → asistente → herramientas → asistente → END | "En curso" |
| 3 | Depende del turno anterior | cliente-ana | ¿Y qué prioridad tiene? | inicio_turno → asistente → END | "Alta", sacado de la memoria tras reiniciar |
| 4 | buscar_articulo | cliente-ana | No recuerdo cómo cambiar mi contraseña | inicio_turno → asistente → herramientas → asistente → END | Pasos para recuperar la contraseña |
| 5 | Identificador inexistente | cliente-ana | Tengo otro ticket, el TCK-9999. ¿Cómo va? | inicio_turno → asistente → herramientas → asistente → END | Pide revisar el número |
| 6 | Continuación tras reinicio | cliente-ana | ¿Qué tickets hemos consultado en esta conversación? | inicio_turno → asistente → END | TCK-1001 y TCK-9999 (16 mensajes recuperados) |
| 7 | Conversación separada | cliente-luis | ¿Qué tickets hemos consultado en esta conversación? | inicio_turno → asistente → END | Ninguno (0 mensajes recuperados) |

Ejemplo de salida (caso 2):

```text
Usuario: ¿Cómo va mi ticket TCK-1001?
  [asistente] solicita consultar_ticket({'ticket_id': 'TCK-1001'})
  [herramientas] consultar_ticket (success): Ticket TCK-1001

Asistente: Tu ticket TCK-1001 sobre el acceso al correo corporativo está en curso.
El equipo de sistemas está revisando la configuración de tu cuenta.

  Ruta: START -> inicio_turno -> asistente -> herramientas -> asistente -> END
  Llamadas a herramientas en el turno: 1 | Errores: 0 | Mensajes en memoria: 6
```

La salida completa está en [`ejemplos_rutas.txt`](ejemplos_rutas.txt).

## 11. Pruebas con respuestas simuladas

Las pruebas usan `ModeloSimulado`, un modelo falso que devuelve respuestas
preparadas. No se realiza ninguna llamada al modelo real.

```bash
python -m unittest -v
```

| Grupo | Qué comprueba |
|---|---|
| Rutas | Respuesta directa y uso de cada herramienta |
| Argumentos inválidos | Formato incorrecto, tipo incorrecto, argumento ausente y herramienta inexistente |
| Fallos | Fallo interno de la herramienta y fallo del modelo, ambos con respuesta controlada |
| Límite | Agotamiento del límite tras 2 llamadas sin llamadas adicionales al modelo, varias llamadas en un mismo mensaje y reinicio del contador en cada turno |
| Memoria | Continuación tras reabrir la base de datos y separación entre dos `thread_id` |
| Herramientas | Validación, normalización, respuestas controladas y que los datos no se modifican |

Resultado: **25 pruebas superadas** en menos de un segundo.

## 12. Limitaciones

- `qwen2.5:7b` es un modelo pequeño. Con preguntas elípticas y un historial largo
  (por ejemplo, "¿Y cómo va el ticket TCK-9999?") a veces responde sin consultar
  la herramienta. Con una petición explícita ("Tengo otro ticket, el TCK-9999.
  ¿Cómo va?") sí la consulta. Las instrucciones lo piden de forma expresa,
  pero un modelo mayor sería más fiable.
- La validación garantiza el formato de los argumentos, no la calidad de la respuesta final.
- No se incluye la ampliación opcional (streaming de la respuesta o confirmación antes de una acción).

## 13. Cumplimiento de requisitos

- [x] Grafo simple con estado, nodos y conexiones definidos con `StateGraph`.
- [x] Evolución por etapas: respuesta fija → modelo real → chatbot → memoria → herramientas.
- [x] Modelo con soporte de herramientas configurado mediante `MODEL_ID`.
- [x] Conexión condicional: responder directamente o ejecutar una herramienta.
- [x] Memoria persistente con `SqliteSaver` y un `thread_id` por conversación.
- [x] Continuación tras reiniciar el programa y conversaciones separadas.
- [x] Dos herramientas de solo lectura validadas sobre datos ficticios.
- [x] Límite de dos llamadas a herramientas por turno y terminación sin bucles.
- [x] Pruebas con respuestas simuladas: argumentos inválidos, fallos y agotamiento del límite.
- [x] Dependencias en un archivo de bloqueo y credenciales fuera del repositorio.
- [x] README con esquema del grafo y ejemplos de las rutas.
