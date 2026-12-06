# Projeto Visão Social — controle de doações

MVP acadêmico em Python e Flask para registrar alimentos, doações por lote,
saídas para distribuição ou perda e consultar estoque e histórico.

O Projeto Visão Social, em Sobradinho II/DF, foi escolhido como referência
comunitária a partir de informações públicas. Não há parceria formal nem
validação em campo confirmadas. Este repositório não é um sistema oficial
da organização. A contribuição proposta está relacionada ao ODS 2.

## Organização

- `mvp/app.py`: rotas, autenticação e configuração.
- `mvp/estoque.py`: regras de movimentação e validação.
- `mvp/consultas.py`: consultas de estoque, lotes e histórico usadas pelas telas.
- `mvp/storage.py` e `schema.sql`: persistência e backup.
- `mvp/templates/` e `mvp/static/`: interface responsiva sem JavaScript obrigatório.
- `tests/`: testes unitários e de integração com dados fictícios.

## Executar localmente no Windows

Requer Python 3.13 ou 3.14. Verificado localmente com Python 3.14.7.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:SECRET_KEY = (.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))")
$env:LOCAL_HTTP = '1'
.\.venv\Scripts\python.exe -m flask --app mvp.app:create_app iniciar-banco
.\.venv\Scripts\python.exe -m flask --app mvp.app:create_app criar-usuario voluntario 'Voluntário'
.\.venv\Scripts\python.exe -m flask --app mvp.app:create_app run --host 127.0.0.1
```

A senha será solicitada sem aparecer na tela. Use de 15 a 256 caracteres.
Não há senha padrão. Abra http://127.0.0.1:5000 no navegador.
A chave precisa permanecer estável durante o uso; reiniciar com outra chave
encerra as sessões. Não publicar chaves ou bancos no Git.

## Fluxo mínimo

1. Entre com a conta criada na instalação.
2. Cadastre um alimento e sua unidade: g, ml ou unidade.
3. Registre uma entrada com quantidade inteira e validade não vencida.
4. Registre uma saída escolhendo o lote, destino geral e motivo.
5. Confira o estoque e o histórico; a consulta aceita filtro por lote.

Exemplo fictício: entrada de 10000 g de arroz, saída de 2000 g e saldo de
8000 g. Use datas atuais no teste. Um alimento vencido admite somente saída
por perda; distribuição e quantidades acima do saldo são recusadas.
Não inserir dados pessoais das famílias no destino.

## Testes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

São 19 testes cobrindo movimentações, datas, quantidades inválidas,
duplicidade, saídas simultâneas, login, autorização, CSRF, conteúdo HTML,
preservação do preenchimento, backup, paginação e filtro por lote. Os bancos de teste são temporários.
Os testes não substituem validação com usuários ou auditoria de segurança.

Para medir a cobertura das linhas Python de todos os módulos de `mvp`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe tools\relatorio_testes.py
```

O comando executa os testes com Coverage.py e salva saída original, resumo,
dados JSON e relatório HTML em `Evidencias_Testes/`. A medição local desta
entrega foi de 86% (202 de 236 linhas executáveis), com 19 testes aprovados.
Essa porcentagem não mede cobertura de HTML/CSS nem comprova ausência de erros.

## Backup e implantação

```powershell
.\.venv\Scripts\python.exe -m flask --app mvp.app:create_app backup 'C:\caminho-seguro\copia.db'
```

Agendar cópia diária em diretório restrito, separado do servidor. Para
restaurar, parar a aplicação, preservar a cópia atual, substituir o arquivo
do banco pela cópia e verificar estoque e histórico antes de reabrir.

Em produção, definir `SECRET_KEY` e `DATABASE` em configuração externa,
remover `LOCAL_HTTP`, utilizar HTTPS e proxy corretamente configurado.
O banco deve ficar em disco permanente, fora da pasta pública.
Executar com servidor WSGI, por exemplo:

```text
waitress-serve --call mvp.app:create_app
```

Manter apenas uma instância com SQLite local, transações curtas e poucos
usuários. As dependências instaladas estão registradas no arquivo de lock;
revisar atualizações de segurança antes da hospedagem e mensalmente.

## Limites desta entrega

- A CI está configurada em `.github/workflows/ci.yml` para push e pull request:
  instala dependências, verifica a compilação dos módulos, executa os testes
  e exige cobertura mínima de 80%. Os resultados ficam no GitHub Actions.
  A validação externa ainda não foi realizada.
- O bloqueio após cinco falhas de login dura 15 minutos e fica em memória:
  é reiniciado com o processo. Não usar múltiplas instâncias sem adaptar esse controle.
- Sair limpa a sessão do navegador; revogação imediata de um cookie previamente
  copiado ainda não está implementada. As sessões expiram em até 20 minutos.
- Desempenho móvel e acessibilidade precisam de verificação prática.
- Estoque e histórico têm paginação; o seletor de lotes ainda precisa de busca
  se o número de lotes ativos crescer.
- A interface não é idêntica às imagens da experiência anterior. Agora apresenta
  dados persistentes e inclui entrada e cadastro de alimentos.
- Não há alteração ou exclusão de movimentações confirmadas nem controle de
  vários depósitos. Correções de registros exigem suporte técnico nesta versão.

Não usar com dados reais antes de revisar a instalação e validar o fluxo com
o parceiro. Não houve promessa de resolver integralmente a fome ou comprovação
de impacto social: essas avaliações dependem de uso real autorizado.
