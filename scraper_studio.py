#!/usr/bin/env python3
"""
Python Web Scraping Studio — CLI
استوديو استخراج الويب ببايثون — أداة سطر أوامر
Programmer Mortada / المبرمج مرتضى
Stdlib only. Real CSS-selector subset engine over html.parser DOM.
Ethics: respect robots.txt, Terms of Service, and rate limits.

Robots behaviour (exact): for --url, robots.txt is always checked unless
--ignore-robots is given (which prints a warning and skips the check).
--robots-check is the explicit form of the same check. If robots.txt
disallows the URL, fetching is refused (exit 2). If robots.txt cannot be
read, a loud warning is printed; fetching then proceeds only when
--robots-check was NOT given explicitly, and is refused when it was.
A valid Crawl-delay raises the effective delay to max(--delay, crawl-delay).
Only http/https URLs are fetched; responses are capped at 10 MB.
"""
import argparse, csv, html as html_mod, io, json, re, sys, time
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote
from urllib.request import Request, urlopen

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
MAX_BYTES = 10 * 1024 * 1024
USER_AGENT = "PythonWebScrapingStudio/1.0 (Programmer Mortada; respectful scraping)"
UA_TOKEN = "PythonWebScrapingStudio"


class Node:
    """Element node. children is an ordered list of Node and str (text),
    so mixed content keeps its real document order."""
    __slots__ = ("tag", "attrs", "children", "parent", "index")

    def __init__(self, tag, attrs, parent=None):
        self.tag = tag.lower() if tag else "#document"
        self.attrs = dict(attrs)
        self.children = []
        self.parent = parent
        self.index = -1

    def element_children(self):
        return [c for c in self.children if isinstance(c, Node)]

    def text(self):
        # Iterative (deep nesting safe), document order preserved.
        chunks = []
        stack = list(reversed(self.children))
        while stack:
            item = stack.pop()
            if isinstance(item, str):
                if item.strip():
                    chunks.append(item.strip())
            else:
                stack.extend(reversed(item.children))
        return re.sub(r"\s+", " ", " ".join(chunks)).strip()

    def inner_html(self):
        # Iterative; text and attribute values escaped; spaces preserved.
        out = []
        stack = [(c, False) for c in reversed(self.children)]
        while stack:
            item, closing = stack.pop()
            if closing:
                out.append(f"</{item.tag}>")
            elif isinstance(item, str):
                out.append(html_mod.escape(item, quote=False))
            else:
                attrs = "".join(
                    f' {k}="{html_mod.escape(str(v), quote=True)}"' if v is not None else f" {k}"
                    for k, v in item.attrs.items())
                out.append(f"<{item.tag}{attrs}>")
                if item.tag not in VOID:
                    stack.append((item, True))
                    stack.extend((c, False) for c in reversed(item.children))
        return "".join(out)


class DOMParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {})
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag.lower() not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, attrs, self.stack[-1]))

    def handle_endtag(self, tag):
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_html(html_text):
    p = DOMParser()
    p.feed(html_text)
    p.close()
    # Assign document-order indexes iteratively.
    counter = 0
    stack = [p.root]
    while stack:
        node = stack.pop()
        node.index = counter
        counter += 1
        stack.extend(c for c in reversed(node.children) if isinstance(c, Node))
    return p.root


def descendants(node, include_self=False):
    """Iterative pre-order traversal of element descendants."""
    stack = [node] if include_self else [c for c in reversed(node.children) if isinstance(c, Node)]
    while stack:
        cur = stack.pop()
        yield cur
        stack.extend(c for c in reversed(cur.children) if isinstance(c, Node))


# ---------- CSS selector subset ----------
# Supported: tag, *, .class, #id, tag.class, tag#id, [attr] (incl. boolean
# attrs), [attr=value] (double/single/unquoted), [attr*=v] [attr^=v]
# [attr$=v] [attr~=v] [attr|=v], descendant (space), child (>), comma
# groups (document order), :nth-of-type(n), :nth-child(n), :first-child,
# :last-child. Anything else raises a clean ValueError.
_IDENT = r"[A-Za-z_][\w-]*"
_ATTR_RE = re.compile(
    r"\[\s*(" + _IDENT + r")\s*"
    r"(?:([*^$~|]?=)\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\]]+))\s*)?\]")
