"""Compile the project's simple gettext catalogs without system gettext."""

import ast
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read_catalog(path: Path) -> dict[str, str]:
    catalog: dict[str, str] = {}
    msgid: list[str] = []
    msgstr: list[str] = []
    section: list[str] | None = None

    def store() -> None:
        if msgid:
            catalog["".join(msgid)] = "".join(msgstr)

    for raw_line in [*path.read_text(encoding="utf-8").splitlines(), ""]:
        line = raw_line.strip()
        if line.startswith("msgid "):
            store()
            msgid = [ast.literal_eval(line[6:])]
            msgstr = []
            section = msgid
        elif line.startswith("msgstr "):
            msgstr = [ast.literal_eval(line[7:])]
            section = msgstr
        elif line.startswith('"') and section is not None:
            section.append(ast.literal_eval(line))
        elif not line:
            store()
            msgid = []
            msgstr = []
            section = None
    return catalog


def write_mo(catalog: dict[str, str], path: Path) -> None:
    keys = sorted(catalog)
    original_pool = b""
    translated_pool = b""
    original_entries = []
    translated_entries = []
    header_size = 28 + (len(keys) * 16)

    for key in keys:
        value = catalog[key]
        key_bytes = key.encode("utf-8")
        value_bytes = value.encode("utf-8")
        original_entries.append((len(key_bytes), header_size + len(original_pool)))
        original_pool += key_bytes + b"\0"
        translated_entries.append(
            (
                len(value_bytes),
                header_size + len(original_pool) + len(translated_pool),
            )
        )
        translated_pool += value_bytes + b"\0"

    # Translation offsets depend on the final original pool size.
    translated_entries = []
    translated_offset = header_size + len(original_pool)
    cursor = translated_offset
    for key in keys:
        value_bytes = catalog[key].encode("utf-8")
        translated_entries.append((len(value_bytes), cursor))
        cursor += len(value_bytes) + 1

    output = struct.pack(
        "<7I",
        0x950412DE,
        0,
        len(keys),
        28,
        28 + len(keys) * 8,
        0,
        0,
    )
    output += b"".join(struct.pack("<2I", *entry) for entry in original_entries)
    output += b"".join(struct.pack("<2I", *entry) for entry in translated_entries)
    output += original_pool + translated_pool
    path.write_bytes(output)


def main() -> None:
    for language in ("fr", "ar"):
        directory = ROOT / "locale" / language / "LC_MESSAGES"
        catalog = read_catalog(directory / "django.po")
        write_mo(catalog, directory / "django.mo")
        print(f"Compiled {language}: {len(catalog)} messages")


if __name__ == "__main__":
    main()
