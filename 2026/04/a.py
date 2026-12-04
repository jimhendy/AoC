def fits(line: str, k: int) -> bool:
    """Whether some block of length k, repeated, matches line (? matches anything)."""
    for r in range(k):
        chars = {c for c in line[r::k] if c != "?"}
        if len(chars) > 1:
            return False
    return True


def run(input: str) -> int:
    result = 0
    for line in input.splitlines():
        if not line:
            continue
        result += next(k for k in range(1, len(line) + 1) if fits(line, k))
    return result
