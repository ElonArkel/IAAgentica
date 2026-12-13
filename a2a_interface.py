"""Demonstração do A2A dentro da interface Streamlit.

O Streamlit Community Cloud só expõe a porta da interface. Por isso o servidor
A2A sobe no mesmo processo, numa porta interna de 127.0.0.1, e a interface faz o
papel do agente externo (ouvidoria): lê o Agent Card e delega o relato por
JSON-RPC, como em a2a_cliente.py.

Dois servidores possíveis, um por processo cada:
* com_modelo=True: token aleatório gerado aqui (nunca exibido); a triagem usa a
  Groq. A interface só o usa depois da senha da equipe.
* com_modelo=False: sem token; a triagem usa só as regras locais.

Se a porta interna não puder ser aberta, a chamada segue pelo mesmo app ASGI em
memória (httpx.ASGITransport), sem rede, com o mesmo protocolo.
"""

import asyncio
import secrets
import socket
import threading
import time

import httpx
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH

from a2a_cliente import delegar
from a2a_servidor import criar_app

_servidores = {}
_trava = threading.Lock()


def _porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _subir(com_modelo):
    """Sobe o servidor em uma thread. Devolve (url, token, app, em_rede)."""
    import uvicorn

    token = secrets.token_urlsafe(24) if com_modelo else ""
    porta = _porta_livre()
    url = f"http://127.0.0.1:{porta}/"
    app = criar_app(url, token)
    try:
        servidor = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=porta, log_level="warning")
        )
        threading.Thread(target=servidor.run, daemon=True, name="a2a").start()
        limite = time.monotonic() + 10
        while not servidor.started and time.monotonic() < limite:
            time.sleep(0.05)
        if servidor.started:
            return url, token, app, True
    except Exception:
        pass
    return url, token, app, False


def servidor(com_modelo):
    """Um servidor por variante e por processo."""
    with _trava:
        if com_modelo not in _servidores:
            _servidores[com_modelo] = _subir(com_modelo)
        return _servidores[com_modelo]


def demonstrar(relato, modo, com_modelo):
    """Faz o papel do agente externo. Devolve dict com card, estado e dados."""
    url, token, app, em_rede = servidor(com_modelo)

    async def rodar():
        if em_rede:
            http = httpx.AsyncClient(timeout=180)
        else:
            http = httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=url, timeout=180
            )
        async with http:
            card = (await http.get(url.rstrip("/") + AGENT_CARD_WELL_KNOWN_PATH)).json()
            estado, dados, _ = await delegar(
                relato, modo, url=url, token=token, httpx_client=http
            )
            return card, estado, dados

    card, estado, dados = asyncio.run(rodar())
    # O protobuf guarda números como double: 1106.0 vira 1106 na tela.
    dados = {
        k: int(v) if isinstance(v, float) and v.is_integer() and k.startswith("tokens") else v
        for k, v in dados.items()
    }
    return {
        "card": card,
        "estado": estado,
        "dados": dados,
        "transporte": f"HTTP {url}" if em_rede else "ASGI em memória",
    }
