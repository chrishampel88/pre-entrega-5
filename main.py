"""Agente ReAct básico con LangGraph y memoria SQLite asíncrona."""

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from tools import buscar_pedidos, calcular_total

load_dotenv(override=True)

INSTRUCCIONES = """Sos un asistente de consultas de pedidos ficticios.
Usá las herramientas cuando la pregunta requiera datos de pedidos.
Para saber el total de dinero: primero llamá a buscar_pedidos y luego
llamá a calcular_total con los IDs que recibiste. No inventes importes.
Si una herramienta devuelve un error, revisá si podés corregir la
consulta; si faltan datos, pedí una aclaración al usuario.
Respondé en español, brevemente. No reveles razonamientos internos.
"""


def crear_grafo(checkpointer: AsyncSqliteSaver) -> Any:
    """Crea el grafo: modelo -> herramientas -> modelo (o fin)."""
    herramientas = [buscar_pedidos, calcular_total]
    llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0)
    llm_con_herramientas = llm.bind_tools(herramientas)

    async def llamar_modelo(state: MessagesState) -> dict:
        respuesta = await llm_con_herramientas.ainvoke(
            [SystemMessage(content=INSTRUCCIONES), *state["messages"]]
        )
        return {"messages": [respuesta]}

    builder = StateGraph(MessagesState)
    builder.add_node("modelo", llamar_modelo)
    builder.add_node("tools", ToolNode(herramientas))
    builder.add_edge(START, "modelo")
    builder.add_conditional_edges("modelo", tools_condition)
    builder.add_edge("tools", "modelo")
    return builder.compile(checkpointer=checkpointer)


def convertir_traza(mensajes: list[Any]) -> list[dict[str, Any]]:
    """Registra mensajes y llamadas a herramientas, no pensamiento privado del modelo."""
    traza: list[dict[str, Any]] = []
    for mensaje in mensajes:
        if isinstance(mensaje, HumanMessage):
            traza.append({"tipo": "usuario", "texto": str(mensaje.content)})
        elif isinstance(mensaje, ToolMessage):
            traza.append({"tipo": "resultado_herramienta", "herramienta": mensaje.name, "resultado": str(mensaje.content)})
        elif isinstance(mensaje, AIMessage):
            for llamada in mensaje.tool_calls:
                traza.append({"tipo": "llamada_herramienta", "herramienta": llamada["name"], "argumentos": llamada["args"]})
            if mensaje.content:
                traza.append({"tipo": "respuesta_agente", "texto": str(mensaje.content)})
    return traza


async def ejecutar_pregunta(grafo: Any, pregunta: str, thread_id: str) -> list[dict[str, Any]]:
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
    # Pasamos SOLO el mensaje nuevo: los mensajes anteriores los recupera SQLite.
    resultado = await grafo.ainvoke({"messages": [HumanMessage(content=pregunta)]}, config=config)
    mensajes = resultado["messages"]
    respuesta = mensajes[-1]
    print(f"\nUsuario: {pregunta}\nAgente: {respuesta.content}")
    return convertir_traza(mensajes)


async def main() -> None:
    parser = argparse.ArgumentParser(description="Agente con memoria persistente")
    parser.add_argument("pregunta", nargs="?", help="Pregunta para el agente")
    parser.add_argument("--thread-id", default="sesion-1", help="ID de conversación")
    parser.add_argument("--demo", action="store_true", help="Ejecuta dos turnos y genera traza.json")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        raise SystemExit("Falta OPENAI_API_KEY en el archivo .env")

    # SQLite se guarda en disco: usar el mismo thread_id recupera el contexto.
    async with AsyncSqliteSaver.from_conn_string("memoria.sqlite") as memoria:
        grafo = crear_grafo(memoria)
        if args.demo:
            # ID distinto del habitual, para evitar mezclar conversaciones anteriores.
            thread_id = "demo-pre-entrega-5"
            traza = await ejecutar_pregunta(
                grafo, "¿Cuántos pedidos tuvo el cliente 102 y cuál fue el total?", thread_id
            )
            segunda = await ejecutar_pregunta(grafo, "¿Y cuál fue el último pedido?", thread_id)
            # La segunda traza contiene todo el historial persistido de esa sesión.
            Path("traza.json").write_text(
                json.dumps(segunda, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            llamadas = sum(1 for paso in traza if paso["tipo"] == "llamada_herramienta")
            print(f"\nLlamadas a herramientas en la primera pregunta: {llamadas}")
            print("Traza guardada en traza.json")
            if llamadas < 2:
                print("ATENCIÓN: el LLM hizo menos de dos llamadas; revisá traza.json.")
        elif args.pregunta:
            await ejecutar_pregunta(grafo, args.pregunta, args.thread_id)
        else:
            parser.print_help()


if __name__ == "__main__":
    asyncio.run(main())
