"""Cliente MCP síncrono para uso nos grafos.

Mantém um subprocesso do servidor e uma sessão MCP abertos numa thread própria,
com seu event loop. Assim os grafos continuam síncronos (.invoke) e o servidor
sobe uma vez por processo, não uma vez por chamada.

CIDADE_MCP=0 desativa o MCP e chama as mesmas funções diretamente. As três
arquiteturas passam sempre pelo mesmo caminho.
"""

import asyncio
import atexit
import os
import sys
import threading
from concurrent.futures import TimeoutError as TempoEsgotado
from pathlib import Path

import ferramentas

_AQUI = Path(__file__).resolve().parent


class ErroMCP(RuntimeError):
    """Servidor MCP indisponível, sem resposta ou conexão interrompida."""


def ativo():
    return os.environ.get("CIDADE_MCP", "1") != "0"


class ClienteMCP:
    def __init__(self, comando=None, argumentos=None):
        self._comando = comando or sys.executable
        self._argumentos = argumentos or [str(_AQUI / "mcp_servidor.py")]
        self._lock = threading.Lock()
        self._pronto = threading.Event()
        self._loop = None
        self._thread = None
        self._sessao = None
        self._parar = None
        self._erro = None

    async def _principal(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(
            command=self._comando, args=self._argumentos, cwd=str(_AQUI)
        )
        try:
            async with stdio_client(params) as (leitura, escrita):
                async with ClientSession(leitura, escrita) as sessao:
                    await sessao.initialize()
                    self._parar = asyncio.Event()
                    self._sessao = sessao
                    self._pronto.set()
                    await self._parar.wait()
        except Exception as e:  # falha ao subir ou queda do servidor
            self._erro = e
        finally:
            self._sessao = None
            self._pronto.set()

    def _executar_loop(self):
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._principal())
        finally:
            self._loop.close()

    def _garantir(self):
        with self._lock:
            if self._thread is None:
                self._loop = asyncio.new_event_loop()
                self._thread = threading.Thread(
                    target=self._executar_loop, daemon=True, name="mcp-cliente"
                )
                self._thread.start()
        if not self._pronto.wait(timeout=30):
            raise ErroMCP("Servidor MCP não respondeu em 30 segundos.")
        if self._sessao is None:
            raise ErroMCP(f"Servidor MCP indisponível: {self._erro!r}")

    def chamar(self, nome, argumentos, timeout=30):
        self._garantir()
        futuro = asyncio.run_coroutine_threadsafe(
            self._sessao.call_tool(nome, argumentos), self._loop
        )
        try:
            resposta = futuro.result(timeout)
        except TempoEsgotado:
            raise ErroMCP(f"Ferramenta MCP '{nome}' excedeu {timeout} s.") from None
        texto = "".join(
            b.text for b in resposta.content if getattr(b, "type", "") == "text"
        )
        if resposta.isError:
            raise ValueError(f"Ferramenta MCP '{nome}' falhou: {texto}")
        return texto

    def listar(self, timeout=30):
        self._garantir()
        futuro = asyncio.run_coroutine_threadsafe(
            self._sessao.list_tools(), self._loop
        )
        return [t.name for t in futuro.result(timeout).tools]

    def encerrar(self):
        if self._loop and self._parar and not self._loop.is_closed():
            self._loop.call_soon_threadsafe(self._parar.set)
        if self._thread:
            self._thread.join(timeout=5)


cliente = ClienteMCP()
atexit.register(cliente.encerrar)


def chamar_ferramenta(nome, relato):
    """Único ponto de entrada usado pelos grafos.

    O relato é fixado pelo código. O modelo nunca escolhe os argumentos.
    """
    if ativo():
        return cliente.chamar(nome, {"relato": relato})
    return ferramentas.FERRAMENTAS[nome](relato)
