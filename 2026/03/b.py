from collections import defaultdict

from tools.inputs import parse_grid


def run(input: str) -> int:
    grid = parse_grid(input, blacklist=".")
    y_to_xs = defaultdict(list[int])
    for p in grid:
        y_to_xs[p.imag].append(p.real)
    result = 0
    ys = sorted(y_to_xs.keys())

    for y_top_left_i, y_top_left in enumerate(ys):
        for x_top_left in y_to_xs[y_top_left]:
            for y_top_right in ys[y_top_left_i:]:
                for x_top_right in y_to_xs[y_top_right]:
                    if x_top_right <= x_top_left:
                        continue
                    dy = y_top_right - y_top_left
                    dx = x_top_right - x_top_left
                    bottom_left = complex(x_top_left - dy, y_top_left + dx)
                    bottom_right = complex(x_top_right - dy, y_top_right + dx)
                    if bottom_left in grid and bottom_right in grid:
                        result += 1
    return result
