"""Разбор конфигурации с помощью грамматики Lark."""

import json
from pathlib import Path

from lark import Lark, Transformer, UnexpectedInput
from lark.exceptions import VisitError

from src.errors import ConfigError

OCTAL_BASE = 8
GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")


class ConfigTransformer(Transformer):
    """Преобразовать дерево разбора в обычные значения Python."""

    def start(self, items):
        """Вернуть корневой словарь конфигурации."""
        return items[0]

    def octal_number(self, items):
        """Преобразовать восьмеричную запись в целое число."""
        number_text = str(items[0])
        number_value = int(number_text, OCTAL_BASE)
        return number_value

    def string(self, items):
        """Снять кавычки и обработать экранирование строки."""
        string_token = items[0]

        try:
            string_value = json.loads(str(string_token))
        except json.JSONDecodeError as error:
            message = (
                f"Некорректная строка: строка {string_token.line}, "
                f"столбец {string_token.column}."
            )
            raise ConfigError(message) from error

        return string_value

    def pair(self, items):
        """Сохранить имя с его позицией и соответствующее значение."""
        name_token = items[0]
        value = items[1]
        return name_token, value

    def dictionary(self, items):
        """Собрать словарь, проверяя повторение имен внутри него."""
        result = {}

        for name_token, value in items:
            name = str(name_token)

            if name in result:
                message = (
                    f"Повторное имя '{name}': "
                    f"строка {name_token.line}, "
                    f"столбец {name_token.column}."
                )
                raise ConfigError(message)

            result[name] = value

        return result


def parse_config(source_text: str) -> dict:
    """Разобрать текст и вернуть конфигурацию в виде словаря."""
    grammar_text = GRAMMAR_PATH.read_text(encoding="utf-8")
    parser = Lark(grammar_text, parser="lalr")

    try:
        syntax_tree = parser.parse(source_text)
        configuration = ConfigTransformer().transform(syntax_tree)
    except UnexpectedInput as error:
        context = error.get_context(source_text)
        message = (
            f"Синтаксическая ошибка: строка {error.line}, "
            f"столбец {error.column}.\n{context}"
        )
        raise ConfigError(message) from error
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigError):
            raise error.orig_exc from error
        raise

    return configuration