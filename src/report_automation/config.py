"""Configuração por arquivo JSON, variáveis de ambiente e CLI.

Precedência (da menor para a maior): valores padrão < arquivo JSON <
variáveis de ambiente < argumentos da linha de comando.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    low_stock_threshold: int = 5
    anomaly_factor: float = 2.0
    output_dir: str = "relatorios"
    log_file: str | None = None

    def validate(self) -> None:
        if self.low_stock_threshold < 0:
            raise ValueError("O limite de estoque baixo não pode ser negativo.")
        if self.anomaly_factor <= 1:
            raise ValueError("O fator de anomalia deve ser maior que 1.")


_ENV_MAP = {
    "REPORT_AUTOMATION_LOW_STOCK": ("low_stock_threshold", int),
    "REPORT_AUTOMATION_ANOMALY_FACTOR": ("anomaly_factor", float),
    "REPORT_AUTOMATION_OUTPUT_DIR": ("output_dir", str),
    "REPORT_AUTOMATION_LOG_FILE": ("log_file", str),
}


def load_settings(
    config_path: str | Path | None = None,
    overrides: dict | None = None,
    environ: dict | None = None,
) -> Settings:
    settings = Settings()

    if config_path:
        path = Path(config_path)
        if not path.exists():
            raise FileNotFoundError(f"Arquivo de configuração não encontrado: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("O arquivo de configuração deve conter um objeto JSON.")
        for key, value in data.items():
            if hasattr(settings, key):
                setattr(settings, key, value)

    env = os.environ if environ is None else environ
    for env_name, (attr, caster) in _ENV_MAP.items():
        raw = env.get(env_name)
        if raw not in (None, ""):
            try:
                setattr(settings, attr, caster(raw))
            except ValueError as exc:
                raise ValueError(
                    f"Valor inválido em {env_name}: {raw!r}"
                ) from exc

    for key, value in (overrides or {}).items():
        if value is not None and hasattr(settings, key):
            setattr(settings, key, value)

    settings.validate()
    return settings
