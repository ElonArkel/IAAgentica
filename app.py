import uuid, os, hmac, json
import streamlit as st
from geopy.exc import GeocoderServiceError
from agente import (
    registrar,
    analisar,
    limpar,
    validar_endereco,
    buscar_duplicata,
    impulsionar_solicitacao,
    MODOS,
    SETORES,
    NIVEIS,
)
from mcp_cliente import ErroMCP, ativo as mcp_ativo, chamar_ferramenta, cliente as cliente_mcp


def diagnostico(exc):
    # Apenas códigos conhecidos podem sair do servidor.
    causas = {
        "insufficient_quota": "Cota da API indisponível. Confira créditos e faturamento.",
        "credit_balance_exhausted": "Créditos da API esgotados.",
        "organization_spend_limit_exceeded": "Limite de gastos da organização atingido.",
        "organization_usage_limit_exceeded": "Limite de uso da organização atingido.",
        "project_spend_limit_exceeded": "Limite de gastos do projeto atingido.",
        "api_key_spend_limit_exceeded": "Limite de gastos da chave atingido.",
        "rate_limit_exceeded": "Limite temporário de requisições ou tokens. Aguarde antes de retomar.",
        "invalid_api_key": "Chave inválida. Confira os Secrets.",
        "model_not_found": "Modelo indisponível para o projeto.",
    }
    for _ in range(4):
        if exc is None:
            break
        if getattr(exc, "status_code", None) == 429:
            return "Limite da Groq atingido. Confira a cota e retome a avaliação mais tarde."
        termos = (
            "tool_use_failed",
            "json_validate_failed",
            "invalid_request_error",
            "reasoning_effort",
            "parallel_tool_calls",
            "response_format",
            "max_tokens",
            "failed to call a function",
            "failed to generate json",
            "tool choice",
            "not supported",
            "invalid schema",
            "context_length_exceeded",
            "bad request",
        )
        detalhes = [x for x in termos if x in str(exc).lower()]
        if detalhes:
            return "Diagnóstico Groq: " + ", ".join(detalhes)
        for codigo, mensagem in causas.items():
            if codigo == getattr(exc, "code", None) or codigo in str(exc):
                return f"{mensagem} ({codigo})"
        exc = exc.__cause__ or exc.__context__
    return "Confira os limites, a conexão e a configuração do projeto."


@st.cache_data(show_spinner=False, ttl=86400)
def geocodificar_com_cache(rua, bairro, cidade):
    return validar_endereco(rua, bairro, cidade)


st.set_page_config(page_title="Cidade em Dia", page_icon="🏙️")
st.title("Cidade em Dia")
st.caption("Triagem municipal • Demonstração acadêmica • Sem envio à prefeitura")
st.info(
    "Use dados fictícios. Não inclua nomes, documentos ou contatos. Este canal não atende emergências."
)
st.caption(
    "A validação consulta o OpenStreetMap (Nominatim) com rua, bairro e cidade. © contribuidores do OpenStreetMap."
)
online = bool(os.getenv("GROQ_API_KEY") and os.getenv("APP_PASSWORD"))
senha = os.getenv("APP_PASSWORD")
if not os.getenv("GROQ_API_KEY"):
    st.sidebar.caption("Groq pendente • configure GROQ_API_KEY nos Secrets")
elif not senha:
    st.sidebar.caption("Defina APP_PASSWORD nos Secrets para ativar a Groq.")
if online and senha:
    digitada = st.sidebar.text_input("Senha da equipe", type="password")
    online = hmac.compare_digest(digitada.encode(), senha.encode())
    if not online:
        st.sidebar.caption("Informe a senha para usar a Groq.")
