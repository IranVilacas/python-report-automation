# Automação de Relatórios de Vendas e Estoque — Python

Ferramenta de linha de comando que lê dados de vendas/estoque de **CSV ou SQLite**, valida os registros, calcula indicadores, detecta **estoque baixo** e **vendas fora do padrão** e gera relatórios em **Excel (.xlsx)**, **HTML** e **CSV**, com logs estruturados em JSON.

Projeto de portfólio de **Iran Vilacas** — Analista de Desenvolvimento Jr. | Sistemas de Informação. A ideia nasceu da experiência com sistemas de varejo e sustentação: transformar a planilha/exportação do dia em um relatório confiável, sem retrabalho manual.

## Problema que resolve

Em operações de varejo e suporte, é comum alguém exportar vendas para uma planilha, conferir estoque produto a produto e montar o relatório na mão. Isso consome tempo e esconde erros: linha com data inválida, preço digitado errado, produto acabando sem ninguém perceber. Esta automação faz esse caminho em um comando, registra o que foi ignorado e sinaliza o que merece atenção.

## Funcionalidades

- Leitura de **CSV** (vírgula ou ponto e vírgula, datas `AAAA-MM-DD` ou `DD/MM/AAAA`, valores `249.90`, `249,90` e `1.249,90`) e de **SQLite** (tabela configurável)
- Validação registro a registro: inválidos são coletados com linha e motivo em português, sem derrubar o relatório (modo `--strict` para falhar)
- Indicadores: receita total, itens vendidos, ticket médio, vendas por produto, por categoria e por dia
- Alerta de **estoque baixo** usando o saldo mais recente de cada SKU
- Detecção de **venda fora do padrão**: dia com receita muito acima/abaixo da mediana do período
- Relatórios em **Excel** (abas Resumo, Vendas por produto, Por categoria, Por dia, Estoque baixo, Alertas e Registros inválidos), **HTML** e **CSV**
- **Logs estruturados em JSON** (console e arquivo), prontos para agendamento e monitoramento
- Configuração por arquivo JSON, variáveis de ambiente e argumentos da CLI
- Comando para **importar CSV para SQLite**, para quem quer sair da planilha e consultar com SQL

## Tecnologias

