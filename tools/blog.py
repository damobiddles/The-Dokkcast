"""Blog support for tools/build.py: Markdown posts in content/blog/*.md -> post data, HTML bodies, cards and an RSS feed.

Dependency-free on purpose (the Netlify build only needs Python). Supported Markdown: headings, paragraphs, bullet and
numbered lists, blockquotes, fenced code, horizontal rules, images, app screenshot rows ([[screens path "alt" ...]]), links, **bold**, *italic*, `code`.
"""
import datetime, email.utils, html, math, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "blog"
esc = html.escape


# ---------------------------------------------------------------- markdown
def _safe_url(u):
    u = u.strip()
    return u if not re.match(r"(?i)^(javascript|data|vbscript):", u) else "#"


def _jpeg_size(path):
    """(width, height) of a local JPEG, read from its SOF header so the build needs no Pillow; None if unreadable."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    i = 2
    while i + 9 < len(data) and data[i] == 0xFF:
        marker, length = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return None


def _img_size(url):
    """ width/height attributes for a local JPEG in the post body, so the page doesn't shift as images load."""
    size = _jpeg_size(ROOT / url) if re.match(r"(?i)^[\w./-]+\.jpe?g$", url) else None
    return f' width="{size[0]}" height="{size[1]}"' if size else ""


def _inline(s):
    s = html.escape(s, quote=False)
    codes = []
    s = re.sub(r"`([^`]+)`", lambda m: (codes.append(m.group(1)) or f"\x00{len(codes) - 1}\x00"), s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
               lambda m: f'<img src="{esc(_safe_url(m.group(2)), True)}" alt="{esc(m.group(1), True)}"{_img_size(m.group(2))} loading="lazy">', s)

    def link(m):
        url = _safe_url(m.group(2))
        ext = ' rel="noopener"' if re.match(r"(?i)^https?://", url) else ""
        return f'<a href="{esc(url, True)}"{ext}>{m.group(1)}</a>'
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", s)   # already escaped above


def screens_html(shots):
    """A row of app screenshots (phone-shaped store images, 230x499). Used by `[[screens path "alt" ...]]` in posts and on pages."""
    return ('<figure class="app-screens">' + "".join(
        f'<img src="{esc(src, True)}" alt="{esc(alt, True)}" width="230" height="499" loading="lazy" decoding="async">' for src, alt in shots)
        + '</figure>')


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", text).lower()).strip("-")