fixo = os.getenv("ARQUITETURA", "workflow")
modo_inicial = fixo if fixo in MODOS else "workflow"
rotulos_modo = {
    "workflow": "Workflow",
    "agente": "Agente único",
    "multiagente": "Multiagente",
}
modo = st.sidebar.selectbox(
    "Modo de análise",
    MODOS,
    index=MODOS.index(modo_inicial),
    format_func=lambda valor: rotulos_modo[valor],
    disabled=not online,
)
if online:
    if modo == "workflow":
        st.sidebar.caption("Workflow selecionado • padrão do atendimento")
    st.sidebar.caption(
        "Ferramentas via servidor MCP"
        if mcp_ativo()
        else "Ferramentas por chamada direta (MCP desativado)"
    )
st.sidebar.write(
    "Groq configurada • GPT-OSS 120B"
    if online
    else "Demonstração por regras locais, sem IA"
)
st.sidebar.subheader("Meus protocolos")
with st.form("entrada"):
    endereco = st.text_input("Endereço", max_chars=160)
    bairro = st.text_input("Bairro", max_chars=100)
    cidade = st.text_input("Cidade", max_chars=100)
    referencia = st.text_input("Ponto de referência", max_chars=160)
    relato = st.text_area(
        "O que aconteceu?",
        max_chars=800,
        placeholder="Uma cratera bloqueia o acesso à escola.",
    )
    enviar = st.form_submit_button("Analisar", type="primary")
if enviar:
    st.session_state.pop("pendente", None)
    try:
        endereco, bairro, cidade = (x.strip() for x in (endereco, bairro, cidade))
        referencia = referencia.strip()
        if not endereco:
            raise ValueError("Informe o endereço.")
        if not bairro:
            raise ValueError("Informe o bairro.")
        if not cidade:
            raise ValueError("Informe a cidade.")
        with st.spinner("Validando endereço no OpenStreetMap…"):
            geocodificado = geocodificar_com_cache(endereco, bairro, cidade)
        if geocodificado is None:
            raise ValueError(
                "Endereço não encontrado. Confira a rua, o bairro e a cidade."
            )
        local = f"Endereço: {geocodificado['endereco']}"
        if referencia:
            local += f"\nPonto de referência: {referencia}"
        uso = [0, 0]
        texto = limpar(relato)
        with st.spinner("Processando solicitação…"):
            trechos = json.loads(chamar_ferramenta("buscar_trechos_carta", texto))
            c, u = analisar(texto, modo, uso, not online, trechos)
        st.session_state.pendente = (
            uuid.uuid4().hex, local, texto, c, u, sum(uso), trechos
        )
    except FileNotFoundError as e:
        st.error(f"Não foi possível carregar a Carta de Serviços da URBANA: {e}")
    except ValueError as e:
        st.error(str(e))
    except ErroMCP as e:
        st.error(f"Ferramenta MCP indisponível: {e}")
    except GeocoderServiceError:
        st.error(
            "O serviço de validação de endereços está indisponível. Tente novamente mais tarde."
        )
    except Exception as exc:
        st.error(diagnostico(exc))
