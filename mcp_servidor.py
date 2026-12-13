"""Servidor MCP (transporte stdio) do Cidade em Dia.

Expõe três ferramentas somente de leitura. O processo é iniciado pelo cliente
em mcp_cliente.py e não recebe GROQ_API_KEY nem APP_PASSWORD.

Atenção: no transporte stdio, a saída padrão carrega o protocolo. Nenhum
módulo importado aqui pode usar print().
"""

from mcp.server.fastmcp import FastMCP

import ferramentas

mcp = FastMCP("cidade-em-dia")


@mcp.tool()
def consultar_catalogo(relato: str) -> str:
    """Busca no catálogo os serviços compatíveis com o relato e seus órgãos."""
    return ferramentas.consultar_catalogo(relato)


@mcp.tool()
def estimar_prioridade(relato: str) -> str:
    """Estima a urgência (baixa, média, alta ou crítica) do relato."""
    return ferramentas.estimar_prioridade(relato)


@mcp.tool()
def buscar_trechos_carta(relato: str) -> str:
    """Recupera trechos da Carta de Serviços da URBANA relacionados ao relato."""
    return ferramentas.buscar_trechos_carta(relato)


if __name__ == "__main__":
    mcp.run()
