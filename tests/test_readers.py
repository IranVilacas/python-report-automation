import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from report_automation.readers import InputError, import_csv_to_sqlite, read_csv, read_sqlite

HEADER = "data;produto;sku;categoria;quantidade;preco_unitario;estoque_atual\n"


class ReadersTest(unittest.TestCase):
    def _write_csv(self, content: str) -> Path:
        tmp = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8"
        )
        tmp.write(content)
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink, missing_ok=True)
        return Path(tmp.name)

    def test_le_csv_brasileiro_com_decimal_com_virgula(self):
        path = self._write_csv(
            HEADER + "01/12/2026;Teclado;tec-001;Periféricos;2;1.249,90;10\n"
        )
        records, invalid = read_csv(path)
        self.assertEqual(invalid, [])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].sku, "TEC-001")  # SKU normalizado
        self.assertEqual(records[0].unit_price, Decimal("1249.90"))
        self.assertEqual(records[0].revenue, Decimal("2499.80"))

    def test_registros_invalidos_sao_coletados_com_motivo(self):
        path = self._write_csv(
            HEADER
            + "2026-12-01;Mouse;MOU-1;Periféricos;1;99.90;5\n"
            + "32/13/2026;Mouse;MOU-1;Periféricos;1;99.90;5\n"
            + "2026-12-02;;MOU-2;Periféricos;1;99.90;5\n"
            + "2026-12-02;Webcam;WEB-1;Vídeo;0;329.90;2\n"
            + "2026-12-02;Webcam;WEB-1;Vídeo;1;-10;2\n"
        )
        records, invalid = read_csv(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(len(invalid), 4)
        self.assertTrue(all(item.reason for item in invalid))
        self.assertEqual(invalid[0].line, 3)

    def test_coluna_obrigatoria_ausente_gera_erro(self):
        path = self._write_csv("data;produto\n2026-12-01;Mouse\n")
        with self.assertRaises(InputError):
            read_csv(path)

    def test_importa_csv_para_sqlite_e_le_de_volta(self):
        csv_path = self._write_csv(
            HEADER
            + "2026-12-01;Mouse;MOU-1;Periféricos;2;99.90;5\n"
            + "2026-12-02;Teclado;TEC-1;Periféricos;1;249.90;8\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "vendas.db"
            count = import_csv_to_sqlite(csv_path, db_path)
            self.assertEqual(count, 2)
            records, invalid = read_sqlite(db_path)
            self.assertEqual(invalid, [])
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0].product, "Mouse")


if __name__ == "__main__":
    unittest.main()
