import uuid, os, hmac
import streamlit as st
from agente import registrar, analisar, limpar, MODOS, SETORES, NIVEIS

st.set_page_config(page_title="Cidade em Dia", page_icon="🏙️")
st.title("Cidade em Dia")
st.caption("Triagem municipal • Demonstração acadêmica • Sem envio à prefeitura")
st.info("Use dados fictícios. Não inclua nomes, documentos ou contatos. Este canal não atende emergências.")
online = bool(os.getenv("OPENAI_API_KEY"))
senha = os.getenv("APP_PASSWORD")
if online and senha:
    digitada = st.sidebar.text_input("Senha da equipe",type="password")
    online = hmac.compare_digest(digitada.encode(),senha.encode())
    if not online:
        st.sidebar.caption("Informe a senha para liberar chamadas pagas.")
fixo = os.getenv("ARQUITETURA")
modo = fixo if fixo in MODOS else st.sidebar.selectbox("Arquitetura", MODOS, disabled=not online)
if online:
    st.sidebar.caption("LangGraph • "+modo)
st.sidebar.subheader("Meus protocolos")
for registro in st.session_state.get("historico",[]):
    st.sidebar.text(registro)
st.sidebar.write("OpenAI ativa" if online else "Demonstração por regras locais, sem IA")
with st.form("entrada"):
    local = st.text_input("Bairro e referência pública", max_chars=120)
    relato = st.text_area("O que aconteceu?", max_chars=800, placeholder="Uma cratera bloqueia o acesso à escola.")
    enviar = st.form_submit_button("Analisar", type="primary")
if enviar:
    st.session_state.pop("pendente", None)
    try:
        local = limpar("Local: "+local)[7:]
        if len(local.strip()) < 3:
            raise ValueError("Informe uma referência.")
        uso = [0,0]
        texto = limpar(relato)
        with st.spinner("Classificando solicitação…"):
            c,u = analisar(texto, modo, uso, not online)
        st.session_state.pendente = (uuid.uuid4().hex, local, texto, c,u,sum(uso))
    except ValueError as e:
        st.error(str(e))
    except Exception:
        st.error("Falha na análise. Verifique conexão, modelo, crédito e chave da API.")
if "pendente" in st.session_state:
    pid, lugar, texto, c,u,tokens = st.session_state.pendente
    st.subheader("Confira antes de encaminhar")
    st.text(lugar+" — "+texto)
    st.caption(f"Proposta inicial • {c} / {u} • {tokens} tokens")
    categoria = st.selectbox("Problema", list(SETORES), list(SETORES).index(c), key=pid+"c")
    nivel = st.selectbox("Urgência", NIVEIS, NIVEIS.index(u), key=pid+"u")
    setor = SETORES[categoria]
    st.write("Destino sugerido", setor)
    if nivel == "crítica":
        st.warning("Requer atenção imediata. A fila é apenas simulada.")
    if st.button("Confirmar e colocar na fila local", type="primary"):
        registrar(pid,lugar,texto,categoria,nivel)
        st.session_state.setdefault("historico",[]).append(f"{setor} • {nivel}\n{pid}")
        del st.session_state.pendente
        st.success(f"Registrado em {setor} • Protocolo {pid}")
