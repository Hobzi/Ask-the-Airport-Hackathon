# Python style guide for Ask the Airport

This project follows **[PEP 8](https://peps.python.org/pep-0008/)** and the
**[Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)**.
Where the two disagree, the **project decision** in the table below wins.
Everything else in this file is a summary of those two documents, with examples.

When in doubt: be consistent with the surrounding code, and choose readability.
Do not reformat code you are not otherwise changing just to satisfy this guide
(it creates merge conflicts for teammates).

## Project decisions (where PEP 8 and Google differ)

| Topic | PEP 8 | Google | **This project** |
|---|---|---|---|
| Code line length | 79, teams may agree up to 99 | 80 | **99** |
| Comments and docstrings line length | 72 | 80 | **72** |
| Line continuation with `\` | allowed when needed | forbidden | **Forbidden** (use brackets) |
| Relative imports (`from . import x`) | allowed | forbidden | **Absolute imports** (`from app import x`) |
| Docstring format | PEP 257 | sections `Args:` / `Returns:` / `Raises:` | **Google sections** |
| String quotes | pick one | pick one per file | **Double quotes** `"…"` |
| Type hints | optional | encouraged, required on public APIs | **Required on public functions** |

Existing code that predates this file is fixed gradually, file by file, in agreement with its owner.

---

## 1. Code layout

### Indentation
- **4 spaces** per level. Never tabs.
- Continuation lines: align with the opening bracket, **or** use a hanging indent
  (nothing after the opening bracket on the first line).

```python
# Correct: aligned with the opening bracket
foo = long_function_name(var_one, var_two,
                         var_three, var_four)

# Correct: hanging indent, one item per line, trailing comma
result = fetch_flights(
    airport="AMS",
    direction="D",
    include_codeshares=True,
)

# Wrong: arguments on the first line of a hanging indent
foo = long_function_name(var_one, var_two,
    var_three, var_four)
```

- A closing bracket goes either at the end of the last line or on its own line,
  under the first character of the line that opened it.

### Line length and breaking
- Code: **99** characters. Comments and docstrings: **72**.
- Break lines **inside brackets**, never with a backslash. Extra parentheses are fine.
- Break **before** binary operators so they line up:

```python
income = (gross_wages
          + taxable_interest
          - ira_deduction)
```

- Break at the highest syntactic level; if you break twice, break at the same level.
- Long strings: wrap in parentheses and use adjacent literals.

```python
message = ("Schiphol has not provided a gate number yet. "
           "Check the departure screens.")
```

- Allowed to exceed the limit: long imports, URLs or paths in comments,
  long module-level string constants without spaces, `# noqa` / `pylint: disable` comments.

### Blank lines
- **Two** blank lines around top-level functions and classes.
- **One** blank line between methods, and between a class docstring and its first method.
- **No** blank line directly after a `def` line.
- Use single blank lines inside functions sparingly, to separate logical steps.

### Trailing commas
- Mandatory in a one-element tuple, which should be parenthesised: `FILES = ("setup.cfg",)`.
- Use one when a list, call or signature is split one item per line, with the closing
  bracket on its own line. Never put it on the same line as the closing bracket (except one-element tuples).

### Statements
- One statement per line. No semicolons.
- A short `if` body may share the line only if there is no `else` and it fits. Never do this with `try`/`except`.

### Encoding
- Files are UTF-8, without an encoding declaration. Identifiers are ASCII and English.

---

## 2. Imports

- At the top of the file, after the module docstring, before constants.
- **One import per line**: `import os` / `import sys`, not `import os, sys`.
  Exception: several names from `typing` and `collections.abc` on one line are fine.
- Groups, in this order, separated by a blank line, each sorted alphabetically (case-insensitive):
  1. `from __future__ import …`
  2. standard library
  3. third-party packages (`fastapi`, `httpx`, …)
  4. this project (`app`, `scripts`)
- **Absolute imports only**: `from app import config`, not `from . import config`.
- Import modules, not single functions or classes (Google 2.2):
  `from app import schiphol` then `schiphol.normalize(...)`.
  Exempt: `typing`, `collections.abc`, `typing_extensions`, and framework classes
  that are always used by name (`from fastapi import FastAPI`).
- Use `import x as y` only for standard abbreviations or name clashes.
- No wildcard imports (`from x import *`).

```python
"""Schiphol Public Flight API client."""
import asyncio
import json
from datetime import datetime, timezone

import httpx

from app import config
```

---

## 3. Whitespace

Avoid extra spaces:
- inside brackets: `spam(ham[1], {"eggs": 2})`, not `spam( ham[ 1 ], { "eggs": 2 } )`;
- before a comma, semicolon or colon: `if x == 4: print(x, y)`;
- before the bracket of a call or an index: `spam(1)`, `items["key"]`;
- to align `=`, `:` or `#` across lines.

Use one space around:
- assignment and augmented assignment (`=`, `+=`), comparisons (`==`, `<`, `in`, `is`),
  booleans (`and`, `or`, `not`);
- `->` in annotations.

Arithmetic: you may space only the lowest-priority operators: `x = x*2 - 1`, `c = (a+b) * (a-b)`.

Keyword arguments and defaults:

```python
def answer(flight: str, spot: str | None = None):   # annotated: spaces around =
def complex(real, imag=0.0):                         # not annotated: no spaces
```

Slices: `ham[1:9]`, `ham[lower+offset : upper+offset]`; no space when a part is omitted: `ham[:upper]`.

No trailing whitespace.

---

## 4. Strings

- **Double quotes** for normal strings. Use the other quote to avoid escaping: `'He said "boarding"'`.
- Docstrings and multi-line strings always use `"""`.
- Format with **f-strings** (or `%` / `.format`). Do not build strings with `+` chains:

```python
text = f"Flight {flight_no} departs at {time}."          # Correct
text = "Flight " + flight_no + " departs at " + time     # Wrong
```

- Do not accumulate strings with `+=` in a loop; collect into a list and `"".join(parts)`.
- **Logging**: pass a literal pattern with `%s` and the values as arguments, never an f-string:

```python
logger.warning("Schiphol API answered HTTP %s for %s", status, flight_no)   # Correct
logger.warning(f"Schiphol API answered HTTP {status}")                       # Wrong
```

- **Error messages** must match the real condition exactly, make interpolated values
  easy to spot, and be greppable: `raise ValueError(f"Not a flight number: {code!r}")`.
- Do not rely on significant trailing whitespace in string literals.

---

## 5. Comments and docstrings

### Comments
- Keep comments up to date; a wrong comment is worse than none.
- Full sentences, capitalised, in **English**.
- Block comments: same indent as the code, each line starts with `# `.
- Inline comments: at least **two spaces** before `#`, then one space. Use them sparingly.
- Explain **why**, not what. Assume the reader knows Python.

```python
x = x + 1  # Compensate for the border      Correct: adds information
x = x + 1  # Increment x                    Wrong: states the obvious
```

### TODO
Format: `# TODO(<link to issue or context>): <what to do>`. Do not put a person's name in the brackets.

```python
# TODO(github.com/Hobzi/Ask-the-Airport-Hackathon/issues/12): Handle diverted arrivals.
```

### Docstrings
- Always `"""triple double quotes"""`.
- First line: a summary of **at most 72 characters**, ending with a period.
  If there is more, a blank line, then the details.
- One-line docstring: closing `"""` on the same line.
- **Required** for: every module (except test modules), every public function, class and method,
  and any function that is long or not obvious.
- Describe behaviour for the caller, not the implementation. Mention side effects.
- Use Google sections. Indent their content consistently (4 spaces here):

```python
def ttl_seconds(flight: dict | None, now: datetime) -> int:
    """Returns how long cached data for a flight stays fresh.

    Args:
        flight: The normalised flight, or None if the API does not know it.
        now: The current time, timezone-aware.

    Returns:
        Seconds until the cached data must be refreshed.

    Raises:
        ValueError: If `now` has no timezone.
    """
```

- `Returns:` may be omitted if the function returns only `None`,
  or if the summary already starts with "Returns …" and says it all.
- Generators use `Yields:` instead of `Returns:`.
- `Raises:` lists only exceptions that are part of the interface.
- Classes: describe what an instance represents; list public attributes under `Attributes:`.
- Exception classes: say what the error **is** ("No flight data is available."),
  not where it is raised.
- Properties: attribute style, `"""The cached access token."""`, not "Returns the …".
- Test modules and `test_` functions need no docstrings unless they add information.

---

## 6. Naming

| Kind | Public | Internal |
|---|---|---|
| Packages, modules (files) | `lower_with_under` | `_lower_with_under` |
| Classes | `CapWords` | `_CapWords` |
| Exceptions | `CapWords` ending in `Error` | |
| Functions, methods | `lower_with_under()` | `_lower_with_under()` |
| Constants (module or class) | `CAPS_WITH_UNDER` | `_CAPS_WITH_UNDER` |
| Global and class variables | `lower_with_under` | `_lower_with_under` |
| Instance variables | `lower_with_under` | `_lower_with_under` |
| Parameters, local variables | `lower_with_under` | |
| Type variables | `_T`, descriptive if constrained or public | |
| Type aliases | `CapWords` (annotated with `TypeAlias`) | `_CapWords` |

Rules:
- Names describe what they hold. Avoid abbreviations and dropped letters (`flight_number`, not `flt_nr`).
- Acronyms in CapWords are all caps: `HTTPError`, `APIClient`.
- No single-letter names, except loop counters (`i`, `j`), `e` for an exception, `f` for a file in `with`,
  and private unconstrained type variables. Never `l`, `O`, `I`.
- Do not put the type in the name (`flights`, not `flights_list`).
- One leading underscore marks internal names. Avoid double leading underscores (name mangling).
- Never invent `__dunder__` names.
- First method argument: `self`; first class-method argument: `cls`.
- Name clashing with a keyword: add a trailing underscore (`class_`) or pick a synonym.
- File names: `.py`, lowercase, no dashes.
- Test names: `test_<what>_<condition>`, e.g. `test_unknown_flight_is_cached_briefly`.

---

## 7. Language rules

### Comparisons and truth values
- `None` and other singletons: `is` / `is not`, never `==`.
- `if x is not None:`, not `if not x is None:`.
- Sequences: `if items:` / `if not items:`, not `if len(items) == 0:`.
- Booleans: `if ready:`, never `if ready == True:` or `if ready is True:`.
- Integers you know are integers may be compared with `0`; do not use `if not i % 10:`.
- Types: `isinstance(obj, int)`, not `type(obj) is int`.
- Prefixes and suffixes: `name.startswith("KL")`, not `name[:2] == "KL"`.

### Exceptions
- Use built-in exceptions when they fit (`ValueError` for a bad argument).
- Own exceptions inherit from `Exception` (not `BaseException`) and end in `Error`.
- **Never** a bare `except:`. Do not catch `Exception` unless you re-raise it, or the
  handler is an isolation point that logs the error and must keep the app running
  (say so in a comment).
- Keep the `try` body as small as possible; put the success path in `else`.

```python
try:
    value = cache[key]
except KeyError:
    return None
else:
    return handle(value)
```

- Chain on purpose: `raise ApiError("Token request failed") from err`.
- Do not `return`, `break` or `continue` out of a `finally` block.
- **Do not use `assert` to check inputs or state** the code depends on; it can be disabled.
  Raise an exception instead. `assert` is fine in tests.

### Functions and returns
- Either every `return` returns a value, or none do. If one does, write `return None` explicitly.
- **No mutable default arguments**:

```python
def add(item, items=None):       # Correct
    if items is None:
        items = []

def add(item, items=[]):         # Wrong: the list is shared between calls
```

- Keep functions short and focused; above ~40 lines, consider splitting.
- Unused arguments: delete them at the top with a comment, `del request  # Unused.`

### Comprehensions, lambdas, conditional expressions
- Comprehensions: **one `for` and at most one `if`**. Anything more: write a loop.
- Prefer generator expressions to `map()` / `filter()` with a lambda.
- Lambdas only for short one-liners. **Never assign a lambda to a name**; write `def`.
- Conditional expression only if each part fits on one line: `label = "late" if delayed else "on time"`.

### Iteration
- Use default iterators: `for key in mapping:`, `for line in file:`, `for k, v in mapping.items():`
  (not `mapping.keys()`, not `file.readlines()`).
- Never modify a container while iterating over it.

### Classes
- Expose simple data as public attributes; no trivial getters and setters.
- `@property` only for cheap, side-effect-free computed values.
- Avoid `@staticmethod`; write a module-level function. Use `@classmethod` only for
  named constructors or class-wide state.
- Define all six rich comparisons if you define one (or use `functools.total_ordering`).

### Global state
- Avoid mutable global state. If it is really needed, name it with a leading underscore,
  give access through functions, and explain why in a comment.
- Module-level **constants** are encouraged.
- Project note: the FastAPI `app` object and the shared flight cache are deliberate
  module-level singletons; keep their creation trivial and side-effect free.

### Resources
- Open files, sockets and HTTP clients with `with` / `async with`, or close them explicitly.
- Do not rely on garbage collection or `__del__`.

### Other
- Nested functions and classes only when they close over a local value.
- Decorators: use when they clearly help; their docstring must say they are decorators.
- Avoid "power features": metaclasses, import hacks, dynamic attribute magic, `__del__`.
- Threads: use `queue.Queue` or locks; do not rely on atomicity of built-in types.
- Executable scripts: put the logic in `main()` and call it under `if __name__ == "__main__":`.
  Importing a module must have no side effects.

---

## 8. Type annotations

- Annotate every public function (parameters and return). Not needed for `self`, `cls`, or `__init__`'s return.
- Optional values: `str | None`, never implicit Optional (`def f(a: str = None)` is wrong).
- Built-in generics: `list[int]`, `dict[str, int]`, `tuple[int, ...]`; prefer abstract types in
  parameters (`collections.abc.Sequence`, `Mapping`).
- Always give type parameters: `Sequence[int]`, not bare `Sequence`.
- Use `Any` only when a type really cannot be expressed; a `TypeVar` is often better.
- Hard-to-infer locals: `token: str | None = None`.
- Forward references: `from __future__ import annotations` or a string `"ClassName"`.
- Long signatures: one parameter per line, trailing comma, return type on the closing line:

```python
async def request_flights(
    client: httpx.AsyncClient,
    params: dict[str, str],
    *,
    wait: bool = True,
) -> list[dict]:
```

- `# type: ignore` only with a reason. Do not add `# type:` comments.

---

## 9. Tests

- Tests run **offline**: fake HTTP with `httpx.MockTransport`, never call the live API.
- `assert` is fine in tests.
- One behaviour per test, named `test_<what>_<condition>`.
- Fixtures with external data go in `tests/fixtures/`.

---

## 10. Checklist before a commit

- [ ] Lines ≤ 99 (code) / ≤ 72 (comments, docstrings).
- [ ] Imports grouped, sorted, absolute, one per line.
- [ ] Public functions have type hints and a Google-style docstring.
- [ ] No bare `except:`, no `assert` for input checks, no mutable defaults.
- [ ] `pytest -q` passes; `python scripts/validate_kb.py` passes if `data/kb/` changed.
- [ ] No secrets: `.env` is never committed.
