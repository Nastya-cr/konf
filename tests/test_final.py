"""Итоговые проверки примеров, вложенности и ошибок вычисления."""

import io
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from src.errors import ConfigError
from src.parser import parse_config
from tests.test_cli import FAILURE, SUCCESS, run_application

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class FinalTests(unittest.TestCase):
    """Проверить законченное приложение на итоговых сценариях."""

    def test_final_examples(self):
        """Сравнить результат CLI с независимо заданными значениями."""
        for name in ["server", "library"]:
            with self.subTest(example=name):
                source_path = PROJECT_ROOT / "examples" / (name + ".conf")
                expected_path = (
                    PROJECT_ROOT / "tests" / "expected" / (name + ".toml")
                )
                source = source_path.read_text(encoding="utf-8")
                expected_text = expected_path.read_text(encoding="utf-8")
                expected = tomllib.loads(expected_text)

                with tempfile.TemporaryDirectory() as directory:
                    output_path = Path(directory) / "result.toml"
                    result = run_application(
                        source, ["-o", str(output_path)],
                    )
                    self.assertEqual(
                        result.returncode, SUCCESS, result.stderr,
                    )
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, "")

                    output = output_path.read_text(encoding="utf-8")
                    self.assertEqual(tomllib.loads(output), expected)

    def test_nested_constructs(self):
        """Совместить словари, константы, строки и вложенные вызовы."""
        source = """
        title: "Привет";
        defaults: @{ enabled_count = 0o1; };
        @{
            outer = @{
                base: 0o2;
                inner = @{
                    message = !(title);
                    value = !(print(max(base, 0o3)));
                    settings = !(defaults);
                    empty = @{};
                };
            };
        }
        """
        expected = {
            "outer": {
                "inner": {
                    "message": "Привет",
                    "value": 3,
                    "settings": {"enabled_count": 1},
                    "empty": {},
                },
            },
        }

        output = io.StringIO()
        with redirect_stdout(output):
            result = parse_config(source)

        self.assertEqual(result, expected)
        self.assertEqual(output.getvalue(), "3\n")

    def test_print_order(self):
        """Выполнить print() по порядку объявлений и полей."""
        source = """
        base: !(print(0o2));
        @{
            first = !(print(base + 1));
            child = @{ value = !(print(base * 3)); };
        }
        """
        output = io.StringIO()

        with redirect_stdout(output):
            result = parse_config(source)

        expected = {"first": 3, "child": {"value": 6}}
        self.assertEqual(result, expected)
        self.assertEqual(output.getvalue(), "2\n3\n6\n")

    def test_invalid_operand_types(self):
        """Отклонить строки и словари в числовых операциях."""
        expressions = [
            "text - 1",
            "text * 2",
            "text / 2",
            "+text",
            "settings + 1",
            "max(settings, 2)",
        ]
        definitions = 'text: "x"; settings: @{}; '

        for expression in expressions:
            with self.subTest(expression=expression):
                source = definitions + "@{ value = !(" + expression + "); }"

                with self.assertRaisesRegex(ConfigError, "требуется число"):
                    parse_config(source)

    def test_local_scope_boundaries(self):
        """Не раскрывать локальные имена соседним словарям."""
        examples = [
            "@{ a = @{ hidden: 0o1; }; b = @{ x = !(hidden); }; }",
            "data: @{ hidden: 0o1; }; @{ x = !(hidden); }",
        ]

        for source in examples:
            with self.subTest(source=source):
                with self.assertRaisesRegex(
                    ConfigError, "Неизвестная константа",
                ):
                    parse_config(source)

    def test_semantic_errors_preserve_output(self):
        """Сохранить прежний файл при ошибке вычисления через CLI."""
        examples = [
            "@{ value = !(missing); }",
            "@{ value = !(10 / 0); }",
            "@{ value = !(max()); }",
            "@{ value = !(unknown(1)); }",
            "a: 0o1; a: 0o2; @{}",
        ]
        previous = 'status = "готово"\n'

        for source in examples:
            with self.subTest(source=source):
                with tempfile.TemporaryDirectory() as directory:
                    output_path = Path(directory) / "result.toml"
                    output_path.write_text(previous, encoding="utf-8")

                    result = run_application(
                        source, ["-o", str(output_path)],
                    )

                    self.assertEqual(result.returncode, FAILURE)
                    self.assertIn("Ошибка:", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

                    output = output_path.read_text(encoding="utf-8")
                    self.assertEqual(output, previous)