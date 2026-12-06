"""
Convert a solution into one self-contained script for Advent of Schrode.

The output reads the puzzle input from stdin, prints the answer as its last
line and declares its third-party dependencies in a uv script header.

Local code is pulled into the file:
- `from tools.x import name` (and the same from a sibling module): the
  definitions the solution needs are copied in, plus whatever they need in
  turn. Unused helpers are left out, as they would cost start-up time.
- `import common` / `from tools import inputs` (used as a module): the module's
  source is embedded and registered in sys.modules, so `common.foo()` works.

Usage: uv run to_aos.py YEAR DAY PART [--no-check]
"""

import argparse
import ast
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "aos"
LOCAL_PACKAGES = {"tools"}
# Import name -> PyPI name, where they differ
DISTRIBUTIONS = {
    "aocd": "advent-of-code-data",
    "cv2": "opencv-python",
    "PIL": "pillow",
    "skimage": "scikit-image",
    "sklearn": "scikit-learn",
    "yaml": "pyyaml",
}


class ConvertError(Exception):
    pass


def resolve(module: str, level: int, unit_dir: Path) -> Path | None:
    """Path of a local module as main.py would import it, or None if external."""
    parts = module.split(".") if module else []
    if level:
        base = unit_dir
        for _ in range(level - 1):
            base = base.parent
    elif not parts or parts[0] in sys.stdlib_module_names:
        return None
    elif parts[0] in LOCAL_PACKAGES:
        base = ROOT
    else:
        base = unit_dir
    target = base.joinpath(*parts)
    if target.with_suffix(".py").is_file():
        return target.with_suffix(".py")
    if (target / "__init__.py").is_file():
        return target / "__init__.py"
    return None


def is_main_guard(node: ast.stmt) -> bool:
    return (
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"
    )


def is_docstring(node: ast.stmt) -> bool:
    return isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)


def defined_names(node: ast.stmt) -> set[str]:
    """Names a top-level statement binds. Empty means: always keep it."""
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return {node.name}
    if isinstance(node, ast.Import):
        return {a.asname or a.name.split(".")[0] for a in node.names}
    if isinstance(node, ast.ImportFrom):
        return {a.asname or a.name for a in node.names if a.name != "*"}
    if isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)}
    return set()


def used_names(node: ast.AST) -> set[str]:
    return {
        n.id
        for n in ast.walk(node)
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store)
    }


def source_of(node: ast.stmt, lines: list[str]) -> str:
    decorators = getattr(node, "decorator_list", [])
    start = min([node.lineno] + [d.lineno for d in decorators])
    return "".join(lines[start - 1 : node.end_lineno])


@dataclass
class Piece:
    """A top-level statement of a helper module, kept if anything needs it."""

    text: str
    defines: set[str]
    uses: set[str]
    is_import: bool
    origin: Path | None = None
    forced: bool = False  # from `import *`: keep it whatever uses it
    loads: set[str] = field(default_factory=set)


