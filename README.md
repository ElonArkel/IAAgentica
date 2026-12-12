# Cidade em Dia

[Abrir a aplicação no Streamlit](https://cidade-em-dia-ufrn.streamlit.app/)
Projeto de IA Agêntica 2026.2 • Protótipo para moradores e atendentes de ouvidoria.

O morador descreve um problema e informa uma referência. A interface mostra uma sugestão editável. A confirmação grava o pedido numa fila SQLite por setor, com protocolo único. Não há integração oficial. As categorias, urgências e competências são hipóteses didáticas em agente.py. A localização fica fora da chamada à Groq.

## Referência e implementação

| Aula ou laboratório | Aplicação em grafos.py |
|---|---|
| 09 - Workflows with LangGraph | StateGraph com busca e classificação em sequência |
| 10 - Agents with LangGraph | MessagesState, bind_tools, ToolNode, arestas condicionais e limite de rodadas |
| 17 - Supervisor and Hierarchies | Command transfere a execução aos especialistas e devolve o controle ao supervisor |
| Labs 04 e 05 | avaliar.py compara os três modos com os mesmos casos e ferramentas |

O supervisor roteia em ordem determinística e usa o modelo para revisar a decisão final. Os especialistas têm prompts e esquemas próprios. O estado dura uma solicitação. A sessão guarda a proposta e o histórico de protocolos. A revisão humana ocorre na interface depois do grafo. A busca é lexical, sem base vetorial. Não há servidores MCP nem comunicação A2A.

## Execução local
Use Python 3.11 ou 3.12. Na pasta do projeto, execute python -m pip install -r requirements.txt, python -m unittest -v e python -m streamlit run app.py. Sem GROQ_API_KEY ou APP_PASSWORD a aplicação usa regras simples. Para ativar o modelo no PowerShell, antes de iniciar, execute

    $env:APP_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Senha da equipe' -AsSecureString)).Password
    $env:GROQ_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Nova chave' -AsSecureString)).Password

## Groq no Streamlit

Em Manage app → Settings → Secrets, substitua a linha da chave antiga por GROQ_API_KEY e preserve APP_PASSWORD. Não coloque a chave em relatos ou arquivos versionados. Após salvar, digite a senha na barra lateral. Faça uma análise e confirme que o número de tokens é positivo.

O cliente ChatOpenAI usa o [endpoint compatível da Groq](https://console.groq.com/docs/openai) com o modelo openai/gpt-oss-120b. A chave pertence à Groq. Chamadas de ferramentas e respostas com esquema estrito ocorrem em etapas separadas. O intervalo mínimo de 6 segundos por processo reduz picos, sem garantir a disponibilidade da cota. A latência inclui essa espera. Os valores em USD são equivalentes comerciais estimados a US$ 0,33 e US$ 0,71 por milhão de tokens de entrada e saída, respectivamente, sem cache. Não representam a fatura do plano gratuito.

## Decisões
O workflow sempre busca palavras-chave e estima impacto antes de classificar. O agente escolhe consultas via function calling, com até três rodadas. No multiagente dois especialistas recebem contextos separados e o supervisor revisa os pareceres. A mesma política, o mesmo modelo e as mesmas funções permitem comparar o efeito da orquestração. A separação por papéis aumenta chamadas e pode propagar erros. Os destinos são definidos pelo código para impedir que o modelo escolha endereços externos.

## Avaliação
Execute python avaliar.py com a chave ativa. São 12 relatos sintéticos por arquitetura, até 84 chamadas à Groq. O acerto exige categoria e urgência corretas simultaneamente. O setor decorre da categoria. resultados.json guarda casos, falhas e médias por solicitação. Custo estimado sem descontos de cache, limitado ao consumo retornado pela API. Falhas contam como erro. Repita se houver indisponibilidade. Priorize acerto, examine erros críticos e desempate por custo e latência. O conjunto pequeno e a ordem fixa limitam generalizações. Nos testes locais passaram os 12 relatos por regras, filtragem, proteção parcial de dados e persistência. As regras foram ajustadas aos exemplos, logo isso não mede generalização. Ainda não há resultados de API medidos nem arquitetura vencedora. Execute python slides.py para gerar slides.pdf com as métricas disponíveis.

## Limites e deploy
O filtro de comandos e a remoção parcial de dados pessoais são insuficientes para dados reais. Os testes incluem negação, múltiplas ocorrências e linguagem indireta. A expressão “não há vítima” ainda aciona urgência crítica na busca por palavras. A confirmação humana permite corrigir ambos. Somente o botão grava na fila. Não publique o banco.

## Publicação no Streamlit Community Cloud
1. Crie um repositório do grupo no GitHub. Envie o conteúdo desta pasta na raiz, incluindo .github e .gitignore. Nunca envie credenciais, bancos ou ambientes virtuais.
2. Confira a execução em Actions. O teste de integração usa um modelo simulado e o LangGraph real. Ele não estima desempenho do modelo da Groq.
3. Acesse https://share.streamlit.io/ e escolha Create app. Informe repositório, branch main e app.py. Escolha Python 3.12 nas configurações avançadas. Sem segredos, o site oferece apenas a demonstração local.
4. Em Secrets, use o formato abaixo substituindo os dois valores antes de salvar. A senha restringe chamadas pagas. O modo de demonstração continua disponível. Use acesso restrito na fase de testes.
    
        GROQ_API_KEY = "sua nova chave"
        APP_PASSWORD = "senha longa exclusiva"

5. Clique em Deploy. Teste com dados fictícios, confira o indicador LangGraph e confirme um protocolo. O SQLite pode ser perdido ao reiniciar a hospedagem. Não é um serviço de emergência.
6. Para a avaliação, execute localmente com a chave em variável de ambiente. No PowerShell execute python avaliar.py e python slides.py. Atualize a tabela e a conclusão do relatório com resultados.json. Fixe ARQUITETURA nos Secrets em workflow, agente ou multiagente conforme as medições. Envie os slides atualizados ao GitHub.

**URL de demonstração** — https://cidade-em-dia-ufrn.streamlit.app/

| Modo | Acerto conjunto | Tokens médios | Segundos médios | USD médio |
|---|---|---|---|---|
| Workflow | pendente | — | — | — |
| Agente | pendente | — | — | — |
| Multiagente | pendente | — | — | — |

Em operação real seriam necessários autenticação de operadores, limites de uso, banco persistente, política de retenção e integração autorizada com a prefeitura.
