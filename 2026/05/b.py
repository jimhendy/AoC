from typing import Callable
from itertools import product

class FancyMicrowave:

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
    funcs = [FancyMicrowave._direct(c) for c in input.split()]  # build closures once
    seen: set[int] = set()
    current = {0}
    while current:
        new = set()
        for value in current:
            for f in funcs:
                new_value = f(value)
                if new_value > 9999:  # same rule as FancyMicrowave.run
                    new_value = value
                if new_value not in seen:
                    seen.add(new_value)
                    new.add(new_value)
        current = new
    return sum(seen)