# Pre-entrega 5 — Agente con LangGraph y memoria SQLite

Proyecto educativo **básico**: un agente consulta pedidos ficticios, decide qué herramienta usar y recuerda preguntas anteriores mediante `thread_id`.

## Archivos

- `main.py`: modelo, `StateGraph(MessagesState)`, `ToolNode`, `tools_condition`, memoria y traza.
- `tools.py`: dos herramientas `@tool` que trabajan con pedidos inventados.
- `.env.example`: configuración sin exponer la API key.
- `requirements.txt`: dependencias.
- `traza_ejemplo.json`: **ejemplo ilustrativo** del formato esperado. La traza verdadera se genera en `traza.json` cuando se ejecuta `--demo`.

## Instalación (Windows + Git Bash)

Necesitás Python **3.12 o superior**, una clave de la API de OpenAI y créditos disponibles.

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Copiar `.env.example` a `.env` y poner la clave **real** en `OPENAI_API_KEY`.

## Ejecutar

```bash
python main.py --demo
```

Esto hace dos preguntas con el **mismo** `thread_id`:

1. «¿Cuántos pedidos tuvo el cliente 102 y cuál fue el total?»
2. «¿Y cuál fue el último pedido?»

La primera pregunta requiere consultar IDs con `buscar_pedidos` y sumarlos con `calcular_total`: esperamos **al menos dos llamadas a herramientas**, pero el LLM decide qué herramientas invocar; se debe verificar la traza obtenida. El programa muestra cuántas llamadas realizó realmente.

La segunda pregunta demuestra el uso del contexto anterior. Se guarda una traza de mensajes y llamadas a herramientas en `traza.json`. **No es una traza del pensamiento privado del modelo.**

También podés hacer preguntas individuales:

```bash
python main.py "¿Cuántos pedidos tuvo el cliente 102 y cuál fue el total?" --thread-id cliente-102
python main.py "¿Y cuál fue el último?" --thread-id cliente-102
```

Aunque sean ejecuciones separadas, SQLite recuerda los mensajes si usás el mismo `thread_id` y conservás el archivo `memoria.sqlite`.

Para usar otra conversación, cambiá el `thread_id`.

## Arquitectura sencilla

`START` → nodo `modelo` → (si decide usar herramienta) `herramientas` → `modelo`; o bien `END`.

- El LLM decide mediante `llm.bind_tools()`; no hay selección manual de herramientas por `if/else`.
- `tools_condition` crea la ruta condicional.
- `AsyncSqliteSaver` es la versión asíncrona de la persistencia SQLite solicitada, necesaria para usar `ainvoke`. `SqliteSaver` es síncrono y no sirve para esta modalidad.
- `recursion_limit=10` limita las iteraciones para evitar bucles.
- `MessagesState` acumula mensajes usando su reducer incorporado.
- Ante datos inexistentes, las herramientas devuelven un error descriptivo para que el modelo pueda consultar de nuevo o pedir aclaración.

## Traza ReAct

Tras `python main.py --demo` se genera `traza.json`. **Antes de entregar**, verificar que incluya al menos dos elementos `llamada_herramienta` de la primera pregunta, por ejemplo `buscar_pedidos` y `calcular_total`. Subir el `traza.json` obtenido realmente a GitHub, junto con el código. El archivo `traza_ejemplo.json` incluido en la carpeta es solamente ilustrativo.

## Límites del ejercicio

Los pedidos están escritos en `tools.py`, no en una base de datos real. SQLite se usa para **memoria conversacional**, no para los pedidos. En conversaciones muy extensas, habría que resumir o limpiar mensajes; no se implementa aquí para conservar la simplicidad. Las llamadas a OpenAI pueden generar costos.

Nunca subas `.env` a GitHub.
