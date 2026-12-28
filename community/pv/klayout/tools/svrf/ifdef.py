"""Apply #DEFINE / #IFDEF / #IFNDEF / #ELSE / #ENDIF to expanded SVRF."""

from __future__ import annotations

import re

_DEFINE_RE = re.compile(r"#DEFINE\s+(\S+)\s*([^\s/]*)")


def switch_values(text: str, name: str) -> list[str]:
    """The values ``#IFDEF <name> <value>`` tests for, sorted."""
    return sorted(set(re.findall(rf"^\s*#IFN?DEF\s+{re.escape(name)}\s+([^\s/]+)", text, re.M)))


def apply_ifdefs(text: str, overrides: dict[str, str] | None = None) -> tuple[str, dict[str, str]]:
    """Kept lines and the defines in force, as the deck or ``overrides`` set them."""
    defines: dict[str, str] = {}
    out: list[str] = []
    stack: list[bool] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith(("#IFDEF", "#IFNDEF")):
            parts = s.split("//", 1)[0].split()
            name = parts[1]
            value = parts[2] if len(parts) > 2 else None
            hit = name in defines and (value is None or defines[name] == value)
            stack.append(hit if s.startswith("#IFDEF") else not hit)
        elif s.startswith("#ELSE"):
            stack[-1] = not stack[-1]
        elif s.startswith("#ENDIF"):
            stack.pop()
        elif not all(stack):
            continue
        elif m := _DEFINE_RE.match(s):
            defines[m.group(1)] = (overrides or {}).get(m.group(1), m.group(2))
        else:
            out.append(line)
    if stack:
        raise ValueError("unbalanced #IFDEF")
    return "\n".join(out) + "\n", defines
