"""Recuperação lexical de trechos da Carta de Serviços da URBANA (RAG)."""
from collections import Counter
from functools import lru_cache
import math
from pathlib import Path
import re
import unicodedata


PDF = Path(__file__).resolve().parent / "documentos" / "carta-servicos-urbana.pdf"
PAGINA_INICIAL = 12
PAGINA_FINAL = 35
TAMANHO_TRECHO = 900
SOBREPOSICAO = 140
STOPWORDS = set(
    "a ao aos aquela aquelas aquele aqueles aquilo as ate com como da das de dela delas "
    "dele deles do dos e ela elas ele eles em essa essas esse esses esta estas este estes "
    "eu foi foram isso isto ja lhe lhes mais mas me mesmo meu minha minhas meus na nao "
    "nas nem no nos nossa nossas nosso nossos num numa o os ou para pela pelas pelo pelos "
    "por porque que quem se sem ser seu seus sua suas tem ter um uma umas uns voce voces "
    "rua ruas cidade natal problema solicitacao solicitação servico serviço servicos serviços"
    .split()
)
EXPANSOES = {
    "bueiro": "boca de lobo drenagem galerias",
    "bueiros": "boca de lobo drenagem galerias",
    "ralo": "boca de lobo drenagem galerias",
    "galho": "poda podacao",
    "galhos": "poda podacao",
    "podar": "poda podacao",
    "mato": "capinacao rocagem vegetacao",
    "matoalto": "capinacao rocagem vegetacao",
    "capinar": "capinacao rocagem",
    "rocar": "rocagem capinacao",
    "sofa": "moveis coleta especial",
    "colchao": "moveis coleta especial",
    "pneu": "pneus recolhimento",
    "pneus": "pneus recolhimento",
    "reciclavel": "reciclaveis coleta seletiva",
    "reciclaveis": "reciclaveis coleta seletiva",
    "reciclagem": "reciclaveis coleta seletiva",
    "entulho": "residuos construcao civil",
}


def _normalizar(texto):
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()


def _tokens(texto):
    return [
        token
        for token in re.findall(r"[a-z0-9]+", _normalizar(texto))
        if len(token) > 1 and token not in STOPWORDS
    ]


def _dividir(texto):
    texto = " ".join(texto.split())
    inicio = 0
    while inicio < len(texto):
        fim = min(inicio + TAMANHO_TRECHO, len(texto))
        if fim < len(texto):
            corte = texto.rfind(" ", inicio + int(TAMANHO_TRECHO * 0.65), fim)
            if corte > inicio:
                fim = corte
        trecho = texto[inicio:fim].strip()
        if trecho:
            yield trecho
        if fim == len(texto):
            break
        inicio = max(inicio + 1, fim - SOBREPOSICAO)


@lru_cache(maxsize=1)
def _carregar_documentos():
    from pypdf import PdfReader

    if not PDF.is_file():
        raise FileNotFoundError(
            f"Carta de Serviços da URBANA não encontrada: {PDF.relative_to(PDF.parent.parent)}"
        )
    leitor = PdfReader(str(PDF))
    documentos = []
    for numero_pagina in range(PAGINA_INICIAL, min(PAGINA_FINAL, len(leitor.pages)) + 1):
        texto = leitor.pages[numero_pagina - 1].extract_text() or ""
        texto = re.sub(r"\b\d+\s*\|\s*P\s*á\s*g\s*i\s*n\s*a\b", " ", texto, flags=re.I)
        texto = texto.replace("", " ")
        for trecho in _dividir(texto):
            tokens = _tokens(trecho)
            if tokens:
                documentos.append(
                    {"pagina": numero_pagina, "texto": trecho, "tokens": tokens}
                )
    if not documentos:
        raise ValueError("Não foi possível extrair texto das páginas de serviços da Carta da URBANA.")
    return documentos


def recuperar_trechos(consulta, top_k=3):
    """Recupera páginas mais relevantes usando BM25; retorna texto e fonte."""
    documentos = _carregar_documentos()
    termos = _tokens(consulta)
    for termo in set(termos):
        if termo in EXPANSOES:
            termos.extend(_tokens(EXPANSOES[termo]))
    if not termos:
        return []

    contagens = [Counter(doc["tokens"]) for doc in documentos]
    frequencia_docs = Counter(
        termo for contagem in contagens for termo in contagem.keys()
    )
    quantidade = len(documentos)
    media_tamanho = sum(len(doc["tokens"]) for doc in documentos) / quantidade
    k1, b = 1.5, 0.75
    melhor_por_pagina = {}

    for documento, contagem in zip(documentos, contagens):
        tamanho = len(documento["tokens"])
        pontuacao = 0.0
        for termo in set(termos):
            frequencia = contagem.get(termo, 0)
            total_docs = frequencia_docs.get(termo, 0)
            if not frequencia or not total_docs:
                continue
            idf = math.log(1 + (quantidade - total_docs + 0.5) / (total_docs + 0.5))
            denominador = frequencia + k1 * (1 - b + b * tamanho / media_tamanho)
            pontuacao += idf * frequencia * (k1 + 1) / denominador
        pagina = documento["pagina"]
        if pontuacao > melhor_por_pagina.get(pagina, (0,))[0]:
            melhor_por_pagina[pagina] = (pontuacao, documento["texto"])

    resultados = sorted(
        (
            {"pagina": pagina, "texto": texto, "score": round(score, 3)}
            for pagina, (score, texto) in melhor_por_pagina.items()
            if score > 0.15
        ),
        key=lambda item: item["score"],
        reverse=True,
    )
    return resultados[:top_k]