- Python 3.11+ (biblioteca padrão para CSV, SQLite, análise, HTML e logs)
- [openpyxl](https://openpyxl.readthedocs.io/) — única dependência externa, para gerar o Excel
- Testes com `unittest` e CI no GitHub Actions (Python 3.11 e 3.12)

## Como rodar

```bash
# 1. Instalar a dependência do Excel
pip install -r requirements.txt

# 2. Gerar o relatório a partir dos dados de exemplo
PYTHONPATH=src python -m report_automation relatorio \
  --input data/exemplo.csv \
  --format xlsx,html,csv \
  --output-dir relatorios
```

No Windows (PowerShell):

```powershell
$env:PYTHONPATH = "src"
python -m report_automation relatorio --input data/exemplo.csv --format xlsx,html,csv
```

Também dá para instalar como comando:

```bash
pip install .
report-automation relatorio --input data/exemplo.csv
```

### A partir de um banco SQLite

```bash
# Importa o CSV para um banco local
PYTHONPATH=src python -m report_automation importar \
  --input data/exemplo.csv --db vendas.db

# Gera o relatório lendo do banco
PYTHONPATH=src python -m report_automation relatorio --input vendas.db
```

### Opções principais

| Opção | Descrição | Padrão |
| --- | --- | --- |
| `--input` | Arquivo `.csv` ou banco `.db`/`.sqlite` | obrigatório |
| `--format` | `xlsx`, `html`, `csv` separados por vírgula | `xlsx,html` |
| `--output-dir` | Pasta de saída | `relatorios` |
| `--low-stock` | Limite para alerta de estoque baixo | `5` |
| `--anomaly-factor` | Fator sobre a mediana diária para venda atípica | `2.0` |
| `--config` | Arquivo JSON de configuração | — |
| `--log-file` | Arquivo de logs em JSON | só console |
| `--strict` | Falha se houver registro inválido | desligado |

Configuração também por variáveis de ambiente: `REPORT_AUTOMATION_LOW_STOCK`, `REPORT_AUTOMATION_ANOMALY_FACTOR`, `REPORT_AUTOMATION_OUTPUT_DIR` e `REPORT_AUTOMATION_LOG_FILE`. Veja `config.example.json`.

## Formato dos dados

Colunas obrigatórias (CSV ou tabela SQLite):

| Coluna | Exemplo | Observação |
| --- | --- | --- |
| `data` | `2026-12-01` ou `01/12/2026` | data da venda |
| `produto` | `Teclado mecânico` | nome do produto |
| `sku` | `TEC-001` | código único; é normalizado em maiúsculas |
| `categoria` | `Periféricos` | agrupamento do relatório |
| `quantidade` | `2` | inteiro maior que zero |
| `preco_unitario` | `249,90` | aceita vírgula ou ponto decimal |
| `estoque_atual` | `18` | saldo conhecido; vale o da linha mais recente do SKU |

Os dados em `data/exemplo.csv` são **fictícios**, criados só para demonstração, incluindo um dia de promoção (venda atípica) e produtos com estoque baixo.

## Saída gerada

Na pasta de saída, arquivos com carimbo de data/hora, por exemplo:

```text
relatorios/
  relatorio-vendas-20261214-183000.xlsx
  relatorio-vendas-20261214-183000.html
  relatorio-vendas-20261214-183000.csv
```

O Excel traz o resumo com indicadores e uma aba por visão (produto, categoria, dia, estoque baixo, alertas e registros inválidos), com filtros e formatação em reais.

## Agendamento

Linux/macOS com `cron` (todo dia às 7h):

```cron
0 7 * * * cd /caminho/do/projeto && PYTHONPATH=src python3 -m report_automation relatorio --input data/exemplo.csv --log-file logs/report-automation.log
```

Windows com o Agendador de Tarefas (PowerShell):

```powershell
$action = New-ScheduledTaskAction -Execute "python" `
  -Argument "-m report_automation relatorio --input data/exemplo.csv --log-file logs/report-automation.log" `
  -WorkingDirectory "C:\caminho\do\projeto"
$trigger = New-ScheduledTaskTrigger -Daily -At 7am
Register-ScheduledTask -TaskName "RelatorioVendas" -Action $action -Trigger $trigger
```

Lembre de definir `PYTHONPATH=src` no ambiente da tarefa ou instalar o projeto com `pip install .`.

## Arquitetura

```text
src/report_automation/
  cli.py            # argumentos, comandos relatorio/importar, códigos de saída
  config.py         # padrão < JSON < ambiente < CLI
  readers.py        # leitura CSV/SQLite, validação e importação
  analysis.py       # agregações, estoque baixo e anomalias
  reports.py        # escrita Excel/HTML/CSV
  logging_setup.py  # logs estruturados em JSON
  models.py         # dataclasses do domínio
tests/              # unittest: leitura, análise, relatórios e CLI
data/exemplo.csv    # dados fictícios de demonstração
```

## Decisões técnicas

- **Biblioteca padrão primeiro:** CSV, SQLite, `Decimal` para dinheiro, datas e logs não precisam de dependência; só o Excel usa `openpyxl`.
- **Dinheiro com `Decimal`**, nunca `float`, para não acumular erro de arredondamento.
- **Validação que não derruba o relatório:** registros inválidos são reportados com motivo; `--strict` existe para rotinas que preferem falhar.
- **Anomalia por mediana**, não média: o próprio dia atípico distorce a média e esconderia o alerta.
- **Estoque pelo registro mais recente do SKU**, porque o saldo muda ao longo do período.
- **Logs em JSON** para facilitar leitura por ferramentas de monitoramento quando roda agendado.

## Testes

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Próximos passos

- Envio automático do relatório por e-mail/Teams ao final da rotina
- Leitura de planilhas `.xlsx` de entrada e de APIs de ERP
- Comparativo com o período anterior (variação percentual)
- Previsão simples de ruptura de estoque pela velocidade de venda

## Licença

MIT

---
<!-- marca-iran-vilacas -->
### ✦ Marca do autor

<p align="center"><img src="https://raw.githubusercontent.com/IranVilacas/IranVilacas/main/assets/marca-iran.jpg" alt="Marca de Iran Vilacas" width="420"></p>

**Iran Vilacas** — Analista de Desenvolvimento Jr. | Sistemas de Informação  
[GitHub](https://github.com/IranVilacas) · [LinkedIn](https://www.linkedin.com/in/iran-vilacas-0ba99320a/) · Rio das Ostras/RJ, Brasil

> Construído com curiosidade, código e persistência. — **Iran Vilacas**
