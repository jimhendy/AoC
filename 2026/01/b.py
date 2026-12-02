from collections import Counter

def run(input: str) -> int:
    counts = Counter(int(i) for i in input.splitlines())
    result = 1
    nums = sorted(counts.items(), key = lambda i: i[1])
    for k, _ in nums[:3]:
        result *= k
    return result
