"""Servidor A2A do Cidade em Dia.

Expõe a triagem existente como um agente A2A (protocolo 1.0, JSON-RPC sobre
HTTP). Outro agente, por exemplo o de uma ouvidoria, descobre o Agent Card em
/.well-known/agent-card.json e envia o relato numa mensagem.

Esta camada não altera as arquiteturas: chama agente.analisar(), a mesma função
usada por app.py e avaliar.py. Regras de segurança desta camada:

* O relato passa por agente.limpar() (filtro de instruções e remoção parcial
  de e-mails e telefones) antes de qualquer modelo.
* O modo é escolhido de uma lista fechada (agente.MODOS); nada mais do pedido
  vira argumento de ferramenta.
* O servidor só classifica. Não grava na fila nem apoia protocolos: a
  confirmação humana continua na interface.
* O modelo da Groq só é usado com A2A_TOKEN definido e enviado pelo cliente
  como "Authorization: Bearer <token>". Sem token configurado, o servidor
  responde só com as regras locais e não gasta a cota.
* A resposta traz apenas categoria, urgência, setor e métricas; o texto do
  relato não é devolvido.

Uso:  python a2a_servidor.py            (porta 8100, ou A2A_PORTA)
"""

import asyncio
import hmac
import os

from a2a.helpers import get_data_parts, get_message_text, new_data_part, new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandlerV2
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    HTTPAuthSecurityScheme,
    SecurityRequirement,
    SecurityScheme,
    StringList,
    Task,
    TaskState,
    TaskStatus,
)
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH, PROTOCOL_VERSION_CURRENT
from starlette.applications import Starlette
from starlette.responses import JSONResponse

from agente import MODOS, MODELO, SETORES, TARIFAS, analisar

MODO_PADRAO = "workflow"  # arquitetura adotada no atendimento (README)
CAMINHO_RPC = "/"


def _token():
    return os.environ.get("A2A_TOKEN", "")


def _usa_modelo():
    """Groq só com chave e com token A2A definido no servidor."""
    return bool(os.environ.get("GROQ_API_KEY") and _token())


