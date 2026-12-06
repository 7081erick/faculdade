"""Regras do estoque, independentes das telas."""
from datetime import date, datetime, timezone
from .storage import conectar


def texto(valor, limite=120):
    valor = str(valor or '').strip()
    if not valor or len(valor) > limite or '<' in valor or '>' in valor:
        raise ValueError('Preencha o texto sem HTML, respeitando o limite de caracteres.')
    return valor


def quantidade(valor):
    valor = str(valor)
    if not valor.isascii() or not valor.isdigit() or not 0 < int(valor) <= 1_000_000_000:
        raise ValueError('Informe uma quantidade inteira positiva de até 1000000000.')
    return int(valor)


def agora():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def autorizado(db, usuario_id):
    if not db.execute('SELECT id FROM usuarios WHERE id=? AND ativo=1', (usuario_id,)).fetchone():
        raise ValueError('Usuário sem autorização.')


def cadastrar_alimento(caminho, nome, unidade):
    nome = ' '.join(texto(nome).split()).lower()
    if unidade not in ('g', 'ml', 'unidade'):
        raise ValueError('Unidade não permitida.')
    with conectar(caminho) as db, db:
        return db.execute('INSERT INTO alimentos(nome,unidade) VALUES(?,?)', (nome, unidade)).lastrowid


def entrada(caminho, usuario_id, alimento_id, valor, recebimento, validade, hoje=None):
    q = quantidade(valor)
    hoje = hoje or date.today()
    recebimento, validade = date.fromisoformat(recebimento), date.fromisoformat(validade)
    if recebimento > hoje or validade < max(hoje, recebimento):
        raise ValueError('Confira recebimento e validade: não é permitido receber alimento vencido.')
    with conectar(caminho) as db, db:
        db.execute('BEGIN IMMEDIATE')
        autorizado(db, usuario_id)
        lote = db.execute('INSERT INTO lotes(alimento_id,recebimento,validade,saldo) VALUES(?,?,?,?)',
                          (alimento_id, recebimento.isoformat(), validade.isoformat(), q)).lastrowid
        db.execute('INSERT INTO movimentacoes(lote_id,usuario_id,tipo,quantidade,data_hora) VALUES(?,?,?,?,?)',
                   (lote, usuario_id, 'entrada', q, agora()))
        return lote


def saida(caminho, usuario_id, lote_id, valor, destino, motivo, hoje=None):
    q, destino = quantidade(valor), texto(destino)
    if motivo not in ('distribuicao', 'perda'):
        raise ValueError('Escolha distribuição ou perda.')
    with conectar(caminho) as db, db:
        db.execute('BEGIN IMMEDIATE')
        autorizado(db, usuario_id)
        lote = db.execute('SELECT * FROM lotes WHERE id=?', (lote_id,)).fetchone()
        if lote is None:
            raise ValueError('Lote não encontrado.')
        if q > lote['saldo']:
            raise ValueError('Quantidade maior que o saldo disponível.')
        if motivo == 'distribuicao' and date.fromisoformat(lote['validade']) < (hoje or date.today()):
            raise ValueError('Lote vencido: distribuição não permitida.')
        db.execute('UPDATE lotes SET saldo=saldo-? WHERE id=?', (q, lote_id))
        db.execute('INSERT INTO movimentacoes(lote_id,usuario_id,tipo,quantidade,data_hora,destino,motivo) VALUES(?,?,?,?,?,?,?)',
                   (lote_id, usuario_id, 'saida', q, agora(), destino, motivo))


def consultar(caminho, sql, parametros=()):
    with conectar(caminho) as db:
        return db.execute(sql, parametros).fetchall()
