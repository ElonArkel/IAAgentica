"""Cliente A2A de demonstração.

Simula outro agente (por exemplo, o de uma ouvidoria) que descobre o Cidade em
Dia pelo Agent Card e delega a triagem de um relato.

Uso:
    python a2a_cliente.py "Poste com fio energizado no chão" [modo]
Variáveis: A2A_URL (padrão http://localhost:8100/) e A2A_TOKEN, se o servidor exigir.
"""

import asyncio
import json
import os
import sys

import httpx
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import get_data_parts, new_data_part, new_text_part
from a2a.types import Message, Role, SendMessageRequest, TaskState


async def delegar(relato, modo=None, url=None, token=None, httpx_client=None):
    """Envia o relato ao agente A2A e devolve (estado, dados)."""
    url = url or os.environ.get("A2A_URL", "http://localhost:8100/")
    token = token if token is not None else os.environ.get("A2A_TOKEN", "")
    cabecalhos = {"Authorization": f"Bearer {token}"} if token else {}
    proprio = httpx_client is None
    http = httpx_client or httpx.AsyncClient(timeout=120)
    http.headers.update(cabecalhos)
    try:
        card = await A2ACardResolver(http, url).get_agent_card()
        cliente = await create_client(
            card, client_config=ClientConfig(streaming=False, httpx_client=http)
        )
        partes = [new_text_part(relato)]
        if modo:
            partes.append(new_data_part({"modo": modo}))
        mensagem = Message(
            role=Role.ROLE_USER, message_id=os.urandom(8).hex(), parts=partes
        )
        tarefa = None
        async for resposta in cliente.send_message(SendMessageRequest(message=mensagem)):
            if resposta.HasField("task"):
                tarefa = resposta.task
        if tarefa is None:
            raise RuntimeError("O agente não devolveu uma tarefa.")
        estado = TaskState.Name(tarefa.status.state)
        if tarefa.artifacts:
            dados = get_data_parts(tarefa.artifacts[-1].parts)[0]
        else:
            msg = tarefa.status.message
            dados = (get_data_parts(msg.parts) or [{}])[0] if msg else {}
        return estado, dados, card.name
    finally:
        if proprio:
            await http.aclose()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    estado, dados, nome = asyncio.run(
        delegar(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    )
    print(f"Agente: {nome}\nEstado: {estado}")
    print(json.dumps(dados, ensure_ascii=False, indent=2))
