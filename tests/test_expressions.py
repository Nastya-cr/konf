"""Проверки констант, вычислений и областей видимости."""

import io
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from src.converter import convert_to_toml
from src.errors import ConfigError
from src.parser import parse_config
from tests.test_cli import FAILURE, SUCCESS, run_application


class ExpressionTests(unittest.TestCase):
    """Проверить конструкции, добавленные на втором этапе."""

    def test_constants_before_dictionary(self):
        """Вычислить зависимые константы и не включать их в результат."""
        source_text = """
        base: 0o10;
        total: !(base + 2);
        @{ value = !(total); }
        """
        self.assertEqual(parse_config(source_text), {"value": 10})

    def test_arithmetic_and_priority(self):
        """Проверить операции, приоритеты, скобки и порядок вычисления."""
        examples = [
            ("2 + 3 * 4", 14),
            ("(2 + 3) * 4", 20),
            ("10 - 3 - 2", 5),
            ("20 / 2 / 2", 5.0),
            ("7 / 2", 3.5),
            ("-2 * +3", -6),
            ("-(2 + 3)", -5),
            ("0o10 + 0O2", 10),
            ("!(2 + 3) * 4", 20),
        ]

        for expression, expected in examples:
            with self.subTest(expression=expression):
                source_text = "@{ value = !(" + expression + "); }"
                self.assertEqual(
                    parse_config(source_text), {"value": expected},
                )

    def test_string_and_dictionary_constants(self):
        """Использовать константы со строками и словарями."""
        source_text = """
        title: "Сервер";
        defaults: @{ port = 0o17500; };
        @{ name = !(title); settings = !(defaults); }
        """
        expected = {"name": "Сервер", "settings": {"port": 8000}}

        self.assertEqual(parse_config(source_text), expected)

    def test_local_constants_and_shadowing(self):
        """Ограничить локальную константу ее словарем."""
        source_text = """
        size: 0o10;
        @{
            first = !(size);
            child = @{
                size: 0o3;
                double: !(size * 2);
                value = !(double);
            };
            last = !(size);
        }
        """
        expected = {"first": 8, "child": {"value": 6}, "last": 8}

        self.assertEqual(parse_config(source_text), expected)

    def test_maximum_and_nested_calls(self):
        """Вычислить max() с одним аргументом и вложенными вызовами."""
        source_text = """
        @{
            single = !(max(5));
            nested = !(max(-2, max(3, 7), 12 / 2));
        }
        """
        expected = {"single": 5, "nested": 7}

        self.assertEqual(parse_config(source_text), expected)

    def test_print_returns_its_argument(self):
        """Напечатать аргумент и использовать его в вычислении."""
        output = io.StringIO()
        source_text = "@{ value = !(print(max(2, 5)) + 1); }"

        with redirect_stdout(output):
            result = parse_config(source_text)

        self.assertEqual(output.getvalue(), "5\n")
        self.assertEqual(result, {"value": 6})

    def test_print_accepts_string_constant(self):
        """Передать строковую константу в print()."""
        output = io.StringIO()
        source_text = 'text: "Привет"; @{ value = !(print(text)); }'

        with redirect_stdout(output):
            result = parse_config(source_text)

        self.assertEqual(output.getvalue(), "Привет\n")
        self.assertEqual(result, {"value": "Привет"})

    def test_semantic_errors(self):
        """Обнаружить неверные имена, типы, аргументы и деление на ноль."""
        examples = [
            ("@{ a = !(missing); }", "Неизвестная константа"),
            ("@{ a = !(1 / 0); }", "Деление на ноль"),
            ("a: 0o1; a: 0o2; @{}", "Повторная константа"),
            ("@{ a: 0o1; a: 0o2; }", "Повторная константа"),
            ("@{ a = !(later); later: 0o1; }", "Неизвестная константа"),
            ("@{ a = !(max()); }", "хотя бы один аргумент"),
            ("@{ a = !(print()); }", "ровно один аргумент"),
            ("@{ a = !(print(1, 2)); }", "ровно один аргумент"),
            ("@{ a = !(other(1)); }", "Неизвестная функция"),
            ('s: "x"; @{ a = !(s + 1); }', "требуется число"),
            ('s: "x"; @{ a = !(max(s)); }', "требуется число"),
            ('s: "x"; @{ a = !(-s); }', "требуется число"),
        ]

        for source_text, expected_message in examples:
            with self.subTest(source=source_text):
                with self.assertRaises(ConfigError) as context:
                    parse_config(source_text)
                self.assertIn(expected_message, str(context.exception))

    def test_invalid_expression_syntax(self):
        """Отклонить незавершенные и неправильно записанные выражения."""
        examples = [
            "@{ a = !(1 +); }",
            "@{ a = !(2 ** 3); }",
            "@{ a = !(max(1,)); }",
            "@{ a = !(2 + 3; }",
        ]

        for source_text in examples:
            with self.subTest(source=source_text):
                with self.assertRaises(ConfigError):
                    parse_config(source_text)

    def test_local_constants_do_not_leak(self):
        """Не переносить локальные константы к соседям и в другой запуск."""
        source_text = "@{ child = @{ hidden: 0o1; }; a = !(hidden); }"

        with self.assertRaisesRegex(ConfigError, "Неизвестная константа"):
            parse_config(source_text)

        parse_config("known: 0o1; @{}")

        with self.assertRaisesRegex(ConfigError, "Неизвестная константа"):
            parse_config("@{ a = !(known); }")

    def test_cli_print_and_toml_output(self):
        """Разделить вывод print() и результат в файле TOML."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.toml"

            result = run_application(
                "base: 0o10; @{ value = !(print(base + 1)); }",
                ["-o", str(output_path)],
            )

            self.assertEqual(result.returncode, SUCCESS, result.stderr)
            self.assertEqual(result.stdout, "9\n")
            self.assertEqual(result.stderr, "")

            output_text = output_path.read_text(encoding="utf-8")
            self.assertEqual(tomllib.loads(output_text), {"value": 9})

    def test_cli_division_error(self):
        """Показать ошибку вычисления без трассировки и выходного файла."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.toml"

            result = run_application(
                "@{ value = !(1 / 0); }",
                ["-o", str(output_path)],
            )

            self.assertEqual(result.returncode, FAILURE)
            self.assertIn("Деление на ноль", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(output_path.exists())

    def test_toml_contains_calculated_values(self):
        """Записать в TOML результаты, включая дробное число."""
        source_text = "base: 0o7; @{ value = !(base / 2); }"
        output_text = convert_to_toml(source_text)

        self.assertEqual(tomllib.loads(output_text), {"value": 3.5})