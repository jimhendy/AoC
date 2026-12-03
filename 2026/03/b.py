from collections import defaultdict

from tools.inputs import parse_grid

def run(input: str) -> int:
    grid = parse_grid(input, blacklist=".")
    y_to_xs = defaultdict(list[int])
    for p in grid:
        y_to_xs[p.imag].append(p.real)
    result = 0
    for y_top_left, xs_top_left in y_to_xs.items():
        for xi in range(len(xs_top_left)):
            top_left_x = xs_top_left[xi]
            for y_top_right, xs_top_right in y_to_xs.items():
                
            for right_x in xs[xi + 1 :]:
                edge_len = right_x - left_x
                if (
                    complex(left_x, y + edge_len) in grid
                    and complex(right_x, y + edge_len) in grid
                ):
                    result += 1
    return result