def md_to_html(text):
    lines, out, i = text.replace("\r\n", "\n").split("\n"), [], 0
    block_start = re.compile(r"^(#{1,6}\s|>|```|\[\[(?:youtube|video|spotify|screens) |\s*[-*+]\s+|\s*\d+[.)]\s+|(-{3,}|\*{3,})\s*$)")
    video = re.compile(r'^\[\[youtube\s+([\w-]{11})(?:\s+"([^"]*)")?\]\]\s*$')
    spotify = re.compile(r'^\[\[spotify\s+([A-Za-z0-9]{22})(?:\s+"([^"]*)")?\]\]\s*$')
    local_video = re.compile(r'^\[\[video\s+([\w./-]+\.mp4)(?:\s+poster=([\w./-]+\.(?:jpg|jpeg|png|webp)))?(?:\s+ratio=(\d+):(\d+))?(?:\s+"([^"]*)")?\]\]\s*$')
    screens = re.compile(r'^\[\[screens((?:\s+[\w./-]+\.(?:webp|jpg|jpeg|png)\s+"[^"]*")+)\]\]\s*$')
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf), quote=False) + "</code></pre>")
        elif local_video.match(line) and ".." not in line:
            src, poster, rw, rh, title = local_video.match(line).groups()
            rw, rh = rw or "9", rh or "16"                       # default: a vertical (9:16) clip
            shape = "video-wide" if int(rw) >= int(rh) else "video-tall"
            out.append(f'<figure class="video-file {shape}"><video controls preload="metadata" playsinline'
                       + (f' poster="{esc(poster, True)}"' if poster else "") + f' aria-label="{esc(title or "Video", True)}" style="aspect-ratio:{rw}/{rh}">'
                       f'<source src="{esc(src, True)}" type="video/mp4"><p>Your browser cannot play this video. <a href="{esc(src, True)}">Download it</a>.</p></video></figure>')
            i += 1
        elif screens.match(line) and ".." not in line:
            out.append(screens_html(re.findall(r'([\w./-]+\.(?:webp|jpg|jpeg|png))\s+"([^"]*)"', screens.match(line).group(1))))
            i += 1
        elif spotify.match(line):
            sid, title = spotify.match(line).groups()
            out.append('<div class="spotify"><iframe src="https://open.spotify.com/embed/episode/' + sid + '" title="' + esc(title or "Spotify episode", True)
                       + '" loading="lazy" allow="encrypted-media; fullscreen; picture-in-picture" style="border:0;width:100%;height:232px;border-radius:12px"></iframe></div>')
            i += 1
        elif video.match(line):
            vid, title = video.match(line).groups()
            out.append('<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/' + vid + '" title="' + esc(title or "Video", True)
                       + '" loading="lazy" referrerpolicy="strict-origin-when-cross-origin" allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; web-share" allowfullscreen></iframe></div>')
            i += 1
        elif re.match(r"^#{1,6}\s", line):
            m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
            level = min(max(len(m.group(1)), 2), 4)      # the post title is the h1, so body headings start at h2
            inner = _inline(m.group(2))
            out.append(f'<h{level} id="{_slug(inner)}">{inner}</h{level}>')
            i += 1
        elif re.match(r"^(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>"); i += 1
        elif line.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i][1:].strip()); i += 1
            out.append("<blockquote>" + md_to_html("\n".join(buf)) + "</blockquote>")
        elif re.match(r"^\s*[-*+]\s+", line) or re.match(r"^\s*\d+[.)]\s+", line):
            ordered = bool(re.match(r"^\s*\d+[.)]\s+", line))
            pat = r"^\s*\d+[.)]\s+" if ordered else r"^\s*[-*+]\s+"
            items = []
            while i < len(lines) and (re.match(pat, lines[i]) or (items and lines[i].startswith("  ") and lines[i].strip())):
                if re.match(pat, lines[i]):
                    items.append(re.sub(pat, "", lines[i]))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not (buf and block_start.match(lines[i])):
                buf.append(lines[i].rstrip("\n")); i += 1
            joined = " ".join(b.strip() for b in buf)
            if re.fullmatch(r"!\[[^\]]*\]\([^)\s]+\)", joined):
                out.append("<figure>" + _inline(joined) + "</figure>")
            else:
                out.append("<p>" + _inline(joined) + "</p>")
    return "\n".join(out)


# ------------------------------------------------------------------- posts
# `brand:` in a post's front matter picks its look. dokkcast (the default) is the navy show branding; udokk is the
# light Udokk variant (same gradient and type, on a pale paper ground) for posts that lead with the Udokk platform.
BRANDS = ("dokkcast", "udokk")
UDOKK_PILL = '<span class="brand-pill"><img src="assets/img/udokk-logo.svg" alt="" width="18" height="20">Udokk</span>'

def _front_matter(raw):
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?", raw, re.S)
    if not m:
        raise ValueError("missing front matter (--- ... ---)")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, raw[m.end():]


def _post_time(meta, name):
    """Optional front matter `time: HH:MM` (UK time). Orders posts that share a date: later time shows first; no time counts as 00:00."""
    t = meta.get("time", "").strip()
    if not t:
        return "00:00"
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t):
        raise SystemExit(f"{name}: time must be HH:MM (got '{t}')")
    return t


