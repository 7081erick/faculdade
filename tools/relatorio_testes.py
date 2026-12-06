"""Executa a suíte e transforma a saída real em evidência legível no navegador."""
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path
import json
import os
import subprocess
import sys


def main():
    raiz = Path(__file__).resolve().parents[1]
    pasta = raiz / 'Evidencias_Testes'
    pasta.mkdir(exist_ok=True)
    ambiente = dict(os.environ, PYTHONIOENCODING='utf-8')

    def executar(*args):
        return subprocess.run([sys.executable, '-m', 'coverage', *args], cwd=raiz,
            env=ambiente, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding='utf-8')

    testes = executar('run', '-m', 'unittest', 'discover', '-v')
    (pasta/'execucao.txt').write_text(testes.stdout, encoding='utf-8')
    if testes.returncode:
        print(testes.stdout)
        return testes.returncode
    resumo = executar('report')
    if resumo.returncode:
        print(resumo.stdout)
        return resumo.returncode
    resultado_json = executar('json', '-o', str(pasta/'coverage.json'))
    if resultado_json.returncode:
        print(resultado_json.stdout)
        return resultado_json.returncode
    dados = json.loads((pasta/'coverage.json').read_text(encoding='utf-8'))
    total = dados['totals']
    percentual = total['percent_covered_display']
    data = datetime.now(timezone(timedelta(hours=4))).strftime('%d/%m/%Y %H:%M (UTC+4)')
    commit = subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=raiz, text=True).strip()
    html = f'''<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Testes automatizados — Projeto Visão Social</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#f2f6f3;color:#162e24;font:16px/1.5 Arial,sans-serif}}main{{max-width:1120px;margin:auto;padding:28px}}h1{{margin:5px 0 8px;font-size:28px}}h2{{font-size:20px}}.tag{{text-transform:uppercase;font-size:13px;letter-spacing:1px}}.resumo{{display:flex;gap:18px;margin:20px 0}}.card{{background:#fff;border:1px solid #b8cbbf;padding:16px 24px;border-radius:9px;flex:1}}.numero{{display:block;font-size:32px;font-weight:bold;color:#145337}}pre{{background:#122b23;color:#edf8f0;padding:22px;border-radius:9px;font:14px/1.55 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}}.meta{{font-size:14px;color:#42594c}}</style>
<main><span class="tag">Projeto Visão Social • Evidência de execução</span><h1>Testes automatizados e cobertura</h1><div class="meta">{data} • Python {sys.version.split()[0]} • Base Git: {commit} + arquivos desta entrega</div>
<div class="resumo"><div class="card"><span class="numero">OK</span>Suíte aprovada</div><div class="card"><span class="numero">{percentual}%</span>Cobertura de linhas Python</div><div class="card"><span class="numero">{total['covered_lines']} / {total['num_statements']}</span>Linhas executáveis cobertas</div></div>
<p>Testes unitários de validação e testes de integração com Flask e SQLite. Medição de todos os módulos Python de <strong>mvp</strong>, sem incluir testes ou bibliotecas externas.</p>
<h2>Saída real da execução</h2><pre>{escape(testes.stdout)}</pre>
<h2>Relatório do Coverage.py</h2><pre>{escape(resumo.stdout)}</pre>
<p class="meta">Resultado local. Não representa execução de CI, validação em campo ou garantia de ausência de falhas.</p></main></html>'''
    (pasta/'relatorio.html').write_text(html,encoding='utf-8')
    (pasta/'cobertura.txt').write_text(resumo.stdout,encoding='utf-8')
    print(testes.stdout)
    print(resumo.stdout)
    print('Relatorio:',pasta/'relatorio.html')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
