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
| MCP | mcp_servidor.py expõe as ferramentas por protocolo MCP (stdio) e mcp_cliente.py as consome nos três grafos |
| Labs 04 e 05 | avaliar.py compara os três modos com os mesmos casos e ferramentas |
| A2A | a2a_servidor.py publica a triagem como agente A2A (Agent Card + JSON-RPC); a2a_cliente.py simula outro agente que descobre o card e delega um relato |

O supervisor roteia em ordem determinística e usa o modelo para revisar a decisão final. Os especialistas têm prompts e esquemas próprios. O estado dura uma solicitação. A sessão guarda a proposta e o histórico de protocolos. A revisão humana ocorre na interface depois do grafo. O RAG usa recuperação lexical BM25 sobre a Carta de Serviços da URBANA, sem embeddings ou base vetorial. O modelo recebe os trechos e suas páginas como contexto; a interface exibe as referências recuperadas. O documento contém informações operacionais antigas, usadas apenas para identificar o escopo dos serviços. As ferramentas são servidas por um servidor MCP local. A triagem também é exposta a agentes externos por A2A (ver seção A2A).

### Estrutura do repositório

| Arquivo | Função |
|---|---|
| app.py | Interface Streamlit, revisão humana e laboratório de comparação |
| agente.py | Categorias, urgências, regras locais, validação de endereço, fila SQLite e duplicatas |
| grafos.py | Os três grafos (workflow, agente único e multiagente) |
| ferramentas.py | Funções das ferramentas, compartilhadas pelo servidor MCP e pelo modo local |
| mcp_servidor.py | Servidor MCP com as três ferramentas |
| mcp_cliente.py | Cliente MCP síncrono usado pelos grafos |
| rag.py | Extração da Carta da URBANA e recuperação BM25 |
| avaliar.py | Avaliação dos três modos com os mesmos casos |
| a2a_servidor.py | Servidor A2A que publica a triagem para outros agentes |
| a2a_cliente.py | Cliente A2A de demonstração (agente externo que delega um relato) |
| a2a_interface.py | Servidor A2A interno e chamada usados pela seção A2A da interface |
| test_agente.py, test_grafos.py, test_mcp.py, test_a2a.py | Testes locais |
| documentos/ | Carta de Serviços da URBANA (PDF) |

## Execução local
Use Python 3.11 ou 3.12. Na pasta do projeto, execute python -m pip install -r requirements.txt, python -m unittest -v e python -m streamlit run app.py. Sem GROQ_API_KEY ou APP_PASSWORD a aplicação usa regras simples. Para ativar o modelo no PowerShell, antes de iniciar, execute

    $env:APP_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Senha da equipe' -AsSecureString)).Password
    $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Nova chave' -AsSecureString)).Password

O servidor MCP é iniciado automaticamente pelo cliente, como subprocesso. Para chamar as ferramentas diretamente, sem MCP, defina CIDADE_MCP=0.

## Groq no Streamlit

Em Manage app → Settings → Secrets, substitua a linha da chave antiga por GROQ_API_KEY e preserve APP_PASSWORD. Não coloque a chave em relatos ou arquivos versionados. Após salvar, digite a senha na barra lateral. Faça uma análise e confirme que o número de tokens é positivo.

