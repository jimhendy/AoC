from collections import Counter

def run(input: str) -> int:
    counts = Counter(int(i) for i in input.splitlines())
    result = 1
    for k, _ in counts.most_common(3):
        result *= k
    return result
