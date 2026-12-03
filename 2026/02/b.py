from collections import Counter

ORDER = 'roygbv'
LEN_ORDER = len(ORDER)

def _max_dest(current: str, possibles: list[str]) -> tuple[int, str]:
    dists: list[tuple[int, str]] = []
    start = ORDER.index(current)
    for p in possibles:
        end = ORDER.index(p)
        if end <= start:
            end += LEN_ORDER
        dists.append((end - start, p))
    return sorted(dists)[-1]

def run(input: str) -> int:
    counts = Counter(input)
    current = "r"
    result = 0
    while counts:
        distance, dest = _max_dest(current, list(counts.keys()))
        result += distance
        current = dest
        result += LEN_ORDER * (counts.pop(dest) - 1)
    return result
