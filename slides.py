from pathlib import Path
import json

paginas = []
def pagina(titulo,*linhas):
    n = len(paginas)+1
    cmds = ["0.035 0.12 0.18 rg 0 0 960 540 re f","0.18 0.82 0.68 rg 54 416 80 5 re f"]
    def escrever(x,y,tam,txt,cor="1 1 1",fonte="F1"):
        dados = txt.encode("cp1252").hex()
        cmds.append(f"{cor} rg BT /{fonte} {tam} Tf {x} {y} Td <{dados}> Tj ET")
    escrever(54,475,14,"CIDADE EM DIA     /     IA AGÊNTICA     /     2026.2","0.35 0.9 0.76","F2")
    escrever(54,355,33,titulo,fonte="F2")
    for i,l in enumerate(linhas):
        escrever(54,289-i*40,18,l)
    escrever(865,36,15,f"{n:02d}","0.35 0.9 0.76")
    paginas.append(("\n".join(cmds)+"\n").encode())

def salvar():
    ids = " ".join(f"{5+2*i} 0 R" for i in range(len(paginas)))
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Kids [{ids}] /Count {len(paginas)} >>".encode()]
    for fonte in ("Helvetica","Helvetica-Bold"):
        objs.append(f"<< /Type /Font /Subtype /Type1 /BaseFont /{fonte} /Encoding /WinAnsiEncoding >>".encode())
    for fluxo in paginas:
        objs.append(("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 960 540] "
                     "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                     f"/Contents {len(objs)+2} 0 R >>").encode())
        objs.append(f"<< /Length {len(fluxo)} >>\nstream\n".encode()+fluxo+b"endstream")
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = ["0000000000 65535 f "]
    for i,obj in enumerate(objs,1):
        offsets.append(f"{len(pdf):010} 00000 n ")
        pdf.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    pos = len(pdf)
    pdf.extend((f"xref\n0 {len(offsets)}\n"+"\n".join(offsets)+
        f"\ntrailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n").encode())
    Path("slides.pdf").write_bytes(pdf)

pagina("Da reclamação ao protocolo","Moradores descrevem o problema e uma referência pública.",
       "A ouvidoria recebe uma proposta de classificação para revisão.",
       "Exemplo: cratera bloqueando a avenida > alta > Obras e Pavimentação.",
       "A demonstração termina em uma fila local, sem integração oficial.")
pagina("Três estratégias com LangGraph","Workflow: duas consultas fixas antes de uma decisão estruturada.",
       "Agente único: o modelo escolhe ferramentas conforme o relato.",
       "Multiagente: especialistas em serviço e risco enviam pareceres ao supervisor.",
       "Todos usam GPT-OSS 120B via Groq, o mesmo catálogo e as mesmas regras.")
pagina("Quem pode encaminhar?","O modelo só consulta dados e sugere valores de uma lista fechada.",
       "O código associa cada categoria a um setor permitido.",
       "O usuário revisa a proposta e confirma a gravação no SQLite.",
       "Filtros de texto não garantem anonimato. Usamos apenas exemplos fictícios.")
pagina("Como medir a qualidade","12 relatos sintéticos por arquitetura, incluindo casos ambíguos.",
       "Acerto exige coincidência de categoria e urgência com o gabarito.",
       "Medimos tempo total, tokens e custo de referência por solicitação.",
       "A latência inclui a espera entre chamadas. USD indica custo comercial estimado.")
pagina("Demonstração local","12 de 12 exemplos passaram nas regras ajustadas ao próprio gabarito.",
       "A fila rejeitou destinos desconhecidos e evitou duplicação do protocolo.",
       "Esse ensaio verifica o código local. A avaliação dos modelos é independente.")
p = Path("resultados.json")
linhas = []
if p.exists():
    for nome,d in json.loads(p.read_text(encoding="utf8"))["resultados"].items():
        s = d["resumo"]
        linhas.append(f"{nome}    {s['acerto']:.1%}    {s['segundos']:.2f} s    {s['tokens']:.0f} tokens    US$ {s['usd']:.6f}")
        falhas = [x for x in d["casos"] if not x["acerto"]]
        if falhas:
            linhas.append("Exemplo de falha: "+falhas[0]["texto"])
pagina("Resultados por solicitação",*(linhas or ["Avaliação com a API ainda pendente."]))
pagina("Onde a classificação falhou",
       "Workflow: acertou os 12 setores, mas reduziu três urgências médias para baixas.",
       "Exemplos: coleta atrasada, buraco pequeno e buraco sem risco de acidente.",
       "Agente: reconheceu o fio energizado como crítico, mas escolheu Ouvidoria.",
       "Multiagente: o supervisor manteve seis urgências abaixo do gabarito.")
pagina("Escolha para o atendimento",
       "O workflow acertou 9 de 12 casos, contra 7 do agente e 6 do multiagente.",
       "Também consumiu menos tokens e teve a menor latência média no teste.",
       "Uma rodada com relatos sintéticos não garante desempenho em uso real.",
       "Próximo teste: revisar a regra de urgência média e usar casos inéditos.",
       "Demonstração: cidade-em-dia-ufrn.streamlit.app")
salvar()