_PSEUDO_RE = re.compile(r":(nth-of-type|nth-child)\(\s*(\d+)\s*\)|:(first-child|last-child)")


def _scan_split(sel, sep):
    """Split on sep outside [...] and quotes; validate brackets/quotes."""
    parts, cur, depth, quote = [], "", 0, None
    for ch in sel:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            cur += ch
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth < 0:
                raise ValueError(f"Invalid selector (unbalanced ']'): {sel!r}")
        if ch == sep and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if quote:
        raise ValueError(f"Invalid selector (unclosed quote): {sel!r}")
    if depth != 0:
        raise ValueError(f"Invalid selector (unclosed '['): {sel!r}")
    parts.append(cur)
    return parts


def parse_compound(compound, full):
    """Parse one compound selector; raise ValueError on anything unsupported."""
    rest = compound
    parsed = {"tag": None, "id": None, "classes": [], "attrs": [], "pseudos": []}
    m = re.match(r"^(\*|" + _IDENT + r")", rest)
    if m:
        parsed["tag"] = m.group(1).lower()
        rest = rest[m.end():]
    while rest:
        if rest.startswith("."):
            m = re.match(r"^\.([\w-]+)", rest)
            if not m:
                raise ValueError(f"Invalid selector: {full!r}")
            parsed["classes"].append(m.group(1))
            rest = rest[m.end():]
        elif rest.startswith("#"):
            m = re.match(r"^#([\w-]+)", rest)
            if not m:
                raise ValueError(f"Invalid selector: {full!r}")
            parsed["id"] = m.group(1)
            rest = rest[m.end():]
        elif rest.startswith("["):
            m = _ATTR_RE.match(rest)
            if not m:
                raise ValueError(f"Invalid attribute selector in: {full!r}")
            val = m.group(3) if m.group(3) is not None else (
                m.group(4) if m.group(4) is not None else m.group(5))
            parsed["attrs"].append((m.group(1).lower(), m.group(2), val))
            rest = rest[m.end():]
        elif rest.startswith(":"):
            m = _PSEUDO_RE.match(rest)
            if not m:
                raise ValueError(
                    f"Unsupported pseudo-class in selector {full!r} "
                    "(supported: :nth-of-type(n), :nth-child(n), :first-child, :last-child)")
            if m.group(1):
                n = int(m.group(2))
                if n < 1:
                    raise ValueError(f"Invalid selector (n must be >= 1): {full!r}")
                parsed["pseudos"].append((m.group(1), n))
            else:
                parsed["pseudos"].append((m.group(3), None))
            rest = rest[m.end():]
        else:
            raise ValueError(f"Invalid selector: {full!r}")
    if parsed["tag"] is None and not (parsed["id"] or parsed["classes"]
                                      or parsed["attrs"] or parsed["pseudos"]):
        raise ValueError(f"Invalid selector: {full!r}")
    return parsed


def parse_selector(selector):
    """Return list of groups; each group is [(combinator, parsed_compound)]."""
    if not selector or not selector.strip():
        raise ValueError("Empty selector")
    sel = selector.strip()
    groups = []
    for group in _scan_split(sel, ","):
        group = group.strip()
        if not group:
            raise ValueError(f"Invalid selector (empty group): {selector!r}")
        # Tokenize into compounds and combinators, bracket/quote aware.
        steps, cur, depth, quote, comb = [], "", 0, None, None
        i = 0

        def flush():
            nonlocal cur, comb
            if cur.strip():
                steps.append((comb, parse_compound(cur.strip(), selector)))
                cur = ""
                comb = " "  # default for next compound

        while i < len(group):
            ch = group[i]
            if quote:
                cur += ch
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in "\"'":
                quote = ch
                cur += ch
            elif ch == "[":
                depth += 1
                cur += ch
            elif ch == "]":
                depth -= 1
                cur += ch
            elif depth == 0 and ch in "+~":
                raise ValueError(
                    f"Unsupported combinator {ch!r} in selector {selector!r} "
                    "(supported: descendant space and child >)")
            elif depth == 0 and ch == ">":
                if not cur.strip() and (not steps or comb == ">"):
                    raise ValueError(f"Invalid selector: {selector!r}")
                flush()
                comb = ">"
            elif depth == 0 and ch.isspace():
                flush()
            else:
                cur += ch
            i += 1
        if quote or depth != 0:
            raise ValueError(f"Invalid selector: {selector!r}")
        if comb == ">" and not cur.strip():
            raise ValueError(f"Invalid selector (trailing '>'): {selector!r}")
        flush()
        if not steps:
            raise ValueError(f"Invalid selector: {selector!r}")
        steps[0] = (None, steps[0][1])
        groups.append(steps)
    return groups


