"""Разбор конфигурации с помощью грамматики Lark."""

from pathlib import Path

from lark import Lark, UnexpectedInput

from src.errors import ConfigError
from src.interpreter import ConfigInterpreter

GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")


def parse_config(source_text: str) -> dict:
    """Разобрать текст и вычислить значения конфигурации."""
    grammar_text = GRAMMAR_PATH.read_text(encoding="utf-8")
    parser = Lark(
        grammar_text,
        parser="lalr",
        maybe_placeholders=False,
    )

    try:
        syntax_tree = parser.parse(source_text)
    except UnexpectedInput as error:
        context = error.get_context(source_text)
        message = (
            f"Синтаксическая ошибка: строка {error.line}, "
            f"столбец {error.column}.\n{context}"
        )
        raise ConfigError(message) from error

    interpreter = ConfigInterpreter()
    configuration = interpreter.visit(syntax_tree)
    return configuration