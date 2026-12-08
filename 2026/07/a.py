from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TypeAlias

NodeName: TypeAlias = str


@dataclass(kw_only=True)
class Delayed:
    func: Callable
    dependencies: list[NodeName]

def evaluate(node_name: NodeName, nodes: dict[NodeName, Delayed]) -> complex:
    node = nodes[node_name]
    args = [evaluate(d, nodes) for d in node.dependencies]
    return node.func(*args)


def run(input: str) -> str:
    nodes = {}
    for line in input.splitlines():
        line_parts = line.split()
        node_name = line_parts[0]
        if line_parts[1] == "is" and line_parts[2] == "at":
            loc = complex(*map(int, line_parts[3].split(",")))
            nodes[node_name] = Delayed(
                func=lambda loc=loc: loc,
                dependencies=[],
            )
            continue
        if node_name in nodes:
            continue
        if line_parts[2] == "between":
            deps = [line_parts[3], line_parts[5]]
            func = lambda a, b: (a + b) / 2
            nodes[node_name] = Delayed(func=func, dependencies=deps)
        elif line_parts[3] == "from":
            deps = [line_parts[4]]
            offset = complex(*map(int, line_parts[2].split(",")))
            func = lambda a, offset=offset: a + offset
            nodes[node_name] = Delayed(func=func, dependencies=deps)
        else:
            raise NotImplementedError(f"{line=}")

    result = evaluate("SHOVEL", nodes)
    return f"{int(result.real)},{int(result.imag)}"