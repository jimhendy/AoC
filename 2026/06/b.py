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

    

    if False:
        expected = {1: 11 + 20j, 2: 10 + 22j, 3: 12 + 20j}
        target = 7
    else:
        expected = {1: 47 + 30j, 2: 29 + 59j, 3: 56 + 35j}
        target = 2026

    pos = {
        int(v): complex(x, y)
        for y, row in enumerate(grid)
        for x, v in enumerate(row)
        if v.isdigit() and int(v) in ({target} | expected.keys())
    }

    # The 8 ways a square can face: rotate (multiply by 1, i, -1 or -i), optionally mirrored (conjugate)
    symmetries = [
        lambda z, r=r, f=f: (z.conjugate() if f else z) * r
        for r in (1, 1j, -1, -1j)
        for f in (False, True)
    ]
    # Linear maps act on relative vectors, so anchor on point 1 and skip the offset entirely
    orient = next(
        s for s in symmetries
        if all(s(pos[k] - pos[1]) == expected[k] - expected[1] for k in expected)
    )

    ans = expected[1] + orient(pos[target] - pos[1])
    return f"{int(ans.real)},{int(ans.imag)}"
