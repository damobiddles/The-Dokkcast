#!/usr/bin/env python3
"""Builds the static site: pages/*.html + partials/ + data/*.json -> *.html in the repo root.

    python3 tools/build.py

Edit content in pages/, data/site.json and data/episodes.json, never the generated
root .html files. The generated files are committed so any static host can serve the repo as-is.
"""
import datetime, email.utils, functools, glob, html, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import blog

ROOT = Path(__file__).resolve().parent.parent
NAV = [("index.html", "Home"), ("episodes.html", "Episodes"), ("blog/", "Blog"), ("udokk.html", "Udokk"), ("about.html", "About"),
       ("dr-nara-daubeney.html", "Dr Nara Daubeney"), ("partners.html", "Sponsors &amp; Partners"),
       ("guests.html", "Guests")]
EXTRA_PAGES = [("media-kit.html", "Media kit")]  # linked from the footer and sitemap, not the header
NAV_PARENT = {"media-kit.html": "partners.html"}  # which header item stays highlighted
DEFAULT_OG_ALT = "The Dokkcast, an evidence-led health podcast hosted by Dr Nara Daubeney, with two people in conversation in the studio"
EMBED_HOSTS = ("https://embed.acast.com/", "https://shows.acast.com/", "https://sphinx.acast.com/")
esc = html.escape


UDOKK_SCREENS = [   # store screenshots shown on the Udokk page, from assets/img/udokk-app/ (alt text included)
    ("trust", "Udokk app screen: health and wellness videos you can trust, from verified doctors and experts"),
    ("learn", "Udokk app screen for learners: learn from verified experts with bite-sized, science-backed lessons, showing a cardiac imaging video by a verified cardiologist"),
    ("unlock-premium", "Udokk app screen for learners: unlock premium knowledge by subscribing to the experts you trust, with monthly, annual and Founder Supporter options"),
    ("teach", "Udokk app screen for creators: teach what you know by uploading videos and building your channel"),
    ("earn", "Udokk app screen for creators: turn your expertise into income by setting your own subscription prices, paid securely via Stripe"),
]


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def link(url, label):
    return f'<a href="{esc(url, True)}" rel="noopener">{esc(label)}</a>'


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _text(html_text, limit=320):
    t = re.sub(r"<[^>]+>", " ", html.unescape(html_text or ""))
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s+([.,;:!?])", r"\1", t)
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + "\u2026"


def parse_feed(xml_text, feed_url=""):
    """Podcast RSS -> episode dicts in the same shape as data/episodes.json."""
    chan = ET.fromstring(xml_text).find("channel")
    m = re.search(r"/([0-9a-f]{24})/?$", feed_url)
    show_hint = m.group(1) if m else ""
    eps = []
    for item in chan.findall("item"):
        f = {}
        for c in item:
            k = _local(c.tag)
            if k == "image":
                f.setdefault("image", c.get("href"))
            elif k not in f:
                f[k] = (c.text or "").strip()
        if not f.get("title"):
            continue
        guid = f.get("guid", "")
        show_id = f.get("showId") or show_hint
        ep_id = f.get("episodeId") or (guid if re.fullmatch(r"[0-9a-f]{24}", guid) else "")
        e = {"title": _text(f["title"], 200), "summary": _text(f.get("summary") or f.get("description"))}
        try:
            e["date"] = email.utils.parsedate_to_datetime(f["pubDate"]).date().isoformat()
        except (KeyError, TypeError, ValueError):
            pass
        if f.get("episode", "").isdigit():
            e["number"] = int(f["episode"])
        if show_id and ep_id:
            e["acast_embed"] = f"https://embed.acast.com/{show_id}/{ep_id}"
        if f.get("link", "").startswith("https://") and "acast.com" in f["link"].split("/")[2]:
            e["link"] = f["link"]
        if (f.get("image") or "").startswith("https://"):
            e["image"] = f["image"]
            e["image_alt"] = ""
        eps.append(e)
    return eps