def _match_compound(node, parsed):
    if node.tag == "#document":
        return False
    if parsed["tag"] and parsed["tag"] != "*" and node.tag != parsed["tag"]:
        return False
    if parsed["id"] is not None and node.attrs.get("id") != parsed["id"]:
        return False
    classes = (node.attrs.get("class") or "").split()
    for c in parsed["classes"]:
        if c not in classes:
            return False
    for attr, op, val in parsed["attrs"]:
        if attr not in node.attrs:
            return False
        if op is None:
            continue
        actual = node.attrs.get(attr) or ""
        if op == "=" and actual != val:
            return False
        elif op == "*=" and val not in actual:
            return False
        elif op == "^=" and not actual.startswith(val):
            return False
        elif op == "$=" and not actual.endswith(val):
            return False
        elif op == "~=" and val not in actual.split():
            return False
        elif op == "|=" and not (actual == val or actual.startswith(val + "-")):
            return False
    for name, n in parsed["pseudos"]:
        parent = node.parent
        if parent is None:
            return False
        siblings = parent.element_children()
        if name == "first-child":
            if not siblings or siblings[0] is not node:
                return False
        elif name == "last-child":
            if not siblings or siblings[-1] is not node:
                return False
        elif name == "nth-child":
            if siblings.index(node) + 1 != n:
                return False
        elif name == "nth-of-type":
            same = [c for c in siblings if c.tag == node.tag]
            if same.index(node) + 1 != n:
                return False
    return True


def _match_chain(node, steps, idx, boundary):
    """node must match steps[idx]; earlier steps match ancestors up to and
    including `boundary` (so '.product .title' works inside a .product row)."""
    comb, parsed = steps[idx]
    if not _match_compound(node, parsed):
        return False
    if idx == 0:
        return True
    parent = node.parent
    if comb == ">":
        if parent is None:
            return False
        return _match_chain(parent, steps, idx - 1, boundary)
    # descendant: any ancestor up to boundary inclusive
    anc = parent
    while anc is not None:
        if _match_chain(anc, steps, idx - 1, boundary):
            return True
        if anc is boundary:
            break
        anc = anc.parent
    return False


def select(root, selector):
    groups = parse_selector(selector)
    found = {}
    for steps in groups:
        last = steps[-1][1]
        for cand in descendants(root, include_self=(root.tag != "#document")):
            if cand.tag == "#document":
                continue
            if _match_compound(cand, last) and _match_chain(cand, steps, len(steps) - 1, root):
                found[id(cand)] = cand
    return sorted(found.values(), key=lambda n: n.index)


def select_one(root, selector):
    r = select(root, selector)
    return r[0] if r else None


# ---------- fields / extraction ----------
def clean_value(value, pattern):
    """Regex cleanup, same semantics as the web studio: if the pattern has a
    capture group that matched, keep group 1; otherwise remove all matches."""
    if not pattern:
        return value
    rx = re.compile(pattern)
    m = rx.search(value)
    if m and m.groups() and m.group(1) is not None:
        return m.group(1)
    return rx.sub("", value)


