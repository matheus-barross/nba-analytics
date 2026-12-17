# Roteiro de teste — NBA Analytics V1.0.0

## Objetivo

Avaliar a versão privada da aplicação como usuário e como desenvolvedor convidado.
O NBA Analytics usa apenas os registros do save pessoal no NBA 2K, não estatísticas
da liga real. Nenhum dado precisa ser alterado para executar o roteiro.

## Acesso e uso

1. O proprietário pode convidar uma pessoa autorizada pelo Streamlit Community Cloud.
   Mantenha a aplicação e o repositório privados. Não compartilhe senha, token ou a
   planilha original. Acesso ao código no GitHub é opcional e deve ser concedido separadamente.
2. Abra o link privado com o e-mail autorizado. Confirme V1.0.0 no cabeçalho e no rodapé.
3. Teste em computador e celular, sem exigir a instalação de Python para visualização.

## Checklist de aceitação

| Área | Como testar | Resultado esperado |
|---|---|---|
| Cabeçalho | Abrir e mudar filtros | Versão e último jogo de toda a carreira não mudam com os filtros |
| Coletivo | Selecionar 2003-04, fase Todas | 99 jogos, 91 vitórias e 8 derrotas no snapshot inicial da V1.0.0 |
| Coletivo | Selecionar 2004-05, Playoffs | 4 jogos e 4 vitórias no snapshot inicial; aumenta quando houver novos registros |
| Meu jogador | Conferir PPG, RPG, APG e FG% | Médias por recorte; sem dados aparecem como traço, não zero |
| Rivais | Escolher um adversário individual e ordenar ranking | Comparações apenas quando ambos têm os dados; sem erro com filtros sem jogos |
| Franquias | Escolher Dallas Mavericks e alterar o mando | Perfil acompanha a seleção; mando desconhecido permanece separado |
| Companheiros | Conferir Kobe Bryant no recorte 2004-05 | Ranking baseado nos destaques selecionados, não em todos os jogos do atleta |
| Sala de troféus | Abrir as conquistas de cada temporada | Prêmios em disputa não aumentam os contadores conquistados |
| Recordes | Filtrar fase e ordenar melhores atuações | Recordes preservam empates; marcos acumulados continuam sendo de toda a carreira |
| Responsividade | Acessar pelo celular | Abas navegáveis horizontalmente, gráficos e tabelas legíveis, sem erros de carregamento |
| Privacidade | Navegar no site hospedado | Nenhuma opção de escrita, exclusão ou importação de dados |

Os números de referência pressupõem os 185 jogos registrados no lançamento e podem
mudar com novas importações. Para conferir os números atuais, execute o diagnóstico
local descrito no README.

## Feedback sugerido

- O que funcionou e o que dificultou a navegação?
- As regras dos filtros e as amostras de comparação estão claras?
- As tabelas e gráficos são legíveis no celular?
- Algum resultado parece incoerente? Informe a aba, os filtros e o valor esperado.
- Que melhoria teria maior utilidade no acompanhamento do save?

Quando houver um erro, informe também a versão do cabeçalho, dispositivo/navegador e
passos para reproduzir; um print sem dados de login é suficiente. Não é necessário
editar a planilha nem o CSV para testar a versão hospedada.
