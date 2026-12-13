"""Strict allowlist HTML sanitizer for untrusted Azure DevOps rich-text fields."""
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

ALLOWED_TAGS = {
    'a', 'b', 'blockquote', 'br', 'code', 'div', 'em', 'h1', 'h2', 'h3',
    'h4', 'h5', 'h6', 'hr', 'i', 'img', 'li', 'ol', 'p', 'pre', 's', 'span',
    'strong', 'table', 'tbody', 'td', 'th', 'thead', 'tr', 'u', 'ul',
}
VOID_TAGS = {'br', 'hr', 'img'}
SKIP_CONTENT_TAGS = {'script', 'style', 'iframe', 'object', 'embed', 'svg', 'math', 'noscript'}
SAFE_SCHEMES = {'http', 'https'}


def _safe_url(value: str) -> str | None:
    candidate = value.strip()
    if not candidate:
        return None
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return None
    if parsed.scheme.lower() in SAFE_SCHEMES and parsed.netloc:
        return candidate
    return None


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in SKIP_CONTENT_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth or tag not in ALLOWED_TAGS:
            return
        safe_attrs: list[str] = []
        attr_map = {k.lower(): (v or '') for k, v in attrs}
        if tag == 'a':
            href = _safe_url(attr_map.get('href', ''))
            if href:
                safe_attrs.append(f'href="{escape(href, quote=True)}"')
                safe_attrs.append('target="_blank"')
                safe_attrs.append('rel="noopener noreferrer"')
        elif tag == 'img':
            src = _safe_url(attr_map.get('src', ''))
            if not src:
                return
            safe_attrs.append(f'src="{escape(src, quote=True)}"')
            if attr_map.get('alt'):
                safe_attrs.append(f'alt="{escape(attr_map["alt"][:200], quote=True)}"')
        if attr_map.get('title') and tag != 'img':
            safe_attrs.append(f'title="{escape(attr_map["title"][:200], quote=True)}"')
        joined = (' ' + ' '.join(safe_attrs)) if safe_attrs else ''
        self.parts.append(f'<{tag}{joined}>')

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in SKIP_CONTENT_TAGS:
            if self.skip_depth > 0:
                self.skip_depth -= 1
            return
        if self.skip_depth or tag not in ALLOWED_TAGS or tag in VOID_TAGS:
            return
        self.parts.append(f'</{tag}>')

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(escape(data, quote=False))


def sanitize_html(raw: str | None) -> str:
    """Strip unsafe tags, event handlers, and non-HTTP(S) URLs from HTML."""
    if not raw:
        return ''
    parser = _Sanitizer()
    parser.feed(raw)
    parser.close()
    return ''.join(parser.parts)
