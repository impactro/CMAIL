"""Extensão do host para vincular aprovação à conversa; CMAIL não importa CA."""
from importlib.metadata import entry_points


def context_for(root):
    adapters = list(entry_points(group="cmail.host_context"))
    if len(adapters) != 1:
        raise PermissionError("O host deve fornecer um único adaptador de contexto para pedidos conversacionais.")
    return adapters[0].load()(root)
