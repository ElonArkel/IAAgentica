import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor

import ferramentas
from mcp_cliente import chamar_ferramenta, cliente

RELATOS = [
    "Poste com fio energizado no chão",
    "Cratera bloqueia a avenida",
    "Mato alto precisa de roçagem na praça",
    "Cano rompido com alagamento",
    "Coleta de lixo atrasada na rua",
]


class TestFerramentas(unittest.TestCase):
    def test_catalogo_e_prioridade(self):
        r = "Poste com fio energizado no chão"
        self.assertIn("Iluminação Pública", ferramentas.consultar_catalogo(r))
        self.assertEqual(ferramentas.estimar_prioridade(r), "crítica")

    def test_rejeita_relato_fora_do_limite(self):
        for ruim in ["oi", "x" * 801, None]:
            with self.assertRaises(ValueError):
                ferramentas.estimar_prioridade(ruim)


class TestServidorMCP(unittest.TestCase):
    """Sobe o servidor real por stdio. Exige o pacote mcp (requirements.txt)."""

    @classmethod
    def setUpClass(cls):
        cls._anterior = os.environ.get("CIDADE_MCP")
        os.environ["CIDADE_MCP"] = "1"

    @classmethod
    def tearDownClass(cls):
        if cls._anterior is None:
            os.environ.pop("CIDADE_MCP", None)
        else:
            os.environ["CIDADE_MCP"] = cls._anterior

    def test_ferramentas_expostas(self):
        self.assertEqual(sorted(cliente.listar()), sorted(ferramentas.FERRAMENTAS))

    def test_resultado_igual_ao_modo_local(self):
        """Passar pelo MCP não pode mudar o que o modelo recebe."""
        for relato in RELATOS:
            for nome, funcao in ferramentas.FERRAMENTAS.items():
                with self.subTest(nome=nome, relato=relato):
                    self.assertEqual(chamar_ferramenta(nome, relato), funcao(relato))

    def test_servidor_rejeita_relato_invalido(self):
        # O erro pode chegar como ValueError (isError) ou como erro do protocolo.
        with self.assertRaises(Exception):
            chamar_ferramenta("estimar_prioridade", "oi")

    def test_chamadas_concorrentes(self):
        with ThreadPoolExecutor(8) as pool:
            saidas = list(
                pool.map(
                    lambda r: chamar_ferramenta("estimar_prioridade", r), RELATOS * 4
                )
            )
        esperado = [ferramentas.estimar_prioridade(r) for r in RELATOS * 4]
        self.assertEqual(saidas, esperado)


class TestModoLocal(unittest.TestCase):
    def test_flag_desativa_mcp(self):
        anterior = os.environ.get("CIDADE_MCP")
        os.environ["CIDADE_MCP"] = "0"
        try:
            self.assertEqual(
                chamar_ferramenta("estimar_prioridade", RELATOS[0]), "crítica"
            )
        finally:
            if anterior is None:
                os.environ.pop("CIDADE_MCP")
            else:
                os.environ["CIDADE_MCP"] = anterior


if __name__ == "__main__":
    unittest.main()