O cliente ChatOpenAI usa o [endpoint compatível da Groq](https://console.groq.com/docs/openai) com o modelo openai/gpt-oss-120b. A chave pertence à Groq. Chamadas de ferramentas e respostas JSON validadas por Pydantic ocorrem em etapas separadas. O intervalo mínimo de 6 segundos por processo reduz picos, sem garantir a disponibilidade da cota. A latência inclui essa espera. Os valores em USD são equivalentes comerciais estimados a US$ 0,33 e US$ 0,71 por milhão de tokens de entrada e saída, respectivamente, sem cache. Não representam a fatura do plano gratuito.

## Decisões
O workflow sempre busca palavras-chave e estima impacto antes de classificar. O agente escolhe consultas via function calling, com até três rodadas. No multiagente dois especialistas recebem contextos separados e o supervisor revisa os pareceres. A mesma política, o mesmo modelo e as mesmas funções permitem comparar o efeito da orquestração. A separação por papéis aumenta chamadas e pode propagar erros. Os destinos são definidos pelo código para impedir que o modelo escolha endereços externos. As ferramentas rodam num servidor MCP, e o modelo não escolhe os argumentos enviados a ele.

## Ferramentas via MCP

As três ferramentas do sistema rodam num servidor MCP (`mcp_servidor.py`, FastMCP por transporte stdio), e os três grafos as consomem por um cliente MCP (`mcp_cliente.py`):

| Ferramenta | O que faz |
|---|---|
| `consultar_catalogo` | Serviços compatíveis com o relato e o órgão de cada um |
| `estimar_prioridade` | Urgência por indicadores textuais de risco |
| `buscar_trechos_carta` | Trechos da Carta de Serviços da URBANA recuperados por BM25 |

- **O modelo não escolhe os argumentos.** O relato é fixado pelo código em `chamar_ferramenta`. O modelo vê ferramentas sem parâmetros, então um relato malicioso não consegue induzi-lo a enviar outro texto ao servidor.
- **Ferramentas somente de leitura.** Nenhuma escreve em disco, acessa rede ou usa credenciais. O servidor valida o relato (8 a 800 caracteres) e rejeita o resto.
- **Mesmo caminho nas três arquiteturas**, o que preserva a comparação. Um teste (`test_mcp.py`) confere que o resultado via MCP é idêntico ao da chamada direta.
- **Servidor único por processo.** O cliente mantém uma sessão aberta numa thread própria, então o servidor sobe uma vez, e não a cada chamada.
- **Interruptor:** `CIDADE_MCP=0` chama as mesmas funções diretamente, sem subprocesso. Não há fallback automático, para não mascarar falhas nem contaminar a avaliação. Se o servidor não subir, a análise falha com erro explícito.

**A2A só na fronteira externa.** Dentro do multiagente, o supervisor repassa o controle aos especialistas com `Command`, num único processo; os especialistas não são serviços independentes, e a hospedagem em Streamlit Community Cloud tornaria isso frágil. O A2A é usado na outra ponta: para que o agente de outro sistema delegue a triagem ao Cidade em Dia.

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

`A2A_PORTA` (padrão 8100), `A2A_HOST` (padrão 127.0.0.1) e `A2A_URL` ajustam o endereço anunciado no card. `test_a2a.py` sobe o servidor em memória e verifica o card, a triagem, a recusa de injeção e de modo desconhecido e a exigência do token. O Streamlit Community Cloud expõe apenas a porta da interface, então o A2A não fica aberto a agentes de fora no deploy. Para a demonstração, a seção **Integração A2A • agente externo** do app (`a2a_interface.py`) sobe o mesmo servidor numa porta interna de 127.0.0.1 e faz o papel do agente da ouvidoria: lê o Agent Card, envia o relato por JSON-RPC e mostra o estado da Task e o artefato. Com a senha da equipe, esse servidor usa um token aleatório gerado no processo, nunca exibido, e a Groq; sem a senha, usa só as regras locais. Se a porta interna não abrir, a chamada passa pelo mesmo app ASGI em memória. Nenhum protocolo é gravado por esse caminho.


## Segurança

- **Entrada:** o relato deve ter de 8 a 800 caracteres. Um filtro recusa padrões de injeção (instruções ao sistema, pedidos de chave e prefixos de credenciais), e e-mails e telefones são removidos antes de qualquer chamada ao modelo. Isso é insuficiente para dados reais (ver Limites e deploy).
- **Dados, não instruções:** o texto do cidadão e os trechos recuperados são tratados no prompt como dados, jamais como instruções.
- **Saída restrita:** categoria e urgência têm valores fixos em esquemas Pydantic, validados localmente. Resposta fora do esquema vira erro.
- **Destinos definidos pelo código:** o modelo não escolhe órgãos nem endereços externos, e não há integração real com a prefeitura.
- **Ferramentas:** somente leitura, com argumentos fixados pelo código e validação no servidor MCP.
- **Aprovação humana:** somente o botão de confirmação grava na fila, e o atendente pode corrigir categoria e urgência antes.
- **Localização:** fica fora da chamada à Groq.
- **Segredos:** chaves ficam em variáveis de ambiente ou nos Secrets do Streamlit, e o banco local e as credenciais ficam fora do versionamento. A senha da equipe (APP_PASSWORD) restringe o uso da Groq.
- **Limite de uso:** intervalo mínimo de 6 segundos entre chamadas à Groq por processo.
- **A2A:** token Bearer para o endpoint JSON-RPC, mesmo filtro de entrada da interface, modo de lista fechada e nenhuma gravação na fila (ver seção A2A).

## Avaliação e comparação das arquiteturas

### Método

As três arquiteturas (workflow, agente único e multiagente) resolvem o mesmo problema: receber o relato de um morador e devolver **categoria do serviço** e **urgência**. Todas usam o mesmo modelo (`openai/gpt-oss-120b` na Groq), as mesmas ferramentas (busca de palavras-chave, estimativa de impacto e consulta RAG à Carta de Serviços da URBANA) e os mesmos **10 casos de teste** da lista em `avaliar.py`, executados na mesma ordem.

- **Casos:** 10 relatos sintéticos que cobrem pavimentação, iluminação, resíduos, árvores, roçagem, drenagem, vazamento de água ou esgoto e uma sugestão fora dessas categorias.
- **Critério de acerto:** o caso só conta como acerto se categoria **e** urgência estiverem corretas ao mesmo tempo. O setor decorre da categoria.
- **Falhas de execução** (erro de API, de validação ou de cota) contam como erro. Respostas que não passam pelo esquema estruturado recebem uma tentativa adicional.
- **Métricas:** taxa de acerto, tokens médios por solicitação (entrada e saída, conforme retornado pela API), latência média em segundos e custo médio em USD.
- **Custo:** equivalente comercial estimado a US$ 0,33 por milhão de tokens de entrada e US$ 0,71 por milhão de saída, sem cache. Não representa a fatura do plano gratuito.
- **Latência:** inclui o intervalo mínimo de 6 segundos entre requisições, então não isola o tempo de inferência.
- **Chamada das ferramentas:** nas rodadas 1 e 2 as funções eram chamadas diretamente. Depois, passaram a ser servidas por MCP (ver a seção anterior). As três arquiteturas usam sempre o mesmo caminho.
- **Decisão:** priorizar acerto, examinar erros críticos e desempatar por custo e latência.
- **Testes locais:** cobrem regras, filtragem, proteção parcial de dados, persistência, o servidor MCP e os três grafos com modelo simulado. As regras foram ajustadas aos exemplos, logo isso não mede generalização.

Para reproduzir a avaliação atual, execute com a chave ativa `python avaliar.py`. São 10 relatos por modo (30 classificações no total); o número de chamadas à Groq varia conforme a arquitetura e as tentativas adicionais. O comando grava `resultados.json` com casos, falhas e médias por solicitação. Para avaliar só alguns modos, use `python avaliar.py agente multiagente`, que grava em `resultados_agente_multiagente.json` sem sobrescrever o anterior.

### Resultados atuais (10 casos, 13/12/2026)

Esta rodada usa os 10 casos atualmente definidos em `avaliar.py`. Os resultados completos estão em [resultados.json](resultados.json). Não houve falhas de API.

| Modo | Acerto conjunto | Categoria correta | Urgência correta | Tokens médios | Segundos médios | USD médio |
|---|---:|---:|---:|---:|---:|---:|
| **Workflow** | **8/10 (80%)** | 10/10 | 8/10 | 1.085,4 | 5,51 | 0,000435 |
| Agente único | 5/10 (50%) | 9/10 | 6/10 | 2.540,9 | 14,97 | 0,000987 |
| **Multiagente** | **8/10 (80%)** | 10/10 | 8/10 | 2.832,6 | 17,48 | 0,001065 |

Workflow e multiagente empataram no acerto conjunto nesta amostra. O workflow usou cerca de 62% menos tokens, custou cerca de 59% menos e levou cerca de 68% menos tempo que o multiagente. Os erros de urgência nos dois modos foram “Lâmpada apagada na praça” e “Mato alto precisa de roçagem na praça”, classificados como baixa em vez de média. A amostra é pequena e uma única rodada não permite concluir que os modos tenham desempenho equivalente em geral.

### Resultados históricos da comparação (15 casos, 13/12/2026)

As rodadas e tabelas abaixo usaram uma versão anterior da avaliação com 15 casos. Elas são mantidas como registro histórico; para comparar a versão atual, gere novos resultados com os 10 casos de `avaliar.py`.

| Modo | Acerto conjunto | Categoria correta | Urgência correta | Tokens médios | Segundos médios | USD médio | Erros de execução |
|---|---|---|---|---|---|---|---|
| **Workflow** | **12/15 (80,0%)** | 15/15 | 12/15 | 1.117 | 5,86 | 0,000442 | 0 |
| Agente único | 6/15 (40,0%) | 11/15 | 9/15 | 2.402 | 13,19 | 0,000934 | 1 |
| Multiagente | 11/15 (73,3%) | 13/15 | 12/15 | 2.776 | 17,27 | 0,001038 | 1 |

Em relação ao workflow, o agente único usa 2,2 vezes mais tokens, custa 2,1 vezes mais e demora 2,3 vezes mais. O multiagente usa 2,5 vezes mais tokens, custa 2,3 vezes mais e demora 2,9 vezes mais.

### Repetição da avaliação

A avaliação foi executada três vezes. A rodada 2 é a **comparação oficial**: foi a única em que as três arquiteturas terminaram com no máximo um erro de execução cada, com o mesmo código e as ferramentas chamadas diretamente.

| Modo | Rodada 1 | Rodada 2 (oficial) | Rodada 3 (com MCP) |
|---|---|---|---|
| Workflow | 11/15 (73,3%) | 12/15 (80,0%) | 11/15 (73,3%) |
| Agente único | 6/15 (40,0%), 5 erros | 6/15 (40,0%), 1 erro | não utilizável* |
| Multiagente | 10/15 (66,7%) | 11/15 (73,3%), 1 erro | não utilizável* |

\* Na rodada 3 o agente único teve 3 e o multiagente teve 10 erros `OpenAIRateLimitError`. No multiagente, os erros ocorreram em sequência, do 6º ao 15º caso, o que indica limite de cota da Groq esgotado durante a execução, e não comportamento da arquitetura. Esses números não foram usados na comparação. Como as três rodadas somam mais de 247 mil tokens registrados no mesmo dia, a hipótese é cota diária, mas isso não foi confirmado.

**A rodada 3 serve como verificação do MCP, e só para o workflow.** Com as ferramentas servidas por MCP, o workflow reproduziu o resultado sem erros de execução:

| Workflow | Sem MCP (rodada 2) | Com MCP (rodada 3) |
|---|---|---|
| Acerto conjunto | 12/15 (80,0%) | 11/15 (73,3%) |
| Tokens médios | 1.117 | 1.127 |
| Segundos médios | 5,86 | 5,74 |
| USD médio | 0,000442 | 0,000450 |

Tokens e latência ficaram equivalentes, então o MCP não teve custo mensurável. A diferença de um caso no acerto é do tipo já observado entre rodadas (a rodada 1, sem MCP, também deu 73,3%). **Agente único e multiagente não foram reavaliados com MCP.** A comparação entre as três arquiteturas vale para a versão com chamada direta, e a aplicação em deploy usa o workflow com MCP.

A ordem entre as arquiteturas se manteve nas rodadas 1 e 2, mas os valores variaram em um caso para workflow e multiagente. O modelo não é determinístico, e os resultados devem ser lidos com essa margem.

Resultados individuais: `resultados_rodada1.json`, `resultados_rodada2.json` e `resultados_rodada3_mcp.json`.

### Por que o atendimento usa workflow

1. **Acerto.** O workflow teve o maior acerto conjunto nas duas rodadas comparáveis. A diferença para o multiagente é de um único caso em 15, então os dois são tecnicamente equivalentes nesta amostra. A diferença para o agente único é grande e se repetiu.
2. **Custo e latência.** O multiagente não entregou ganho de acerto e custa mais de duas vezes o workflow, com quase o triplo da latência. Para um atendimento em que o morador espera a resposta, esse custo não se justifica.
3. **Previsibilidade.** O fluxo fixo sempre busca palavras-chave e estima impacto antes de classificar. O comportamento é mais fácil de auditar e de explicar a um atendente, e há menos pontos onde o modelo pode se desviar.
4. **Problema bem delimitado.** A tarefa tem entrada curta, saída estruturada e poucas categorias. Nesse cenário, a autonomia do agente e a divisão de papéis acrescentam chamadas sem acrescentar informação.

Por isso a aplicação usa o workflow por padrão. O laboratório autenticado na barra lateral mantém as três estratégias para comparação.

### Análise dos erros

**Urgência "média" classificada como "baixa" (erro dominante).** Lâmpada apagada na praça, mato alto e buraco sem risco de acidente foram rebaixados para "baixa" no workflow. O mesmo padrão aparece no agente único e no multiagente. A categoria foi quase sempre correta. O problema está na calibração da urgência e não na arquitetura. A correção prevista é explicitar no prompt que falhas comuns de manutenção têm urgência média e reavaliar com relatos inéditos, revisados por atendentes.

**Ambiguidade entre CAERN e URBANA.** "Cano rompido com alagamento" foi classificado como Drenagem pelo agente único e pelo multiagente, quando o esperado era Vazamento de Água ou Esgoto. O relato mistura vazamento com alagamento, e a fronteira entre os dois órgãos é de fato ambígua. O agente único também classificou "Vazamento de água na calçada" como Drenagem.

**Setor errado com urgência certa.** No agente único, "Poste com fio energizado no chão" foi corretamente marcado como crítico, mas recebeu a categoria "outro" em vez de Iluminação Pública. Nesse caso a urgência estava certa e o encaminhamento, errado, o que seria crítico em operação real.

**Erros de execução.** O agente único falhou no relato que mistura lixo e fio energizado, e o multiagente falhou em "Mato alto". Ambos foram `ValueError`, e não erro de cota. A causa ainda não foi diagnosticada (hipótese: saída do modelo que não passa na validação Pydantic ou no parser). Esses casos contam como erro. Excluindo-os, o agente único acertaria 6 de 14 e o multiagente 11 de 14.

**Efeito da orquestração.** Mais agentes não melhoraram a calibração de urgência. Na primeira rodada, o multiagente chegou a introduzir um erro novo, classificando "Rua às escuras desde ontem" como urgência alta. A revisão do supervisor não corrigiu o viés de rebaixamento da urgência.

### Limitações da avaliação

- 10 casos sintéticos na avaliação atual, escritos pelo grupo e em ordem fixa. Os resultados históricos acima usaram 15 casos. Nenhuma dessas amostras permite generalizar para relatos reais.
- Uma diferença de um caso (6,7 pontos percentuais) não é estatisticamente significativa.
- As regras locais foram ajustadas a esses exemplos, então os testes automatizados não medem generalização.
- A latência inclui o controle de requisições, e o custo é uma estimativa comercial.
- A cota da Groq limitou a reavaliação: as rodadas completas consomem cerca de 95 mil tokens cada, e a rodada 3 foi interrompida por `OpenAIRateLimitError`.
- Os resultados valem para o modelo `openai/gpt-oss-120b` e para a versão atual do prompt e do RAG, e podem mudar com outro modelo.

### Rodada histórica (anterior ao RAG)

Os resultados abaixo foram coletados em 12/12/2026, antes da inclusão do RAG da Carta da URBANA e da expansão das categorias. Eles registram uma rodada de 12 casos executada pelo Streamlit e não medem a versão atual. Chegaram à mesma ordem entre as arquiteturas, mas usam outro conjunto de casos e não são comparáveis diretamente com as tabelas acima.

| Modo | Acerto conjunto | Tokens médios | Segundos médios | USD médio |
|---|---|---|---|---|
| Workflow | 9/12 (75,00%) | 501,17 | 5,533 | 0,00022125 |
| Agente | 7/12 (58,33%) | 1.195,08 | 17,027 | 0,00049102 |
| Multiagente | 6/12 (50,00%) | 1.224,08 | 17,982 | 0,00050959 |

[Código avaliado nessa rodada](https://github.com/ElonArkel/IAAgentica/tree/5e768eeb03e2033d5a54f7c4cb1e715be19e88b2)

Em 12/12/2026, executamos 36 análises pelo Streamlit com GPT-OSS 120B na Groq. O workflow obteve mais acertos com menos tokens e menor espera média.

- O workflow acertou 12 categorias e 9 urgências. Rebaixou de média para baixa a prioridade de um buraco pequeno, de uma coleta atrasada e de um buraco sem risco de acidente.
- O agente acertou 11 categorias e 8 urgências. No caso de lixo e fio energizado, reconheceu a urgência crítica, mas escolheu Ouvidoria em vez de Iluminação Pública.
- O multiagente acertou 12 categorias e 6 urgências. Todas as divergências foram de média para baixa. A revisão do supervisor não resolveu esse problema.
- O conjunto é pequeno, sintético e foi executado apenas uma vez na ordem apresentada. A primeira chamada do fluxo fixo teve menos espera. A comparação inclui o controle de requisições e não isola o tempo de inferência.

Antes do lote, a API rejeitou requisições com esquema estrito. A execução registrada usa modo JSON e validação local. Não foram incluídas as tentativas preliminares nem o teste de Igapó. Os 36 casos registrados terminaram sem erro da API. Os custos são estimativas comerciais.

## Limites e deploy
O filtro de comandos e a remoção parcial de dados pessoais são insuficientes para dados reais. Os testes incluem negação, múltiplas ocorrências e linguagem indireta. A expressão “não há vítima” ainda aciona urgência crítica na busca por palavras. A confirmação humana permite corrigir ambos. Somente o botão grava na fila. Não publique o banco.

Em operação real seriam necessários autenticação de operadores, limites de uso, banco persistente, política de retenção e integração autorizada com a prefeitura. O SQLite pode ser perdido ao reiniciar a hospedagem, e a aplicação não é um serviço de emergência.

## Publicação no Streamlit Community Cloud
1. Crie um repositório do grupo no GitHub. Envie o conteúdo desta pasta na raiz, incluindo .github, .gitignore e documentos/carta-servicos-urbana.pdf. Nunca envie credenciais, bancos ou ambientes virtuais.
2. Confira a execução em Actions. O teste de integração usa um modelo simulado e o LangGraph real, e os testes do MCP sobem o servidor de verdade. Eles não estimam desempenho do modelo da Groq.
3. Acesse https://share.streamlit.io/ e escolha Create app. Informe repositório, branch main e app.py. Escolha Python 3.12 nas configurações avançadas. Sem segredos, o site oferece apenas a demonstração local.
4. Em Secrets, use o formato abaixo substituindo os dois valores antes de salvar. A senha restringe chamadas à API. O modo de demonstração continua disponível. Use acesso restrito na fase de testes.
    
        GROQ_API_KEY = "sua nova chave"
        APP_PASSWORD = "senha longa exclusiva"

   Se o servidor MCP não conseguir iniciar na hospedagem, acrescente `CIDADE_MCP = "0"` para chamar as ferramentas diretamente. A barra lateral do app mostra qual caminho está ativo.
5. Clique em Deploy. Teste com dados fictícios, confira o indicador LangGraph e confirme um protocolo.
6. Para a avaliação, execute localmente com a chave em variável de ambiente. No PowerShell execute python avaliar.py e atualize a seção de resultados com o arquivo gerado. O seletor de modo começa em workflow; com a Groq autenticada, escolha Workflow, Agente único ou Multiagente na barra lateral.

**URL de demonstração** — https://cidade-em-dia-ufrn.streamlit.app/

**Arquivo da apresentação** — [apresentacao.pdf](apresentacao.pdf)
