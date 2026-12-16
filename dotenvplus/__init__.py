import os
import re

from collections.abc import Iterator, MutableMapping
from typing import Any, Generic, TypeVar, cast

__version__ = "0.3.0"
__all__ = (
    "DotEnv",
    "ParsingError",
)

# RegEx patterns
re_keyvar = re.compile(r"^\s*(?:export\s+)?([a-zA-Z0-9_.-]+)\s*=(.*)$")
re_isdigit = re.compile(r"^-?(?:0|[1-9]\d*)$")
re_isfloat = re.compile(r"^-?(?:0|[1-9]\d*)\.\d+$")
re_inline_comment = re.compile(r"\s#")

_re_var = r"\$\{((?:\$\{[^{}]*\}|[^{}])*)\}|\$([a-zA-Z_][a-zA-Z0-9_]*)"
re_braced_name = re.compile(r"[a-zA-Z0-9_.-]+")
re_braced_colon_default = re.compile(r"([a-zA-Z0-9_.-]+):-(.*)", re.DOTALL)
re_braced_dash_default = re.compile(r"([a-zA-Z0-9_.]+)-(.*)", re.DOTALL)
re_unquoted_sub = re.compile(r"\\(\$)|" + _re_var)
re_double_quoted_sub = re.compile(r"\\([\\\"$nrt])|" + _re_var)

_ESCAPES: dict[str, str] = {"n": "\n", "r": "\r", "t": "\t"}
_MISSING: Any = object()

# Return types
DotT = TypeVar("DotT")


class ParsingError(Exception):
    pass


def _find_closing_quote(text: str, quote: str) -> int:
    """ Returns the index of the first unescaped `quote` in `text`, or -1. """
    i = 0
    while i < len(text):
        char = text[i]
        if char == "\\" and quote == '"':
            i += 2
            continue
        if char == quote:
            return i
        i += 1
    return -1


def _expand(value: str, pattern: re.Pattern[str], known: dict[str, str]) -> str:
    """
    Resolves escapes and variable references in a single pass.

    Variables are looked up in `known` first, then `os.environ`.
    `${NAME:-default}` uses the default when NAME is unset or empty,
    `${NAME-default}` only when NAME is unset.
    Undefined variables without a default are left untouched, so values like `pa$word` survive.

    Since key names may contain `-`, `${my-key}` refers to the key `my-key` when it is defined.
    Otherwise the first `-` is read as the default operator, like the shell does.
    """
    def lookup(name: str) -> str | None:
        return known.get(name, os.environ.get(name))

    def repl(match: re.Match[str]) -> str:
        escaped = match.group(1)
        if escaped is not None:
            return _ESCAPES.get(escaped, escaped)

        braced = match.group(2)
        if braced is None:
            found = lookup(match.group(3))
            return match.group(0) if found is None else found

        if re_braced_name.fullmatch(braced):
            found = lookup(braced)
            if found is not None:
                return found

        with_default = re_braced_colon_default.fullmatch(braced)
        empty_uses_default = with_default is not None
        if with_default is None:
            with_default = re_braced_dash_default.fullmatch(braced)
        if with_default is None:
            return match.group(0)

        name, default = with_default.groups()
        found = lookup(name)
        if found is None or (empty_uses_default and found == ""):
            return _expand(default, pattern, known)
        return found

    return pattern.sub(repl, value)


