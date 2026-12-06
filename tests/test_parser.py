"""Проверки значений, вложенности и ошибок исходного языка."""

import unittest

from src.errors import ConfigError
from src.parser import parse_config


class ParserTests(unittest.TestCase):
    """Проверить синтаксис, реализованный на первом этапе."""

    def test_octal_numbers(self):
        """Прочитать числа с обоими префиксами и ведущими нулями."""
        examples = [
            ("0o0", 0),
            ("0o17", 15),
            ("0O20", 16),
            ("0o007", 7),
        ]

        for number_text, expected in examples:
            with self.subTest(number=number_text):
                source_text = "@{ value = " + number_text + "; }"
                result = parse_config(source_text)
                self.assertEqual(result, {"value": expected})

    def test_strings(self):
        """Прочитать пустую строку, кириллицу и экранированные символы."""
        examples = [
            ('""', ""),
            ('"Привет, мир"', "Привет, мир"),
            (r'"Строка\nТабуляция\t"', "Строка\nТабуляция\t"),
            (r'"Он сказал: \"да\""', 'Он сказал: "да"'),
            (r'"C:\\work"', "C:\\work"),
            (r'"\u0410"', "А"),
        ]

        for string_text, expected in examples:
            with self.subTest(string=string_text):
                source_text = "@{ value = " + string_text + "; }"
                result = parse_config(source_text)
                self.assertEqual(result["value"], expected)

    def test_empty_dictionary(self):
        """Разобрать пустой корневой словарь."""
        self.assertEqual(parse_config("@{}"), {})

    def test_nested_dictionaries(self):
        """Разобрать несколько уровней вложенности и пустой словарь."""
        source_text = """
        @{
            name = "Пример";
            outer = @{
                inner = @{ number = 0o10; };
                empty = @{};
            };
        }
        """
        expected = {
            "name": "Пример",
            "outer": {
                "inner": {"number": 8},
                "empty": {},
            },
        }

        self.assertEqual(parse_config(source_text), expected)

    def test_valid_names(self):
        """Принять подчеркивания и латинские буквы разного регистра."""
        source_text = "@{ _ = 0o1; _Name = 0o2; ABC = 0o3; }"
        expected = {"_": 1, "_Name": 2, "ABC": 3}

        self.assertEqual(parse_config(source_text), expected)

    def test_whitespace(self):
        """Принять пробелы, табуляцию и переводы строк Windows."""
        source_text = "\t@{\r\n key\t=\t0o7;\r\n}\t"

        self.assertEqual(parse_config(source_text), {"key": 7})

    def test_same_name_in_different_dictionaries(self):
        """Разрешить одинаковые имена в разных словарях."""
        source_text = "@{ value = 0o1; child = @{ value = 0o2; }; }"
        expected = {"value": 1, "child": {"value": 2}}

        self.assertEqual(parse_config(source_text), expected)

    def test_invalid_syntax(self):
        """Отклонить неверные числа, имена, скобки и разделители."""
        examples = [
            "",
            "@{ key = 0o8; }",
            "@{ key = 0o; }",
            "@{ key = 10; }",
            "@{ key = -0o1; }",
            "@{ key = 0o7 }",
            "@{ key 0o7; }",
            "@{ key = 0o7;",
            "@{ key1 = 0o7; }",
            "@{ имя = 0o7; }",
            "@{ key = 0o7; } extra",
            "@{} @{}",
            "@{ key = [0o1]; }",
            '@{ key = "без закрывающей кавычки; }',
            "@{ key = 0o1, other = 0o2; }",
        ]

        for source_text in examples:
            with self.subTest(source=source_text):
                with self.assertRaises(ConfigError):
                    parse_config(source_text)

    def test_duplicate_names(self):
        """Отклонить повторение имени на любом уровне вложенности."""
        examples = [
            "@{ key = 0o1; key = 0o2; }",
            "@{ child = @{ key = 0o1; key = 0o2; }; }",
        ]

        for source_text in examples:
            with self.subTest(source=source_text):
                with self.assertRaisesRegex(ConfigError, "Повторное имя"):
                    parse_config(source_text)

    def test_invalid_string_escape(self):
        """Сообщить о недопустимой escape-последовательности."""
        with self.assertRaisesRegex(ConfigError, "Некорректная строка"):
            parse_config(r'@{ value = "\q"; }')

    def test_error_position(self):
        """Указать строку и столбец синтаксической ошибки."""
        source_text = "@{\n    value = 0o8;\n}"

        with self.assertRaises(ConfigError) as context:
            parse_config(source_text)

        message = str(context.exception)
        self.assertIn("строка 2", message)
        self.assertIn("столбец", message)
        self.assertIn("^", message)