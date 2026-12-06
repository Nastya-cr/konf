"""Вычисление констант и выражений в дереве, построенном Lark."""

import json

from lark.visitors import Interpreter

from src.errors import ConfigError

OCTAL_BASE = 8
ZERO = 0
PRINT_ARGUMENT_COUNT = 1


def require_number(value):
    """Проверить, что значение подходит для арифметики."""
    if not isinstance(value, (int, float)):
        raise ConfigError("Для арифметической операции требуется число.")
    return value


class ConfigInterpreter(Interpreter):
    """Последовательно вычислить значения узлов конфигурации."""

    def __init__(self):
        """Создать общую область констант для одного документа."""
        super().__init__()
        self.scopes = [{}]

    def start(self, tree):
        """Выполнить объявления и получить корневой словарь."""
        for definition in tree.children[:-1]:
            self.visit(definition)
        return self.visit(tree.children[-1])

    def definition(self, tree):
        """Сохранить константу в текущей области видимости."""
        name_token = tree.children[0]
        name = str(name_token)
        current_scope = self.scopes[-1]

        if name in current_scope:
            raise ConfigError(f"Повторная константа '{name}'.")

        value = self.visit(tree.children[1])
        current_scope[name] = value

    def constant_value(self, tree):
        """Найти константу от ближайшей области к внешней."""
        name_token = tree.children[0]
        name = str(name_token)

        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]

        message = (
            f"Неизвестная константа '{name}': "
            f"строка {name_token.line}, столбец {name_token.column}."
        )
        raise ConfigError(message)

    def dictionary(self, tree):
        """Собрать словарь с собственной областью констант."""
        self.scopes.append({})

        try:
            result = {}
            for statement in tree.children:
                if statement.data == "definition":
                    self.visit(statement)
                else:
                    name_token, value = self.visit(statement)
                    name = str(name_token)
                    if name in result:
                        raise ConfigError(f"Повторное имя '{name}'.")
                    result[name] = value
            return result
        finally:
            self.scopes.pop()

    def pair(self, tree):
        """Получить имя поля и вычислить его значение."""
        name_token = tree.children[0]
        value = self.visit(tree.children[1])
        return name_token, value

    def octal_number(self, tree):
        """Преобразовать восьмеричную запись в целое число."""
        number_text = str(tree.children[0])
        return int(number_text, OCTAL_BASE)

    def decimal_number(self, tree):
        """Прочитать десятичное число внутри выражения."""
        number_text = str(tree.children[0])
        return int(number_text)

    def string(self, tree):
        """Снять кавычки и обработать экранирование строки."""
        string_token = tree.children[0]

        try:
            return json.loads(str(string_token))
        except json.JSONDecodeError as error:
            message = (
                f"Некорректная строка: строка {string_token.line}, "
                f"столбец {string_token.column}."
            )
            raise ConfigError(message) from error

    def constant_expression(self, tree):
        """Вернуть результат выражения внутри !(...)."""
        return self.visit(tree.children[0])

    def read_operands(self, tree):
        """Вычислить и проверить оба операнда бинарной операции."""
        left = self.visit(tree.children[0])
        right = self.visit(tree.children[1])
        require_number(left)
        require_number(right)
        return left, right

    def add(self, tree):
        """Сложить два числовых значения."""
        left, right = self.read_operands(tree)
        return left + right

    def subtract(self, tree):
        """Вычесть правый операнд из левого."""
        left, right = self.read_operands(tree)
        return left - right

    def multiply(self, tree):
        """Умножить два числовых значения."""
        left, right = self.read_operands(tree)
        return left * right

    def divide(self, tree):
        """Выполнить обычное деление с проверкой делителя."""
        left, right = self.read_operands(tree)
        if right == ZERO:
            raise ConfigError("Деление на ноль.")
        return left / right

    def negate(self, tree):
        """Изменить знак числового значения."""
        value = self.visit(tree.children[0])
        require_number(value)
        return -value

    def positive(self, tree):
        """Проверить число с унарным плюсом."""
        value = self.visit(tree.children[0])
        require_number(value)
        return value

    def arguments(self, tree):
        """Вычислить аргументы функции слева направо."""
        values = []
        for argument in tree.children:
            value = self.visit(argument)
            values.append(value)
        return values

    def function_call(self, tree):
        """Выбрать разрешенную функцию по ее имени."""
        name = str(tree.children[0])
        values = self.visit(tree.children[1])

        if name == "max":
            return self.maximum(values)
        if name == "print":
            return self.print_value(values)

        raise ConfigError(f"Неизвестная функция '{name}'.")

    def maximum(self, values):
        """Найти максимум среди одного или нескольких чисел."""
        if not values:
            raise ConfigError("max() требует хотя бы один аргумент.")
        for value in values:
            require_number(value)
        return max(values)

    def print_value(self, values):
        """Напечатать один аргумент и вернуть его как значение."""
        if len(values) != PRINT_ARGUMENT_COUNT:
            raise ConfigError("print() требует ровно один аргумент.")
        value = values[0]
        print(value)
        return value