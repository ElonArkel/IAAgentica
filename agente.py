import os, re, json, unicodedata
import sqlite3
import threading

SETORES = {
    "Pavimentação e Tapa-Buracos": "SEINFRA",
    "Iluminação Pública": "SEMSUR",
    "Recolhimento de Resíduos Sólidos": "URBANA",
    "Drenagem": "URBANA",
    "Roçagem": "URBANA",
    "Poda e Remoção de Árvores": "SEMSUR",
    "Vazamento de Água ou Esgoto": "CAERN",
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
        return ["Iluminação Pública"]
    padrao_recolhimento_poda = (
        r"(recolh|retirada|coleta).{0,35}(restos?|residuos?|poda|galhos?)"
        r"|restos? de poda|residuos? de poda|galhos? cortados"
    )
    if re.search(padrao_recolhimento_poda, t):
        return ["Recolhimento de Resíduos Sólidos"]
    padrao_poda_arvore = (
        r"poda|podar|arvore.{0,35}(remocao|corte|risco|cair|caiu|caida|queda|poda)"
        r"|remocao.{0,25}arvore|remover.{0,25}arvore|corte.{0,25}arvore"
        r"|galhos?.{0,25}(risco|cair|caiu|caid|queda|remocao|cortar)"
    )
    if re.search(padrao_poda_arvore, t):
        return ["Poda e Remoção de Árvores"]
    padrao_vazamento = r"vazamento|cano|esgoto|tubulacao|agua vazando|falta de agua|sem agua"
    padrao_infra_drenagem = r"bueiro|boca de lobo|galeria|drenagem|canal|lagoa|sarjeta|calha|poco de visita"
    if re.search(padrao_vazamento, t) and not re.search(padrao_infra_drenagem, t):
        return ["Vazamento de Água ou Esgoto"]
    regras = [
        (
            "Pavimentação e Tapa-Buracos",
            r"buraco|cratera|asfalto|pavimentacao|tapa[- ]?buracos?",
        ),
        ("Iluminação Pública", r"lampada|poste|iluminacao|rua escura|as escuras"),
        (
            "Recolhimento de Resíduos Sólidos",
            r"lixo|entulho|coleta|residuo|descarte|pneu|reciclavel",
        ),
        (
            "Drenagem",
            r"bueiro|boca de lobo|galeria|drenagem|canal|lagoa|alagamento|enchente|sarjeta|calha|poco de visita",
        ),
        (
            "Roçagem",
            r"rocag|capin|mato|vegetacao|grama|ervas daninhas|varricao|varrer",
        ),
        ("Vazamento de Água ou Esgoto", padrao_vazamento),
    ]
    return [categoria for categoria, padrao in regras if re.search(padrao, t)] or ["outro"]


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
            urgencia TEXT, setor TEXT, criado TEXT DEFAULT CURRENT_TIMESTAMP,
            reclamacoes INTEGER NOT NULL DEFAULT 1)""")
        _garantir_coluna_reclamacoes(db)
        db.execute(
            "INSERT OR IGNORE INTO fila "
            "(protocolo,local,relato,categoria,urgencia,setor) VALUES(?,?,?,?,?,?)",
            (pid, local, relato, categoria, urgencia, SETORES[categoria]),
        )
    return pid


def _garantir_coluna_reclamacoes(db):
    colunas = {linha[1] for linha in db.execute("PRAGMA table_info(fila)")}
    if "reclamacoes" not in colunas:
        db.execute(
            "ALTER TABLE fila ADD COLUMN reclamacoes INTEGER NOT NULL DEFAULT 1"
        )


def buscar_duplicata(local, relato, banco="fila.db"):
    """Localiza solicitação com endereço e relato iguais na fila local."""
    from contextlib import closing
    from pathlib import Path

    if not Path(banco).exists():
        return None

    def chave(texto):
        return re.sub(r"[^a-z0-9]+", " ", normalizar(texto)).strip()

    def endereco_de(local_salvo):
        linhas = local_salvo.splitlines()
        return next(
            (linha.partition(":")[2].strip() for linha in linhas
             if linha.lower().startswith("endereço:")),
            linhas[0] if linhas else local_salvo,
        )

    endereco_alvo = chave(endereco_de(local))
    relato_alvo = chave(relato)
    with closing(sqlite3.connect(banco)) as db, db:
        tabela = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='fila'"
        ).fetchone()
        if not tabela:
            return None
        _garantir_coluna_reclamacoes(db)
        registros = db.execute(
            "SELECT protocolo, local, relato, reclamacoes "
            "FROM fila ORDER BY criado DESC"
        ).fetchall()

    for protocolo, local_salvo, relato_salvo, reclamacoes in registros:
        if (chave(endereco_de(local_salvo)) == endereco_alvo
                and chave(relato_salvo) == relato_alvo):
            return {"protocolo": protocolo, "reclamacoes": reclamacoes}
    return None


def impulsionar_solicitacao(protocolo, banco="fila.db"):
    """Incrementa a contagem de reclamações de uma solicitação existente."""
    from contextlib import closing

    with closing(sqlite3.connect(banco)) as db, db:
        _garantir_coluna_reclamacoes(db)
        cursor = db.execute(
            "UPDATE fila SET reclamacoes = reclamacoes + 1 WHERE protocolo = ?",
            (protocolo,),
        )
        if cursor.rowcount == 0:
            return None
        return db.execute(
            "SELECT reclamacoes FROM fila WHERE protocolo = ?", (protocolo,)
        ).fetchone()[0]


def analisar(texto, modo, uso, offline=False, referencias=None):
    t = limpar(texto)
    if modo not in MODOS:
        raise ValueError("Arquitetura inválida")
    if offline:
        return consultar(t)[0], risco(t)
    from grafos import executar

    return executar(t, modo, uso, referencias)
