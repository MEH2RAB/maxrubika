import re
from html.parser import HTMLParser
from typing import Dict, List, Any, Optional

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

def _extract_nomd(text: str):
    placeholders: Dict[str, str] = {}
    used_chars = set(text)

    def marker_generator(start: int, end: int):
        for codepoint in range(start, end + 1):
            char = chr(codepoint)
            if char not in used_chars:
                yield char

    bmp_candidates = marker_generator(0xE000, 0xF8FF)
    supplementary_candidates = iter(
        char for start, end in ((0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))
        for char in marker_generator(start, end)
    )

    def get_marker(supplementary: bool) -> str:
        candidates = supplementary_candidates if supplementary else bmp_candidates
        try:
            return next(candidates)
        except StopIteration:
            raise ValueError("Insufficient unique NOMD placeholder characters.")

    def create_placeholder(content: str) -> str:
        if not content:
            return ''
        masked = []
        for char in content:
            if char in '\r\n':
                masked.append(char)
                continue
            supplementary = ord(char) > 0xFFFF
            masked.append(get_marker(supplementary))
        key = ''.join(masked)
        placeholders[key] = content
        return key

    result, content = [], []
    depth = start = i = 0
    text_length = len(text)

    while i < text_length:
        if text[i:i + 6].lower() == '<nomd>':
            if depth == 0:
                start = i
                content = []
            depth += 1
            i += 6
            continue
        if depth > 0 and text[i:i + 7].lower() == '</nomd>':
            depth -= 1
            i += 7
            if depth == 0:
                result.append(create_placeholder(''.join(content)))
            continue
        char = text[i]
        if depth > 0:
            content.append(char)
        else:
            result.append(char)
        i += 1

    if depth > 0:
        result.append(text[start:])

    return ''.join(result), placeholders

def _restore_nomd(text: str, placeholders: Dict[str, str]) -> str:
    for key, value in placeholders.items():
        text = text.replace(key, value)
    return text

def _utf16_len(text: str) -> List[int]:
    lens = [0]
    total = 0
    for ch in text:
        total += 2 if ord(ch) > 0xFFFF else 1
        lens.append(total)
    return lens

def _utf16_length(text: str) -> int:
    return sum(2 if ord(char) > 0xFFFF else 1 for char in text)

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


def to_metadata(text: str) -> Dict[str, Any]:
    if not isinstance(text, str):
        raise TypeError('text must be a string')

    processed_text, nomd_placeholders = _extract_nomd(text)

    parts = []
    current = processed_text
    offset = char_offset = 0
    utf16 = _utf16_len(processed_text)

    for match in MARKDOWN_RE.finditer(processed_text):
        group = match.group()
        start, end = match.span()

        if group.startswith('__') and _is_in_username(processed_text, start):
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
                inner = to_metadata(raw_content)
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
                inner = to_metadata(raw_content)
                content = inner["text"]
                if "metadata" in inner:
                    for p in inner["metadata"]["meta_data_parts"]:
                        p["from_index"] += adj_start
                        parts.append(p)

            content_len = _utf16_length(content)
            markup_len = utf16[end] - utf16[start]
            char_markup = end - start

            if md_type == "Link" and (url.startswith('u0') or url.startswith('b0')):
                mention_type = "User" if url.startswith('u0') else "Bot"
                part = {
                    "type": "MentionText",
                    "from_index": adj_start,
                    "length": content_len,
                    "mention_text_object_guid": url,
                    "mention_text_object_type": mention_type,
                }
            elif md_type == "Link":
                part = {
                    "type": "Link",
                    "from_index": adj_start,
                    "length": content_len,
                    "link": {
                        "type": "hyperlink",
                        "hyperlink_data": {"url": url},
                    },
                }
            elif md_type == "Pre":
                part = {
                    "type": "Pre",
                    "from_index": adj_start,
                    "length": content_len,
                    "language": lang,
                }
            elif md_type == "Quote":
                part = {
                    "type": "Quote",
                    "from_index": adj_start,
                    "length": content_len,
                }
            else:
                part = {
                    "type": md_type,
                    "from_index": adj_start,
                    "length": content_len,
                }

            if content_len > 0:
                parts.append(part)

            current = current[:adj_char_start] + content + current[end - char_offset:]
            offset += markup_len - content_len
            char_offset += char_markup - len(content)
            break

    result_text = _restore_nomd(current, nomd_placeholders)
    result = {"text": result_text}
    if parts:
        result["metadata"] = {"meta_data_parts": parts}
    return result

