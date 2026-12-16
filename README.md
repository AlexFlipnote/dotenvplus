# DotEnvPlus
Reads key-value pairs from a `.env` file with automatic type conversion and variable interpolation.
Zero dependencies, native Python 3.10+.

Values are returned as a dictionary-like object, so `.items()`, `.keys()`, `.values()`, and all standard dict operations work out of the box.

## Installing
> You need **Python >=3.10** to use this library.

```bash
pip install dotenvplus
```

## Usage
```env
# .env
KEY1=value
KEY2=123
KEY3=true
```

```python
from dotenvplus import DotEnv

env = DotEnv(".env")

env["KEY1"]  # "value"
env["KEY2"]  # 123
env["KEY3"]  # True
```

## Type conversion
Values are automatically converted to the appropriate Python type:

| .env value | Python type | Example |
|---|---|---|
| `hello` | `str` | `"hello"` |
| `"123"` | `str` | `"123"` |
| `123` | `int` | `123` |
| `01234` | `str` | `"01234"` |
| `12.34` | `float` | `12.34` |
| `true` / `false` | `bool` | `True` / `False` |
| `null` / `none` / `nil` / `undefined` | `None` | `None` |

Quoting a value (single or double quotes) forces it to remain a string regardless of its content.
Numbers with a leading zero (zip codes, PINs, file modes) are kept as strings so no digits are lost.

## Quotes and comments
- **Unquoted** values: a `#` starts a comment only when whitespace comes before it, so `URL=http://x.com/#top` and `COLOR=#fff` are kept whole.
- **Single quotes** are literal: no escapes, no variable interpolation.
- **Double quotes** support the escapes `\n`, `\r`, `\t`, `\"`, `\\` and `\$`. Other backslashes are kept as-is.
  If you need a Windows path such as `C:\new`, use single quotes.
- A comment may follow a closing quote: `KEY="value" # comment`.
- An unclosed quote, or text after a closing quote, raises `ParsingError`.
- Key names may contain letters, digits, `_`, `.` and `-`. Reference keys with `.` or `-` using braces: `${app.port}`.
  `${my-key}` refers to `my-key` when it is defined, otherwise the `-` is read as a default (`my` with default `key`).
- A UTF-8 byte order mark at the start of the file is ignored.

## Variable interpolation
Reference other keys or system environment variables using `${VAR}` or `$VAR`:

```env
HOST=localhost
PORT=5432
DATABASE_URL=postgres://${HOST}:${PORT}/mydb
REPLICA_URL=postgres://$HOST:$PORT/replica
```

```python
env["DATABASE_URL"]   # "postgres://localhost:5432/mydb"
env["REPLICA_URL"]    # "postgres://localhost:5432/replica"
```

Defaults work like they do in the shell and docker compose:

```env
DB_HOST=${DB_HOST:-localhost}   # used when DB_HOST is unset or empty
DB_PORT=${DB_PORT-5432}         # used only when DB_PORT is unset
DB_URL=${DATABASE_URL:-postgres://${DB_HOST}:${DB_PORT}/mydb}
```

- Interpolation happens in unquoted and double-quoted values, not in single-quoted ones.
- References to variables that aren't defined (and have no default) are left untouched, so `PASSWORD=pa$word` stays `pa$word`.
  Note that the shell, docker compose and python-dotenv replace them with an empty string instead.
- Write `\$` for a literal dollar sign in front of a name that *is* defined.
- The value is inserted as it was written in the file, so `${KEY}` where `KEY=null` gives `"null"`, not `"None"`.

## Multiline values
Wrap a value in quotes and span it across multiple lines:

```env
PRIVATE_KEY="-----BEGIN RSA PRIVATE KEY-----
MIIEowIBAAKCAQEA...
-----END RSA PRIVATE KEY-----"
```

```python
env["PRIVATE_KEY"]  # "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA...\n-----END RSA PRIVATE KEY-----"
```

## Constructor options

```python
# Returns None instead of raising KeyError for missing keys
env = DotEnv(".env", handle_key_not_found=True)
env["MISSING"]  # None
"MISSING" in env  # False, membership still reflects the real keys

# Loads all values into os.environ, exactly as written in the file
env = DotEnv(".env", update_system_env=True)

# Don't overwrite keys already set in os.environ (useful as a dev fallback)
env = DotEnv(".env", update_system_env=True, override=False)

# Custom file encoding (defaults to utf-8)
env = DotEnv(".env", encoding="latin-1")
```

## TypedDict support
For full type hint support, define a `TypedDict` and use `as_typed()`:

```python
from typing import TypedDict
from dotenvplus import DotEnv

class MyEnv(TypedDict):
    HOST: str
    PORT: int
    DEBUG: bool

env: DotEnv[MyEnv] = DotEnv(".env")
typed = env.as_typed()
typed["PORT"]  # typed as int
```
