"""Banco local do servidor; arquivos de dados não entram no Git."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


@contextmanager
def conectar(caminho):
    db = sqlite3.connect(caminho, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        yield db
    finally:
        db.close()


def iniciar(caminho):
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    with conectar(caminho) as db:
        db.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))


def backup(caminho, destino):
    """Cria uma cópia consistente, inclusive com o sistema em uso."""
    with conectar(caminho) as origem:
        with conectar(destino) as copia:
            origem.backup(copia)
