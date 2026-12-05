from typing import Callable
from itertools import product

class FancyMicrowave:

    def __init__(self, value: int = 0):
        self.value = value

    def run(self, command: str) -> int:
        func = self._direct(command)
        self.value = func(self.value)
        return self.value

    @staticmethod
    def _direct(command: str) -> Callable:
        if command == "[oct]":
            return lambda x: int(oct(x)[2:])
        elif command == "[bksp]":
            return lambda x: x // 10
        elif "->" in command:
            return FancyMicrowave._replace(command)
        elif command.startswith("[/"):
            return lambda x: x // int(command[2:-1])
        elif command.startswith("[*"):
            return int(command[2:-1]).__mul__
        elif command[1:-1].isnumeric():
            return lambda x: 10 * x + int(command[1:-1])
        raise NotImplementedError(f"Unexpected {command=}")

    @staticmethod
    def _replace(command: str) -> Callable:
        a, b = command[1:-1].split("->")
        return lambda x: int(str(x).replace(a, b))

def run(input: str) -> int:
    values: set[int] = set()
    commands = input.split()
    print(commands)
    for r in range(1, 4):
        for coms in product(commands, repeat=r):
            print(f"{coms=}")
            microwave = FancyMicrowave()
            for c in coms:
                microwave.run(c)
            print(f"{microwave.value=}")
            values.add(microwave.value)
    return sum(values)
