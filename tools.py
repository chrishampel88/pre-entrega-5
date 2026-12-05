"""Herramientas de ejemplo: pedidos ficticios, sin base de datos real."""

from langchain_core.tools import tool


# Datos de prueba. El total no aparece en buscar_pedidos: el agente debe
# consultar primero los pedidos y luego llamar a calcular_total.
PEDIDOS: dict[int, dict[str, object]] = {
    501: {"cliente_id": 102, "fecha": "2026-11-10", "importe": 4500},
    502: {"cliente_id": 102, "fecha": "2026-11-15", "importe": 6000},
    503: {"cliente_id": 102, "fecha": "2026-11-20", "importe": 4000},
    601: {"cliente_id": 205, "fecha": "2026-11-21", "importe": 2500},
}


@tool
def buscar_pedidos(cliente_id: int) -> dict:
    """Busca pedidos de un cliente por su ID numérico.

    Usar cuando el usuario pregunta cuántos pedidos tuvo un cliente,
    cuáles son sus pedidos o cuál fue el último. Devuelve identificadores
    de pedidos y sus fechas, pero NO sus importes. Si el usuario pide
    un total de dinero, después de esta búsqueda hay que llamar a
    calcular_total pasando los IDs recuperados. Si el cliente no tiene
    pedidos, informar esa situación sin inventar datos.
    """
    encontrados = [
        {"pedido_id": pedido_id, "fecha": datos["fecha"]}
        for pedido_id, datos in PEDIDOS.items()
        if datos["cliente_id"] == cliente_id
    ]
    if not encontrados:
        return {"error": f"No hay pedidos para el cliente {cliente_id}."}
    return {"cliente_id": cliente_id, "pedidos": encontrados}


@tool
def calcular_total(pedido_ids: list[int]) -> dict:
    """Calcula la suma de los importes de una lista de IDs de pedidos.

    Usar después de buscar_pedidos cuando el usuario solicita el monto
    total. Requiere una lista de IDs reales devueltos por buscar_pedidos.
    Si algún pedido no existe, devuelve un error: se deben revisar los
    IDs con buscar_pedidos antes de reintentar o pedir aclaración.
    """
    faltantes = [pedido_id for pedido_id in pedido_ids if pedido_id not in PEDIDOS]
    if faltantes:
        return {"error": "Pedidos inexistentes", "pedido_ids": faltantes}
    return {"cantidad": len(pedido_ids), "total": sum(int(PEDIDOS[p]["importe"]) for p in pedido_ids)}