if "pendente" in st.session_state:
    pid, lugar, texto, c, u, tokens, trechos = st.session_state.pendente
    st.subheader("Confira antes de encaminhar")
    st.text(lugar + "\nRelato: " + texto)
    if trechos and SETORES.get(c) == "URBANA":
        paginas = ", ".join(str(trecho["pagina"]) for trecho in trechos)
        with st.expander(f"Referências da Carta de Serviços da URBANA • páginas {paginas}"):
            st.caption("A Carta pode conter dados operacionais antigos; os trechos servem como referência de escopo.")
            for trecho in trechos:
                st.markdown(f"**Página {trecho['pagina']}**")
                st.write(trecho["texto"])
    duplicata = buscar_duplicata(lugar, texto)
    if duplicata:
        st.warning(
            f"Já existem {duplicata['reclamacoes']} reclamações registradas para este problema."
        )
        ja_registrada = any(
            registro.splitlines()[-1] == duplicata["protocolo"]
            for registro in st.session_state.get("historico", [])
        )
        if ja_registrada:
            st.info("Essa solicitação já está em Meus protocolos; não é possível apoiar novamente.")
        elif st.button("Apoiar solicitação existente", type="primary"):
            total = impulsionar_solicitacao(duplicata["protocolo"])
            if total is None:
                st.error(
                    "A solicitação não foi encontrada na fila local. Tente analisar novamente."
                )
            else:
                st.session_state.setdefault("historico", []).append(
                    duplicata["protocolo"]
                )
                del st.session_state.pendente
                st.success(f"Solicitação apoiada. Total de reclamações: {total}.")
    else:
        st.caption(f"Proposta inicial • {c} / {u} • {tokens} tokens")
        categoria = st.selectbox(
            "Problema", list(SETORES), list(SETORES).index(c), key=pid + "c"
        )
        nivel = st.selectbox("Urgência", NIVEIS, NIVEIS.index(u), key=pid + "u")
        setor = SETORES[categoria]
        st.write("Reclamação direcionada ao órgão responsável", setor)
        if nivel == "crítica":
            st.warning("Requer atenção imediata. A fila é apenas simulada.")
        if st.button("Confirmar e colocar na fila local", type="primary"):
            registrar(pid, lugar, texto, categoria, nivel)
            st.session_state.setdefault("historico", []).append(
                f"{setor} • {nivel}\n{pid}"
            )
            del st.session_state.pendente
            st.success(
                f"Reclamação registrada para encaminhamento a {setor} • Protocolo {pid}"
            )

# Renderiza o histórico depois da confirmação para mostrar o protocolo recém-criado.
for registro in st.session_state.get("historico", []):
    st.sidebar.text(registro)


@st.cache_data(show_spinner=False, ttl=600)
def validar_grafos():
    import unittest
    from test_grafos import Grafos

    resultado = unittest.TestResult()
    Grafos("test_caminhos").run(resultado)
    return resultado.wasSuccessful() and not resultado.skipped


if validar_grafos():
    st.sidebar.caption("3 grafos validados com modelo simulado")
else:
    st.sidebar.warning("Falha no autoteste dos grafos")

with st.expander("Integração A2A • agente externo"):
    st.write(
        "Aqui a interface faz o papel de outro agente, como o de uma ouvidoria: "
        "descobre o Cidade em Dia pelo Agent Card e delega a triagem pelo protocolo A2A. "
        "O servidor A2A roda dentro deste app, numa porta interna."
    )
    st.caption(
        f"Modo da barra lateral ({rotulos_modo[modo]}) com a Groq"
        if online
        else "Sem a senha da equipe, o servidor A2A usa só as regras locais."
    )
    with st.form("a2a"):
        relato_a2a = st.text_area(
            "Relato recebido pela ouvidoria",
            max_chars=800,
            placeholder="Poste com fio energizado no chão.",
        )
        delegar_a2a = st.form_submit_button("Delegar via A2A")
    if delegar_a2a:
        from a2a_interface import demonstrar

        try:
            with st.spinner("Enviando mensagem A2A…"):
                r = demonstrar(relato_a2a.strip(), modo, online)
        except Exception as exc:
            st.error(f"Falha na chamada A2A ({type(exc).__name__}).")
        else:
            card = r["card"]
            st.markdown("**1. Agent Card descoberto**")
            st.caption(f"{card['name']} • transporte {r['transporte']}")
            st.json(
                {
                    "skills": [s["id"] for s in card.get("skills", [])],
                    "autenticacao": list(card.get("securitySchemes", {})) or "nenhuma",
                    "entrada": card.get("defaultInputModes"),
                    "saida": card.get("defaultOutputModes"),
                },
                expanded=False,
            )
            st.markdown("**2. Estado da Task**")
            if r["estado"] == "TASK_STATE_COMPLETED":
                st.success(r["estado"])
            else:
                st.warning(r["estado"])
            st.markdown("**3. Resposta do agente**")
            st.json(r["dados"])
            st.info(
                "Nenhum protocolo foi gravado. Pelo A2A o agente só sugere; "
                "o registro exige a confirmação humana no formulário acima."
            )

