"""Ferramentas puras, compartilhadas pelo servidor MCP e pelo modo local.

Nenhuma delas acessa rede, disco de escrita ou credenciais: recebem o relato
e devolvem texto. O servidor MCP apenas as expõe por protocolo.
"""

import json

from agente import SETORES, consultar, risco

LIMITE_RELATO = 800


def validar_relato(relato):
    if not isinstance(relato, str) or not 8 <= len(relato.strip()) <= LIMITE_RELATO:
        raise ValueError(f"O relato deve ter de 8 a {LIMITE_RELATO} caracteres.")
    return relato


def consultar_catalogo(relato):
    """Serviços compatíveis com o relato e o órgão de cada um, em JSON."""
    validar_relato(relato)
    return json.dumps({k: SETORES[k] for k in consultar(relato)}, ensure_ascii=False)


def estimar_prioridade(relato):
    """Urgência estimada por indicadores textuais de risco."""
    validar_relato(relato)
    return risco(relato)


def buscar_trechos_carta(relato):
    """Trechos da Carta de Serviços da URBANA recuperados por BM25, em JSON."""
    from rag import recuperar_trechos

    validar_relato(relato)
    return json.dumps(recuperar_trechos(relato), ensure_ascii=False)


FERRAMENTAS = {
    "consultar_catalogo": consultar_catalogo,
    "estimar_prioridade": estimar_prioridade,
    "buscar_trechos_carta": buscar_trechos_carta,
}
