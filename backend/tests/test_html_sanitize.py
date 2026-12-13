"""Tests for HTML sanitization on untrusted Azure DevOps rich-text fields."""
from app.services.html_sanitize import sanitize_html


def test_sanitize_html_strips_scripts_event_handlers_and_unsafe_urls():
    dirty = (
        '<p onclick="alert(1)">Hello <strong>world</strong></p>'
        '<script>fetch("/steal")</script>'
        '<iframe src="https://evil.example"></iframe>'
        '<a href="javascript:alert(2)" title="bad">Bad link</a>'
        '<a href="https://dev.azure.com/org/proj/_workitems/edit/42">Safe link</a>'
        '<img src="data:text/html,<script>1</script>" onerror="alert(3)">'
        '<img src="https://example.com/ok.png" alt="Screenshot" onerror="alert(4)">'
    )
    cleaned = sanitize_html(dirty)
    assert "<script" not in cleaned
    assert "<iframe" not in cleaned
    assert "onclick" not in cleaned
    assert "onerror" not in cleaned
    assert "javascript:" not in cleaned
    assert "data:text/html" not in cleaned
    assert "<p>Hello <strong>world</strong></p>" in cleaned
    assert 'href="https://dev.azure.com/org/proj/_workitems/edit/42"' in cleaned
    assert 'rel="noopener noreferrer"' in cleaned
    assert 'src="https://example.com/ok.png"' in cleaned
