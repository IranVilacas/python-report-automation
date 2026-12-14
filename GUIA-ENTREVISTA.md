# Guia de entrevista — Automação de relatórios em Python

Como explicar este projeto sem exagerar: ele é uma ferramenta de portfólio, feita para demonstrar Python, SQL, automação e cuidado com dados.

## Pitch de 30 segundos

"Eu criei uma automação em Python que lê vendas e estoque de CSV ou SQLite, valida os registros, calcula receita, ticket médio e vendas por produto/categoria/dia, alerta produto com estoque baixo e dia de venda fora do padrão, e gera relatório em Excel, HTML e CSV com logs em JSON. Ela foi pensada para rodar agendada, por exemplo todo dia de manhã, substituindo a conferência manual de planilha."

## Perguntas prováveis

**Por que Python e pouca dependência?**
Porque a biblioteca padrão já resolve CSV, SQLite, datas e logs. A única dependência é o openpyxl para gerar Excel formatado. Menos dependência significa instalação mais simples e menos quebra em rotina agendada.

**Como você trata dado errado?**
Valido linha a linha: data, quantidade, preço, estoque, SKU. O registro inválido não derruba o relatório; ele vai para uma aba própria com linha e motivo. Se a rotina precisar ser rigorosa, existe o modo `--strict`, que falha.

**Por que Decimal e não float para dinheiro?**
Float acumula erro binário (0.1 + 0.2 não é exatamente 0.3). Com Decimal, a receita fecha centavo a centavo.

**Como detecta venda fora do padrão?**
Comparo a receita de cada dia com a mediana dos dias do período. Se passar do dobro da mediana, ou cair abaixo da metade, gera alerta. Mediana é melhor que média aqui porque o dia atípico distorce a média.

**E o estoque baixo?**
Uso o saldo da ocorrência mais recente de cada SKU e comparo com um limite configurável. Produto abaixo do limite entra no alerta e na aba própria do Excel.

**Como roda sozinho?**
É uma CLI com códigos de saída e logs em JSON, então agenda no cron do Linux ou no Agendador de Tarefas do Windows. Os exemplos estão no README.

**O que você faria depois?**
Enviar o relatório por e-mail, ler planilha Excel de entrada, comparar com o período anterior e estimar em quantos dias o estoque acaba pela velocidade de venda.

## O que não afirmar

- Não dizer que está em produção em empresa; é projeto de portfólio com dados fictícios.
- Não prometer previsão estatística avançada; a detecção de anomalia é regra simples e explicável.
- Se perguntarem de pandas: dizer que conhece o conceito, mas neste projeto preferiu biblioteca padrão por leveza — e que pandas faria sentido com volumes maiores.