def load_posts(today=None):
    """Published posts, newest first. Drafts and posts dated in the future are skipped (they appear once their date arrives)."""
    today = today or datetime.date.today()
    posts = []
    for f in sorted(CONTENT.glob("*.md")) if CONTENT.exists() else []:
        try:
            meta, body = _front_matter(f.read_text(encoding="utf-8"))
            date = datetime.date.fromisoformat(meta["date"])
            title = meta["title"]
        except (KeyError, ValueError) as e:
            raise SystemExit(f"{f.name}: {e}. A post needs front matter with at least title and date (YYYY-MM-DD).")
        # DOKKCAST_SHOW_DRAFTS=1 builds drafts too, for local previews only (never set it on Netlify)
        if (meta.get("draft", "").lower() in ("true", "yes", "1") and not os.environ.get("DOKKCAST_SHOW_DRAFTS")) or date > today:
            continue
        brand = meta.get("brand", "dokkcast").lower()
        if brand not in BRANDS:
            raise SystemExit(f"{f.name}: brand must be one of {', '.join(BRANDS)} (got '{brand}')")
        slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", f.stem)
        body_html = md_to_html(body)
        words = len(re.sub(r"<[^>]+>", " ", body_html).split())
        first_p = re.search(r"<p>(.*?)</p>", body_html, re.S)
        excerpt = meta.get("description") or (re.sub(r"<[^>]+>", "", first_p.group(1))[:170] if first_p else "")
        posts.append({
            "slug": slug, "url": f"blog/{slug}.html", "title": title, "date": date,
            "date_str": f"{date.day} {date.strftime('%B %Y')}", "author": meta.get("author", "The Dokkcast"),
            "description": excerpt, "tags": [t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
            "image": meta.get("image", ""), "image_alt": meta.get("image_alt", ""), "seo_title": meta.get("seo_title", ""),
            "time": _post_time(meta, f.name),
            "body_html": body_html, "brand": brand, "minutes": max(1, math.ceil(words / 200)),
        })
    return sorted(posts, key=lambda p: (p["date"], p["time"], p["slug"]), reverse=True)


def meta_line(p):
    return f'{esc(p["date_str"])} &middot; {p["minutes"]} min read'


def tags_html(p):
    return ('<ul class="tags">' + "".join(f"<li>{esc(t)}</li>" for t in p["tags"]) + "</ul>") if p["tags"] else ""


def card_html(p, heading="h2"):
    img = (f'<img src="{esc(p["image"], True)}" alt="" width="800" height="450" loading="lazy">' if p["image"]
           else '<span class="post-card-ph"><img src="assets/img/udokk-logo.svg" alt="" width="64" height="71"></span>')
    udokk = p["brand"] == "udokk"
    return (f'<article class="post-card{" udokk" if udokk else ""}"><a class="post-card-img" href="{esc(p["url"], True)}" tabindex="-1" aria-hidden="true">{img}</a>'
            f'<div class="post-card-body">{UDOKK_PILL if udokk else ""}<div class="meta">{meta_line(p)}</div>'
            f'<{heading} class="post-card-title"><a href="{esc(p["url"], True)}">{esc(p["title"])}</a></{heading}>'
            f'<p>{esc(p["description"])}</p>{tags_html(p)}</div></article>')


def post_nav_html(posts, i):
    """Links to the newer and older post."""
    newer = posts[i - 1] if i > 0 else None
    older = posts[i + 1] if i + 1 < len(posts) else None
    if not (newer or older):
        return ""
    a = lambda p, label, rel: f'<a href="{esc(p["url"], True)}" rel="{rel}"><span>{label}</span>{esc(p["title"])}</a>'
    return ('<nav class="post-nav" aria-label="More posts">'
            + (a(newer, "&larr; Newer", "prev") if newer else "<span></span>")
            + (a(older, "Older &rarr;", "next") if older else "<span></span>") + "</nav>")


def _published(p):
    """When a post goes out, as an aware datetime: its `time:` in UK time, or 09:00 UK when it has none."""
    hh, mm = (int(x) for x in (p["time"] if p["time"] != "00:00" else "09:00").split(":"))
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("Europe/London")
    except Exception:  # no tz database on the build machine: UTC is at most an hour out
        tz = datetime.timezone.utc
    return datetime.datetime.combine(p["date"], datetime.time(hh, mm), tz)


def feed_xml(site, posts):
    base = site["site_url"].rstrip("/")
    items = "".join(
        f"<item><title>{esc(p['title'])}</title><link>{base}/{p['url']}</link><guid isPermaLink=\"true\">{base}/{p['url']}</guid>"
        f"<pubDate>{email.utils.format_datetime(_published(p))}</pubDate>"
        f"<description>{esc(p['description'])}</description></item>" for p in posts)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>{esc(site['show_name'])} blog</title><link>{base}/blog/</link>"
            f"<description>Articles and show notes from {esc(site['show_name'])}.</description><language>en-gb</language>"
            f'<atom:link href="{base}/blog/feed.xml" rel="self" type="application/rss+xml"/>{items}</channel></rss>\n')