@dataclass
class Converter:
    # Module-style imports: sys.modules name -> converted source
    registry: dict[str, str] = field(default_factory=dict)
    in_progress: set[Path] = field(default_factory=set)
    # Helpers to load as modules rather than inline, as inlining clashes names
    embed: set[Path] = field(default_factory=set)
    clashes: set[Path] = field(default_factory=set)

    def convert(self, path: Path) -> str:
        """The source of `path` with its local `from` imports inlined."""
        if path in self.in_progress:
            msg = f"Circular local import through {path.relative_to(ROOT)}"
            raise ConvertError(msg)
        self.in_progress.add(path)

        lines = path.read_text().splitlines(keepends=True)
        tree = ast.parse("".join(lines), filename=str(path))
        pieces: list[Piece] = []
        inlined: set[Path] = set()
        # Line ranges of the file to drop, and text to put there instead
        replacements: dict[tuple[int, int], str] = {}

        # numba can't write a cache in the sandbox, and it wouldn't persist
        for node in ast.walk(tree):
            for decorator in getattr(node, "decorator_list", []):
                for call in ast.walk(decorator):
                    for keyword in getattr(call, "keywords", []):
                        value = keyword.value
                        if (
                            keyword.arg == "cache"
                            and getattr(value, "value", 0) is True
                        ):
                            line = lines[value.lineno - 1]
                            lines[value.lineno - 1] = (
                                line[: value.col_offset]
                                + "False"
                                + line[value.end_col_offset :]
                            )

        for node in tree.body:
            if is_main_guard(node):
                replacements[node.lineno, node.end_lineno] = ""
            elif isinstance(node, ast.Import | ast.ImportFrom):
                new = self.local_import(node, path.parent, pieces, inlined)
                if new is not None:
                    replacements[node.lineno, node.end_lineno] = new

        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Import | ast.ImportFrom)
                and node not in tree.body
                and self.is_local(node, path.parent)
            ):
                msg = (
                    f"{path.relative_to(ROOT)}:{node.lineno}: local imports"
                    " must be at the top level of the module"
                )
                raise ConvertError(msg)

        body = []
        skip_until = 0
        for number, line in enumerate(lines, start=1):
            if number <= skip_until:
                continue
            for (start, end), new in replacements.items():
                if start == number:
                    body.append(new)
                    skip_until = end
                    # A removed import leaves no gap behind
                    while not new and skip_until < len(lines):
                        if lines[skip_until].strip():
                            break
                        skip_until += 1
                    break
            else:
                body.append(line)
        own = "".join(body)

        self.in_progress.discard(path)
        return self.assemble(pieces, used_names(ast.parse(own)), own, path)

    def is_local(self, node: ast.Import | ast.ImportFrom, unit_dir: Path) -> bool:
        if isinstance(node, ast.Import):
            return any(resolve(a.name, 0, unit_dir) for a in node.names)
        return resolve(node.module or "", node.level, unit_dir) is not None

    def local_import(
        self,
        node: ast.Import | ast.ImportFrom,
        unit_dir: Path,
        pieces: list[Piece],
        inlined: set[Path],
    ) -> str | None:
        """Handle a top-level import. Returns replacement text if it is local."""
        if isinstance(node, ast.Import):
            if not self.is_local(node, unit_dir):
                return None
            for alias in node.names:
                target = resolve(alias.name, 0, unit_dir)
                if target is not None:
                    self.register(alias.name, target)
            # The modules are in sys.modules, so the import itself still works
            return ast.unparse(node) + "\n"

        target = resolve(node.module or "", node.level, unit_dir)
        if target is None:
            return None
        module_name = node.module or ""
        if target in self.embed:
            if node.level:
                msg = f"Can't embed {target.relative_to(ROOT)}: relative import"
                raise ConvertError(msg)
            self.register(module_name, target)
            return ast.unparse(node) + "\n"
        kept = []
        for alias in node.names:
            if alias.name == "*":
                self.inline(target, pieces, inlined, star=True)
                continue
            submodule = resolve(f"{module_name}.{alias.name}", node.level, unit_dir)
            if target.name == "__init__.py" and submodule is not None:
                # `from tools import inputs`: a module, not a name in one
                full_name = f"{module_name}.{alias.name}"
                self.register(full_name, submodule)
                kept.append(f"import {full_name} as {alias.asname or alias.name}")
                continue
            self.inline(target, pieces, inlined)
            if alias.asname and alias.asname != alias.name:
                pieces.append(
                    Piece(
                        text=f"{alias.asname} = {alias.name}\n",
                        defines={alias.asname},
                        uses={alias.name},
                        is_import=False,
                    ),
                )
        return "".join(f"{line}\n" for line in kept)

    def register(self, name: str, path: Path) -> None:
        # Modules may import each other: the import hook handles the cycle
        if name not in self.registry:
            self.registry[name] = ""
            self.registry[name] = self.convert(path)

    def inline(
        self,
        path: Path,
        pieces: list[Piece],
        inlined: set[Path],
        *,
        star=False,
    ) -> None:
        """Add the top-level statements of a helper module to the pool."""
        if path in inlined:
            if star:
                for piece in pieces:
                    if piece.origin == path:
                        piece.forced = True
            return
        inlined.add(path)
        source = self.convert(path)
        lines = source.splitlines(keepends=True)
        for node in ast.parse(source).body:
            if is_docstring(node) or is_main_guard(node):
                continue
            defines = defined_names(node)
            uses = used_names(node)
            pieces.append(
                Piece(
                    text=source_of(node, lines),
                    defines=defines,
                    uses=uses,
                    is_import=isinstance(node, ast.Import | ast.ImportFrom),
                    origin=path,
                    forced=star,
                    loads=uses,
                ),
            )

    def assemble(
        self,
        pieces: list[Piece],
        needed: set[str],
        own: str,
        path: Path,
    ) -> str:
        """Keep the pieces `own` needs, transitively, and put them before it."""
        needed = set(needed)
        kept: set[int] = set()
        changed = True
        while changed:
            changed = False
            for i, piece in enumerate(pieces):
                if i in kept:
                    continue
                if piece.forced or not piece.defines or piece.defines & needed:
                    kept.add(i)
                    needed |= piece.uses
                    changed = True

        chosen = []
        for i, piece in enumerate(pieces):  # a helper may arrive by two routes
            if i in kept and piece.text not in {c.text for c in chosen}:
                chosen.append(piece)
        self.find_clashes(chosen, own, path)
        own_lines = set(own.splitlines())
        imports = []
        for piece in chosen:
            new = piece.text not in imports and piece.text.strip() not in own_lines
            if piece.is_import and new:
                imports.append(piece.text)
        code = [p.text for p in chosen if not p.is_import]
        if not imports and not code:
            return own

        # Helpers go after the file's own leading docstring and imports
        own_lines = own.splitlines(keepends=True)
        split = len(own_lines)
        for node in ast.parse(own).body:
            if not (
                is_docstring(node) or isinstance(node, ast.Import | ast.ImportFrom)
            ):
                decorators = getattr(node, "decorator_list", [])
                split = min([node.lineno] + [d.lineno for d in decorators]) - 1
                break
        head, tail = "".join(own_lines[:split]), "".join(own_lines[split:])
        parts = [head.strip("\n") + "\n" if head.strip() else ""]
        if imports:
            parts.append("".join(imports))
        parts.extend(code)
        parts.append(tail.strip("\n") + "\n")
        return "\n\n".join(p.rstrip("\n") + "\n" for p in parts if p)

    def find_clashes(self, chosen: list[Piece], own: str, path: Path) -> None:
        """Note helpers whose globals clash with another's or the file's own."""
        origins: dict[str, set[Path]] = {}
        for node in ast.parse(own).body:
            for name in defined_names(node):
                origins.setdefault(name, set()).add(path)
        for piece in chosen:
            if piece.is_import:  # two modules importing numpy as np is fine
                continue
            # An alias (`Point = HexPoint`) belongs to the importing file
            origin = piece.origin or path
            for name in piece.defines:
                origins.setdefault(name, set()).add(origin)
        for found in origins.values():
            if len(found) > 1:
                self.clashes |= found - {path}


