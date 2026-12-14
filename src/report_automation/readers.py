"""Leitura e validação de dados de vendas/estoque (CSV e SQLite)."""

from __future__ import annotations

import csv
import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import InvalidRecord, SaleRecord

REQUIRED_COLUMNS = [
    "data",
    "produto",
    "sku",
    "categoria",
    "quantidade",
    "preco_unitario",
    "estoque_atual",
]


class InputError(Exception):
    """Erro de entrada com mensagem amigável em português."""


def _parse_date(value: str) -> date:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"data inválida: {value!r} (use AAAA-MM-DD ou DD/MM/AAAA)")


def _parse_decimal(value: str) -> Decimal:
    text = value.strip().replace("R$", "").strip()
    # Aceita 249.90, 249,90 e 1.249,90.
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        return Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"número inválido: {value!r}") from exc


def _parse_int(value: str, field_name: str) -> int:
    try:
        number = _parse_decimal(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} inválido: {value!r}") from exc
    if number != number.to_integral_value():
        raise ValueError(f"{field_name} deve ser um número inteiro: {value!r}")
    return int(number)


def _validate_row(row: dict, line: int | None) -> SaleRecord:
    def text(name: str) -> str:
        return str(row.get(name) or "").strip()

    product = text("produto")
    sku = text("sku").upper()
    category = text("categoria") or "Sem categoria"
    if not product:
        raise ValueError("produto vazio")
    if not sku:
        raise ValueError("SKU vazio")

    quantity = _parse_int(text("quantidade"), "quantidade")
    if quantity <= 0:
        raise ValueError("quantidade deve ser maior que zero")

    unit_price = _parse_decimal(text("preco_unitario"))
    if unit_price < 0:
        raise ValueError("preço unitário não pode ser negativo")

    current_stock = _parse_int(text("estoque_atual"), "estoque atual")
    if current_stock < 0:
        raise ValueError("estoque atual não pode ser negativo")

    return SaleRecord(
        sale_date=_parse_date(text("data")),
        product=product,
        sku=sku,
        category=category,
        quantity=quantity,
        unit_price=unit_price,
        current_stock=current_stock,
        source_line=line,
    )


def _rows_to_records(rows: list[tuple[int | None, dict]]):
    records: list[SaleRecord] = []
    invalid: list[InvalidRecord] = []
    for line, row in rows:
        try:
            records.append(_validate_row(row, line))
        except ValueError as exc:
            invalid.append(
                InvalidRecord(
                    line=line,
                    reason=str(exc),
                    raw={k: str(v) for k, v in row.items() if v is not None},
                )
            )
    return records, invalid


def read_csv(path: str | Path):
    path = Path(path)
    if not path.exists():
        raise InputError(f"Arquivo não encontrado: {path}")
    # utf-8-sig aceita CSV exportado do Excel com BOM; o delimitador é
    # detectado para aceitar tanto vírgula quanto ponto e vírgula.
    with path.open(newline="", encoding="utf-8-sig") as handle:
        sample = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(handle, dialect=dialect)
        headers = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED_COLUMNS if c not in headers]
        if missing:
            raise InputError(
                "Colunas obrigatórias ausentes no CSV: " + ", ".join(missing)
            )
        rows = []
        for index, raw in enumerate(reader, start=2):
            row = {(k or "").strip().lower(): v for k, v in raw.items()}
            if all(not str(v or "").strip() for v in row.values()):
                continue  # ignora linhas totalmente vazias
            rows.append((index, row))
    return _rows_to_records(rows)


def read_sqlite(path: str | Path, table: str = "vendas"):
    path = Path(path)
    if not path.exists():
        raise InputError(f"Banco SQLite não encontrado: {path}")
    if not table.replace("_", "").isalnum():
        raise InputError(f"Nome de tabela inválido: {table!r}")
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        cursor = connection.execute(
            f"SELECT {', '.join(REQUIRED_COLUMNS)} FROM {table}"
        )
        rows = [
            (index, dict(row)) for index, row in enumerate(cursor.fetchall(), start=1)
        ]
    except sqlite3.Error as exc:
        raise InputError(
            f"Não foi possível ler a tabela '{table}' do SQLite: {exc}"
        ) from exc
    finally:
        connection.close()
    return _rows_to_records(rows)


def read_input(path: str | Path, table: str = "vendas"):
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return read_csv(path)
    if suffix in {".db", ".sqlite", ".sqlite3"}:
        return read_sqlite(path, table=table)
    raise InputError(
        f"Formato não suportado: {suffix or '(sem extensão)'}. Use .csv ou .db/.sqlite."
    )


def import_csv_to_sqlite(csv_path: str | Path, db_path: str | Path, table: str = "vendas") -> int:
    """Importa os registros válidos de um CSV para uma tabela SQLite."""
    if not table.replace("_", "").isalnum():
        raise InputError(f"Nome de tabela inválido: {table!r}")
    records, invalid = read_csv(csv_path)
    if invalid:
        reasons = "; ".join(f"linha {item.line}: {item.reason}" for item in invalid[:5])
        raise InputError(f"CSV com registros inválidos, importação cancelada: {reasons}")
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {table} (
                data TEXT NOT NULL,
                produto TEXT NOT NULL,
                sku TEXT NOT NULL,
                categoria TEXT NOT NULL,
                quantidade INTEGER NOT NULL,
                preco_unitario TEXT NOT NULL,
                estoque_atual INTEGER NOT NULL
            )
            """
        )
        connection.executemany(
            f"INSERT INTO {table} VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    record.sale_date.isoformat(),
                    record.product,
                    record.sku,
                    record.category,
                    record.quantity,
                    str(record.unit_price),
                    record.current_stock,
                )
                for record in records
            ],
        )
        connection.commit()
    finally:
        connection.close()
    return len(records)
