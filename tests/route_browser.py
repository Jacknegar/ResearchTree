"""Development check: python tests/route_browser.py [--online] [--proxy URL].

Requires Playwright with Chromium. Default mode uses only offline browser contexts,
the checked-in demo and temporary fixtures. --online follows the actual README
links and requires the deployed demo to match this checkout.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo" / "index.html"
REPO = "https://github.com/Jacknegar/ResearchTree"
SITE = "https://jacknegar.github.io/ResearchTree/"
VIEWS = [(1366, 768), (390, 844)]
GUIDE = (("failure", "03-cache", "1150"), ("fix", "05-tokens", "820"), ("merge", "06-merge", "520"))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def fixtures(folder):
    """Render real inputs twice. Only the linked evidence changes between snapshots."""
    repo = folder / "临时 实验"
    nodes = repo / ".research-tree" / "nodes"
    nodes.mkdir(parents=True)
    config = nodes.parent / "project.json"
    config.write_text(json.dumps(dict(version=1, discover=False)), encoding="utf8")

    def generate(name):
        out = folder / (name + ".html")
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/launch.py"),
                        str(repo), "--no-open", "--out", str(out)],
                       check=True, stdout=subprocess.PIPE, timeout=30,
                       env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(folder)))
        return out.as_uri()

    empty = generate("empty")
    source = repo / "result.txt"
    source.write_bytes(b"original")
    pin = dict(path=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    for i in range(18):
        node = dict(id="step-" + str(i), title="实验 " + str(i),
                    status="failed" if i == 16 else "completed",
                    parents=[dict(id="step-" + str(i - 1), kind="follows")] if i else [],
                    sources=[pin] if i == 16 else [])
        body = ("```research-node\n" + json.dumps(node) + "\n```\n\n"
                "## 观察结果\n\n原始观察。\n\n## 原因与解释\n\n原因待核对。")
        (nodes / (node["id"] + ".md")).write_text(body, encoding="utf8")
    original = {p: p.read_bytes() for p in nodes.iterdir()}
    clean = generate("clean")
    source.write_bytes(b"modified")
    changed = generate("changed")
    require(original == {p: p.read_bytes() for p in nodes.iterdir()}, "Research records changed")
    return empty, clean, changed


# Resolve each displayed SVG path endpoint in screen coordinates, then compare
# parent-child pairs with the model, including both parents of every merge.
GEOMETRY = """
key => {
    const data = JSON.parse(document.querySelector('#data').textContent);
    const rows = key === 'tree' ? data.nodes : data.git.commits;
    const expected = rows.flatMap(n => n.parents.map(p => [p.id, n.id]));
    const cells = [...document.querySelectorAll('#forest .cell')];
    const at = (point, end) => cells.find(el => {
        const box = el.getBoundingClientRect();
        return Math.abs(box[end] - point.y) < 3 &&
            point.x >= box.left - 2 && point.x <= box.right + 2;
    })?.dataset.node;
    const actual = [...document.querySelectorAll('#paths path')].map(edge => {
        const point = distance => edge.getPointAtLength(distance).matrixTransform(edge.getScreenCTM());
        return [at(point(0), 'bottom'), at(point(edge.getTotalLength()), 'top')];
    });
    return {expected:expected.sort(), actual:actual.sort(), count:cells.length};
}
"""


def graph(page, key, count):
    geometry = page.evaluate(GEOMETRY, key)
    require(geometry["count"] == count, f"Expected {count} {key} nodes, got {geometry['count']}")
    require(geometry["actual"] == geometry["expected"], f"{key} disconnected: {geometry}")
    require(page.evaluate("document.body.scrollWidth <= innerWidth"), f"{key} viewport overflow")


def enter(page, online, mobile):
    if online:
        response = page.goto(REPO, wait_until="domcontentloaded")
        require(response.ok, f"GitHub HTTP {response.status}")
        cta = page.locator('article a').filter(has_text="在线体验").first
        cover = page.locator('article a:has(img[alt*="在线体验"])').first
        for link in (cta, cover):
            require(link.get_attribute("href") == SITE, "README link missing or points to source")
        (cover if mobile else cta).click()
        page.wait_for_url(SITE, wait_until="domcontentloaded")
    else:
        page.goto(DEMO.as_uri(), wait_until="domcontentloaded")
    page.locator("#tour").wait_for()
    require(page.locator('#tour a').get_attribute("href") == REPO + "?tab=readme-ov-file#user-content-quick-start", "Lost return URL")
    content = DEMO.read_text(encoding="utf8").split('id="data" type="application/json">')[1].split("</script>")[0]
    require(json.loads(page.locator('#data').text_content()) == json.loads(content), "Wrong demo data")
    graph(page, "tree", 8)


def back(page, mobile):
    if mobile:
        page.click("#back")
        page.wait_for_function("""() => {
          const r = document.querySelector('#forest .selected').getBoundingClientRect();
          return r.top >= -1 && r.bottom <= innerHeight + 1 && r.left >= -1 && r.right <= innerWidth + 1;
        }""", timeout=2000)


def tour(page, mobile):
    for step, key, metric in GUIDE:
        page.click(f'[data-step="{step}"]')
        require(page.locator(".cell.selected").get_attribute("data-node") == key, step)
        require(metric in page.locator("#side .metrics").inner_text(), f"Missing {metric}")
        back(page, mobile)
    page.click('[data-tab="bad"]')
    require(page.locator("#side .link").count() == 1, "Incorrect negative count")
    page.click('#side [data-node="03-cache"]')
    require("1150" in page.locator("#side").inner_text(), "Lost negative result")
    page.click('#side [data-node="05-tokens"]')
    require("820" in page.locator("#side").inner_text(), "Lost revision")
    page.click('[data-tab="good"]')
    require(page.locator("#side .link").count() == 5, "Incorrect result count")


def search(page):
    query = page.locator("#find")
    query.fill("缓存")
    hits = []
    for key in ("Enter", "Enter", "Shift+Enter"):
        query.press(key)
        hit = page.locator("#forest .cell.selected")
        require("缓存" in hit.inner_text(), "Search selected a nonmatch")
        hits.append(hit.get_attribute("data-node"))
    require(hits[0] != hits[1] and hits[0] == hits[2], f"Unexpected search navigation {hits}")
    query.press("Escape")
    require(query.input_value() == "", "Escape did not clear search")
    graph(page, "tree", 8)


def versions(page):
    page.click('#views [data-view="git"]')
    graph(page, "git", 6)
    page.click('[data-view="work"]')
    require(page.locator(".file").count() == 4, "Missing files")
    for query, count in (("cold", 1), ("xxxx-yyyy", 0), ("", 4)):
        page.fill("#query", query)
        require(page.locator(".file").count() == count, f"Filter {query!r}")
    page.click('[data-view="tree"]')
    graph(page, "tree", 8)


def local_reports(page, paths, mobile):
    empty, clean, changed = paths
    page.goto(empty)
    require(not page.locator("#tour").is_visible(), "Tour leaked to local reports")
    page.click('[data-view="tree"]')
    require(not page.locator(".cell").count() and page.locator("#forest").inner_text().strip(),
            "Empty project needs a useful message")
    for url, mismatch in ((clean, False), (changed, True)):
        page.goto(url)
        graph(page, "tree", 18)
        require(page.locator(".cell.selected").get_attribute("data-node") == "step-17",
                "With no explicit focus, the graph should open at its only leaf")
        page.click('.cell[data-node="step-16"]')
        require("原始观察" in page.locator("#side").inner_text(), "Execution failure disappeared")
        warning = page.locator("#side .warning")
        require(warning.is_visible() == mismatch, "Incorrect evidence change warning")
        if mismatch:
            require("result.txt" in warning.text_content(), "Changed source not identified")
        back(page, mobile)


def run(browser, size, online, paths, screenshots):
    width, height = size
    mobile = width < 600
    ctx = browser.new_context(offline=not online, viewport=dict(width=width, height=height),
                              has_touch=mobile, is_mobile=mobile, locale="zh-CN",
                              reduced_motion="reduce", accept_downloads=False)
    page = ctx.new_page()
    page.set_default_timeout(25000 if online else 4000)
    errors = []
    requests = []
    if not online:
        page.on("request", lambda req: requests.append(req.url) if urlsplit(req.url).scheme != "file" else None)
    try:
        enter(page, online, mobile)
        page.on("pageerror", lambda error: errors.append(str(error)))
        if screenshots:
            page.screenshot(path=str(screenshots / f"demo-{width}.png"), full_page=True)
        tour(page, mobile)
        versions(page)
        search(page)
        if online:
            page.click("#tour a")
            page.wait_for_url(REPO + "?tab=readme-ov-file#user-content-quick-start", wait_until="domcontentloaded")
            heading = page.locator("article h2").filter(has_text="快速开始").first
            heading.wait_for()
            page.wait_for_function("""() => [...document.querySelectorAll('article h2')].some(el => {
                const r = el.getBoundingClientRect();
                return el.textContent.includes('快速开始') && r.top >= 0 && r.bottom < innerHeight;
            })""")
        else:
            local_reports(page, paths, mobile)
        require(not errors, f"JavaScript errors: {errors}")
        require(not requests, f"Offline report requested network assets: {requests}")
    except Exception:
        if screenshots:
            page.screenshot(path=str(screenshots / f"failure-{width}.png"))
        raise
    finally:
        ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="follow GitHub README to the public demo")
    parser.add_argument("--proxy", default=os.environ.get("YANJI_BROWSER_PROXY"), help="online browser proxy URL")
    parser.add_argument("--screenshots", type=Path, help="optional directory for local verification images")
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        paths = None if args.online else fixtures(Path(tmp).resolve())
        proxy = dict(server=args.proxy) if args.online and args.proxy else None
        browser = pw.chromium.launch(proxy=proxy)
        try:
            for size in VIEWS:
                run(browser, size, args.online, paths, args.screenshots)
                print("PASS", "online" if args.online else "offline", *size, flush=True)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
