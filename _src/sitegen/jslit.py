"""Read a JavaScript literal (arrays, objects, strings, numbers, true/false, null)
out of a minified bundle, the way esbuild writes it: unquoted keys, '…' or "…"
strings with \\x / \\u escapes, and !0 / !1 for true / false.

    value, end = parse_at(text, index_of_the_opening_bracket)
"""
import re

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
_KEY = re.compile(r"[A-Za-z_$][\w$]*")
_WORDS = (("!0", True), ("!1", False), ("true", True), ("false", False), ("null", None), ("void 0", None))


class _Reader:
    def __init__(self, text: str, start: int):
        self.s, self.i = text, start

    def skip(self):
        while self.s[self.i] in " \t\r\n":
            self.i += 1

    def value(self):
        self.skip()
        c = self.s[self.i]
        if c == "[":
            return self.array()
        if c == "{":
            return self.object()
        if c in "\"'":
            return self.string()
        for word, val in _WORDS:
            if self.s.startswith(word, self.i):
                self.i += len(word)
                return val
        m = _NUMBER.match(self.s, self.i)
        if not m:
            raise ValueError(f"unexpected JavaScript at {self.i}: {self.s[self.i:self.i + 40]!r}")
        self.i = m.end()
        n = m.group(0)
        return float(n) if any(ch in n for ch in ".eE") else int(n)

    def string(self) -> str:
        quote, out = self.s[self.i], []
        self.i += 1
        while True:
            c = self.s[self.i]
            if c == quote:
                self.i += 1
                return "".join(out)
            if c != "\\":
                out.append(c)
                self.i += 1
                continue
            n = self.s[self.i + 1]
            if n == "x":
                out.append(chr(int(self.s[self.i + 2:self.i + 4], 16)))
                self.i += 4
            elif n == "u" and self.s[self.i + 2] == "{":
                end = self.s.index("}", self.i)
                out.append(chr(int(self.s[self.i + 3:end], 16)))
                self.i = end + 1
            elif n == "u":
                out.append(chr(int(self.s[self.i + 2:self.i + 6], 16)))
                self.i += 6
            else:
                out.append(_ESCAPES.get(n, n))
                self.i += 2

    def array(self) -> list:
        self.i += 1
        out = []
        while True:
            self.skip()
            if self.s[self.i] == "]":
                self.i += 1
                return out
            out.append(self.value())
            self.skip()
            if self.s[self.i] == ",":
                self.i += 1

    def object(self) -> dict:
        self.i += 1
        out = {}
        while True:
            self.skip()
            if self.s[self.i] == "}":
                self.i += 1
                return out
            if self.s[self.i] in "\"'":
                key = self.string()
            else:
                m = _KEY.match(self.s, self.i)
                if not m:
                    raise ValueError(f"unexpected key at {self.i}: {self.s[self.i:self.i + 40]!r}")
                key, self.i = m.group(0), m.end()
            self.skip()
            if self.s[self.i] != ":":
                raise ValueError(f"expected ':' at {self.i}")
            self.i += 1
            out[key] = self.value()
            self.skip()
            if self.s[self.i] == ",":
                self.i += 1


def parse_at(text: str, start: int):
    """The literal that starts at ``text[start]`` and the index just after it."""
    reader = _Reader(text, start)
    return reader.value(), reader.i
