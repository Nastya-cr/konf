"""Проверки приложения через настоящий запуск отдельного процесса."""

import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SUCCESS = 0
FAILURE = 1
ARGUMENT_ERROR = 2


def run_application(source_text, arguments):
    """Запустить приложение с указанным стандартным вводом."""
    command = [sys.executable, "-X", "utf8", "-m", "src"]
    command.extend(arguments)

    return subprocess.run(
        command,
        input=source_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=PROJECT_ROOT,
        check=False,
    )


class CliTests(unittest.TestCase):
    """Проверить файлы, сообщения и коды завершения приложения."""

    def test_reads_stdin_and_writes_file(self):
        """Прочитать stdin и записать UTF-8 по пути с пробелами."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "результат работы.toml"
            source_text = '@{ title = "Привет"; count = 0o12; }'

            result = run_application(
                source_text,
                ["--output", str(output_path)],
            )

            self.assertEqual(result.returncode, SUCCESS, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(result.stderr, "")

            output_text = output_path.read_text(encoding="utf-8")
            expected = {"title": "Привет", "count": 10}

            self.assertEqual(tomllib.loads(output_text), expected)

    def test_short_output_option(self):
        """Принять сокращенное имя параметра выходного файла."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.toml"

            result = run_application(
                "@{}",
                ["-o", str(output_path)],
            )

            self.assertEqual(result.returncode, SUCCESS, result.stderr)
            self.assertTrue(output_path.exists())

    def test_invalid_input_does_not_create_file(self):
        """При ошибке входа вывести сообщение и не создавать файл."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.toml"

            result = run_application(
                "@{",
                ["-o", str(output_path)],
            )

            self.assertEqual(result.returncode, FAILURE)
            self.assertIn("Синтаксическая ошибка", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertFalse(output_path.exists())

    def test_invalid_input_preserves_existing_file(self):
        """Не затирать существующий результат при ошибке разбора."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.toml"
            previous_text = 'status = "готово"\n'
            output_path.write_text(previous_text, encoding="utf-8")

            run_application(
                "@{",
                ["-o", str(output_path)],
            )

            actual_text = output_path.read_text(encoding="utf-8")
            self.assertEqual(actual_text, previous_text)

    def test_duplicate_name_is_reported_without_traceback(self):
        """Показать понятную ошибку повторного имени."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "result.toml"

            result = run_application(
                "@{ key = 0o1; key = 0o2; }",
                ["-o", str(output_path)],
            )

            self.assertEqual(result.returncode, FAILURE)
            self.assertIn("Повторное имя", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_missing_output_directory(self):
        """Сообщить об отсутствующей папке для результата."""
        with tempfile.TemporaryDirectory() as directory:
            output_path = Path(directory) / "missing" / "result.toml"

            result = run_application(
                "@{}",
                ["-o", str(output_path)],
            )

            self.assertEqual(result.returncode, FAILURE)
            self.assertIn("Ошибка чтения или записи", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_output_option_is_required(self):
        """Отклонить запуск без обязательного параметра."""
        result = run_application("@{}", [])

        self.assertEqual(result.returncode, ARGUMENT_ERROR)
        self.assertIn("--output", result.stderr)

    def test_help(self):
        """Показать справку без чтения конфигурации."""
        result = run_application("", ["--help"])

        self.assertEqual(result.returncode, SUCCESS)
        self.assertIn("--output", result.stdout)