BOOTSTRAP = """\
import importlib.abc as _abc
import importlib.util as _util
import sys as _sys

_SOURCES = {}


class _Embedded(_abc.MetaPathFinder, _abc.Loader):
    \"\"\"Import local modules from the sources embedded below.\"\"\"

    def find_spec(self, name, path=None, target=None):
        if name in _SOURCES:
            return _util.spec_from_loader(name, self, is_package=True)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        code = compile(_SOURCES[module.__name__], f"<{module.__name__}>", "exec")
        exec(code, module.__dict__)  # noqa: S102


_sys.meta_path.insert(0, _Embedded())

"""

ENTRY_POINT = """\
if __name__ == "__main__":
    import sys

    answer = run(sys.stdin.read().rstrip("\\n"))
    if isinstance(answer, float) and answer.is_integer():
        answer = int(answer)
    print(answer)
"""


def string_literal(source: str) -> str:
    if "'''" not in source and not source.endswith("\\"):
        return f"r'''{source}'''"
    return repr(source)


def imported_packages(source: str) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names.add(node.module.split(".")[0])
    return names


def build(solver: Path) -> str:
    embed: set[Path] = set()
    while True:
        converter = Converter(embed=set(embed))
        body = converter.convert(solver)
        if converter.clashes <= embed:
            break
        for clash in sorted(converter.clashes - embed):
            print(
                f"note: {clash.relative_to(ROOT)} clashes with a name in the"
                " code that uses it, so it is embedded as a module",
                file=sys.stderr,
            )
        embed |= converter.clashes
    if "run" not in used_names(ast.parse(body)) | {
        n.name for n in ast.parse(body).body if isinstance(n, ast.FunctionDef)
    }:
        msg = f"{solver.relative_to(ROOT)} has no run() function"
        raise ConvertError(msg)

    sources = [body, *converter.registry.values()]
    registered = {name.split(".")[0] for name in converter.registry}
    packages = set().union(*(imported_packages(s) for s in sources))
    packages -= set(sys.stdlib_module_names) | registered | {"__future__"}
    if "aocd" in packages:
        print(
            "warning: the solution imports aocd, which has no network in the sandbox",
            file=sys.stderr,
        )
    dependencies = sorted(DISTRIBUTIONS.get(p, p) for p in packages)

    python = (ROOT / ".python-version").read_text().strip()
    header = [
        "# /// script",
        f'# requires-python = ">={python}"',
        f"# dependencies = [{', '.join(f'{d!r}' for d in dependencies)}]".replace(
            "'",
            '"',
        ),
        "# ///",
        f"# Converted from {solver.relative_to(ROOT)} by to_aos.py",
    ]
    parts = ["\n".join(header) + "\n"]
    if converter.registry:
        sources = dict(converter.registry)
        for name in converter.registry:  # `tools.inputs` needs a `tools` package
            parent = name.rpartition(".")[0]
            while parent:
                sources.setdefault(parent, "")
                parent = parent.rpartition(".")[0]
        registrations = "".join(
            f"_SOURCES[{name!r}] = {string_literal(source)}\n\n"
            for name, source in sorted(sources.items())
        )
        parts.append(BOOTSTRAP + registrations)
    parts.extend([body.strip("\n") + "\n", ENTRY_POINT])
    output = "\n\n".join(p.rstrip("\n") + "\n" for p in parts)
    ast.parse(output)
    return output