def parse_field(spec):
    """Legacy --field name=selector[:attr]. The attr suffix is taken only
    when the text after the last ':' is a valid attribute name and is not a
    supported pseudo-class; for anything ambiguous use --fields-json."""
    if "=" not in spec:
        raise ValueError(f"Field must be name=selector[:attr], got: {spec!r}")
    name, rest = spec.split("=", 1)
    name, rest = name.strip(), rest.strip()
    attr, ftype = "", "text"
    m = re.search(r":([A-Za-z_][\w-]*)$", rest)
    pseudo_names = {"first-child", "last-child", "hover", "focus", "active",
                    "visited", "link", "target", "checked", "disabled",
                    "enabled", "required", "optional", "read-only",
                    "read-write", "placeholder-shown", "default", "valid",
                    "invalid", "in-range", "out-of-range", "first", "last",
                    "even", "odd", "empty", "root", "scope", "defined",
                    "focus-within", "focus-visible", "only-child",
                    "only-of-type", "first-of-type", "last-of-type"}
    if m and m.group(1) not in pseudo_names:
        # Only treat as attr if the selector part still parses without it
        # or the suffix is not part of a pseudo-class construct.
        attr, ftype = m.group(1), "attr"
        rest = rest[:m.start()]
    if not name:
        raise ValueError(f"Field name is empty: {spec!r}")
    if not rest:
        raise ValueError(f"Field selector is empty: {spec!r}")
    return {"name": name, "selector": rest, "type": ftype, "attr": attr, "regex": ""}


def normalize_fields(raw):
    if not isinstance(raw, list) or not raw:
        raise ValueError("Fields must be a non-empty JSON array")
    fields, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each field must be an object {name, selector, type, attr, regex}")
        name = item.get("name")
        selector = item.get("selector")
        ftype = item.get("type", "text")
        attr = item.get("attr", "")
        regex = item.get("regex", "")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Field name must be a non-empty string")
        name = name.strip()
        if name in seen:
            raise ValueError(f"Duplicate field name: {name!r}")
        seen.add(name)
        if not isinstance(selector, str) or not selector.strip():
            raise ValueError(f"Field {name!r}: selector must be a non-empty string")
        if ftype not in ("text", "attr", "html"):
            raise ValueError(f"Field {name!r}: type must be text, attr or html")
        if not isinstance(attr, str) or not isinstance(regex, str):
            raise ValueError(f"Field {name!r}: attr and regex must be strings")
        if ftype == "attr" and not attr.strip():
            raise ValueError(f"Field {name!r}: attribute name is required for type=attr")
        if regex:
            try:
                re.compile(regex)
            except re.error as e:
                raise ValueError(f"Field {name!r}: invalid regex: {e}")
        parse_selector(selector)  # clean ValueError on invalid/unsupported
        fields.append({"name": name, "selector": selector.strip(), "type": ftype,
                       "attr": attr.strip(), "regex": regex})
    return fields


def extract(root, row_selector, fields):
    if row_selector:
        parse_selector(row_selector)
        row_nodes = select(root, row_selector)
    else:
        row_nodes = [root]
    rows = []
    for rn in row_nodes:
        row = {}
        for f in fields:
            node = select_one(rn, f["selector"])
            if node is None:
                value = ""
            elif f["type"] == "attr":
                value = node.attrs.get(f["attr"].lower(), "") or ""
            elif f["type"] == "html":
                value = node.inner_html()
            else:
                value = node.text()
            value = clean_value(value, f.get("regex", ""))
            row[f["name"]] = value.strip() if f["type"] != "html" else value
        rows.append(row)
    return rows


def dedupe_rows(rows, fields):
    seen, out = set(), []
    for r in rows:
        key = tuple(r.get(f["name"], "") for f in fields)
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def neutralize_cell(value):
    """CSV formula-injection guard: prefix ' when a cell starts with
    =, +, -, @, tab or CR."""
    v = str(value if value is not None else "")
    if v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def rows_to_csv(rows, fields):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=[f["name"] for f in fields],
                            quoting=csv.QUOTE_MINIMAL)
    writer.writeheader()
    for r in rows:
        writer.writerow({f["name"]: neutralize_cell(r.get(f["name"], "")) for f in fields})
    return "\ufeff" + buf.getvalue()  # UTF-8 BOM for Excel/Arabic


# ---------- robots.txt (same semantics as the web studio) ----------
def normalize_path(raw):
    p = (raw or "/").strip()
    parsed = urlparse(p)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        p = parsed.path or "/"
        if parsed.query:
            p += "?" + parsed.query
    if not p.startswith("/"):
        p = "/" + p
    try:
        p = unquote(p)
    except Exception:
        pass
    return p


