"""Чтение стандартного ввода и обработка аргументов запуска."""

import argparse
import sys
from pathlib import Path

from src.converter import convert_to_toml
from src.errors import ConfigError

SUCCESS = 0
FAILURE = 1


def create_argument_parser() -> argparse.ArgumentParser:
    """Описать доступные параметры командной строки."""
    argument_parser = argparse.ArgumentParser(
        description="Преобразование учебной конфигурации в TOML.",
    )
    argument_parser.add_argument(
        "-o",
        "--output",
        required=True,
        type=Path,
        help="путь к выходному файлу TOML",
    )
    return argument_parser


def main(arguments=None) -> int:
    """Прочитать конфигурацию и сохранить результат либо сообщить ошибку."""
    argument_parser = create_argument_parser()
    options = argument_parser.parse_args(arguments)

    try:
        source_text = sys.stdin.read()
        toml_text = convert_to_toml(source_text)
        options.output.write_text(toml_text, encoding="utf-8")
    except ConfigError as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return FAILURE
    except (OSError, UnicodeError) as error:
        print(f"Ошибка чтения или записи: {error}", file=sys.stderr)
        return FAILURE

    return SUCCESS