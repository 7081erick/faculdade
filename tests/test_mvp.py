from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import re
import sqlite3
import unittest
from werkzeug.security import generate_password_hash
from mvp.app import create_app
from mvp import estoque
from mvp.storage import iniciar, conectar, backup


class TestMVP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.senha = 'senha ficticia somente para teste'
        cls.hash = generate_password_hash(cls.senha, method='scrypt:131072:8:1')

    def setUp(self):
        self.pasta = TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.banco = str(Path(self.pasta.name)/'teste.db')
        iniciar(self.banco)
        with conectar(self.banco) as db, db:
            db.execute('INSERT INTO usuarios(nome,login,senha_hash) VALUES(?,?,?)', ('Pessoa de teste','teste',self.hash))
        self.alimento = estoque.cadastrar_alimento(self.banco,'Arroz','g')
        self.hoje = date.today()
        self.lote = estoque.entrada(self.banco,1,self.alimento,10000,self.hoje.isoformat(),(self.hoje+timedelta(days=30)).isoformat())
        self.app = create_app({'TESTING':True,'SECRET_KEY':'somente-teste-sem-valor-real','DATABASE':self.banco,'SESSION_COOKIE_SECURE':False})
        self.client = self.app.test_client()

    def saldo(self):
        return estoque.consultar(self.banco,'SELECT saldo FROM lotes WHERE id=?',(self.lote,))[0]['saldo']

    def post(self, rota, dados):
        pagina = self.client.get('/' if rota == '/sair' else rota)
        token = re.search(r'name="csrf_token" value="([^"]+)"', pagina.get_data(as_text=True)).group(1)
        return self.client.post(rota,data={**dados,'csrf_token':token})

    def login(self):
        return self.post('/login',{'login':'teste','senha':self.senha})

    def test_saida_atualiza_saldo_e_historico(self):
        estoque.saida(self.banco,1,self.lote,2000,'Distribuição comunitária','distribuicao')
        self.assertEqual(self.saldo(),8000)
        rows = estoque.consultar(self.banco,'SELECT * FROM movimentacoes WHERE tipo=?',('saida',))
        self.assertEqual((len(rows),rows[0]['quantidade']),(1,2000))

    def test_saida_maior_que_saldo_nao_grava(self):
        with self.assertRaises(ValueError):
            estoque.saida(self.banco,1,self.lote,10001,'Distribuição','distribuicao')
        self.assertEqual(self.saldo(),10000)
        self.assertEqual(len(estoque.consultar(self.banco,'SELECT * FROM movimentacoes')),1)

    def test_vencido_somente_perda(self):
        depois = self.hoje+timedelta(days=31)
        with self.assertRaises(ValueError):
            estoque.saida(self.banco,1,self.lote,100,'Distribuição','distribuicao',hoje=depois)
        estoque.saida(self.banco,1,self.lote,100,'Descarte','perda',hoje=depois)
        self.assertEqual(self.saldo(),9900)

    def test_entrada_vencida_rejeitada(self):
        with self.assertRaises(ValueError):
            estoque.entrada(self.banco,1,self.alimento,100,self.hoje.isoformat(),(self.hoje-timedelta(days=1)).isoformat())
        self.assertEqual(len(estoque.consultar(self.banco,'SELECT * FROM lotes')),1)

    def test_quantidades_invalidas(self):
        for valor in (0,-1,'1.5','abc','1000000001'):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                estoque.saida(self.banco,1,self.lote,valor,'Distribuição','distribuicao')
        self.assertEqual(self.saldo(),10000)

    def test_duplicidade_alimento(self):
        with self.assertRaises(sqlite3.IntegrityError):
            estoque.cadastrar_alimento(self.banco,' ARROZ ','g')

    def test_concorrencia_nao_gera_saldo_negativo(self):
        barreira = Barrier(2)
        def retirar():
            barreira.wait()
            try:
                estoque.saida(self.banco,1,self.lote,7000,'Distribuição','distribuicao')
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(lambda _:retirar(),range(2)))
        self.assertEqual(sum(resultados),1)
        self.assertEqual(self.saldo(),3000)

    def test_acesso_sem_sessao(self):
        self.assertEqual(self.client.get('/').status_code,302)
        self.assertEqual(self.client.post('/saida',data={}).status_code,400)

    def test_login_invalido_e_injecao(self):
        resposta = self.post('/login',{'login':"' OR 1=1 --",'senha':'incorreta'})
        self.assertIn('inválidos',resposta.get_data(as_text=True))
        self.assertEqual(self.client.get('/').status_code,302)

    def test_limite_login(self):
        for _ in range(5):
            self.post('/login',{'login':'teste','senha':'incorreta'})
        self.assertEqual(self.post('/login',{'login':'teste','senha':self.senha}).status_code,429)

    def test_fluxo_web_e_saida(self):
        self.assertEqual(self.login().status_code,302)
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertEqual(self.client.get('/entrada').status_code,200)
        resposta = self.post('/saida',{'lote':str(self.lote),'quantidade':'2000','destino':'Distribuição comunitária','motivo':'distribuicao'})
        self.assertEqual(resposta.status_code,302)
        self.assertIn('8000',self.client.get('/historico').get_data(as_text=True))
        self.post('/sair',{})
        self.assertEqual(self.client.get('/').status_code,302)

    def test_conta_desativada_perde_acesso(self):
        self.login()
        with conectar(self.banco) as db, db:
            db.execute('UPDATE usuarios SET ativo=0 WHERE id=1')
        self.assertEqual(self.client.get('/').status_code,302)

    def test_erro_preserva_dados_e_xss_rejeitado(self):
        self.login()
        resposta = self.post('/saida',{'lote':str(self.lote),'quantidade':'10001','destino':'Comunidade','motivo':'distribuicao'})
        html = resposta.get_data(as_text=True)
        self.assertIn('Quantidade maior',html)
        self.assertIn('value="10001"',html)
        resposta = self.post('/alimentos',{'nome':'<script>alert(1)</script>','unidade':'g'})
        self.assertNotIn('<script>',resposta.get_data(as_text=True))
        self.assertIn('Content-Security-Policy',resposta.headers)

    def test_backup_preserva_dados(self):
        destino = str(Path(self.pasta.name)/'copia.db')
        backup(self.banco,destino)
        self.assertEqual(estoque.consultar(destino,'SELECT saldo FROM lotes')[0]['saldo'],10000)

    def test_paginacao_nao_repete_alimentos(self):
        for numero in range(21):
            estoque.cadastrar_alimento(self.banco,f'item-{numero:02d}','unidade')
        self.login()
        primeira = self.client.get('/').get_data(as_text=True)
        segunda = self.client.get('/?pagina=2').get_data(as_text=True)
        self.assertIn('item-18',primeira)
        self.assertNotIn('item-19',primeira)
        self.assertIn('item-19',segunda)
        self.assertNotIn('item-18',segunda)
        self.assertIn('Próxima',primeira)
        self.assertNotIn('Próxima',segunda)

    def test_historico_filtrado_nao_mistura_lotes(self):
        outro = estoque.entrada(self.banco,1,self.alimento,1234,self.hoje.isoformat(),(self.hoje+timedelta(days=40)).isoformat())
        estoque.saida(self.banco,1,self.lote,500,'Destino do primeiro lote','distribuicao')
        self.login()
        html = self.client.get(f'/historico?lote={outro}').get_data(as_text=True)
        self.assertIn('1234',html)
        self.assertNotIn('Destino do primeiro lote',html)


if __name__=='__main__':
    unittest.main()
