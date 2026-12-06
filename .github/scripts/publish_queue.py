"""Article Zehn publisher (runs in GitHub Actions). Publishes ONE due article per run from the `article-queue` branch
(checked out at ./queue_branch). Queue layout: queue/<YYYY-MM-DD>-<lang>-<slug>/meta.json + files/<site paths>.
A queued article is published only when its date is today or earlier AND every page it links to already exists on the site
(e.g. Hindi/Urdu articles wait until those book pages are live). Never deletes anything."""
import datetime, json, os, pathlib, shutil, sys, urllib.request

SITE = pathlib.Path(".")
Q = pathlib.Path("queue_branch/queue")
LOG = SITE / ".github/article-zehn-published.txt"
today = datetime.date.today().isoformat()
done = set(LOG.read_text().split()) if LOG.exists() else set()


def page_exists(url):
    p = url.split("#")[0].strip("/")
    return (SITE / p / "index.html").exists() or (SITE / p).is_file()


published = None
for d in sorted(Q.iterdir()) if Q.exists() else []:
    if not d.is_dir() or d.name in done or d.name[:10] > today:
        continue
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    missing = [u for u in meta.get("requires", []) if not page_exists(u)]
    if missing:
        print(f"waiting: {d.name} needs {len(missing)} page(s) first, e.g. {missing[0]}")
        continue
    for f in (d / "files").rglob("*"):
        if f.is_file():
            dst = SITE / f.relative_to(d / "files")
            if dst.exists() and dst.name == "index.html" and dst.parent.as_posix().endswith("/blog"):
                continue  # never overwrite an existing blog index; the card is inserted below
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
    idx = SITE / meta["index"]
    if idx.exists():
        s = idx.read_text(encoding="utf-8")
        if meta["url"] not in s:
            mark = "<!-- article-zehn:cards -->"
            if mark in s:
                s = s.replace(mark, mark + "\n" + meta["card"], 1)
            else:
                i = s.find('class="post-card"')
                i = s.rfind("<a ", 0, i)
                s = s[:i] + meta["card"].strip() + "\n                " + s[i:]
            idx.write_text(s, encoding="utf-8")
    sm = SITE / "sitemap.xml"
    s = sm.read_text(encoding="utf-8"); loc = "https://thezehnapp.com" + meta["url"]
    if loc not in s:
        s = s.replace("</urlset>", f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod><priority>0.7</priority></url>\n</urlset>")
        sm.write_text(s, encoding="utf-8")
    done.add(d.name); LOG.write_text("\n".join(sorted(done)) + "\n")
    published = meta
    break

if not published:
    print("nothing to publish today"); sys.exit(0)
print("published:", published["url"])
with open(os.environ.get("GITHUB_OUTPUT", "/dev/null"), "a") as fh:
    fh.write(f"url={published['url']}\n")
