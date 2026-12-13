from agente import analisar, MODOS, MODELO, TARIFAS
import time, os, json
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
    resultados = {}
    for modo in MODOS:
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
        Path("resultados.json").write_text(
            json.dumps(
                dict(modelo=MODELO, tarifas=[entrada, saida], resultados=resultados),
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf8",
        )