def fetch_episodes(url):
    """Episodes from the RSS feed, or None if it can't be read (the build must never fail on this)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "dokkcast-site-build"})
        with urllib.request.urlopen(req, timeout=25) as r:
            eps = parse_feed(r.read().decode("utf-8"), url)
        print(f"feed: {len(eps)} episodes from {url}")
        return eps
    except Exception as ex:  # network, XML, anything
        print(f"feed: could not read {url} ({ex}); using data/episodes.json", file=sys.stderr)
        return None


def episode_html(e, heading="h3"):
    if not any(e.get("acast_embed", "").startswith(h) for h in EMBED_HOSTS) and e.get("acast_embed"):
        sys.exit(f"episode '{e.get('title')}': acast_embed must start with one of {EMBED_HOSTS}")
    meta = " &middot; ".join(x for x in (f"Episode {e['number']}" if e.get("number") else "",
                                         _date(e.get("date"))) if x)
    art = f'<figure class="ep-art"><img src="{esc(e["image"], True)}" alt="{esc(e.get("image_alt", ""), True)}" width="140" height="140" loading="lazy"></figure>' if e.get("image") else ""
    out = [f'<article class="episode{" has-art" if art else ""}">']
    if art:
        out.append(art)
    out.append('<div class="ep-body">')
    if meta:
        out.append(f'<div class="meta">{meta}</div>')
    out.append(f"<{heading}>{esc(e['title'])}</{heading}>")
    if e.get("guest"):
        out.append(f'<p class="guest-line">With {esc(e["guest"])}</p>')
    if e.get("summary"):
        out.append(f"<p>{esc(e['summary'])}</p>")
    out.append("</div>")
    if e.get("acast_embed"):
        out.append(f'<div class="player"><iframe src="{esc(e["acast_embed"], True)}" title="Listen: {esc(e["title"], True)}" loading="lazy" '
                   f'allow="autoplay" height="190"></iframe></div>')
    elif e.get("link"):
        out.append(f'<div class="player"><a class="btn ghost" href="{esc(e["link"], True)}" rel="noopener">Listen on Acast</a></div>')
    out.append("</article>")
    return "\n".join(out)


def _date(s):
    if not s:
        return ""
    d = datetime.date.fromisoformat(s)
    return f"{d.day} {d.strftime('%B %Y')}"


def guest_showcase_html(heading="Some of our guests"):
    """Cards for the guests listed in data/guests.json. Renders nothing until the list has entries."""
    guests = load("guests.json")
    if not guests:
        return ""
    cards = []
    for g in guests:
        img = (f'<img src="{esc(g["photo"], True)}" alt="" width="72" height="72" loading="lazy">' if g.get("photo") else "")
        name = link(g["url"], g["name"]) if g.get("url") else esc(g["name"])
        cards.append(f'<div class="guest">{img}<div><strong>{name}</strong><span>{esc(g.get("title", ""))}</span></div></div>')
    return f'''<section style="padding-top:0">
  <div class="wrap">
    <h2>{esc(heading)}</h2>
    <div class="guest-grid">
{chr(10).join(cards)}
    </div>
  </div>
</section>'''


def champions_html():
    """Udokk Creator Champions from data/champions.json. Only entries with "show": true appear (set it once the champion has approved)."""
    shown = [c for c in load("champions.json") if c.get("show")]
    if not shown:
        return ""
    cards = "".join(
        f'<article class="champion"><img src="{esc(c["photo"], True)}" alt="{esc(c["name"], True)}" width="480" height="480" loading="lazy"><div>'
        f'<span class="brand-pill small">Creator Champion</span><h3>{esc(c["name"])}</h3><p class="champion-title">{esc(c["title"])}</p>'
        f'<p>{esc(c.get("bio", ""))}</p>' + (f'<p class="handle">{esc(c["handle"])}</p>' if c.get("handle") else "") + "</div></article>"
        for c in shown)
    return ('<section style="padding-top:0"><div class="wrap"><span class="eyebrow">Creator Champions</span>'
            '<h2>Professionals already sharing on Udokk</h2><p class="lead">We champion the health professionals putting their expertise out there on Udokk.</p>'
            f'<div class="champion-grid">{cards}</div></div></section>')


def href_of(h):
    """Home is linked as './' so the site has one address for it, not index.html as well."""
    return "./" if h == "index.html" else h


@functools.lru_cache(maxsize=None)
def webp_variants(name):
    """(width, path) of the NAME-<width>.webp files beside assets/img/NAME.jpg, smallest first. Cached: many pages share photos."""
    found = ((re.search(r"-(\d+)\.webp$", f), f) for f in glob.glob(str(ROOT / f"assets/img/{name}-*.webp")))
    return tuple(sorted((int(m.group(1)), f) for m, f in found if m))


def responsive_images(doc):
    """Wrap local photos in <picture> with WebP variants (NAME-<width>.webp) when they exist."""
    def repl(m):
        name, rest = m.group(1), m.group(2)
        variants = webp_variants(name)
        if len(variants) < 2:
            return m.group(0)
        srcset = ", ".join(f"assets/img/{Path(f).name} {w}w" for w, f in variants)
        return (f'<picture><source type="image/webp" srcset="{srcset}" sizes="(max-width: 700px) calc(100vw - 40px), 1120px">'
                f'<img src="assets/img/{name}.jpg"{rest}></picture>')
    return re.sub(r'<img src="assets/img/([\w-]+)\.jpg"([^>]*)>', repl, doc)


def plain(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def jsonld(site, name, title, meta, body, chunk, extra_nodes=(), crumbs=None):
    """Structured data for a page, as a <script type="application/ld+json"> block ('' if no site_url yet)."""
    if not site.get("site_url"):
        return ""
    base = site["site_url"].rstrip("/")
    show = site["show_name"]
    nara = {"@type": "Person", "name": "Dr Nara Daubeney", "url": f"{base}/dr-nara-daubeney.html"}
    series = {"@type": "PodcastSeries", "name": show, "url": f"{base}/", "description": site.get("description", ""),
              "image": f"{base}/assets/img/the-dokkcast-cover.jpg", "author": nara,
              "publisher": {"@type": "Organization", "name": "Udokk Ltd", "url": site["udokk_url"]}}
    if site.get("rss_url"):
        series["webFeed"] = site["rss_url"]
    same = [u for u in site["listen"].values() if u]
    if same:
        series["sameAs"] = same
    nodes = []
    if name == "index.html":
        nodes.append({**series})
    if name == "dr-nara-daubeney.html":
        nodes.append({"@type": "Person", "name": "Dr Nara Daubeney", "honorificPrefix": "Dr", "jobTitle": "Consultant ENT surgeon",
                      "url": f"{base}/dr-nara-daubeney.html", "image": f"{base}/assets/img/nara.jpg",
                      "description": "Consultant ENT surgeon and entrepreneur based in London, and host of The Dokkcast.",
                      "alumniOf": {"@type": "CollegeOrUniversity", "name": "Imperial College London"},
                      "knowsAbout": ["ENT surgery", "Immunology", "Autoimmunity"]})
    if name == "about.html":
        qa = re.findall(r"<details><summary>(.*?)</summary><p>(.*?)</p></details>", body, re.S)
        if qa:
            nodes.append({"@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": plain(q), "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in qa]})
    if name.startswith("episodes"):
        for e in chunk:
            ep = {"@type": "PodcastEpisode", "name": e["title"], "url": e.get("link") or f"{base}/episodes.html",
                  "partOfSeries": {"@type": "PodcastSeries", "name": show, "url": f"{base}/"}}
            if e.get("date"):
                ep["datePublished"] = e["date"]
            if e.get("summary"):
                ep["description"] = e["summary"]
            nodes.append(ep)
    nodes.extend(extra_nodes)
    if name not in ("index.html", "404.html"):
        if crumbs is None:
            crumbs = [("Home", f"{base}/")]
            if name == "media-kit.html":
                crumbs.append(("Sponsors & Partners", f"{base}/partners.html"))
            crumbs.append((meta["title"].strip(), f"{base}/{name}"))
        nodes.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]})
    if not nodes:
        return ""
    data = {"@context": "https://schema.org", "@graph": nodes}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def rebase(doc, depth):
    """Pages in a sub-folder (blog/) point at site files with ../ so assets and links resolve from there."""
    if not depth:
        return doc
    pre = "../" * depth
    local = lambda u: bool(u) and not re.match(r"(?i)^(https?:|//|/|#|mailto:|tel:|data:)", u)
    fix = lambda u: pre if u in ("./", ".") else (pre + u if local(u) else u)

    def sub(m):
        attr, q, val = m.group(1), m.group(2), m.group(3)
        if attr == "srcset":
            val = ", ".join(" ".join([fix(p.split()[0])] + p.split()[1:]) for p in val.split(",") if p.strip())
        else:
            val = fix(val)
        return f"{attr}={q}{val}{q}"
    return re.sub(r'\b(href|src|srcset|poster)=(["\'])(.*?)\2', sub, doc)


def mail_btn(email, label, subject):
    if not email:
        return '<span class="note">Contact email to be added.</span>'
    return f'<a class="btn" href="mailto:{esc(email, True)}?subject={urllib.parse.quote(subject)}">{esc(label)}</a>'


def pager_html(cur, total, href=None, label="Episode pages"):
    """Newer / page numbers / Older links for paginated lists (episodes by default)."""
    if total <= 1:
        return ""
    href = href or (lambda n: "episodes.html" if n == 1 else f"episodes-{n}.html")
    items, prev = [], 0
    for n in [n for n in range(1, total + 1) if n in (1, total) or abs(n - cur) <= 1]:
        if n - prev > 1:
            items.append('<span class="gap" aria-hidden="true">&hellip;</span>')
        items.append('<a href="%s"%s aria-label="Page %d">%d</a>' % (href(n), ' aria-current="page"' if n == cur else "", n, n))
        prev = n
    newer = f'<a class="step" href="{href(cur - 1)}" rel="prev">&larr; Newer</a>' if cur > 1 else ""
    older = f'<a class="step" href="{href(cur + 1)}" rel="next">Older &rarr;</a>' if cur < total else ""
    return f'<nav class="pager" aria-label="{label}">{newer}{"".join(items)}{older}</nav>'


def build():
    site = load("site.json")
    eps = (fetch_episodes(site["rss_url"]) if site.get("rss_url") else None) or load("episodes.json")
    if not eps and site.get("rss_url") and os.environ.get("NETLIFY") == "true":
        # On Netlify a failed build leaves the last good deploy live. That beats publishing a site whose episode pages say
        # "no episodes yet" because the Acast feed had a blip. Locally the build carries on so pages can still be previewed.
        sys.exit("feed: no episodes from the feed or data/episodes.json; stopping so the live site keeps its episodes")
    eps = sorted(eps, key=lambda e: e.get("date", ""), reverse=True)
    posts = blog.load_posts()
    base_url = site["site_url"].rstrip("/")
    listen = {k: v for k, v in site["listen"].items() if v}
    social = {k: v for k, v in site["social"].items() if v}
    header = (ROOT / "partials/header.html").read_text(encoding="utf-8")
    footer = (ROOT / "partials/footer.html").read_text(encoding="utf-8")

    placeholder = lambda t: f'<div class="placeholder">{t}</div>'
    udokk_app = {k: v for k, v in site.get("udokk_app", {}).items() if v}
    udokk_app_buttons = "".join(f'<a class="btn" href="{esc(u, True)}" rel="noopener">Download on {esc(k)}</a>' for k, u in udokk_app.items())
    udokk_posts = [p for p in posts if p["brand"] == "udokk"]
    tokens = {
        "show_name": site["show_name"], "udokk_url": site["udokk_url"], "year": str(datetime.date.today().year),
        "email": site["email"],
        "contact_line": f'        <p>Press and partnership enquiries:<br>{link("mailto:" + site["email"], site["email"])}</p>' if site["email"] else "",
        "listen_menu": ('<details class="listen-menu"><summary>Listen</summary><div class="listen-pop">'
                        + "".join(f'<a href="{esc(u, True)}" rel="noopener">{esc(k)}</a>' for k, u in listen.items())
                        + "</div></details>") if listen else "",
        "listen_inline": ", ".join(link(u, k) for k, u in listen.items()),
        "listen_items": "\n".join(f"          <li>{link(u, k)}</li>" for k, u in listen.items())
                        or "          <li>Episodes coming soon.</li>",
        "listen_buttons": "\n".join(f'<a class="btn ghost" href="{esc(u, True)}" rel="noopener">{esc(k)}</a>' for k, u in listen.items()),
        "social_items": "\n".join(f"<li>{link(u, k)}</li>" for k, u in social.items()),
        "footer_nav": "\n".join(f'          <li><a href="{href_of(h)}">{t}</a></li>' for h, t in NAV + EXTRA_PAGES),
        "guest_showcase": guest_showcase_html(),
        "udokk_app_buttons": udokk_app_buttons,
        "udokk_screens": blog.screens_html([(f"assets/img/udokk-app/{k}.webp", a) for k, a in UDOKK_SCREENS]),
        "udokk_app_buttons_ghost": udokk_app_buttons.replace('class="btn"', 'class="btn ghost"').replace('Download on ', ''),
        "udokk_champions": champions_html(),
        "udokk_posts": ('<section style="padding-top:0"><div class="wrap"><span class="eyebrow">From the blog</span>'
                        '<h2>Udokk articles</h2><div class="post-grid">' + "".join(blog.card_html(p, "h3") for p in udokk_posts[:3]) +
                        '</div></div></section>') if udokk_posts else "",
        "latest_posts": ('<section style="padding-top:0"><div class="wrap"><span class="eyebrow">From the blog</span>'
                         '<h2>Latest articles</h2><div class="post-grid">' + "".join(blog.card_html(p, "h3") for p in posts[:3]) +
                         '</div><div class="btn-row"><a class="btn ghost" href="blog/">All articles</a></div></div></section>') if posts else "",
        "latest_episode": episode_html(eps[0], "h3") if eps else placeholder(
            "<strong>Our first episode is on its way.</strong> Check back soon."),
        "email_cta": mail_btn(site["email"], "Email us", "Dokkcast Enquiry"),
        "email_cta_partner": mail_btn(site["email"], "Discuss a partnership", "Dokkcast Partnership Enquiry"),
        "email_cta_guest": mail_btn(site["email"], "Get in touch", "Dokkcast Guest Enquiry"),
    }
    per_page = max(1, int(site.get("episodes_per_page", 10)))
    for old in ROOT.glob("episodes-*.html"):  # drop pages left over from a longer feed
        old.unlink()
    no_eps = placeholder("<strong>No episodes published yet.</strong> They'll appear here as soon as they're released.")
    jobs = []  # (output name, nav highlight, meta, body, extra tokens, page number)
    for src in sorted((ROOT / "pages").glob("*.html")):
        text = src.read_text(encoding="utf-8")
        m = re.match(r"<!--meta\s*(.*?)-->\s*", text, re.S)
        if not m:
            sys.exit(f"{src.name}: missing <!--meta ... --> block")
        meta = {k.strip(): v for k, v in (l.split(":", 1) for l in m.group(1).strip().splitlines() if ":" in l)}
        body = text[m.end():]
        if src.name == "episodes.html":
            chunks = [eps[i:i + per_page] for i in range(0, len(eps), per_page)] or [[]]
            for i, chunk in enumerate(chunks):
                extra = {"episodes_list": "\n".join(episode_html(e, "h2") for e in chunk) or no_eps,
                         "pager": pager_html(i + 1, len(chunks)), "_chunk": chunk}
                jobs.append(("episodes.html" if i == 0 else f"episodes-{i + 1}.html", "episodes.html", meta, body, extra, i + 1))
        else:
            jobs.append((src.name, NAV_PARENT.get(src.name, src.name), meta, body, {"_theme": meta.get("theme", "").strip()}, 1))
    # ---- blog: paginated index, one page per post, RSS feed
    for old in list((ROOT / "blog").glob("*.html")) + list((ROOT / "blog").glob("feed.xml")):
        old.unlink()
    (ROOT / "blog").mkdir(exist_ok=True)
    blog_per_page = max(1, int(site.get("blog_per_page", 9)))
    tpl_index = (ROOT / "templates/blog-index.html").read_text(encoding="utf-8")
    tpl_post = (ROOT / "templates/blog-post.html").read_text(encoding="utf-8")
    blog_href = lambda n: "blog/" if n == 1 else f"blog/page-{n}.html"
    chunks = [posts[i:i + blog_per_page] for i in range(0, len(posts), blog_per_page)] or [[]]
    blog_meta = {"title": "Blog", "desc": "Articles and show notes from The Dokkcast, the evidence-led health podcast hosted by Dr Nara Daubeney."}
    for i, chunk_posts in enumerate(chunks):
        listing = ('<div class="post-grid">' + "\n".join(blog.card_html(p) for p in chunk_posts) + "</div>") if chunk_posts else placeholder(
            "<strong>Our first articles are coming soon.</strong>")
        name = "blog/index.html" if i == 0 else f"blog/page-{i + 1}.html"
        jobs.append((name, "blog/", dict(blog_meta, **({"fulltitle": "The Dokkcast Blog | Health articles and show notes"} if i == 0 else {"desc": f"Page {i + 1} of articles and show notes from The Dokkcast, the evidence-led health podcast hosted by Dr Nara Daubeney."})), tpl_index, {
            "blog_list": listing, "blog_pager": pager_html(i + 1, len(chunks), blog_href, "Blog pages"), "_depth": 1,
            "_url": f"{base_url}/{blog_href(i + 1)}" if base_url else "",
            "_crumbs": [("Home", f"{base_url}/"), ("Blog", f"{base_url}/blog/")],
            "_nodes": [{"@type": "Blog", "name": f"{site['show_name']} blog", "url": f"{base_url}/blog/",
                        "publisher": {"@type": "Organization", "name": "Udokk Ltd", "url": site["udokk_url"]}}] if i == 0 and base_url else []}, i + 1))
    for i, p in enumerate(posts):
        author_html = (f'<a href="dr-nara-daubeney.html">{esc(p["author"])}</a>' if p["author"] == "Dr Nara Daubeney" else esc(p["author"]))
        img_abs = (p["image"] if p["image"].startswith("http") else f"{base_url}/{p['image']}") if p["image"] and base_url else ""
        author_node = ({"@type": "Person", "name": p["author"], "url": f"{base_url}/dr-nara-daubeney.html"} if p["author"] == "Dr Nara Daubeney"
                       else {"@type": "Organization", "name": p["author"], "url": f"{base_url}/"})
        node = {"@type": "BlogPosting", "headline": p["title"], "description": p["description"], "datePublished": p["date"].isoformat(),
                "dateModified": p["date"].isoformat(), "author": author_node,
                "publisher": {"@type": "Organization", "name": "Udokk Ltd", "url": site["udokk_url"]},
                "image": img_abs or f"{base_url}/assets/img/og-image.png", "mainEntityOfPage": f"{base_url}/{p['url']}"} if base_url else None
        head_extra = (f'<meta property="article:published_time" content="{p["date"].isoformat()}">'
                      f'<meta property="article:author" content="{esc(p["author"], True)}">'
                      + "".join(f'<meta property="article:tag" content="{esc(tg, True)}">' for tg in p["tags"]))
        if p["brand"] == "udokk":
            post_cta = ('<div class="panel udokk-cta">' + blog.UDOKK_PILL + '<h2>Find verified health voices on Udokk</h2>'
                        '<p>Udokk is a verified health platform where only credentialled medical and wellness professionals can post. '
                        'It is free to use and available on the Apple App Store, Google Play, and at udokk.com.</p>'
                        f'<div class="btn-row">{udokk_app_buttons}<a class="btn ghost" href="{esc(site["udokk_url"], True)}" rel="noopener">udokk.com</a></div></div>'
                        '<a class="dk-badge" href="episodes.html"><img src="assets/img/udokk-logo.svg" alt="" width="28" height="31">'
                        '<span>From the team behind <b>The Dokkcast</b></span><span class="dk-go">Listen &rarr;</span></a>')
        else:
            post_cta = ('<div class="panel"><h2>Listen to The Dokkcast</h2><p>Evidence-led conversations with eminent doctors, clinicians, '
                        'researchers and healthcare specialists, hosted by Dr Nara Daubeney.</p>'
                        f'<div class="btn-row">{tokens["listen_buttons"]}<a class="btn ghost" href="episodes.html">All episodes</a></div></div>'
                        '<a class="udokk-strip" href="udokk.html"><img src="assets/img/udokk-logo.svg" alt="" width="28" height="31">'
                        '<span>The Dokkcast is brought to you by <b>Udokk</b>, the home of verified health voices.</span><span class="dk-go">Get the app &rarr;</span></a>')
        jobs.append((p["url"], "blog/", {"title": p["title"], "desc": p["description"], **({"fulltitle": p["seo_title"]} if p["seo_title"] else {})}, tpl_post, {
            "post_title": esc(p["title"]), "post_tags": blog.tags_html(p), "post_cta": post_cta,
            "post_brand": blog.UDOKK_PILL if p["brand"] == "udokk" else "", "_theme": p["brand"] if p["brand"] == "udokk" else "",
            "post_byline": f'By {author_html} &middot; {blog.meta_line(p)}',
            "post_image": (f'<figure class="post-image"><img src="{esc(p["image"], True)}" alt="{esc(p["image_alt"], True)}" width="1200" height="630" fetchpriority="high"></figure>' if p["image"] else ""),
            "post_body": p["body_html"], "post_nav": blog.post_nav_html(posts, i), "_depth": 1, "_og_type": "article",
            "_url": f"{base_url}/{p['url']}" if base_url else "", "_og_image": img_abs, "_og_image_alt": p["image_alt"] if img_abs else "", "_head_extra": head_extra,
            "_crumbs": [("Home", f"{base_url}/"), ("Blog", f"{base_url}/blog/"), (p["title"], f"{base_url}/{p['url']}")],
            "_nodes": [node] if node else []}, 1))
    if posts and base_url:
        (ROOT / "blog/feed.xml").write_text(blog.feed_xml(site, posts), encoding="utf-8")
    built = []
    for name, nav_name, meta, body, extra, pageno in jobs:
        nav = "\n".join('      <a href="%s"%s>%s</a>' % (href_of(h), ' aria-current="page"' if h == nav_name else "", t) for h, t in NAV)
        chunk = extra.get("_chunk", [])
        page_tokens = {**tokens, **{k: v for k, v in extra.items() if not k.startswith("_")}, "nav": nav}
        title = meta["title"].strip() + (f" (page {pageno})" if pageno > 1 else "")
        full_title = meta["fulltitle"].strip() if meta.get("fulltitle") else (site["show_name"] if name == "index.html" else f"{title} | {site['show_name']}")
        url = extra["_url"] if "_url" in extra else (f'{base_url}/{"" if name == "index.html" else name}' if base_url else "")
        og_img = extra.get("_og_image") or (f"{base_url}/assets/img/og-image.png" if base_url else "assets/img/og-image.png")
        depth = extra.get("_depth", 0)
        head = f'''<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(meta["desc"].strip(), True)}">
<meta name="theme-color" content="{"#f4f7ff" if extra.get("_theme") == "udokk" else "#0a0f2c"}">
{'<base href="/">' if name == "404.html" else ""}
{f'<link rel="canonical" href="{url}">' if url and name != "404.html" else ""}
{'<meta name="robots" content="noindex">' if name == "404.html" else ""}
<meta property="og:type" content="{extra.get("_og_type", "website")}">
<meta property="og:locale" content="en_GB">
<meta property="og:site_name" content="{esc(site["show_name"], True)}">
<meta property="og:title" content="{esc(full_title, True)}">
<meta property="og:description" content="{esc(meta["desc"].strip(), True)}">
{f'<meta property="og:url" content="{url}">' if url and name != "404.html" else ""}
<meta property="og:image" content="{og_img}">
<meta property="og:image:alt" content="{esc(extra.get("_og_image_alt") or DEFAULT_OG_ALT, True)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(full_title, True)}">
<meta name="twitter:description" content="{esc(meta["desc"].strip(), True)}">
<meta name="twitter:image" content="{og_img}">
{f'<link rel="alternate" type="application/rss+xml" title="{esc(site["show_name"], True)} podcast feed" href="{esc(site["rss_url"], True)}">' if site.get("rss_url") and name != "404.html" else ""}
{f'<link rel="alternate" type="application/rss+xml" title="{esc(site["show_name"], True)} blog" href="blog/feed.xml">' if posts and base_url and name != "404.html" else ""}
{extra.get("_head_extra", "")}
<link rel="icon" href="favicon.ico?v=3" sizes="32x32">
<link rel="icon" href="assets/img/favicon.svg?v=3" type="image/svg+xml">
<link rel="apple-touch-icon" href="assets/img/apple-touch-icon.png?v=3">
{jsonld(site, name, title, meta, body, chunk, extra.get('_nodes', ()), extra.get('_crumbs'))}
<link rel="preload" href="assets/fonts/manrope-latin-800-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/styles.css">
</head>
<body{' class="theme-udokk"' if extra.get("_theme") == "udokk" else ""}>
'''
        doc = head + header + '\n<main id="main">\n' + body.strip() + "\n</main>\n" + footer + \
              '\n<script src="assets/site.js" defer></script>\n</body>\n</html>\n'
        for k, v in page_tokens.items():
            doc = doc.replace("{{" + k + "}}", v)
        doc = rebase(responsive_images(doc), depth)
        left = re.findall(r"\{\{(\w+)\}\}", doc)
        if left:
            sys.exit(f"{name}: unknown tokens {left}")
        (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / name).write_text(doc, encoding="utf-8")
        built.append(name)
        print("built", name)
    if site["site_url"]:
        base = site["site_url"].rstrip("/")
        locs = [("" if h == "index.html" else h, None) for h, _ in NAV + EXTRA_PAGES]
        locs += [(n, None) for n in built if n.startswith(("episodes-", "blog/page-"))]
        locs += [(p["url"], p["date"].isoformat()) for p in posts]
        urls = "".join(f"  <url><loc>{base}/{loc}</loc>" + (f"<lastmod>{mod}</lastmod>" if mod else "") + "</url>\n" for loc, mod in locs)
        (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
        (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")


if __name__ == "__main__":
    build()
