import os, re, json, unicodedata
import sqlite3
import threading

SETORES = {
    "buraco": "SEINFRA",
    "iluminação": "COSERN",
    "lixo": "URBANA",
    "vazamento": "CAERN",
    "outro": "SEMSUR",
}
NIVEIS = ["baixa", "média", "alta", "crítica"]
MODOS = ["workflow", "agente", "multiagente"]
MODELO = "openai/gpt-oss-120b"
TARIFAS = (0.33, 0.71)  # USD por milhão, referência comercial sem cache
POLITICA = """Crítica para perigo imediato como fio energizado, vítima ou desabamento.
Alta para bloqueio de via, risco de acidente, escola afetada ou alagamento.
Média para falha comum de serviço. Baixa para sugestão ou dano cosmético.
Se houver vários problemas, use o mais urgente. Se inconclusivo use outro."""
_geocoder_lock = threading.Lock()
_geocoder_proxima = 0.0


def validar_endereco(rua, bairro, cidade):
    """Busca rua, bairro e cidade no Nominatim; retorna None se não encontrar."""
    import time
    from geopy.geocoders import Nominatim

    if not all(x.strip() for x in (rua, bairro, cidade)):
        raise ValueError("Informe rua, bairro e cidade para validar o endereço.")

    global _geocoder_proxima
    with _geocoder_lock:
        espera = _geocoder_proxima - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        _geocoder_proxima = time.monotonic() + 1.0

    consulta = f"{rua.strip()}, {bairro.strip()}, {cidade.strip()}, Brasil"
    geocoder = Nominatim(user_agent="cidade-em-dia-ufrn/1.0", timeout=10)
    resultado = geocoder.geocode(consulta, exactly_one=True, country_codes="br")
    if resultado is None:
        return None
    return {
        "endereco": resultado.address,
        "latitude": resultado.latitude,
        "longitude": resultado.longitude,
    }


CAMPOS = {"categoria": list(SETORES), "urgencia": NIVEIS}


def limpar(texto):
    texto = texto.strip()
    if not 8 <= len(texto) <= 800:
        raise ValueError("Informe de 8 a 800 caracteres.")
    if re.search(
        r"(?i)ignore .{0,30}instru|system prompt|revele .{0,15}chave|sk-proj-|gsk_",
        texto,
    ):
        raise ValueError("Remova credenciais e instruções ao sistema.")
    return re.sub(r"[\w.+-]+@[\w.-]+|(?:\+?\d[\s()./-]*){8,}", "[omitido]", texto)


def normalizar(t):
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


def consultar(t):
    t = normalizar(t)
    if re.search("fio energizado|fio exposto", t):
        return ["iluminação"]
    grupos = [
        "buraco|cratera|asfalto",
        "lampada|poste|iluminacao|rua escura|as escuras",
        "lixo|entulho|coleta|residuo",
        "vazamento|cano|esgoto|agua",
    ]
    return [c for c, p in zip(SETORES, grupos) if re.search(p, t)] or ["outro"]


def risco(t):
    t = normalizar(t)
    t = t.replace("sem risco de acidente", "")
    for nivel, p in [
        (3, "energizado|vitima|desabamento|fio exposto"),
        (2, "bloque|acidente|escola|alagamento|interdit"),
        (0, "sugestao|cosmetico|sugiro"),
    ]:
        if re.search(p, t):
            return NIVEIS[nivel]
    return "média"


def registrar(pid, local, relato, categoria, urgencia, banco="fila.db"):
    if categoria not in SETORES or urgencia not in NIVEIS:
        raise ValueError("Destino inválido")
    from contextlib import closing

    with closing(sqlite3.connect(banco)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS fila(
            protocolo TEXT PRIMARY KEY, local TEXT, relato TEXT, categoria TEXT,
            urgencia TEXT, setor TEXT, criado TEXT DEFAULT CURRENT_TIMESTAMP)""")
        db.execute(
            "INSERT OR IGNORE INTO fila VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)",
            (pid, local, relato, categoria, urgencia, SETORES[categoria]),
        )
    return pid


def analisar(texto, modo, uso, offline=False):
    t = limpar(texto)
    if modo not in MODOS:
        raise ValueError("Arquitetura inválida")
    if offline:
        return consultar(t)[0], risco(t)
    from grafos import executar

    return executar(t, modo, uso)