if online:
    import json, time
    from avaliar import casos, MODELO, TARIFAS

    with st.expander("Laboratório • comparar arquiteturas"):
        st.markdown(
            "[Ver resultados da avaliação de 12/12/2026](https://github.com/ElonArkel/IAAgentica/blob/main/README.md#por-que-o-atendimento-usa-workflow)"
        )
        st.write(
            f"{len(casos)} casos por arquitetura • JSON validado. Até {len(casos) * 7} chamadas à Groq. Não envie outros formulários durante a execução."
        )
        st.caption(
            f"{MODELO} • USD de referência sem cache. No plano gratuito, não há cobrança dentro da cota. A latência inclui a espera entre chamadas."
        )
        if st.button("Listar ferramentas do servidor MCP"):
            try:
                st.write(cliente_mcp.listar())
            except ErroMCP as e:
                st.error(str(e))
        rotulo = (
            "Retomar avaliação"
            if st.session_state.get("parcial")
            else f"Avaliar {len(MODOS) * len(casos)} solicitações"
        )
        iniciar_avaliacao = st.button(rotulo, key="executar_avaliacao")
        if st.session_state.pop("retomar_avaliacao_pendente", False):
            iniciar_avaliacao = True
        if iniciar_avaliacao:
            resultados = {}
            st.session_state.pop("avaliacao", None)
            progresso = st.progress(0)
            for i, arquitetura in enumerate(MODOS):
                linhas = st.session_state.setdefault("parcial", {}).setdefault(
                    arquitetura, []
                )
                for j, (relato_teste, cat, urg) in enumerate(casos):
                    if j < len(linhas):
                        continue
                    uso_teste = [0, 0]
                    inicio = time.perf_counter()
                    try:
                        pred = analisar(relato_teste, arquitetura, uso_teste)
                    except Exception as exc:
                        st.error(
                            f"Interrompido em {arquitetura}, caso {j+1}: {type(exc).__name__}. {diagnostico(exc)}"
                        )
                        if st.button(
                            "Retomar avaliação", key="retomar_apos_falha"
                        ):
                            st.session_state.retomar_avaliacao_pendente = True
                            st.rerun()
                        st.stop()
                    linhas.append(
                        dict(
                            texto=relato_teste,
                            esperado=[cat, urg],
                            obtido=pred,
                            erro=None,
                            acerto=pred == (cat, urg),
                            segundos=time.perf_counter() - inicio,
                            tokens=sum(uso_teste),
                            usd=(TARIFAS[0] * uso_teste[0] + TARIFAS[1] * uso_teste[1])
                            / 1e6,
                        )
                    )
                    progresso.progress(
                        (len(casos) * i + j + 1) / (len(casos) * len(MODOS)),
                        text=f"{arquitetura} • {j+1}/{len(casos)}",
                    )
                resumo = {
                    k: sum(x[k] for x in linhas) / len(linhas)
                    for k in ("acerto", "segundos", "tokens", "usd")
                }
                resumo["falhas_api"] = 0
                resultados[arquitetura] = dict(resumo=resumo, casos=linhas)
            st.session_state.pop("parcial", None)
            st.session_state.avaliacao = dict(
                modelo=MODELO, tarifas=TARIFAS, resultados=resultados
            )
        if "avaliacao" in st.session_state:
            dados = st.session_state.avaliacao
            for nome, item in dados["resultados"].items():
                m = item["resumo"]
                st.text(
                    f'{nome} | {m["acerto"]:.2%} | {m["segundos"]:.3f} s | {m["tokens"]:.2f} tokens | US$ {m["usd"]:.8f}'
                )
                for linha in item["casos"]:
                    if not linha["acerto"]:
                        st.text(
                            f'{linha["texto"]} | esperado {linha["esperado"]} | obtido {linha["obtido"]}'
                        )
            st.download_button(
                "Baixar resultados",
                json.dumps(dados, ensure_ascii=False, indent=2),
                "resultados.json",
                "application/json",
            )
