"""Consultas de leitura usadas pelas telas, com parâmetros separados do SQL."""
from .storage import conectar

TAMANHO_PAGINA = 20


def buscar(caminho, sql, parametros=()):
    with conectar(caminho) as db:
        return db.execute(sql, parametros).fetchall()


def pagina_estoque(caminho, pagina):
    return buscar(caminho, '''
        SELECT a.id, a.nome, a.unidade, COALESCE(SUM(l.saldo),0) AS saldo
        FROM alimentos a LEFT JOIN lotes l ON l.alimento_id=a.id
        GROUP BY a.id ORDER BY a.nome, a.id LIMIT ? OFFSET ?
    ''', (TAMANHO_PAGINA+1, (pagina-1)*TAMANHO_PAGINA))


def lotes_disponiveis(caminho):
    return buscar(caminho, '''
        SELECT l.*, a.nome, a.unidade FROM lotes l
        JOIN alimentos a ON a.id=l.alimento_id
        WHERE saldo>0 ORDER BY validade, l.id
    ''')


def pagina_historico(caminho, pagina, lote_id=None):
    return buscar(caminho, '''
        SELECT m.*, a.nome, a.unidade, l.validade, l.saldo,
               u.nome AS responsavel
        FROM movimentacoes m JOIN lotes l ON l.id=m.lote_id
        JOIN alimentos a ON a.id=l.alimento_id
        JOIN usuarios u ON u.id=m.usuario_id
        WHERE (? IS NULL OR m.lote_id=?)
        ORDER BY m.id DESC LIMIT ? OFFSET ?
    ''', (lote_id, lote_id, TAMANHO_PAGINA+1, (pagina-1)*TAMANHO_PAGINA))