HTML_TAG_MAP = {
    'b': 'Bold', 'strong': 'Bold',
    'i': 'Italic', 'em': 'Italic',
    'u': 'Underline', 'ins': 'Underline',
    's': 'Strike', 'del': 'Strike', 'strike': 'Strike',
    'code': 'Mono', 'pre': 'Pre',
    'blockquote': 'Quote',
    'tg-spoiler': 'Spoiler', 'span': 'Spoiler',
    'a': 'Link',
}

VOID_TAGS = {
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img',
    'input', 'link', 'meta', 'param', 'source', 'track', 'wbr',
}

class _HTMLToMetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text_parts: List[str] = []
        self.meta_parts: List[Dict[str, Any]] = []
        self.stack: List[Dict[str, Any]] = []
        self.current_utf16 = 0

    def _append_text(self, text: str):
        if not text:
            return
        self.text_parts.append(text)
        self.current_utf16 += _utf16_length(text)

    def _find_pre_frame(self) -> Optional[Dict[str, Any]]:
        for frame in reversed(self.stack):
            if frame['tag'] == 'pre':
                return frame
        return None

    def _get_tag_type(self, tag: str, attrs: Dict[str, Any]):
        if tag == 'span':
            classes = (attrs.get('class') or '').split()
            if 'tg-spoiler' not in classes:
                return None
            return 'Spoiler'
        return HTML_TAG_MAP.get(tag)

    def _close_frame(self, frame: Dict[str, Any]):
        typ = frame['type']
        if typ is None:
            return
        end_utf16 = self.current_utf16
        length = end_utf16 - frame['start']
        if length <= 0:
            return
        part: Dict[str, Any] = {
            'type': typ,
            'from_index': frame['start'],
            'length': length,
        }
        if typ == 'Link':
            href = frame['attrs'].get('href', '')
            if href.startswith('u0') or href.startswith('b0'):
                mention_type = 'User' if href.startswith('u0') else 'Bot'
                part['type'] = 'MentionText'
                part['mention_text_object_guid'] = href
                part['mention_text_object_type'] = mention_type
            else:
                part['type'] = 'Link'
                part['link'] = {
                    'type': 'hyperlink',
                    'hyperlink_data': {'url': href},
                }
        elif typ == 'Pre':
            part['language'] = frame.get('language', '')
        self.meta_parts.append(part)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs_dict = dict(attrs)
        if tag == 'br':
            self._append_text('\n')
            return
        pre_frame = self._find_pre_frame() if tag == 'code' else None
        if pre_frame is not None:
            cls = attrs_dict.get('class', '') or ''
            for item in cls.split():
                if item.startswith('language-'):
                    pre_frame['language'] = item[len('language-'):]
                    break
        if tag == 'code' and pre_frame is not None:
            typ = None
        else:
            typ = self._get_tag_type(tag, attrs_dict)
        frame = {
            'tag': tag,
            'type': typ,
            'start': self.current_utf16,
            'attrs': attrs_dict,
            'language': '',
        }
        if tag not in VOID_TAGS:
            self.stack.append(frame)

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if tag == 'br':
            self._append_text('\n')
            return
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]['tag'] == tag:
                frames = self.stack[i:]
                del self.stack[i:]
                for frame in reversed(frames):
                    self._close_frame(frame)
                return

    def handle_data(self, data):
        self._append_text(data)

    def close(self):
        super().close()
        while self.stack:
            frame = self.stack.pop()
            self._close_frame(frame)

def html_to_metadata(html: str) -> Dict[str, Any]:
    if not isinstance(html, str):
        raise TypeError('html must be a string')
    parser = _HTMLToMetadataParser()
    parser.feed(html)
    parser.close()
    text = ''.join(parser.text_parts)
    result: Dict[str, Any] = {'text': text}
    if parser.meta_parts:
        parser.meta_parts.sort(key=lambda part: (part['from_index'], -part['length']))
        result['metadata'] = {'meta_data_parts': parser.meta_parts}
    return result