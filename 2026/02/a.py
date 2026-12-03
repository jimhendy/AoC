from collections import defaultdict

ORDER = 'roygbv'
LEN_ORDER = len(ORDER)

def run(input: str) -> int:
    cache: dict[str, dict[str, int]] = defaultdict(dict)
    result = 0
    current = 'r'
    for dest in input:
        if dest not in cache[current]:
            if dest == current:
                distance = LEN_ORDER
            else:
                start = ORDER.index(current)
                end = ORDER.index(dest)
                if end < start:
                    end += LEN_ORDER
                distance = end - start
            cache[current][dest] = distance
        result += cache[current][dest]
        current = dest
    return result
