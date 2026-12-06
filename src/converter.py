"""Преобразование конфигурации в текст TOML."""

import tomli_w

from src.parser import parse_config


def convert_to_toml(source_text: str) -> str:
    """Разобрать исходный текст и сформировать документ TOML."""
    configuration = parse_config(source_text)
    toml_text = tomli_w.dumps(configuration)
    return toml_text