import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402


class SeoGeoAdsTests(unittest.TestCase):
    def test_all_jsonld_blocks_are_valid_and_use_primary_domain(self):
        blocks = 0
        for page in sorted(ROOT.glob("**/*.html")):
            if page.name.startswith("._"):
                continue
            rel = page.relative_to(ROOT).as_posix()
            if rel.startswith(build.SKIP_PREFIXES):
                continue
            html_text = page.read_text(encoding="utf-8")
            for raw in re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', html_text, re.DOTALL):
                parsed = json.loads(raw)
                self.assertIsInstance(parsed, dict, f"{rel} has non-object JSON-LD")
                blocks += 1
        self.assertGreaterEqual(blocks, 35)

    def test_canonicals_match_site_url(self):
        site_url = build.SITE_URL
        self.assertEqual(site_url, "https://427795.xyz")
        for page in sorted(ROOT.glob("**/*.html")):
            if page.name.startswith("._"):
                continue
            rel = page.relative_to(ROOT).as_posix()
            if rel.startswith(build.SKIP_PREFIXES) or rel in ("404.html", "docs/prd/index.html", "shexian/index.html") or (rel.startswith("google") and rel.endswith(".html")):
                continue
            html_text = page.read_text(encoding="utf-8")
            if re.search(r'content="[^"]*noindex[^"]*"', html_text):
                continue
            m = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', html_text)
            self.assertIsNotNone(m, f"{rel} missing canonical link")
            self.assertTrue(m.group(1).startswith(site_url + "/"), f"{rel} canonical {m.group(1)} does not start with {site_url}/")

    def test_featured_works_rendered_on_home(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        for expected in (
            "https://hk.427795.xyz/",
            "https://macau.427795.xyz/",
            "https://huizhou.427795.xyz/",
            "./shexian/",
        ):
            self.assertIn(expected, home, f"index.html missing featured work link {expected}")

    def test_ads_disabled_by_default_and_enabled_when_configured(self):
        empty_site = {"analytics": {"provider": "goatcounter", "code": "anaxagore"}, "ads": {"provider": "adsense", "client": "", "slot": ""}}
        self.assertNotIn("googlesyndication", build.render_analytics(empty_site))
        self.assertEqual(build.render_ad_slot(empty_site), "")
        self.assertNotIn("google-adsense-account", build.render_verification(empty_site))

        active_site = {
            "analytics": {"provider": "goatcounter", "code": "anaxagore"},
            "ads": {"provider": "adsense", "client": "ca-pub-1234567890123456", "slot": "9876543210", "auto_ads": True},
        }
        self.assertNotIn("googlesyndication", build.render_analytics(active_site))
        self.assertEqual(build.render_adsense_head(empty_site), "")
        self.assertIn("ca-pub-1234567890123456", build.render_adsense_head(active_site))
        self.assertIn('data-ad-slot="9876543210"', build.render_ad_slot(active_site))
        self.assertIn('name="google-adsense-account" content="ca-pub-1234567890123456"', build.render_verification(active_site))

        with tempfile.TemporaryDirectory() as tmp:
            orig_root = build.ROOT
            try:
                build.ROOT = Path(tmp)
                build.write_ads_txt(active_site)
                self.assertEqual(
                    (Path(tmp) / "ads.txt").read_text(encoding="utf-8"),
                    "google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0\n",
                )
                build.write_ads_txt(empty_site)
                self.assertFalse((Path(tmp) / "ads.txt").exists())
            finally:
                build.ROOT = orig_root

    def test_adsense_remediation_rules(self):
        for rel in (
            "guides/proxy/index.html",
            "notes/gcp-e2-micro-vps-monitoring/index.html",
        ):
            html_text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn('content="noindex, follow"', html_text, f"{rel} missing noindex, follow")
            self.assertNotIn("adsbygoogle.js", html_text, f"{rel} should not include adsbygoogle.js")

        for rel in ("index.html", "about/index.html", "privacy/index.html", "notes/index.html", "guides/pc/index.html"):
            html_text = (ROOT / rel).read_text(encoding="utf-8")
            head, _, body = html_text.partition("</head>")
            self.assertIn("adsbygoogle.js", head, f"{rel} missing adsbygoogle.js in <head>")
            self.assertNotIn("adsbygoogle.js", body, f"{rel} should not load adsbygoogle.js in <body>")

        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        for excluded in ("/radar/", "/status/", "/guides/proxy/", "/notes/gcp-e2-micro-vps-monitoring/"):
            self.assertNotIn(excluded, sitemap, f"sitemap.xml should exclude {excluded}")
        self.assertIn("https://427795.xyz/privacy/", sitemap)

    def test_daily_is_indexable_and_has_no_ads(self):
        directory = ROOT / "sglang-daily"
        pages = [directory / "index.html", *sorted(directory.glob("????-??-??/index.html"))]
        self.assertGreater(len(pages), 1)
        sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
        for page in pages:
            with self.subTest(page=page):
                rel = page.relative_to(ROOT).as_posix()
                canonical = build.SITE_URL + "/" + rel.removesuffix("index.html")
                html_text = page.read_text(encoding="utf-8")
                self.assertFalse(build.ads_allowed(rel))
                self.assertFalse(build.is_noindex_page(rel))
                self.assertNotIn("adsbygoogle.js", html_text)
                self.assertNotIn("data-ad-slot", html_text)
                self.assertNotIn("noindex", html_text)
                self.assertIn(f'<link rel="canonical" href="{canonical}"', html_text)
                self.assertIn(f"<loc>{canonical}</loc>", sitemap)
                blocks = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', html_text, re.S)
                self.assertTrue(blocks)
                schemas = [json.loads(block) for block in blocks]
                types = {obj["@type"] for schema in schemas for obj in schema.get("@graph", [schema])}
                self.assertEqual(types, {"CollectionPage"} if page.parent == directory else {"BreadcrumbList", "TechArticle"})
