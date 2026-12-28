# NBA Analytics - V1.1.1

Projeto de portfólio de **Matheus Barros**: aplicação de análise esportiva para acompanhar uma carreira fictícia no NBA 2K (MyCareer Eras), unindo análise de dados, indicadores interativos, validação e versionamento.

**[Acessar a demonstração interativa](https://nba-analytics-matheus-barross.streamlit.app)** · [Histórico de versões](CHANGELOG.md)

Python 3.13 · Streamlit · pandas · Altair · SQLite · Git · unittest

> Projeto independente e educacional, sem vínculo oficial com NBA, NBA 2K ou suas organizações. Os dados representam partidas do save, não estatísticas reais da NBA. Ausências e estimativas são explicitamente identificadas.

## O que o projeto demonstra

- Análise de desempenho coletivo e individual, séries de playoffs, franquias, rivalidades, recordes e evolução temporal.
- Pipeline de atualização por CSV com validação, prévia de divergências, persistência atômica e backups locais.
- Governança de dados: distinção entre valores ausentes, reconstruídos e estimados; comparações pareadas e métricas ponderadas.
- Separação entre demonstração somente leitura, atualizadores locais, regras analíticas e testes automatizados.

O checkpoint V1.1.1 inclui **201 jogos, 15 checkpoints de Scout e 69 testes automatizados aprovados** (28/12/2026), com as duas primeiras temporadas concluídas. O histórico acompanha o progresso do save, não uma base ao vivo da NBA.

## Executar a demonstração localmente

No PowerShell, com Git e Python 3.13 instalados:

```powershell
git clone https://github.com/matheus-barross/nba-analytics.git
cd nba-analytics
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run demo_app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Não são necessárias chaves de API, acesso à planilha original ou conta adicional para execução local.

## Uso cotidiano

| Quero… | Como fazer |
|---|---|
| Consultar o painel | Abra a demonstração no Streamlit ou execute `demo_app.py` localmente |
| Registrar novas partidas | Atualize a planilha de carreira, exporte **Temporada Atual** em CSV e abra `Atualizar_NBA.cmd` |
| Conferir a atualização | Revise a prévia; salve somente se os jogos e divergências estiverem corretos |
| Validar os dados | Execute o diagnóstico abaixo (somente leitura) |
| Atualizar o site | Faça commit apenas das alterações autorizadas e envie ao GitHub (instruções abaixo) |
| Atualizar eventos e Scouts | Abra `Atualizar_Historico.cmd` para registrar eventos confirmados ou importar o CSV da aba BD Scout |
| Receber feedback | Use o [roteiro de teste da V1.0](docs/TESTE_ACEITACAO_V1.md) e as verificações da V1.1 abaixo |

No PowerShell, dentro da pasta `nba-analytics`:

```powershell
.\.venv\Scripts\python.exe verify_career.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

O diagnóstico identifica a versão, as campanhas, o último jogo, a cobertura e as
lacunas numéricas. Não substitui a conferência dos resultados com a planilha original.
Na V1.1.1: 201 jogos (184–17), 70 mandos conhecidos e 18 registros de conquistas
(17 conquistados e um não conquistado). Os números são um checkpoint
e mudam com a atualização dos dados. A versão aparece no alto do painel.

Se a hospedagem mostrar a versão anterior após o push, recarregue a página (Ctrl+F5).
Se necessário, reinicie o app no Streamlit Community Cloud e aguarde a reconstrução.
Não há necessidade de excluir ou recriar a aplicação. Veja o [histórico de versões](CHANGELOG.md).

## Painel de carreira

- Snapshot V1.1.1: 201 partidas, 99 da campanha 2003-04 (75–7 na regular, 16–1 nos playoffs)
  e 102 da campanha 2004-05 (77–5 na regular, 16–4 nos playoffs). Duas temporadas completas e dois títulos.
- Oito abas: desempenho coletivo, meu jogador, rivais, franquias, companheiros, sala de troféus, recordes e histórico e dados.
- Filtros de temporada, fase, adversário e mando de quadra; séries de playoffs,
  comparações individuais, recordes, metas e ranking de companheiros por score MVP.
- Snapshot proveniente da planilha pessoal de carreira. A planilha continua sendo
  a fonte de registro; o painel é somente leitura. Novos jogos podem ser incorporados
  com o atualizador local da V0.6.

## Evolução analítica (V1.1)

- Filtros gerais de modalidade (Manual, Simulado, Desconhecido) e origem do registro
  (Registro direto, Reconstruído de prints, Reconstruído parcial, Estimado, Desconhecido).
  A classificação inicial foi reconciliada por temporada/fase/jogo, adversário, resultado
  e ambos os placares com a planilha de carreira. Não foram alterados placares ou estatísticas.
- 37 jogos manuais, 67 simulados e 97 desconhecidos; exemplos inferidos por minutos permanecem
  desconhecidos. Há 7 jogos explicitamente estimados, 32 reconstruídos de prints e 4 parciais.
  Origem desconhecida não é sinônimo de registro direto. O histórico completo preserva 201 jogos.
- Por padrão, a aba Recordes exclui jogos estimados das marcas e sequências; a seleção
  `Todas` restaura a base completa. Lacunas quebram sequências. Totais acumulados e sala
  de troféus mantêm o legado completo, com origem explícita na tabela de recordes.
- Meu jogador: médias móveis de 5/10 partidas do recorte, reiniciadas por temporada/fase,
  exigindo N observações conhecidas. FG% ponderado; partidas filtradas não são interpoladas.
- Franquias: comparação de séries de playoffs do mesmo adversário em todas as temporadas.
  Rivais: evolução de médias pareadas por campanha/fase de um atleta. Ambos respeitam
  modalidade e origem, mas não o filtro geral de temporada ou adversário.
- Histórico e dados: cobertura por temporada/fase, partidas a revisar, linha do tempo de
  recordes não estimados e conquistas confirmadas, mais eventos manuais. Scout: 15 checkpoints
  originais, notas internas e campanha posterior; não são probabilidades ou notas oficiais.
- Narrativas, recomendações e notas privadas da planilha não integram o snapshot. A data
  do Scout é a data de elaboração do relatório, não a data fictícia de uma partida no save.
- Correção do eixo percentual do aproveitamento acumulado: escala 0–100, rótulos inteiros.

### Atualizar dados novos

O fluxo de partidas continua em `Atualizar_NBA.cmd`. O importador reconhece somente
classificações explícitas da coluna `Nota / contexto`, sem publicar o texto, e aceita
colunas opcionais `Modalidade` e `Origem do registro`. Valores desconhecidos não apagam
classificações conhecidas. Inferências de modalidade permanecem desconhecidas.

Para manter o histórico de eventos e Scouts, abra `Atualizar_Historico.cmd` (local, porta 8504):

1. **Eventos**: informe temporada, fase/jogo quando conhecido, tipo, evento e fonte.
   Lesões e trocas não são inferidas; só registre fatos confirmados.
2. **Scouts**: exporte a aba `BD Scout` em CSV UTF-8. O importador usa somente as 16
   colunas iniciais, descarta narrativas, preserva checkpoints antigos e bloqueia divergências.
3. Confira e salve a prévia local; os backups ficam em `data/career_backups/`, fora do Git.
4. Revise e publique apenas arquivos aprovados: `career_data/events.csv` e/ou
   `career_data/scout_history.csv`. Não publique o CSV bruto da planilha.

O site hospedado continua somente leitura. Não é necessária API nem assinatura adicional.

## Central de recordes (V0.9)

- Recordes individuais e coletivos, com a identificação de todas as partidas empatadas
  na melhor marca e a cobertura dos dados. Ranking configurável das 10 melhores partidas
  por indicador; a tabela preserva todos os empates na marca de corte.
- Sequências de vitórias e derrotas: não cruzam temporadas, fases nem números de jogo
  ausentes. Exibe períodos, adversários e máximos por campanha/fase.
- Filtros próprios de temporada e fase para recordes e sequências; os filtros gerais
  não alteram a central. A comparação histórica usa todas as temporadas na fase selecionada.
- Marcos acumulados: partidas (a cada 50), vitórias (25), pontos (1.000), rebotes e
  assistências (500), tocos (250). Os totais e o histórico de cruzamento dos marcos
  usam toda a carreira registrada, independentemente de filtros; dados ausentes
  ficam fora da soma e a cobertura aparece nos cartões.
- Evolução de médias individuais e aproveitamento por temporada/fase, com seleção
  do indicador, amostra no gráfico e tabela de campanha. FG% é ponderado;
  playoffs em andamento são parciais. Sem novas dependências ou dados externos.

## Identidade visual (V0.8)

- Tema escuro original em roxo e dourado, inspirado no basquete e na equipe
  da carreira, sem reproduzir a identidade gráfica oficial da NBA ou dos Lakers.
- Cabeçalho com o último jogo registrado (placar, adversário, fase e resultado),
  independente do recorte dos filtros; indicadores em cartões nativos.
- Gráficos com hierarquia, bordas e tipografia consistentes; tabelas com primeira
  coluna textual fixada para auxiliar a consulta em telas estreitas.
- Sala de troféus com cartões de estado e contexto; contadores incluem apenas
  conquistas confirmadas. A tabela completa continua disponível para consulta.
- Layout responsivo: filtros e indicadores em duas colunas nas telas estreitas,
  painéis de gráficos empilhados e navegação horizontal pelas abas.
- Tema definido em `.streamlit/config.toml`, CSS local em `assets/career.css`.
  Não há fontes externas, imagens remotas, JavaScript personalizado ou instalação
  adicional. O importador, os dados, os filtros e os cálculos permanecem intactos.

- V0.8.1: os templates HTML locais e o CSS são renderizados via Markdown com
  HTML habilitado, evitando o módulo JavaScript separado de `st.html`, que
  apresentou falha de carregamento na aplicação hospedada. Os dados exibidos
  nos templates continuam escapados; não há JavaScript personalizado.

## Rivalidades e franquias (V0.7)

- **Franquias:** ranking configurável por saldo, aproveitamento, derrotas,
  número de confrontos ou desempenho individual, com mínimo de partidas ajustável.
- Perfil de cada franquia: campanha, sequência de confrontos, desempenho pessoal,
  saldo jogo a jogo, comparação com os demais adversários, divisão por mando,
  temporada/fase, séries de playoffs e principais rivais registrados.
- Mapa histórico das campanhas (V–D) por temporada e franquia quando o filtro
  contém mais de uma temporada.
- **Rivais:** ordenação adicional por derrotas do time, aproveitamento e diferença
  de pontos/impacto em amostras pareadas; comparação histórica por temporada,
  fase, franquia e mando. O mínimo de destaques limita o ranking, não o perfil.
- O ranking de franquias usa os filtros de temporada, fase e mando. O filtro
  global de adversário seleciona o perfil sem ocultar a base de comparação.
- As franquias são agrupadas pelo nome registrado no save; não inferimos mudanças
  de nome/localização. Os destaques de rivais são amostras, não todos os jogos
  disputados por cada atleta. A dificuldade depende do critério escolhido.
- Mando desconhecido é uma categoria separada. Percentuais de FG são ponderados;
  comparações individuais usam somente jogos com ambos os dados conhecidos para
  cada indicador. Diferenças de percentuais são expressas em pontos percentuais.
- As séries exibem os jogos do recorte, não necessariamente o placar completo
  da série quando há filtros. Sequências consideram os confrontos registrados.

Para abrir o novo painel de carreira localmente:

```powershell
.\.venv\Scripts\python.exe -m streamlit run career_app.py --server.address 127.0.0.1 --server.port 8502 --browser.gatherUsageStats false
```

## Atualizar os jogos da planilha (V0.6)

1. Abra o Google Sheets da carreira e selecione a aba **Temporada Atual**.
2. Em **Arquivo → Fazer download → Valores separados por vírgulas (.csv, página atual)**, baixe a aba.
3. No Windows, abra `Atualizar_NBA.cmd` com dois cliques. Alternativamente, no PowerShell, na pasta do projeto:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run update_app.py --server.address 127.0.0.1 --server.port 8503 --browser.gatherUsageStats false
   ```

4. Selecione o CSV. Confira os novos jogos, campos completados e divergências.
   Campos ausentes no arquivo não apagam dados conhecidos. Correções de valores já
   preenchidos exigem marcar a opção correspondente e conferir a prévia. Ao corrigir
   a identidade de um destaque, preserva-se a separação entre os atletas; estatísticas
   vazias do novo jogador não são herdadas do anterior.
5. Clique **Salvar atualização local**. O atualizador modifica somente `career_data/games.csv`,
   de forma atômica, e cria uma cópia do snapshot anterior em `data/career_backups/` (fora do Git).
6. Para visualizar na demonstração hospedada, revise e publique pelo Git:

   ```powershell
   git add career_data/games.csv
   git commit -m "dados: atualiza partidas da carreira"
   git push origin main
   ```

Se não houver alterações, não é necessário salvar nem criar um commit. A demonstração
continua somente leitura, sem upload ou gravação na nuvem. A importação não atualiza
os prêmios de `career_data/awards.csv` automaticamente: isso exige confirmação do resultado.

O importador reconhece os cabeçalhos das duas fases e a temporada/equipe da aba,
não depende da posição exata das linhas e aceita o CSV em UTF-8 (ponto ou vírgula decimal).
Partidas incompletas, duplicadas, placares incompatíveis e mudanças de equipe no meio
da mesma temporada são bloqueados. Compromissos agendados sem resultado são ignorados.
Se a planilha mudar de estrutura, o importador deve ser revisado; novas temporadas
com o mesmo formato podem ser importadas quando a temporada anterior estiver arquivada.
O CSV de origem, notas pessoais, credenciais e backups não são enviados ao GitHub.

Modo de linha de comando (opcional; prévia sem gravação por padrão):

```powershell
.\.venv\Scripts\python.exe career_import.py "C:\caminho\Temporada Atual.csv"
```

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

Para abrir a versão original de cadastro local da temporada 2003-04:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

O Streamlit abre a aplicação no navegador. A instalação inicial das dependências
requer internet; o uso é local e dispensa contas, chaves de API e hospedagem.

## Estrutura

- `career_app.py`: painel de carreira e visualizações de todas as temporadas.
- `career_core.py`: validação, métricas, rankings e comparações equivalentes.
- `rivalry_core.py`: rankings de franquias, sequências, comparações e métricas pareadas de rivais.
- `rivalry_views.py` e `career_ui.py`: visualizações históricas e componentes visuais compartilhados.
- `records_core.py` e `records_views.py`: regras e visualizações da central de recordes e marcos.
- `version.py` e `verify_career.py`: identificação da versão e diagnóstico local de integridade.
- `CHANGELOG.md` e `docs/TESTE_ACEITACAO_V1.md`: histórico e roteiro de avaliação.
- `.streamlit/config.toml` e `assets/career.css`: tema e adaptação visual do painel.
- `career_import.py`: leitura da exportação CSV, prévia, validação, fusão e backup.
- `update_app.py` e `Atualizar_NBA.cmd`: atualizador visual exclusivamente local.
- `career_data/games.csv` e `career_data/awards.csv`: snapshot de estatísticas do save.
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

## Demonstração na nuvem

O arquivo `demo_app.py` é a entrada para hospedagem no Streamlit Community Cloud.
A V1.1.1 usa somente os CSVs aprovados da pasta `career_data/` e não acessa o banco
SQLite local. Os arquivos anteriores de `demo_data/` são mantidos como referência
para testes de regressão. Não há cadastro ou exclusão de partidas na demonstração.

Para testar localmente a mesma versão da nuvem:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo_app.py --server.address 127.0.0.1 --server.port 8502 --browser.gatherUsageStats false
```

Configuração da hospedagem: repositório `matheus-barross/nba-analytics`,
branch `main`, arquivo de entrada `demo_app.py` e Python 3.14 no Streamlit Community Cloud
(verificado em 28/12/2026; o ambiente local foi testado com Python 3.13). A demonstração é somente leitura.
O conteúdo versionado pode ser consultado por qualquer visitante quando o repositório estiver público;
não publique credenciais, planilhas brutas, dados pessoais ou backups. Não há chaves de API
nem credenciais no repositório.

## Regras do painel de carreira

- A chave única é temporada + fase + jogo. A fase regular e os playoffs são separados.
- Destaques de rivais e companheiros são registros selecionados da planilha, não
  box scores completos; a ausência de um jogador não indica que ele não jogou.
- A comparação individual de cada indicador utiliza apenas jogos com ambos os dados
  disponíveis. FG% usa FGM/FGA acumulados, e não média simples dos percentuais.
- Score MVP = impacto médio × raiz quadrada do total de registros como destaque.
  O ranking completo de 2004-05 inclui os 20 jogos de playoffs, com 84 registros
  de Kobe Bryant e score 365,9. O recorte exclusivamente regular contém 70 destaques.
- Abreviações inequívocas de nomes foram unificadas (p. ex. K. Bryant, D. Nowitzki).
  Abreviações ambíguas permanecem como na fonte. Um texto no campo de impacto de
  Elton Brand (jogo 30 de 2003-04) foi tratado como dado ausente.
- Conquistas centrais e extras provêm do resumo de temporadas, sala de troféus e
  tracker oficial da planilha. As lideranças de 2004-05 utilizam o checkpoint
  aceito no jogo 81/82; título e MVP das Finais foram confirmados pelo jogador após a final contra Washington (4–2).
- Campos vazios não viram zeros. Os 99 placares e estatísticas individuais da
  versão anterior são reconciliados por testes automatizados.
- Nenhuma API, IA integrada, assinatura adicional, credencial ou planilha original
  é necessária para executar o snapshot localmente.

## Regras da versão original de cadastro local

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

Incorporar novas temporadas usando o atualizador, coletar feedback de
usuários e revisar melhorias a partir do uso real. A V1.1.1 conclui as duas
primeiras campanhas, sem substituir o histórico das versões anteriores.
