def run(input: str) -> str:
    lines = input.splitlines()
    password = lines[0].split()[1]
    start = int(lines[1].split()[-1]) + 100000000000000
    length = int(lines[2].split()[-1])

    i = 1
    while len(password) < (start + length):
        s, e = i - 1, 2 * i - 1
        password += password[s:e][::-1]
        i += 1
    return password[start - 1:start+length - 1]