def check(script: Path, year: int, day: int, part: str) -> bool:
    """Run the script as the sandbox would and compare with the known answer."""
    import aocd  # noqa: PLC0415 only needed when checking answers

    puzzle = aocd.models.Puzzle(year=year, day=day)
    try:
        answered = getattr(puzzle, f"answered_{part}")
        expected = getattr(puzzle, f"answer_{part}") if answered else None
    except Exception as error:  # noqa: BLE001 aocd can fail to parse the page
        print(f"warning: couldn't get the known answer from aocd: {error!r}")
        expected = None

    start = time.perf_counter()
    result = subprocess.run(  # noqa: S603
        ["uv", "run", "--quiet", "--script", str(script)],  # noqa: S607
        input=puzzle.input_data,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    elapsed = time.perf_counter() - start
    if result.returncode:
        print(result.stderr, file=sys.stderr)
        print(f"✗ the script failed (exit {result.returncode})")
        return False
    lines = result.stdout.strip().splitlines()
    answer = lines[-1].strip() if lines else ""
    timing = f"{elapsed:.2f}s including uv start-up"
    if expected is None:
        print(f"? answer {answer!r} ({timing}); no known answer to compare with")
        return True
    if answer == str(expected):
        print(f"✓ answer {answer!r} is correct ({timing})")
        return True
    print(f"✗ answer {answer!r}, expected {expected!r} ({timing})")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("year", type=int)
    parser.add_argument("day", type=int)
    parser.add_argument("part", choices=["a", "b"])
    parser.add_argument(
        "--no-check",
        action="store_true",
        help="Don't run the output on the input",
    )
    args = parser.parse_args()

    solver = ROOT / f"{args.year}" / f"{args.day:02d}" / f"{args.part}.py"
    if not solver.is_file():
        print(f"No solution at {solver.relative_to(ROOT)}", file=sys.stderr)
        return 1
    try:
        output = build(solver)
    except ConvertError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(exist_ok=True)
    script = OUT_DIR / f"{args.year}_{args.day:02d}_{args.part}.py"
    script.write_text(output)
    print(f"Wrote {script}")
    if args.no_check:
        return 0
    return 0 if check(script, args.year, args.day, args.part) else 1


if __name__ == "__main__":
    sys.exit(main())
