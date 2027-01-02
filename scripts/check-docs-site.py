"""Validate search-discovery metadata in the generated documentation site."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path("site")
BASE = "https://hwdavr.github.io/mobile-harness-engineering/"


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonicals = []
        self.descriptions = []
        self.noindex = False
        self.images = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "img":
            self.images.append(attrs)
        if tag == "link" and "canonical" in attrs.get("rel", "").split():
            self.canonicals.append(attrs.get("href"))
        if tag == "meta" and attrs.get("name", "").lower() == "description":
            self.descriptions.append(attrs.get("content", "").strip())
        if tag == "meta" and attrs.get("name", "").lower() in {"robots", "googlebot"}:
            self.noindex |= "noindex" in attrs.get("content", "").lower()


def main():
    sitemap = ET.parse(ROOT / "sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    entries = [node.text for node in sitemap.findall("s:url/s:loc", ns)]
    expected = set()
    descriptions = set()
    checked_images = 0
    for path in sorted(ROOT.rglob("index.html")):
        relative = path.parent.relative_to(ROOT).as_posix()
        url = BASE if relative == "." else BASE + relative + "/"
        metadata = Metadata()
        metadata.feed(path.read_text(encoding="utf-8"))
        assert metadata.canonicals == [url], (path, metadata.canonicals, url)
        assert len(metadata.descriptions) == 1 and metadata.descriptions[0], path
        assert metadata.descriptions[0] not in descriptions, (path, "duplicate description")
        descriptions.add(metadata.descriptions[0])
        assert not metadata.noindex, path
        for image in metadata.images:
            src = image.get("src", "")
            parsed = urlsplit(src)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue  # external, data URI or non-file reference
            # MkDocs emits relative URLs for project assets.
            asset = (path.parent / unquote(parsed.path)).resolve()
            assert asset.is_relative_to(ROOT.resolve()) and asset.is_file(), (path, src)
            assert image.get("alt", "").strip(), (path, src, "missing image alt text")
            checked_images += 1
        expected.add(url)
    assert expected, "No published pages"
    assert len(entries) == len(set(entries)), "Duplicate sitemap entries"
    assert set(entries) == expected, (entries, sorted(expected))
    print(f"Verified {len(expected)} page canonicals, descriptions and sitemap entries")
    print(f"Verified {checked_images} local image references and alt text")


if __name__ == "__main__":
    main()
