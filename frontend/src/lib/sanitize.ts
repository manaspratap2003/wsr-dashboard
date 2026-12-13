const ALLOWED_TAGS = new Set([
  "A", "B", "BLOCKQUOTE", "BR", "CODE", "DIV", "EM", "H1", "H2", "H3",
  "H4", "H5", "H6", "HR", "I", "IMG", "LI", "OL", "P", "PRE", "S", "SPAN",
  "STRONG", "TABLE", "TBODY", "TD", "TH", "THEAD", "TR", "U", "UL",
]);

const VOID_TAGS = new Set(["BR", "HR", "IMG"]);

function safeUrl(raw: string | null): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw.trim(), window.location.origin);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.href;
    }
  } catch {
    return null;
  }
  return null;
}

function sanitizeNode(node: Node, doc: Document): Node | null {
  if (node.nodeType === Node.TEXT_NODE) {
    return doc.createTextNode(node.textContent || "");
  }
  if (node.nodeType !== Node.ELEMENT_NODE) {
    return null;
  }
  const el = node as Element;
  const tag = el.tagName.toUpperCase();
  if (tag === "SCRIPT" || tag === "STYLE" || tag === "IFRAME" || tag === "OBJECT" || tag === "EMBED" || tag === "SVG") {
    return null;
  }
  if (!ALLOWED_TAGS.has(tag)) {
    const fragment = doc.createDocumentFragment();
    for (const child of Array.from(el.childNodes)) {
      const clean = sanitizeNode(child, doc);
      if (clean) fragment.appendChild(clean);
    }
    return fragment;
  }

  if (tag === "IMG") {
    const src = safeUrl(el.getAttribute("src"));
    if (!src) return null;
    const cleanImg = doc.createElement("img");
    cleanImg.setAttribute("src", src);
    const alt = el.getAttribute("alt");
    if (alt) cleanImg.setAttribute("alt", alt.slice(0, 200));
    return cleanImg;
  }

  const cleanEl = doc.createElement(tag.toLowerCase());
  if (tag === "A") {
    const href = safeUrl(el.getAttribute("href"));
    if (href) {
      cleanEl.setAttribute("href", href);
      cleanEl.setAttribute("target", "_blank");
      cleanEl.setAttribute("rel", "noopener noreferrer");
    }
  }
  const title = el.getAttribute("title");
  if (title) cleanEl.setAttribute("title", title.slice(0, 200));

  if (!VOID_TAGS.has(tag)) {
    for (const child of Array.from(el.childNodes)) {
      const clean = sanitizeNode(child, doc);
      if (clean) cleanEl.appendChild(clean);
    }
  }
  return cleanEl;
}

export function sanitizeHtml(raw: string | null | undefined): string {
  if (!raw) return "";
  const parser = new DOMParser();
  const parsed = parser.parseFromString(raw, "text/html");
  const container = document.createElement("div");
  for (const child of Array.from(parsed.body.childNodes)) {
    const clean = sanitizeNode(child, document);
    if (clean) container.appendChild(clean);
  }
  return container.innerHTML;
}
