"""Testes unitários de validação: não acessam banco nem servidor."""
import unittest
from mvp.estoque import quantidade, texto


class TestValidacao(unittest.TestCase):
    def test_quantidade_inteira_positiva(self):
        self.assertEqual(quantidade('2000'), 2000)
        self.assertEqual(quantidade('1'), 1)

    def test_texto_remove_espacos_externos(self):
        self.assertEqual(texto('  Distribuição comunitária  '), 'Distribuição comunitária')

    def test_texto_rejeita_vazio_html_e_excesso(self):
        for valor in ('', '   ', '<script>alert(1)</script>', 'a' * 121):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                texto(valor)


if __name__ == '__main__':
    unittest.main()
