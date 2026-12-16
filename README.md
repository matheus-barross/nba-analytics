# NBA Analytics — V0.4

Aplicação local para registrar e analisar uma campanha pessoal no NBA 2K.
Projeto de aprendizado: Python, Streamlit, SQLite, testes e Git.

## Executar no Windows

No PowerShell, dentro da pasta `nba-analytics`:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Se estiver recuperando os arquivos de um checkpoint sem os bancos SQLite, execute **uma vez**:

```powershell
.\.venv\Scripts\python.exe import_history.py
.\.venv\Scripts\python.exe import_player_history.py
```

O primeiro comando cria o banco da V0.1. O segundo cria uma cópia do banco e importa
os registros individuais para a V0.2, preservando a versão anterior. A importação
não aceita jogos duplicados.

Para abrir o software:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

O Streamlit abre a aplicação no navegador. A instalação inicial das dependências
requer internet; o uso é local e dispensa contas, chaves de API e hospedagem.

## Estrutura

- `app.py`: filtros, abas, formulários, tabelas e indicadores.
- `nba_core.py`: regras coletivas e persistência de jogos.
- `player_core.py`: regras individuais e persistência de estatísticas.
- `ui_charts.py`: gráficos Altair.
- `import_history.py` e `import_player_history.py`: importação dos CSVs locais.
- `tests/`: testes automatizados de regras e interface.
- `requirements.txt`: versões das dependências utilizadas.
- `data/games_2003-04.db`: banco original da V0.1.
- `data/games_2003-04_v02.db`: banco utilizado pela V0.2.
- `data/`: dados pessoais fora do Git por padrão.

## Demonstração privada na nuvem

O arquivo `demo_app.py` é a entrada para hospedagem no Streamlit Community Cloud.
Ele usa somente os CSVs aprovados da pasta `demo_data/` e não acessa o banco
SQLite local. Os painéis e filtros funcionam normalmente, mas não há cadastro ou
exclusão de partidas na demonstração.

Para testar localmente a mesma versão da nuvem:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo_app.py --server.address 127.0.0.1 --server.port 8502 --browser.gatherUsageStats false
```

Configuração da hospedagem: repositório privado `matheus-barross/nba-analytics`,
branch `main`, arquivo de entrada `demo_app.py` e Python 3.13. O acesso deve ser
restrito aos e-mails convidados pelo proprietário no Streamlit. Não há chaves
de API nem credenciais no repositório.

## Regras e fonte dos dados

- Uma campanha: Lakers, temporada 2003–04.
- Temporada regular (1–82) e playoffs (1–28), cada jogo único dentro da fase.
- O placar final não admite empate ou pontos negativos.
- Estatísticas individuais são opcionais no cadastro; quando informadas, ficam vinculadas ao jogo.
- Uma exclusão de jogo remove também suas estatísticas individuais, na mesma transação.
- Ausências de dados são preservadas e não se tornam zero. As médias usam os registros disponíveis.
- FG% = soma de FGM / soma de FGA, considerando jogos com ambos os valores; zero tentativas torna o percentual indefinido.
- Filtros de fase, adversário e mando de quadra incidem sobre os painéis coletivo e individual.
- O aproveitamento acumulado considera a sequência de partidas do recorte filtrado.
- Os arquivos `data/season_2003-04.csv` e `data/player_2003-04.csv` contêm informações de 99 partidas copiadas da aba BD Jogos do arquivo NBA 2K27 - MyCareer Eras (82 jogos da temporada regular e 17 dos playoffs). A planilha no Drive não é modificada.
- Há 50 partidas com mando não informado; três jogos dos playoffs apresentam campos individuais ausentes. O FG% é calculado pelos arremessos, mesmo quando o percentual de origem não estava informado.

## Próximas etapas

Validação da demonstração hospedada, feedback dos convidados, edição de partidas e outras campanhas.