def parse_robots(text):
    """Return {agent_token: {rules:[(type,pattern)], delay, invalid_delay}}.
    Consecutive User-agent lines form one group; a User-agent line after any
    directive (or after a blank line) starts a new group, so an empty group
    never absorbs the next group's rules. Duplicate groups for the same
    agent are merged."""
    groups = []
    cur = None
    last_was_ua = False
    blank_since = False
    for line in text.splitlines():
        clean = line.split("#", 1)[0].strip()
        if not clean:
            blank_since = True
            continue
        if ":" not in clean:
            last_was_ua = False
            continue
        key, val = clean.split(":", 1)
        key, val = key.strip().lower(), val.strip()
        if key == "user-agent":
            if cur is None or not last_was_ua or blank_since:
                cur = {"agents": [], "rules": [], "delay": None, "invalid_delay": False}
                groups.append(cur)
            cur["agents"].append(val.lower())
            last_was_ua = True
        else:
            last_was_ua = False
            if cur is not None and key in ("allow", "disallow"):
                if val:
                    cur["rules"].append((key, val))
            elif cur is not None and key == "crawl-delay":
                try:
                    d = float(val)
                    if d < 0 or d != d or d in (float("inf"), float("-inf")):
                        raise ValueError
                    cur["delay"] = d
                except ValueError:
                    cur["invalid_delay"] = True
        blank_since = False
    merged = {}
    for g in groups:
        for agent in g["agents"]:
            slot = merged.setdefault(agent, {"rules": [], "delay": None, "invalid_delay": False})
            slot["rules"].extend(g["rules"])
            if slot["delay"] is None and g["delay"] is not None:
                slot["delay"] = g["delay"]
            slot["invalid_delay"] = slot["invalid_delay"] or g["invalid_delay"]
    return merged


def _robots_match(pattern, path):
    anchored = pattern.endswith("$")
    core = pattern[:-1] if anchored else pattern
    try:
        core = unquote(core)
    except Exception:
        pass
    rx = "^" + ".*".join(re.escape(s) for s in core.split("*")) + ("$" if anchored else "")
    return re.match(rx, path) is not None


def robots_verdict(robots_text, path, user_agent=UA_TOKEN):
    """Longest matching rule wins; Allow wins ties. UA matching: a group
    token contained in the UA string (case-insensitive), longest token
    wins, '*' is the fallback."""
    merged = parse_robots(robots_text)
    ua = (user_agent or "*").lower()
    candidates = [tok for tok in merged if tok != "*" and tok and tok in ua]
    token = max(candidates, key=len) if candidates else ("*" if "*" in merged else None)
    if token is None:
        return {"allowed": True, "rule": None, "delay": None, "invalid_delay": False, "agent": None}
    group = merged[token]
    p = normalize_path(path)
    best = None
    for rtype, pattern in group["rules"]:
        if _robots_match(pattern, p):
            if (best is None or len(pattern) > len(best[1])
                    or (len(pattern) == len(best[1]) and rtype == "allow")):
                best = (rtype, pattern)
    return {"allowed": best is None or best[0] == "allow", "rule": best,
            "delay": group["delay"], "invalid_delay": group["invalid_delay"], "agent": token}


def fetch_url(url, delay=0.0):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Only http/https URLs can be fetched, got: {url!r}")
    if delay > 0:
        time.sleep(delay)
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=30) as resp:
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Response larger than 10 MB cap; refusing")
        charset = resp.headers.get_content_charset() or "utf-8"
        return data.decode(charset, errors="replace")


