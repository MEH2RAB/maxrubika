import re
import uuid

from typing import Dict, List, Any

class NoMetadata:
    def __init__(self, text: Any):
        self.text = str(text)

    def __str__(self):
        encoded = self.text.encode("utf-8").hex()
        marker = uuid.uuid4().hex

        return f"\uE000NM:{marker}:{encoded}\uE001"

MARKDOWN_RE = re.compile(
    r"(?:^(?:> ?[^\n]*\n?)+)"
    r"|```([\s\S]*?)```"
    r"|\*\*([^\n]+?)\*\*"
    r"|`([^\n`]+?)`"
    r"|__([^\n]+?)__"
    r"|==([^\n=]+?)=="
    r"|--([^\n]+?)--"
    r"|~~([^\n]+?)~~"
    r"|\|\|([^\n]+?)\|\|"
    r"|\[([^\n]+?)\]\((\S+)\)",
    flags=re.DOTALL | re.MULTILINE,
)

MARKDOWN_TYPES = {
    ">": ("Quote", None),
    "```": ("Pre", 1),
    "**": ("Bold", 2),
    "`": ("Mono", 3),
    "__": ("Italic", 4),
    "==": ("Underline", 5),
    "--": ("Underline", 6),
    "~~": ("Strike", 7),
    "||": ("Spoiler", 8),
    "[": ("Link", 9),
}

MARKDOWN_TYPE_SEQUENCE = tuple(MARKDOWN_TYPES.items())

def _utf16_len(text: str) -> List[int]:
    lens = [0]
    total = 0
    for ch in text:
        total += 2 if ord(ch) > 0xFFFF else 1
        lens.append(total)
    return lens

_NO_METADATA_RE = re.compile(
    r"\uE000NM:([0-9a-f]{32}):([0-9a-f]*)\uE001"
)

def _restore_no_metadata(text: str, parts: List[Dict[str, Any]]):
    matches = list(_NO_METADATA_RE.finditer(text))

    if not matches:
        return text, parts

    utf16 = _utf16_len(text)
    protected = []

    for match in matches:
        original = bytes.fromhex(match.group(2)).decode("utf-8")
        start = utf16[match.start()]
        end = utf16[match.end()]
        original_len = len(original.encode("utf-16-be")) // 2

        protected.append({
            "start": start,
            "end": end,
            "text": original,
            "delta": original_len - (end - start),
        })

    def map_offset(position):
        shift = sum(
            item["delta"]
            for item in protected
            if item["end"] <= position
        )
        return position + shift

    restored_parts = []

    for part in parts:
        start = part["from_index"]
        end = start + part["length"]
        cursor = start

        for item in protected:
            if item["end"] <= cursor:
                continue

            if item["start"] >= end:
                break

            if cursor < item["start"]:
                segment_end = min(item["start"], end)

                if segment_end > cursor:
                    new_part = part.copy()
                    new_part["from_index"] = map_offset(cursor)
                    new_part["length"] = (
                        map_offset(segment_end) - map_offset(cursor)
                    )
                    restored_parts.append(new_part)

            cursor = max(cursor, item["end"])

            if cursor >= end:
                break

        if cursor < end:
            new_part = part.copy()
            new_part["from_index"] = map_offset(cursor)
            new_part["length"] = map_offset(end) - map_offset(cursor)
            restored_parts.append(new_part)

    restored_text = _NO_METADATA_RE.sub(
        lambda match: bytes.fromhex(match.group(2)).decode("utf-8"),
        text
    )

    return restored_text, restored_parts

def _is_in_username(text: str, position: int) -> bool:
    i = position - 1
    found_at = False

    while i >= 0:
        if text[i] == '@':
            found_at = True
            break
        elif text[i] in ' \n':
            break
        i -= 1

    if not found_at:
        return False

    j = position
    while j < len(text) and text[j] not in ' \n':
        j += 1

    return position < j

def to_metadata(
    text: str,
    _finalize: bool = True
) -> Dict[str, Any]:
    """Convert Markdown to metadata for Rubika API"""
    parts = []
    current = text
    offset = 0
    char_offset = 0
    utf16 = _utf16_len(text)

    for match in MARKDOWN_RE.finditer(text):
        group = match.group()
        start, end = match.span()

        if group.startswith('__'):
            if _is_in_username(text, start):
                continue

        adj_start = utf16[start] - offset
        adj_char_start = start - char_offset

        for prefix, (md_type, idx) in MARKDOWN_TYPE_SEQUENCE:
            if not group.startswith(prefix):
                continue

            if md_type == "Quote":
                lines = []
                for line in group.split('\n'):
                    if line.startswith('> '):
                        lines.append(line[2:])
                    elif line.startswith('>'):
                        lines.append(line[1:])
                    else:
                        lines.append(line)
                raw_content = '\n'.join(lines)

                inner = to_metadata(raw_content, _finalize=False)
                content = inner["text"]

                if "metadata" in inner:
                    for p in inner["metadata"]["meta_data_parts"]:
                        p["from_index"] += adj_start
                        parts.append(p)

            elif md_type == "Pre":
                content = (match.group(idx) or "").strip('\n')
                lang = ""

            elif md_type == "Link":
                content = match.group(idx) or ""
                url = match.group(10) or ""

            else:
                raw_content = match.group(idx) or ""
                inner = to_metadata(raw_content, _finalize=False)
                content = inner["text"]
                if "metadata" in inner:
                    for p in inner["metadata"]["meta_data_parts"]:
                        p["from_index"] += adj_start
                        parts.append(p)

            content_len = len(content.encode("utf-16-be")) // 2
            markup_len = utf16[end] - utf16[start]
            char_markup = end - start

            if md_type == "Link" and url.startswith('u0'):
                part = {
                    "type": "MentionText",
                    "from_index": adj_start,
                    "length": content_len,
                    "mention_text_user_id": url
                }
            elif md_type == "Link":
                part = {
                    "type": "Link",
                    "from_index": adj_start,
                    "length": content_len,
                    "link_url": url
                }
            elif md_type == "Pre":
                part = {
                    "type": "Pre",
                    "from_index": adj_start,
                    "length": content_len,
                    "language": lang
                }
            elif md_type == "Quote":
                part = {
                    "type": "Quote",
                    "from_index": adj_start,
                    "length": content_len
                }
            else:
                part = {
                    "type": md_type,
                    "from_index": adj_start,
                    "length": content_len
                }

            if content_len > 0:
                parts.append(part)

            current = current[:adj_char_start] + content + current[end - char_offset:]
            offset += markup_len - content_len
            char_offset += char_markup - len(content)
            break

    if _finalize:
        current, parts = _restore_no_metadata(current, parts)

    result = {"text": current}
    if parts:
        result["metadata"] = {"meta_data_parts": parts}

    return result
