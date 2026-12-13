# Cidade em Dia

[Abrir a aplicação no Streamlit](https://cidade-em-dia-ufrn.streamlit.app/)
Projeto de IA Agêntica 2026.2 • Protótipo para moradores e atendentes de ouvidoria.

O morador descreve um problema e informa endereço, bairro, cidade e, opcionalmente, um ponto de referência. Rua, bairro e cidade são validados pelo Nominatim via Geopy, que recebe esses três campos para a consulta. Na revisão, o app procura na fila local uma solicitação com o mesmo endereço e relato. Se encontrar, mostra a contagem de reclamações e permite apoiar a solicitação existente, sem criar outro protocolo. A confirmação de um novo pedido grava a solicitação numa fila SQLite com protocolo único e indica o órgão responsável sugerido: SEINFRA (Pavimentação e Tapa-Buracos), URBANA (Recolhimento de Resíduos Sólidos, Drenagem e Roçagem), SEMSUR (Iluminação Pública, Poda e Remoção de Árvores e outros) ou CAERN (Vazamento de Água ou Esgoto). Não há envio ou integração oficial com esses órgãos; o encaminhamento é simulado localmente. As categorias, urgências e competências são hipóteses didáticas em agente.py. A localização fica fora da chamada à Groq.

## Referência e implementação

| Aula ou laboratório | Aplicação no projeto |
|---|---|
| 09 - Workflows with LangGraph | StateGraph com busca e classificação em sequência |
| 10 - Agents with LangGraph | MessagesState, bind_tools, ToolNode, arestas condicionais e limite de rodadas |
| 17 - Supervisor and Hierarchies | Command transfere a execução aos especialistas e devolve o controle ao supervisor |
| RAG | rag.py extrai páginas de serviços da Carta da URBANA, divide em trechos e recupera referências por BM25 para compor o contexto do modelo |
| MCP | mcp_servidor.py expõe ferramentas de catálogo, prioridade e busca na Carta; mcp_cliente.py mantém a sessão local usada pelos grafos |
| Labs 04 e 05 | avaliar.py compara os três modos com os mesmos casos e ferramentas |
| A2A | a2a_servidor.py publica a triagem como agente A2A (Agent Card + JSON-RPC); a2a_cliente.py simula outro agente que descobre o card e delega um relato |

O supervisor roteia em ordem determinística e usa o modelo para revisar a decisão final. Os especialistas têm prompts e esquemas próprios. O estado dura uma solicitação. A sessão guarda a proposta e o histórico de protocolos. A revisão humana ocorre na interface depois do grafo. O RAG usa recuperação lexical BM25 sobre a Carta de Serviços da URBANA, sem embeddings ou base vetorial. O modelo recebe os trechos e suas páginas como contexto; a interface exibe referências quando o destino sugerido é URBANA. O documento contém informações operacionais antigas, usadas apenas para identificar o escopo dos serviços.

O cliente MCP inicia o servidor local por stdio e mantém uma sessão compartilhada pelo processo. As ferramentas recebem o relato fixado pelo código, sem deixar o modelo escolher argumentos. `CIDADE_MCP=0` desativa o transporte MCP e chama as mesmas funções diretamente. O servidor não recebe credenciais da Groq nem senha do app.

## A2A
A triagem também está disponível para outros agentes pelo protocolo [A2A](https://a2a-protocol.org/) 1.0, com o SDK oficial `a2a-sdk`. A camada é aditiva: `a2a_servidor.py` chama `agente.analisar()`, a mesma função usada pela interface e pela avaliação, sem alterar os grafos, o MCP ou a comparação entre arquiteturas.

O cenário é o de uma ouvidoria ou de outro sistema municipal com agente próprio, que recebe relatos por outros canais e precisa de uma sugestão de categoria, urgência e órgão. Esse agente lê o Agent Card em `/.well-known/agent-card.json`, encontra a skill `triar_ocorrencia` e envia uma mensagem com o relato em texto e, opcionalmente, uma parte de dados `{"modo": "workflow" | "agente" | "multiagente"}`. O padrão é `workflow`, a arquitetura adotada no atendimento. A resposta é uma Task A2A: `completed` com um artefato JSON (categoria, urgência, setor, tokens e custo estimado) ou `rejected` com o motivo.

Medidas de segurança da camada A2A:
- O relato passa pelo mesmo `limpar()` da interface: limite de tamanho, filtro de instruções ao sistema e remoção parcial de e-mails e telefones. Pedidos recusados terminam em `rejected`.
- O modo vem de uma lista fechada. Nenhum outro campo do pedido chega às ferramentas.
- O agente só classifica. Não grava na fila nem apoia protocolos; o registro continua exigindo a confirmação humana na interface.
- O modelo da Groq só é usado quando o servidor tem `A2A_TOKEN` definido, e o endpoint JSON-RPC exige `Authorization: Bearer <token>`. O card continua público para descoberta e declara o esquema Bearer. Sem token, o servidor responde só com as regras locais e não consome a cota.
- Erros internos são devolvidos apenas pelo nome da exceção, sem chaves, URLs ou pilha. O texto do relato não é devolvido.

Execução local, em dois terminais:

    python a2a_servidor.py
    python a2a_cliente.py "Poste com fio energizado no chão" workflow

`A2A_PORTA` (padrão 8100), `A2A_HOST` (padrão 127.0.0.1) e `A2A_URL` ajustam o endereço anunciado no card. `test_a2a.py` sobe o servidor em memória e verifica o card, a triagem, a recusa de injeção e de modo desconhecido e a exigência do token. O servidor A2A não faz parte do deploy no Streamlit Community Cloud, que expõe apenas a porta da interface; ele roda localmente ou em outra hospedagem.

## Execução local
Use Python 3.11 ou 3.12. Na pasta do projeto, execute python -m pip install -r requirements.txt, python -m unittest -v e python -m streamlit run app.py. Sem GROQ_API_KEY ou APP_PASSWORD a aplicação usa regras simples. Para ativar o modelo no PowerShell, antes de iniciar, execute

    $env:APP_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Senha da equipe' -AsSecureString)).Password
    $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Nova chave' -AsSecureString)).Password

## Groq no Streamlit

Em Manage app → Settings → Secrets, substitua a linha da chave antiga por GROQ_API_KEY e preserve APP_PASSWORD. Não coloque a chave em relatos ou arquivos versionados. Após salvar, digite a senha na barra lateral. Faça uma análise e confirme que o número de tokens é positivo.

O cliente ChatOpenAI usa o [endpoint compatível da Groq](https://console.groq.com/docs/openai) com o modelo openai/gpt-oss-120b. A chave pertence à Groq. Chamadas de ferramentas e respostas JSON validadas por Pydantic ocorrem em etapas separadas. O intervalo mínimo de 6 segundos por processo reduz picos, sem garantir a disponibilidade da cota. A latência inclui essa espera. Os valores em USD são equivalentes comerciais estimados a US$ 0,33 e US$ 0,71 por milhão de tokens de entrada e saída, respectivamente, sem cache. Não representam a fatura do plano gratuito.

## Decisões
O workflow sempre busca palavras-chave e estima impacto antes de classificar. O agente escolhe consultas via function calling, com até três rodadas. No multiagente dois especialistas recebem contextos separados e o supervisor revisa os pareceres. A mesma política, o mesmo modelo e as mesmas funções permitem comparar o efeito da orquestração. A separação por papéis aumenta chamadas e pode propagar erros. Os destinos são definidos pelo código para impedir que o modelo escolha endereços externos.

## Avaliação
Execute `python avaliar.py` com a chave ativa. A avaliação usa 10 relatos sintéticos por arquitetura, totalizando 30 execuções de classificação. Cada execução pode gerar mais de uma chamada ao modelo, especialmente nos modos agente e multiagente. O acerto exige categoria e urgência corretas simultaneamente; o setor decorre da categoria. `resultados.json` é atualizado com os casos, falhas e médias por solicitação. O custo é uma estimativa sem descontos de cache, calculada sobre o consumo informado pela API. Falhas contam como erro. A ordem dos casos é fixa; o conjunto pequeno não mede generalização. Os resultados existentes foram gerados com uma versão anterior de 15 casos e não representam a lista atual: rode a avaliação novamente antes de divulgar métricas. Os testes locais cobrem regras, filtragem, proteção parcial de dados, persistência e os três grafos com modelo simulado. As regras foram ajustadas aos exemplos, portanto os testes também não medem generalização.

## Limites e deploy
O filtro de comandos e a remoção parcial de dados pessoais são insuficientes para dados reais. Os testes incluem negação, múltiplas ocorrências e linguagem indireta. A expressão “não há vítima” ainda aciona urgência crítica na busca por palavras. A confirmação humana permite corrigir ambos. Somente o botão grava na fila. Não publique o banco.

## Publicação no Streamlit Community Cloud
1. Crie um repositório do grupo no GitHub. Envie o conteúdo desta pasta na raiz, incluindo .github, .gitignore e documentos/carta-servicos-urbana.pdf. Nunca envie credenciais, bancos ou ambientes virtuais.
2. Confira a execução em Actions. O teste de integração usa um modelo simulado e o LangGraph real. Ele não estima desempenho do modelo da Groq.
3. Acesse https://share.streamlit.io/ e escolha Create app. Informe repositório, branch main e app.py. Escolha Python 3.12 nas configurações avançadas. Sem segredos, o site oferece apenas a demonstração local.
4. Em Secrets, use o formato abaixo substituindo os dois valores antes de salvar. A senha restringe chamadas à API. O modo de demonstração continua disponível. Use acesso restrito na fase de testes.
    
        GROQ_API_KEY = "sua nova chave"
        APP_PASSWORD = "senha longa exclusiva"

5. Clique em Deploy. Teste com dados fictícios, confira o indicador LangGraph e confirme um protocolo. O SQLite pode ser perdido ao reiniciar a hospedagem. Não é um serviço de emergência.
6. Para a avaliação, execute localmente com a chave em variável de ambiente e rode `python avaliar.py`. Com a Groq autenticada, escolha Workflow, Agente único ou Multiagente na barra lateral. A avaliação não roda no deploy; faça-a localmente e atualize os resultados publicados manualmente.

**URL de demonstração** — https://cidade-em-dia-ufrn.streamlit.app/

Em operação real seriam necessários autenticação de operadores, limites de uso, banco persistente, política de retenção e integração autorizada com a prefeitura.