def cartao(url, token=None):
    """Agent Card publicado em /.well-known/agent-card.json."""
    token = _token() if token is None else token
    seguranca = {}
    requisitos = []
    if token:
        seguranca = {
            "bearer": SecurityScheme(
                http_auth_security_scheme=HTTPAuthSecurityScheme(
                    scheme="Bearer",
                    description="Token compartilhado com a equipe (A2A_TOKEN).",
                )
            )
        }
        requisitos = [SecurityRequirement(schemes={"bearer": StringList(list=[])})]
    return AgentCard(
        name="Cidade em Dia - Triagem",
        description=(
            "Classifica relatos de problemas urbanos (categoria, urgência e órgão "
            "responsável sugerido). Demonstração acadêmica: não registra protocolos, "
            "não envia nada à prefeitura e não atende emergências."
        ),
        version="1.0.0",
        supported_interfaces=[
            AgentInterface(
                url=url,
                protocol_binding="JSONRPC",
                protocol_version=PROTOCOL_VERSION_CURRENT,
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=["text/plain", "application/json"],
        default_output_modes=["application/json"],
        security_schemes=seguranca,
        security_requirements=requisitos,
        skills=[
            AgentSkill(
                id="triar_ocorrencia",
                name="Triar ocorrência urbana",
                description=(
                    "Recebe o relato em texto (8 a 800 caracteres). Opcionalmente, "
                    'uma parte de dados {"modo": "workflow" | "agente" | "multiagente"}. '
                    "Devolve um artefato JSON com categoria, urgencia, setor e métricas."
                ),
                tags=["triagem", "ouvidoria", "zeladoria"],
                examples=[
                    "Poste com fio energizado no chão",
                    "Bueiro entupido causa alagamento na rua",
                ],
                input_modes=["text/plain", "application/json"],
                output_modes=["application/json"],
            )
        ],
    )


def _ler_pedido(context: RequestContext):
    """Extrai relato e modo. Campos desconhecidos são ignorados."""
    texto = context.get_user_input().strip()
    modo = MODO_PADRAO
    if context.message is not None:
        for dado in get_data_parts(context.message.parts):
            if not isinstance(dado, dict):
                continue
            modo = dado.get("modo", modo)
            texto = texto or str(dado.get("relato", "")).strip()
    if modo not in MODOS:
        raise ValueError(f"Modo inválido. Use um destes: {', '.join(MODOS)}.")
    return texto, modo


def triar(texto, modo, online=None):
    """Chamada síncrona à triagem existente. Retorna o artefato em dict."""
    uso = [0, 0]
    online = _usa_modelo() if online is None else online
    categoria, urgencia = analisar(texto, modo, uso, offline=not online)
    entrada, saida = TARIFAS
    return {
        "categoria": categoria,
        "urgencia": urgencia,
        "setor": SETORES[categoria],
        "modo": modo if online else "regras",
        "modelo": MODELO if online else None,
        "tokens_entrada": uso[0],
        "tokens_saida": uso[1],
        "usd_estimado": (uso[0] * entrada + uso[1] * saida) / 1e6,
        "aviso": "Sugestão automática. Exige confirmação humana antes de registrar.",
    }


class TriagemExecutor(AgentExecutor):
    def __init__(self, online=None):
        self.online = online

    async def execute(self, context: RequestContext, event_queue: EventQueue):
        tarefa = context.current_task or Task(
            id=context.task_id,
            context_id=context.context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
            history=[context.message] if context.message else [],
        )
        if context.current_task is None:
            await event_queue.enqueue_event(tarefa)
        atualizador = TaskUpdater(event_queue, tarefa.id, tarefa.context_id)
        try:
            texto, modo = _ler_pedido(context)
            await atualizador.start_work()
            # analisar() é síncrono (LangGraph .invoke + cliente MCP próprio).
            resultado = await asyncio.to_thread(triar, texto, modo, self.online)
        except ValueError as e:
            # Entrada recusada pelos guardrails: mensagem curta e conhecida.
            await atualizador.reject(
                atualizador.new_agent_message([new_data_part({"erro": str(e)})])
            )
            return
        except Exception as e:
            # Não repassa detalhes internos (chaves, URLs, pilha) ao cliente.
            await atualizador.failed(
                atualizador.new_agent_message(
                    [new_data_part({"erro": f"Falha na triagem ({type(e).__name__})."})]
                )
            )
            return
        await atualizador.add_artifact(
            [new_data_part(resultado)], name="triagem"
        )
        await atualizador.complete()

    async def cancel(self, context: RequestContext, event_queue: EventQueue):
        atualizador = TaskUpdater(event_queue, context.task_id, context.context_id)
        await atualizador.cancel()


def criar_app(url="http://localhost:8100/", token=None):
    """Monta o app ASGI. token=None lê A2A_TOKEN; "" desliga o token (só regras)."""
    token = _token() if token is None else token
    card = cartao(url, token)
    online = bool(os.environ.get("GROQ_API_KEY") and token)
    manipulador = DefaultRequestHandlerV2(
        agent_executor=TriagemExecutor(online),
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    rotas = create_agent_card_routes(card) + create_jsonrpc_routes(
        manipulador, rpc_url=CAMINHO_RPC
    )
    return ExigirToken(Starlette(routes=rotas), token)


class ExigirToken:
    """Middleware ASGI: o Agent Card é público (descoberta); o RPC exige token."""

    def __init__(self, app, token=""):
        self.app = app
        self.token = token

    async def __call__(self, scope, receive, send):
        token = self.token
        if (
            scope["type"] == "http"
            and token
            and scope["path"] != AGENT_CARD_WELL_KNOWN_PATH
        ):
            enviado = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(enviado, f"Bearer {token}".encode()):
                resposta = JSONResponse({"erro": "Não autorizado"}, status_code=401)
                return await resposta(scope, receive, send)
        return await self.app(scope, receive, send)


if __name__ == "__main__":
    import uvicorn

    porta = int(os.environ.get("A2A_PORTA", "8100"))
    host = os.environ.get("A2A_HOST", "127.0.0.1")
    publico = os.environ.get("A2A_URL", f"http://localhost:{porta}/")
    print(
        "A2A com modelo da Groq" if _usa_modelo() else "A2A só com regras locais",
        f"• card em {publico.rstrip('/')}{AGENT_CARD_WELL_KNOWN_PATH}",
    )
    uvicorn.run(criar_app(publico), host=host, port=porta)
