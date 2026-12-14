"""Interface de linha de comando da automação."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from .analysis import analyze
from .config import load_settings
from .logging_setup import log_event, setup_logging
from .readers import InputError, import_csv_to_sqlite, read_input
from .reports import WRITERS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="report-automation",
        description=(
            "Gera relatórios de vendas e estoque (Excel, HTML e CSV) "
            "a partir de um CSV ou banco SQLite."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    report = subparsers.add_parser("relatorio", help="Gera o relatório de vendas/estoque")
    report.add_argument("--input", required=True, help="Arquivo .csv ou banco .db/.sqlite de entrada")
    report.add_argument("--table", default="vendas", help="Tabela do SQLite (padrão: vendas)")
    report.add_argument(
        "--format",
        default="xlsx,html",
        help="Formatos separados por vírgula: xlsx, html, csv (padrão: xlsx,html)",
    )
    report.add_argument("--output-dir", help="Pasta de saída (padrão: relatorios)")
    report.add_argument("--config", help="Arquivo JSON de configuração")
    report.add_argument("--low-stock", type=int, help="Limite para alerta de estoque baixo")
    report.add_argument("--anomaly-factor", type=float, help="Fator para venda fora do padrão")
    report.add_argument("--log-file", help="Arquivo para gravar os logs em JSON")
    report.add_argument(
        "--strict",
        action="store_true",
        help="Falha se houver qualquer registro inválido",
    )
    report.add_argument("--verbose", action="store_true", help="Logs mais detalhados")

    importer = subparsers.add_parser(
        "importar", help="Importa um CSV válido para um banco SQLite"
    )
    importer.add_argument("--input", required=True, help="Arquivo .csv de entrada")
    importer.add_argument("--db", required=True, help="Banco SQLite de destino")
    importer.add_argument("--table", default="vendas", help="Tabela de destino (padrão: vendas)")
    return parser


def _run_report(args) -> int:
    settings = load_settings(
        config_path=args.config,
        overrides={
            "low_stock_threshold": args.low_stock,
            "anomaly_factor": args.anomaly_factor,
            "output_dir": args.output_dir,
            "log_file": args.log_file,
        },
    )
    logger = setup_logging(settings.log_file, verbose=args.verbose)
    log_event(logger, logging.INFO, "inicio_relatorio", input=args.input)

    records, invalid = read_input(args.input, table=args.table)
    log_event(
        logger,
        logging.INFO,
        "dados_lidos",
        valid_records=len(records),
        invalid_records=len(invalid),
    )
    if args.strict and invalid:
        for item in invalid:
            log_event(
                logger, logging.ERROR, "registro_invalido",
                line=item.line, reason=item.reason,
            )
        print(
            f"Erro: {len(invalid)} registro(s) inválido(s) e o modo --strict está ativo.",
            file=sys.stderr,
        )
        return 2
    if not records:
        print("Erro: nenhum registro válido encontrado na entrada.", file=sys.stderr)
        return 2

    report = analyze(
        records,
        invalid,
        low_stock_threshold=settings.low_stock_threshold,
        anomaly_factor=settings.anomaly_factor,
    )

    formats = [item.strip().lower() for item in args.format.split(",") if item.strip()]
    unknown = [item for item in formats if item not in WRITERS]
    if unknown:
        print(f"Erro: formato(s) não suportado(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    output_dir = Path(settings.output_dir)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    generated: list[Path] = []
    for fmt in formats:
        path = output_dir / f"relatorio-vendas-{stamp}.{fmt}"
        WRITERS[fmt](report, path)
        generated.append(path)
        log_event(logger, logging.INFO, "relatorio_gerado", format=fmt, path=str(path))

    revenue_brl = (
        f"R$ {report.total_revenue:,.2f}"
        .replace(",", "X").replace(".", ",").replace("X", ".")
    )
    print(
        f"Relatório gerado: {report.total_records} registro(s), "
        f"{report.total_items} item(ns), receita de {revenue_brl}, "
        f"{len(report.low_stock)} produto(s) com estoque baixo e "
        f"{len(report.alerts)} alerta(s)."
    )
    for path in generated:
        print(f"- {path}")
    if invalid:
        print(
            f"Aviso: {len(invalid)} registro(s) inválido(s) foram ignorados "
            "(detalhes na aba 'Registros inválidos' do Excel).",
            file=sys.stderr,
        )
    log_event(logger, logging.INFO, "fim_relatorio", alerts=len(report.alerts))
    return 0


def _run_import(args) -> int:
    logger = setup_logging()
    count = import_csv_to_sqlite(args.input, args.db, table=args.table)
    log_event(logger, logging.INFO, "importacao_concluida", records=count, db=args.db)
    print(f"{count} registro(s) importados para {args.db} (tabela {args.table}).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "relatorio":
            return _run_report(args)
        if args.command == "importar":
            return _run_import(args)
    except (InputError, FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
