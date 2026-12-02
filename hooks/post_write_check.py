"""PostToolUse hook: validate scene files after Edit/Write.

Claude Code sends the tool call as JSON on stdin (tool_input.file_path).
CLAUDE_FILE_PATH is kept as a fallback for older setups.
Supports English, Russian and Turkish scene files.
"""
import json
import os
import sys

SLUG_PREFIXES = (
    "INT./EXT.", "INT.", "EXT.",
    "ИНТ./НАТ.", "ИНТ.", "НАТ.",
    "İÇ./DIŞ.", "İÇ.-DIŞ.", "İÇ.", "DIŞ.",
    # str.upper() turns Turkish "iç." into "IÇ." (dotless I), so accept that too
    "IÇ./DIŞ.", "IÇ.-DIŞ.", "IÇ.",
)

DOC_HEADING_WORDS = ("block", "блок", "blok")


def get_file_path():
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        if raw.strip():
            data = json.loads(raw)
            path = (data.get("tool_input") or {}).get("file_path", "")
            if path:
                return path
    except Exception:
        pass
    return os.environ.get("CLAUDE_FILE_PATH", "")


def is_slug(stripped):
    up = stripped.upper()
    return any(stripped.startswith(p) or up.startswith(p) for p in SLUG_PREFIXES)


def ok():
    sys.exit(0)


def block(reason):
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    sys.exit(0)


def main():
    file_path = get_file_path()

    # Only check files in scenes/
    if "/scenes/" not in file_path.replace("\\", "/"):
        ok()
    if not os.path.isfile(file_path) or not file_path.endswith(".md"):
        ok()

    with open(file_path, encoding="utf-8") as f:
        content = f.read()
    lines = content.split("\n")

    # Determine type from heading
    is_fiction = True
    for line in lines:
        if line.startswith("# "):
            low = line.lower()
            if any(w in low for w in DOC_HEADING_WORDS):
                is_fiction = False
            break

    if not is_fiction:
        ok()

    errors = []

    # Check: no bold (**) in fiction scene files
    for i, line in enumerate(lines, 1):
        if "**" in line:
            errors.append(f"Line {i}: bold markers (**) found. Fiction scenes must be plain text, no bold.")
            break

    # Check: one slug per file
    slug_count = sum(
        1 for line in lines
        if not line.strip().startswith("#") and is_slug(line.strip())
    )
    if slug_count > 1:
        errors.append(
            "Multiple slug lines detected. Split this file now: "
            "each slug becomes its own scene file. Renumber subsequent scenes."
        )

    # Check: no two blank lines before character name
    for i in range(2, len(lines)):
        stripped = lines[i].strip()
        if (
            stripped
            and stripped.isupper()
            and len(stripped) > 2
            and not stripped.startswith("#")
            and not is_slug(stripped)
            and lines[i - 1].strip() == ""
            and lines[i - 2].strip() == ""
        ):
            errors.append(f"Line {i + 1}: two blank lines before character name '{stripped}'. Use exactly one.")
            break

    if errors:
        block(errors[0])
    ok()


if __name__ == "__main__":
    main()
