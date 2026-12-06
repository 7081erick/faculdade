"""Aplicação web. Executar pela CLI do Flask ou servidor WSGI."""
from collections import defaultdict
from datetime import date, timedelta
from functools import wraps
from pathlib import Path
import getpass
import os
import sqlite3
import time
import click
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash
from . import estoque
from .storage import conectar, iniciar, backup


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY'),
        DATABASE=os.environ.get('DATABASE', str(Path('instance/estoque.db').resolve())),
        SESSION_COOKIE_SECURE=os.environ.get('LOCAL_HTTP') != '1',
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=20), SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=32 * 1024)
    if config:
        app.config.update(config)
    if not app.config['SECRET_KEY']:
        raise RuntimeError('Configure SECRET_KEY fora do código.')
    CSRFProtect(app)
    falhas = defaultdict(list)
    caminho = lambda: app.config['DATABASE']

    def protegido(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            usuario = estoque.consultar(caminho(), 'SELECT id,nome FROM usuarios WHERE id=? AND ativo=1', (session.get('uid'),))
            if not usuario:
                session.clear()
                return redirect(url_for('login'))
            return func(*args, **kwargs)
        return wrapper

    @app.after_request
    def cabecalhos(response):
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'same-origin'
        if request.is_secure:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        return response

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            nome = request.form.get('login','').strip().lower()[:120]
            chave = nome
            agora = time.monotonic()
            # Limite global de entradas para não manter chaves ilimitadas na memória.
            if chave not in falhas and len(falhas) >= 1000:
                vencidas = [k for k,v in falhas.items() if not v or agora-v[-1]>=900]
                for k in vencidas:
                    falhas.pop(k, None)
                if len(falhas) >= 1000:
                    return 'Muitas tentativas. Tente novamente em 15 minutos.', 429
            falhas[chave] = [t for t in falhas[chave] if agora-t < 900]
            if len(falhas[chave]) >= 5:
                flash('Acesso temporariamente bloqueado. Tente novamente em 15 minutos.')
                return render_template('tela.html', tela='login', dados={}), 429
            usuarios = estoque.consultar(caminho(), 'SELECT * FROM usuarios WHERE login=?', (nome,))
            senha = request.form.get('senha','')
            valido = bool(usuarios and len(senha) <= 256 and check_password_hash(usuarios[0]['senha_hash'], senha))
            if valido and usuarios[0]['ativo']:
                falhas.pop(chave, None)
                session.clear()
                session['uid'] = usuarios[0]['id']
                session.permanent = True
                return redirect(url_for('estoque_pagina'))
            falhas[chave].append(agora)
            flash('Login ou senha inválidos.')
        return render_template('tela.html', tela='login', dados={})

    @app.post('/sair')
    def sair():
        session.clear()
        return redirect(url_for('login'))

    @app.get('/')
    @protegido
    def estoque_pagina():
        pagina = max(1, request.args.get('pagina',1,type=int))
        alimentos = estoque.consultar(caminho(), 'SELECT a.id,a.nome,a.unidade,COALESCE(SUM(l.saldo),0) AS saldo FROM alimentos a LEFT JOIN lotes l ON l.alimento_id=a.id GROUP BY a.id ORDER BY a.nome LIMIT 21 OFFSET ?', ((pagina-1)*20,))
        return render_template('tela.html', tela='estoque', dados={}, alimentos=alimentos[:20], pagina=pagina, proxima=len(alimentos)>20)

    @app.route('/alimentos', methods=['GET','POST'])
    @protegido
    def alimentos():
        if request.method == 'POST':
            try:
                estoque.cadastrar_alimento(caminho(), request.form.get('nome'), request.form.get('unidade'))
                flash('Alimento cadastrado.')
                return redirect(url_for('estoque_pagina'))
            except ValueError as erro:
                flash(str(erro))
            except sqlite3.IntegrityError:
                flash('Confira o cadastro: esse alimento e unidade já podem existir.')
        return render_template('tela.html', tela='alimento', dados=request.form)

    @app.route('/entrada', methods=['GET','POST'])
    @protegido
    def entrada():
        if request.method == 'POST':
            try:
                estoque.entrada(caminho(), session['uid'], int(request.form.get('alimento','')), request.form.get('quantidade'), request.form.get('recebimento',''), request.form.get('validade',''))
                flash('Doação registrada e saldo atualizado.')
                return redirect(url_for('estoque_pagina'))
            except (ValueError, sqlite3.IntegrityError):
                flash('Confira alimento, quantidade e datas. Não é permitido receber alimento vencido.')
        return render_template('tela.html', tela='entrada', dados=request.form, alimentos=estoque.consultar(caminho(),'SELECT * FROM alimentos ORDER BY nome'), hoje=date.today().isoformat())

    @app.route('/saida', methods=['GET','POST'])
    @protegido
    def saida():
        if request.method == 'POST':
            try:
                estoque.saida(caminho(), session['uid'], int(request.form.get('lote','')), request.form.get('quantidade'), request.form.get('destino'), request.form.get('motivo'))
                flash('Saída registrada. Confira o histórico e o saldo atualizado.')
                return redirect(url_for('historico'))
            except ValueError as erro:
                flash(str(erro))
        lotes = estoque.consultar(caminho(), 'SELECT l.*,a.nome,a.unidade FROM lotes l JOIN alimentos a ON a.id=l.alimento_id WHERE saldo>0 ORDER BY validade,l.id')
        return render_template('tela.html', tela='saida', dados=request.form, lotes=lotes, hoje=date.today().isoformat())

    @app.get('/historico')
    @protegido
    def historico():
        pagina = max(1, request.args.get('pagina',1,type=int))
        lote_id = request.args.get('lote',type=int)
        registros = estoque.consultar(caminho(), 'SELECT m.*,a.nome,a.unidade,l.validade,l.saldo,u.nome AS responsavel FROM movimentacoes m JOIN lotes l ON l.id=m.lote_id JOIN alimentos a ON a.id=l.alimento_id JOIN usuarios u ON u.id=m.usuario_id WHERE (? IS NULL OR m.lote_id=?) ORDER BY m.id DESC LIMIT 21 OFFSET ?', (lote_id,lote_id,(pagina-1)*20))
        return render_template('tela.html', tela='historico', dados={}, registros=registros[:20], pagina=pagina, proxima=len(registros)>20, lote_id=lote_id)

    @app.cli.command('iniciar-banco')
    def iniciar_banco():
        iniciar(caminho())
        click.echo('Banco preparado.')

    @app.cli.command('criar-usuario')
    @click.argument('login_nome')
    @click.argument('nome')
    def criar_usuario(login_nome, nome):
        senha = getpass.getpass('Senha (15 a 256 caracteres): ')
        if not 15 <= len(senha) <= 256 or senha != getpass.getpass('Confirme a senha: '):
            raise click.ClickException('Senhas diferentes ou tamanho inválido.')
        with conectar(caminho()) as db, db:
            db.execute('INSERT INTO usuarios(nome,login,senha_hash) VALUES(?,?,?)',
                (estoque.texto(nome), estoque.texto(login_nome).lower(), generate_password_hash(senha, method='scrypt:131072:8:1')))
        click.echo('Usuário criado.')

    @app.cli.command('backup')
    @click.argument('destino')
    def copiar(destino):
        if Path(destino).resolve() == Path(caminho()).resolve():
            raise click.ClickException('Escolha um arquivo de destino diferente.')
        backup(caminho(), destino)
        click.echo('Cópia criada. Guarde-a fora da pasta pública.')

    @app.errorhandler(400)
    def invalido(erro):
        return 'Solicitação inválida. Reabra o formulário e tente novamente.', 400

    @app.errorhandler(500)
    def falha(erro):
        return 'Não foi possível concluir. Avise o responsável pelo sistema.', 500

    return app
