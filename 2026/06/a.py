from collections import defaultdict

def run(input: str) -> int:
    connections = defaultdict(list)
    for line in input.splitlines():
        from_, to = line.split("-")
        for t in to.split(","):
            connections[from_].append(t)
            connections[t].append(from_)
    corners = {k for k, v in connections.items() if len(v) == 2}
    perimeter = corners | {k for k, v in connections.items() if len(v) == 3}

    # Walk the top edge from one corner to the next
    row = [next(iter(corners))]
    while len(row) < 2 or row[-1] not in corners:
        row.append(next(c for c in connections[row[-1]] if c in perimeter and c not in row))

    grid = [row]
    allocated = set(row)
    for _row in range(1, len(row)):
        grid.append([next(c for c in connections[above] if c not in allocated) for above in grid[-1]])
        allocated.update(grid[-1])

    #print("\n".join(" ".join(str(x) for x in row) for row in grid))
    mid = len(grid) // 2
    return grid[mid][mid]
