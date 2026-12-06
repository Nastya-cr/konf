"""Проверки выходного TOML независимым стандартным парсером."""

import tomllib
import unittest
from pathlib import Path

from src.converter import convert_to_toml
from src.parser import parse_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ConverterTests(unittest.TestCase):
    """Проверить сохранение значений при преобразовании в TOML."""

    def test_numbers_are_saved_as_values(self):
        """Сохранить числовое значение, а не восьмеричную строку."""
        result = convert_to_toml("@{ port = 0o17500; }")

        self.assertEqual(tomllib.loads(result), {"port": 8000})

    def test_nested_values_round_trip(self):
        """Сохранить вложенность, пустые словари и сложные строки."""
        source_text = r'''
        @{
            title = "Книга \"Мир\"";
            text = "Первая\nВторая\tстрока";
            child = @{ deep = @{ number = 0O17; }; };
            empty = @{};
        }
        '''
        expected = {
            "title": 'Книга "Мир"',
            "text": "Первая\nВторая\tстрока",
            "child": {"deep": {"number": 15}},
            "empty": {},
        }

        result = tomllib.loads(convert_to_toml(source_text))
        self.assertEqual(result, expected)

    def test_empty_configuration(self):
        """Получить допустимый пустой документ TOML."""
        result = convert_to_toml("@{}")

        self.assertEqual(tomllib.loads(result), {})

    def test_example_configurations(self):
        """Преобразовать примеры из двух предметных областей."""
        for filename in ["server.conf", "library.conf"]:
            with self.subTest(example=filename):
                source_path = PROJECT_ROOT / "examples" / filename
                source_text = source_path.read_text(encoding="utf-8")

                expected = parse_config(source_text)
                result = tomllib.loads(convert_to_toml(source_text))

                self.assertEqual(result, expected)