def robots_check(url, user_agent=UA_TOKEN):
    """Return (verdict_dict_or_None, info). None verdict = robots unreadable."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        text = fetch_url(robots_url)
    except Exception as e:
        return None, f"Could not read {robots_url}: {e}"
    verdict = robots_verdict(text, parsed.path or "/", user_agent)
    return verdict, f"robots.txt={robots_url} agent={verdict['agent']} allowed={verdict['allowed']} crawl_delay={verdict['delay']}"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Python Web Scraping Studio CLI — Programmer Mortada / المبرمج مرتضى")
    ap.add_argument("--file", help="Local HTML file (max 10 MB)")
    ap.add_argument("--url", help="http/https URL to fetch")
    ap.add_argument("--row", default="", help="Row selector for repeating items, e.g. '.product'")
    ap.add_argument("--field", action="append", default=[],
                    help="name=selector[:attr] (repeatable, legacy form)")
    ap.add_argument("--fields-json", default="",
                    help='JSON array of {name, selector, type: text|attr|html, attr, regex}')
    ap.add_argument("--format", choices=["csv", "json"], default="json")
    ap.add_argument("--out", help="Output file (default: stdout)")
    ap.add_argument("--delay", type=float, default=1.0,
                    help="Delay seconds before fetch (rate-limit respect)")
    ap.add_argument("--dedupe", action="store_true", help="Remove duplicate rows")
    ap.add_argument("--robots-check", action="store_true",
                    help="Explicit robots.txt check (refuse if unreadable or disallowing)")
    ap.add_argument("--ignore-robots", action="store_true",
                    help="Skip robots.txt check (prints a warning)")
    args = ap.parse_args(argv)

    try:
        if bool(args.file) == bool(args.url):
            ap.error("Provide exactly one of --file or --url")
        if args.fields_json and args.field:
            raise ValueError("Use either --field or --fields-json, not both")
        if args.fields_json:
            try:
                raw_fields = json.loads(args.fields_json)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid --fields-json: {e}")
            fields = normalize_fields(raw_fields)
        elif args.field:
            fields = normalize_fields([parse_field(s) for s in args.field])
        else:
            raise ValueError("Provide --field (repeatable) or --fields-json")
        if args.row:
            parse_selector(args.row)
        if args.delay != args.delay or args.delay in (float("inf"), float("-inf")):
            raise ValueError("--delay must be a finite number")
        delay = max(0.0, args.delay)

        if args.url:
            parsed = urlparse(args.url)
            if parsed.scheme not in ("http", "https"):
                raise ValueError(f"Only http/https URLs can be fetched, got: {args.url!r}")
            if args.ignore_robots:
                print("[robots] WARNING: --ignore-robots given; robots.txt NOT checked. "
                      "Respect site terms and rate limits!", file=sys.stderr)
            else:
                verdict, info = robots_check(args.url)
                print(f"[robots] {info}", file=sys.stderr)
                if verdict is None:
                    print("[robots] WARNING: robots.txt could not be read.", file=sys.stderr)
                    if args.robots_check:
                        print("[robots] Refusing to fetch: --robots-check was given explicitly.",
                              file=sys.stderr)
                        return 2
                    print("[robots] Proceeding without robots guidance; be respectful.",
                          file=sys.stderr)
                else:
                    if verdict["invalid_delay"]:
                        print("[robots] Note: invalid/negative Crawl-delay ignored.",
                              file=sys.stderr)
                    if not verdict["allowed"]:
                        print(f"[robots] Refusing to fetch: disallowed by {verdict['rule']}. "
                              "Use --ignore-robots only if you have permission.",
                              file=sys.stderr)
                        return 2
                    if verdict["delay"] is not None and verdict["delay"] > delay:
                        print(f"[robots] Crawl-delay {verdict['delay']}s honored "
                              f"(delay raised from {delay}s).", file=sys.stderr)
                        delay = verdict["delay"]
            html_text = fetch_url(args.url, delay=delay)
        else:
            try:
                with open(args.file, "rb") as fh:
                    data = fh.read(MAX_BYTES + 1)
            except OSError as e:
                raise ValueError(f"Cannot read file {args.file!r}: {e.strerror or e}")
            if len(data) > MAX_BYTES:
                raise ValueError("File larger than 10 MB cap; refusing")
            html_text = data.decode("utf-8", errors="replace")

        root = parse_html(html_text)
        rows = extract(root, args.row, fields)
        if args.dedupe:
            rows = dedupe_rows(rows, fields)

        if args.format == "json":
            output = json.dumps(rows, ensure_ascii=False, indent=2)
        else:
            output = rows_to_csv(rows, fields)

        if args.out:
            try:
                with open(args.out, "w", encoding="utf-8", newline="") as fh:
                    fh.write(output)
            except OSError as e:
                raise ValueError(f"Cannot write output {args.out!r}: {e.strerror or e}")
            print(f"Wrote {len(rows)} row(s) to {args.out}", file=sys.stderr)
        else:
            sys.stdout.write(output if output.endswith("\n") else output + "\n")
        return 0
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # network errors etc.: clean message, no traceback
        print(f"Error: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
