import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from report_automation.analysis import analyze
from report_automation.cli import main
from report_automation.models import InvalidRecord, SaleRecord
from report_automation.reports import write_csv, write_html, write_xlsx


def sample_report():
    records = [
        SaleRecord(date(2026, 12, 1), "Teclado", "TEC-1", "Periféricos", 2, Decimal("249.90"), 3),
        SaleRecord(date(2026, 12, 2), "Mouse", "MOU-1", "Periféricos", 1, Decimal("119.90"), 20),
    ]
    invalid = [InvalidRecord(line=4, reason="data inválida", raw={"data": "x"})]
    return analyze(records, invalid, low_stock_threshold=5)


class ReportsTest(unittest.TestCase):
    def test_gera_xlsx_com_abas(self):
        from openpyxl import load_workbook

        with tempfile.TemporaryDirectory() as tmp:
            path = write_xlsx(sample_report(), Path(tmp) / "relatorio.xlsx")
            workbook = load_workbook(path)
            self.assertIn("Resumo", workbook.sheetnames)
            self.assertIn("Vendas por produto", workbook.sheetnames)
            self.assertIn("Estoque baixo", workbook.sheetnames)
            self.assertIn("Registros inválidos", workbook.sheetnames)
            sheet = workbook["Vendas por produto"]
            self.assertEqual(sheet["A2"].value, "TEC-1")

    def test_gera_html_e_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            html_path = write_html(sample_report(), Path(tmp) / "relatorio.html")
            self.assertIn("Teclado", html_path.read_text(encoding="utf-8"))
            csv_path = write_csv(sample_report(), Path(tmp) / "relatorio.csv")
            content = csv_path.read_text(encoding="utf-8-sig")
            self.assertIn("TEC-1", content)
            self.assertIn("499,80", content)


class CliTest(unittest.TestCase):
    def test_cli_gera_relatorio_a_partir_de_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "vendas.csv"
            csv_path.write_text(
                "data,produto,sku,categoria,quantidade,preco_unitario,estoque_atual\n"
                "2026-12-01,Teclado,TEC-1,Periféricos,2,249.90,3\n",
                encoding="utf-8",
            )
            output_dir = Path(tmp) / "saida"
            exit_code = main(
                [
                    "relatorio",
                    "--input", str(csv_path),
                    "--format", "xlsx,html,csv",
                    "--output-dir", str(output_dir),
                ]
            )
            self.assertEqual(exit_code, 0)
            generated = sorted(p.suffix for p in output_dir.iterdir())
            self.assertEqual(generated, [".csv", ".html", ".xlsx"])

    def test_cli_strict_falha_com_registro_invalido(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "vendas.csv"
            csv_path.write_text(
                "data,produto,sku,categoria,quantidade,preco_unitario,estoque_atual\n"
                "2026-12-01,Teclado,TEC-1,Periféricos,2,249.90,3\n"
                "invalido,Mouse,MOU-1,Periféricos,1,99.90,5\n",
                encoding="utf-8",
            )
            exit_code = main(
                ["relatorio", "--input", str(csv_path), "--strict",
                 "--output-dir", str(Path(tmp) / "saida")]
            )
            self.assertEqual(exit_code, 2)


if __name__ == "__main__":
    unittest.main()