class DotEnv(MutableMapping, Generic[DotT]):
    """
    DotEnv is a dotenv parser for Python with additional type support.

    It supports parsing of string, integer, float, none, and boolean values.

    Arguments
    ---------
    path:
        The path to the .env file.
        If none are provided, it defaults to `./.env`
    update_system_env:
        If True, it will load the values to the instance's environment variables.
        The values are written exactly as they appear in the file (after interpolation),
        so `null` stays `"null"` and `true` stays `"true"`.
    override:
        Only relevant when `update_system_env=True`.
        If False, keys already present in `os.environ` will not be overwritten.
        Defaults to True.
    handle_key_not_found:
        If True, it will make the object return `None` for any key that is not found.
        Essentially simulating `dict().get("Key", None)`
    encoding:
        The encoding used to read the .env file. Defaults to `utf-8`.

    Returns
    -------
        A DotEnv object that can be used to access the parsed values, just like dict.
        The object is a dictionary-like object, so you can do `DotEnv()["KEY"]` to access the value.

        It also supports type hints via TypedDict. Define a TypedDict subclass with your keys,
        then do `env: DotEnv[MyTypes] = DotEnv(".env")` and call `env.as_typed()` to get
        a typed view. See `as_typed()` for a full example.

    Raises
    ------
    FileNotFoundError
        If the file_path is not a valid path.
    ParsingError
        If one of the values cannot be parsed.
    """

    _QUOTES: tuple[str, ...] = ('"', "'")
    _BOOLS: tuple[str, ...] = ("true", "false")
    _NONE_VALUES: tuple[str, ...] = ("null", "none", "nil", "undefined")

    def __init__(
        self,
        path: str | os.PathLike[str] | None = None,
        *,
        update_system_env: bool = False,
        override: bool = True,
        handle_key_not_found: bool = False,
        encoding: str = "utf-8",
    ):
        self.__env: dict[str, Any] = {}
        self.__path: str | os.PathLike[str] = path or ".env"
        self.__handle_key_not_found: bool = handle_key_not_found

        raw = self.__parser(encoding)

        if update_system_env:
            for key, value in raw.items():
                if override or key not in os.environ:
                    os.environ[key] = value

    def __repr__(self) -> str:
        return f"<DotEnv path={self.__path!r} keys={list(self.__env.keys())}>"

    def __getitem__(self, key: str) -> Any:  # noqa: ANN401
        if self.__handle_key_not_found:
            return self.__env.get(key, None)
        return self.__env[key]

    def __setitem__(self, key: str, value: Any) -> None:  # noqa: ANN401
        if not isinstance(value, (str, int, float, bool, type(None))):
            raise TypeError(f"Value must be a string, int, float, bool, or None, got {type(value)}")
        self.__env[key] = value

    def __delitem__(self, key: str) -> None:
        del self.__env[key]

    def __contains__(self, key: object) -> bool:
        return key in self.__env

    def __str__(self) -> str:
        return repr(self)

    def __len__(self) -> int:
        return len(self.__env)

    def __iter__(self) -> Iterator[str]:
        return iter(self.__env)

    def get(self, key: str, default: Any = None) -> Any:  # noqa: ANN401
        """ Returns the value for `key`, or `default` if the key is not present. """
        return self.__env.get(key, default)

    def pop(self, key: str, default: Any = _MISSING) -> Any:  # noqa: ANN401
        """ Removes `key` and returns its value, or `default` if given and the key is not present. """
        if default is _MISSING:
            return self.__env.pop(key)
        return self.__env.pop(key, default)

    def setdefault(self, key: str, default: Any = None) -> Any:  # noqa: ANN401
        """ Returns the value for `key`, setting it to `default` first if the key is not present. """
        if key not in self.__env:
            self[key] = default
        return self.__env[key]

    def to_dict(self) -> dict[str, Any]:
        """ Returns a shallow copy of the parsed values. """
        return self.__env.copy()

    def as_typed(self) -> DotT:
        """
        Returns a shallow copy of the parsed values as a typed dictionary.

        Helpful if you want to have TypedDict support.
        Otherwise doing `DotEnv[...]` is fine, but you lose types.

        Example
        -------
        .. code-block:: python
            from dotenvplus import DotEnv
            from typing import TypedDict

            class MyTypes(TypedDict):
                STRING_VALUE: str

            env: DotEnv[MyTypes] = DotEnv(".env")
            env_types = env.as_typed()
            print(env_types["STRING_VALUE"])
        """
        return cast("DotT", self.__env.copy())

    def __convert(self, value: str) -> Any:  # noqa: ANN401
        """ Converts an unquoted value to int, float, bool or None where it matches. """
        if re_isdigit.search(value):
            return int(value)
        if re_isfloat.search(value):
            return float(value)
        if value.lower() in self._BOOLS:
            return value.lower() == "true"
        if value.lower() in self._NONE_VALUES:
            return None
        return value

    def __is_mismatched_quote(self, text: str, quote: str) -> bool:
        """
        Checks for a value like `'value"`: it opens with one quote and ends with the other.

        Such values are treated as unquoted, not as the start of a multiline value.
        """
        text = text.rstrip()
        return (
            len(text) > 1
            and text[-1] in self._QUOTES
            and text[-1] != quote
            and _find_closing_quote(text[1:], quote) == -1
        )

    def __parser(self, encoding: str) -> dict[str, str]:
        """
        Parse the .env file and store the values in a dictionary.

        The keys are accessible later by using the square bracket notation
        directly on the DotEnv object.

        Returns
        -------
            The values as strings, before type conversion.
            Used for interpolation and for `update_system_env`.

        Raises
        ------
        FileNotFoundError
            If the file_path is not a valid path.
        ParsingError
            If one of the values cannot be parsed.
        """
        with open(self.__path, encoding=encoding) as f:
            data: list[str] = f.readlines()

        # Editors like Notepad may save a byte order mark, which would break the first key
        if data:
            data[0] = data[0].removeprefix("﻿")

        raw: dict[str, str] = {}
        lines = iter(enumerate(data, start=1))

        for line_no, line in lines:
            line = line.removesuffix("\n")
            stripped = line.strip()

            if stripped.startswith("#") or stripped == "":
                continue

            find_kv = re_keyvar.search(line)
            if not find_kv:
                raise ParsingError(
                    f"Error at line {line_no}: "
                    f"Expected key=value format, got '{stripped}'"
                )

            key, value = find_kv.groups()
            text = value.lstrip()
            quote = text[:1]

            if quote in self._QUOTES and not self.__is_mismatched_quote(text, quote):
                body = text[1:]
                end_line = line_no
                end = _find_closing_quote(body, quote)

                # No closing quote yet: the value continues on the next lines
                while end == -1:
                    try:
                        end_line, next_line = next(lines)
                    except StopIteration:
                        raise ParsingError(
                            f"Error at line {line_no}: "
                            f"Unterminated {quote} quote in value for '{key}'"
                        )
                    body += "\n" + next_line.removesuffix("\n")
                    end = _find_closing_quote(body, quote)

                trailing = body[end + 1:].strip()
                if trailing and not trailing.startswith("#"):
                    raise ParsingError(
                        f"Error at line {end_line}: "
                        f"Unexpected characters after closing quote in value for '{key}': '{trailing}'"
                    )

                content = body[:end]
                if quote == '"':
                    content = _expand(content, re_double_quoted_sub, raw)

                raw[key] = content
                self.__env[key] = content
                continue

            # Unquoted: a comment starts at a `#` with whitespace before it
            comment = re_inline_comment.search(value)
            if comment:
                value = value[:comment.start()]

            value = _expand(value.strip(), re_unquoted_sub, raw)
            raw[key] = value
            self.__env[key] = self.__convert(value)

        return raw
