PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS usuarios (
 id INTEGER PRIMARY KEY, nome TEXT NOT NULL, login TEXT NOT NULL UNIQUE,
 senha_hash TEXT NOT NULL, ativo INTEGER NOT NULL DEFAULT 1 CHECK(ativo IN(0,1))
);
CREATE TABLE IF NOT EXISTS alimentos (
 id INTEGER PRIMARY KEY, nome TEXT NOT NULL COLLATE NOCASE,
 unidade TEXT NOT NULL CHECK(unidade IN('g','ml','unidade')),
 UNIQUE(nome, unidade)
);
CREATE TABLE IF NOT EXISTS lotes (
 id INTEGER PRIMARY KEY, alimento_id INTEGER NOT NULL REFERENCES alimentos(id),
 recebimento TEXT NOT NULL, validade TEXT NOT NULL,
 saldo INTEGER NOT NULL DEFAULT 0 CHECK(typeof(saldo)='integer' AND saldo>=0)
);
CREATE TABLE IF NOT EXISTS movimentacoes (
 id INTEGER PRIMARY KEY, lote_id INTEGER NOT NULL REFERENCES lotes(id),
 usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
 tipo TEXT NOT NULL CHECK(tipo IN('entrada','saida')),
 quantidade INTEGER NOT NULL CHECK(typeof(quantidade)='integer' AND quantidade>0),
 data_hora TEXT NOT NULL, destino TEXT NOT NULL DEFAULT '',
 motivo TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_lotes_alimento ON lotes(alimento_id);
CREATE INDEX IF NOT EXISTS idx_mov_lote ON movimentacoes(lote_id, data_hora);
