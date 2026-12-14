import unittest
from datetime import date
from decimal import Decimal

from report_automation.analysis import analyze
from report_automation.models import SaleRecord


def record(day, sku, quantity, price, stock, category="Periféricos", product=None):
    return SaleRecord(
        sale_date=date(2026, 12, day),
        product=product or sku,
        sku=sku,
        category=category,
        quantity=quantity,
        unit_price=Decimal(price),
        current_stock=stock,
    )


class AnalysisTest(unittest.TestCase):
    def test_agregacoes_e_ticket_medio(self):
        report = analyze(
            [
                record(1, "TEC-1", 2, "100.00", 10),
                record(1, "MOU-1", 1, "50.00", 3),
                record(2, "TEC-1", 1, "100.00", 9),
            ]
        )
        self.assertEqual(report.total_revenue, Decimal("350.00"))
        self.assertEqual(report.total_items, 4)
        self.assertEqual(report.average_ticket, Decimal("116.67"))
        self.assertEqual(report.products[0].sku, "TEC-1")
        self.assertEqual(report.products[0].quantity_sold, 3)
        self.assertEqual(len(report.days), 2)

    def test_estoque_baixo_usa_ocorrencia_mais_recente(self):
        report = analyze(
            [
                record(1, "TEC-1", 1, "100.00", 20),
                record(3, "TEC-1", 1, "100.00", 2),  # saldo caiu
                record(2, "MOU-1", 1, "50.00", 1),
                record(3, "MOU-1", 1, "50.00", 30),  # reposição
            ],
            low_stock_threshold=5,
        )
        self.assertEqual([p.sku for p in report.low_stock], ["TEC-1"])
        self.assertTrue(any(a.kind == "estoque_baixo" for a in report.alerts))

    def test_detecta_dia_de_venda_fora_do_padrao(self):
        records = [record(day, "TEC-1", 1, "100.00", 50) for day in range(1, 6)]
        records.append(record(6, "TEC-1", 20, "100.00", 50))  # dia atípico
        report = analyze(records, anomaly_factor=2.0)
        kinds = [a.kind for a in report.alerts]
        self.assertIn("venda_atipica_alta", kinds)

    def test_sem_registros_nao_quebra(self):
        report = analyze([])
        self.assertEqual(report.total_revenue, Decimal("0"))
        self.assertEqual(report.products, [])
        self.assertIsNone(report.period_start)


if __name__ == "__main__":
    unittest.main()
