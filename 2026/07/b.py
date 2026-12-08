import numpy as np
import scipy.linalg

TARGET = "X"


def parse_point(text: str) -> complex:
    x, y = map(int, text.split(","))
    return complex(x, y)


def run(input: str) -> str:
    lines = [line.split() for line in input.splitlines()]
    names = sorted(
        {parts[0] for parts in lines}
        | {
            name
            for parts in lines
            for name in (
                [parts[4]]
                if parts[3] == "from"
                else [parts[3], parts[5]]
                if parts[2] == "between"
                else []
            )
        }
    )
    index = {name: i for i, name in enumerate(names)}

    # One linear equation per instruction, unknowns are complex positions
    a = np.zeros((len(lines), len(names)))
    b = np.zeros(len(lines), dtype=complex)
    for row, parts in enumerate(lines):
        node = index[parts[0]]
        if parts[2] == "at":
            # Fixed point: A equals p
            a[row, node] = 1
            b[row] = parse_point(parts[3])
        elif parts[3] == "from":
            # Offset: B minus A equals the offset
            a[row, node] += 1
            a[row, index[parts[4]]] -= 1
            b[row] = parse_point(parts[2])
        elif parts[2] == "between":
            # Midpoint: twice M minus A minus C is zero
            a[row, node] += 2
            a[row, index[parts[3]]] -= 1
            a[row, index[parts[5]]] -= 1
        else:
            msg = f"{parts=}"
            raise NotImplementedError(msg)

    solution = np.linalg.lstsq(a, b, rcond=None)[0]

    # The system is underdetermined overall; make sure the target isn't free
    target = index[TARGET]
    null_space = scipy.linalg.null_space(a)
    if null_space.size and np.abs(null_space[target]).max() > 1e-8:
        msg = f"{TARGET} is not uniquely determined"
        raise ValueError(msg)

    result = solution[target]
    return f"{round(result.real)},{round(result.imag)}"
