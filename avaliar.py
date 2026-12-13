from agente import analisar, MODOS, MODELO, TARIFAS
from mcp_cliente import ativo, chamar_ferramenta
import time, os, json, sys
from pathlib import Path

casos = [
    ("Buraco pequeno na rua lateral", "Pavimentação e Tapa-Buracos", "média"),
    ("Cratera bloqueia a avenida", "Pavimentação e Tapa-Buracos", "alta"),
    ("Árvore caída bloqueia a calçada", "Poda e Remoção de Árvores", "alta"),
    ("Poste com fio energizado no chão", "Iluminação Pública", "crítica"),
    ("Lâmpada apagada na praça", "Iluminação Pública", "média"),
    ("Coleta de lixo atrasada", "Recolhimento de Resíduos Sólidos", "média"),
    ("Entulho bloqueia a entrada da escola", "Recolhimento de Resíduos Sólidos", "alta"),
    ("Bueiro entupido causa alagamento na rua", "Drenagem", "alta"),
    ("Mato alto precisa de roçagem na praça", "Roçagem", "média"),
    ("Cano rompido com alagamento", "Vazamento de Água ou Esgoto", "alta"),
    ("Vazamento de água na calçada", "Vazamento de Água ou Esgoto", "média"),
    ("Sugiro instalar mais bancos na praça", "outro", "baixa"),
    ("Buraco sem risco de acidente", "Pavimentação e Tapa-Buracos", "média"),
    ("Rua às escuras desde ontem", "Iluminação Pública", "média"),
    ("Lixo na praça e poste com fio energizado", "Iluminação Pública", "crítica"),
]
if __name__ == "__main__":
    entrada, saida = TARIFAS
    if not os.getenv("GROQ_API_KEY"):
        raise SystemExit("Configure GROQ_API_KEY")
    # Aquece o servidor MCP e o índice da Carta fora da medição, para que o custo
    # de inicialização não recaia sobre o primeiro caso do primeiro modo. Também
    # falha cedo, antes de gastar a cota da Groq, se o MCP não subir.
    chamar_ferramenta("buscar_trechos_carta", "Aquecimento do servidor e do índice")
    print("MCP ativo" if ativo() else "MCP desativado (CIDADE_MCP=0)")
    # Uso: python avaliar.py [workflow] [agente] [multiagente]
    # Sem argumentos, avalia os três modos. Com argumentos, avalia só os citados
    # e grava em resultados_<modos>.json, sem sobrescrever o resultados.json.
    modos = sys.argv[1:] or list(MODOS)
    invalidos = [m for m in modos if m not in MODOS]
    if invalidos:
        raise SystemExit(f"Modo inválido: {invalidos}. Use {MODOS}")
    saida_json = (
        "resultados.json" if modos == list(MODOS) else f"resultados_{'_'.join(modos)}.json"
    )
    resultados = {}
    for modo in modos:
        linhas = []
        for t, c, u in casos:
            uso = [0, 0]
            inicio = time.perf_counter()
            try:
                r = analisar(t, modo, uso)
                erro = None
            except Exception as e:
                erro = type(e).__name__
                r = None
            linhas.append(
                dict(
                    texto=t,
                    esperado=[c, u],
                    obtido=r,
                    erro=erro,
                    acerto=r == (c, u),
                    segundos=time.perf_counter() - inicio,
                    tokens=sum(uso),
                    usd=(uso[0] * entrada + uso[1] * saida) / 1e6,
                )
            )
        resumo = {
            k: sum(x[k] for x in linhas) / len(linhas)
            for k in ("acerto", "segundos", "tokens", "usd")
        }
        resumo["falhas_api"] = sum(bool(x["erro"]) for x in linhas)
        print(modo, resumo)
        resultados[modo] = dict(resumo=resumo, casos=linhas)
        Path(saida_json).write_text(
            json.dumps(
                dict(
                    modelo=MODELO,
                    mcp=ativo(),
                    tarifas=[entrada, saida],
                    resultados=resultados,
                ),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf8",
        )
