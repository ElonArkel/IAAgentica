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
| Labs 04 e 05 | avaliar.py compara os três modos com os mesmos casos e ferramentas |

O supervisor roteia em ordem determinística e usa o modelo para revisar a decisão final. Os especialistas têm prompts e esquemas próprios. O estado dura uma solicitação. A sessão guarda a proposta e o histórico de protocolos. A revisão humana ocorre na interface depois do grafo. O RAG usa recuperação lexical BM25 sobre a Carta de Serviços da URBANA, sem embeddings ou base vetorial. O modelo recebe os trechos e suas páginas como contexto; a interface exibe as referências recuperadas. O documento contém informações operacionais antigas, usadas apenas para identificar o escopo dos serviços. Não há servidores MCP nem comunicação A2A.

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
Execute python avaliar.py com a chave ativa. A avaliação atual usa 15 relatos sintéticos por arquitetura, até 105 chamadas à Groq. O acerto exige categoria e urgência corretas simultaneamente. O setor decorre da categoria. resultados.json guarda casos, falhas e médias por solicitação. Custo estimado sem descontos de cache, limitado ao consumo retornado pela API. Falhas contam como erro. Repita se houver indisponibilidade. Priorize acerto, examine erros críticos e desempate por custo e latência. O conjunto pequeno e a ordem fixa limitam generalizações. Os testes locais cobrem regras, filtragem, proteção parcial de dados, persistência e os três grafos com modelo simulado. As regras foram ajustadas aos exemplos, logo isso não mede generalização. A tabela e resultados.json abaixo registram a rodada histórica de 12 casos, anterior ao RAG e à expansão das categorias. Execute python slides.py para gerar slides.pdf com as métricas disponíveis.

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
6. Para a avaliação, execute localmente com a chave em variável de ambiente. No PowerShell execute python avaliar.py e python slides.py. Atualize a tabela e a conclusão do relatório com resultados.json. O seletor de modo começa em workflow; com a Groq autenticada, escolha Workflow, Agente único ou Multiagente na barra lateral. Envie os slides atualizados ao GitHub.

**URL de demonstração** — https://cidade-em-dia-ufrn.streamlit.app/

| Modo | Acerto conjunto | Tokens médios | Segundos médios | USD médio |
|---|---|---|---|---|
| Workflow | 9/12 (75,00%) | 501,17 | 5,533 | 0,00022125 |
| Agente | 7/12 (58,33%) | 1.195,08 | 17,027 | 0,00049102 |
| Multiagente | 6/12 (50,00%) | 1.224,08 | 17,982 | 0,00050959 |

### Por que o atendimento usa workflow

Os resultados abaixo foram coletados antes da inclusão do RAG da Carta da URBANA e da expansão das categorias. Eles registram uma rodada de 12 casos e não medem a versão atual.

[Resultados individuais](resultados.json) · [Apresentação](slides.pdf) · [Código avaliado](https://github.com/ElonArkel/IAAgentica/tree/5e768eeb03e2033d5a54f7c4cb1e715be19e88b2)

Em 12/12/2026, executamos 36 análises pelo Streamlit com GPT-OSS 120B na Groq. O workflow obteve mais acertos com menos tokens e menor espera média. A aplicação usa esse fluxo por padrão e o laboratório autenticado mantém as três estratégias para comparação.

- O workflow acertou 12 categorias e 9 urgências. Rebaixou de média para baixa a prioridade de um buraco pequeno, de uma coleta atrasada e de um buraco sem risco de acidente.
- O agente acertou 11 categorias e 8 urgências. No caso de lixo e fio energizado, reconheceu a urgência crítica, mas escolheu Ouvidoria em vez de Iluminação Pública.
- O multiagente acertou 12 categorias e 6 urgências. Todas as divergências foram de média para baixa. A revisão do supervisor não resolveu esse problema.
- O conjunto é pequeno, sintético e foi executado apenas uma vez na ordem apresentada. A primeira chamada do fluxo fixo teve menos espera. A comparação inclui o controle de requisições e não isola o tempo de inferência.

Antes do lote, a API rejeitou requisições com esquema estrito. A execução registrada usa modo JSON e validação local. Não foram incluídas as tentativas preliminares nem o teste de Igapó. Os 36 casos registrados terminaram sem erro da API. Os custos são estimativas comerciais. Para uma nova rodada, explicitar que falhas comuns de manutenção têm urgência média e avaliar com relatos inéditos revisados por atendentes.

Em operação real seriam necessários autenticação de operadores, limites de uso, banco persistente, política de retenção e integração autorizada com a prefeitura.
