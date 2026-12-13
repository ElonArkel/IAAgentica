import unittest
from importlib.util import find_spec


@unittest.skipUnless(find_spec("langgraph"), "Instale requirements.txt")
class Grafos(unittest.TestCase):
    def test_caminhos(self):
        from grafos import construir
        from langchain_core.messages import AIMessage
        from agente import MODOS

        class Modelo:
            def bind_tools(self, *args, **kwargs):
                return self

            def invoke(self, mensagens):
                return AIMessage(
                    content="",
                    tool_calls=[dict(name="catalogo", args={}, id=str(len(mensagens)))],
                )

            def with_structured_output(self, esquema, **kwargs):
                class Resposta:
                    def invoke(self, mensagens):
                        d = {
                            "categoria": "Pavimentação e Tapa-Buracos",
                            "urgencia": "alta",
                        }
                        return {
                            "raw": AIMessage(content="ok"),
                            "parsed": esquema.model_validate(d),
                        }

                return Resposta()

        for modo in MODOS:
            with self.subTest(modo=modo):
                g = construir("Buraco bloqueia a rua", modo, [0, 0], Modelo())
                r = g.invoke({"messages": []}, {"recursion_limit": 12})
                self.assertEqual(
                    r["final"],
                    dict(categoria="Pavimentação e Tapa-Buracos", urgencia="alta"),
                )
                if modo == "agente":
                    self.assertEqual(r["rodadas"], 2)
                    self.assertEqual(r["messages"][-1].type, "tool")
                    self.assertIn("SEINFRA", r["messages"][-1].content)
