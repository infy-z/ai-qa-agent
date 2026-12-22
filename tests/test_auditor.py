"""Offline unit tests for AI QA Agent v0.4.

Stdlib unittest only (also runnable with pytest):
    python3 -m unittest discover -s tests -v
No network: every check is fed fixture HTML / fake headers / fake samples.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import auditor  # noqa: E402
import desktop_app  # noqa: E402


def page(body="", head=""):
    return auditor.parse_html(
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>A Reasonable Test Page Title Here</title>{head}</head>"
        f"<body>{body}</body></html>")


def messages(issues):
    return " | ".join(m for _, _, m in issues)


class TitleParsingTests(unittest.TestCase):
    def test_normal_title_entities_and_whitespace(self):
        html = ("<html><head><title>  Shoes &amp;\n  Bags  </title></head>"
                "<body>x</body></html>")
        self.assertEqual(auditor.extract_title(html), "Shoes & Bags")

    def test_unclosed_title_does_not_swallow_page(self):
        # v0.3 bug: 2486-char "title" grabbed from page text.
        html = ("<html><head><title>Real Title</head><body>"
                + "<p>lorem ipsum dolor sit amet</p>" * 200 + "</body></html>")
        title = auditor.extract_title(html)
        self.assertLessEqual(len(title), auditor.TITLE_MAX_CHARS)
        self.assertNotIn("lorem", title)

    def test_svg_title_in_body_ignored(self):
        html = ("<html><head></head><body><svg><title>Icon label</title>"
                "</svg></body></html>")
        self.assertEqual(auditor.extract_title(html), "")

    def test_first_head_title_wins_and_tags_stripped(self):
        html = ("<html><head><title>First <b>Title</b></title>"
                "<title>Second</title></head><body></body></html>")
        self.assertEqual(auditor.extract_title(html), "First Title")

    def test_parser_title_capped(self):
        parser = auditor.parse_html(
            "<html><head><title>" + "word " * 800 + "</title></head>"
            "<body>hello</body></html>")
        self.assertLessEqual(len(parser.clean_title),
                             auditor.TITLE_MAX_CHARS)

    def test_missing_title(self):
        self.assertEqual(auditor.extract_title("<html><body>x</body>"), "")


class BotProtectionTests(unittest.TestCase):
    def test_shopify_auth_redirect_403_is_info(self):
        sev, msg = auditor.classify_link_status(
            "https://shop.example.com/customer_authentication/redirect", 403)
        self.assertEqual(sev, "info")
        self.assertIn("Bot-protected", msg)

    def test_login_and_checkout_403_is_info(self):
        for url in ("https://example.com/login",
                    "https://example.com/account/orders",
                    "https://example.com/checkout"):
            sev, _ = auditor.classify_link_status(url, 403)
            self.assertEqual(sev, "info", url)

    def test_cloudflare_403_is_info(self):
        sev, _ = auditor.classify_link_status(
            "https://example.com/page", 403, headers={"cf-ray": "abc"})
        self.assertEqual(sev, "info")

    def test_401_and_429_are_info(self):
        for status in (401, 429):
            sev, _ = auditor.classify_link_status(
                "https://example.com/page", status)
            self.assertEqual(sev, "info")

    def test_plain_404_is_major_broken(self):
        sev, msg = auditor.classify_link_status(
            "https://example.com/gone", 404)
        self.assertEqual(sev, "major")
        self.assertIn("404", msg)

    def test_plain_403_without_signals_is_major(self):
        sev, _ = auditor.classify_link_status(
            "https://example.com/private-doc", 403)
        self.assertEqual(sev, "major")

    def test_ok_statuses_return_none(self):
        for status in (200, 301, 302):
            self.assertIsNone(auditor.classify_link_status(
                "https://example.com/", status))

    def test_unreachable_is_major(self):
        sev, _ = auditor.classify_link_status("https://example.com/", 0)
        self.assertEqual(sev, "major")


class FontCheckTests(unittest.TestCase):
    def test_google_fonts_without_display_swap(self):
        parser = page(head="<link rel='stylesheet' href='https://fonts."
                           "googleapis.com/css2?family=Inter:wght@400;700'>")
        issues, info = auditor.font_checks(parser)
        self.assertIn("display=swap", messages(issues))
        self.assertEqual(info["services"], ["Google Fonts"])
        self.assertEqual(info["families"], ["inter"])
        self.assertEqual(info["weights_requested"], 2)

    def test_google_fonts_with_swap_no_foit_warning(self):
        parser = page(head="<link rel='stylesheet' href='https://fonts."
                           "googleapis.com/css2?family=Inter&display=swap'>")
        issues, _ = auditor.font_checks(parser)
        self.assertNotIn("display=swap", messages(issues))

    def test_too_many_families_and_weights(self):
        fams = "&".join(f"family=F{i}:wght@300;400;700" for i in range(6))
        parser = page(head=f"<link rel='stylesheet' href='https://fonts."
                           f"googleapis.com/css2?{fams}&display=swap'>")
        issues, _ = auditor.font_checks(parser)
        self.assertIn("font families", messages(issues))
        self.assertIn("weights", messages(issues))

    def test_font_face_missing_display_and_old_format(self):
        css = ("@font-face { font-family: 'Brand'; "
               "src: url(/fonts/brand.ttf) format('truetype'); }")
        issues, info = auditor.font_checks(page(), css_text=css)
        self.assertIn("font-display", messages(issues))
        self.assertIn("ttf", messages(issues))
        self.assertEqual(info["font_faces"], 1)

    def test_font_face_swap_woff2_clean(self):
        css = ("@font-face { font-family: 'Brand'; font-display: swap; "
               "src: url(/fonts/brand.woff2) format('woff2'); }")
        parser = page(head="<link rel='preload' as='font' "
                           "href='/fonts/brand.woff2' crossorigin>")
        issues, _ = auditor.font_checks(parser, css_text=css)
        self.assertEqual(issues, [])

    def test_large_font_file_and_missing_preload(self):
        css = ("@font-face { font-family: 'Brand'; font-display: swap; "
               "src: url(/f.woff2); }")
        issues, _ = auditor.font_checks(
            page(), css_text=css,
            font_assets=[{"url": "https://example.com/f.woff2",
                          "size": 500_000}])
        self.assertIn("Large font file", messages(issues))
        self.assertIn("preloaded", messages(issues))


    def test_legacy_family_names_counted_once(self):
        css = "".join(
            f"@font-face {{ font-family: '{name}'; font-display: swap; "
            f"src: url(/f/{name}.woff2); }}"
            for name in ("Flux-Regular", "Flux-Bold", "Flux-BoldItalic"))
        _, info = auditor.font_checks(page(), css_text=css)
        self.assertEqual(info["families"], ["flux"])

    def test_best_font_src_resolves_against_css_and_prefers_woff2(self):
        face = {"family": "Brand", "display": "swap",
                "srcs": ["../fonts/brand.eot?#iefix",
                         "../fonts/brand.woff2", "../fonts/brand.ttf"]}
        self.assertEqual(
            auditor.best_font_src(
                face, "https://example.com/static/css/style.css"),
            "https://example.com/static/fonts/brand.woff2")


class PerformanceCheckTests(unittest.TestCase):
    def test_missing_compression_and_cache_headers(self):
        issues, info = auditor.performance_checks(
            page(), html_size=50_000, headers={"content-type": "text/html"})
        self.assertIn("compression", messages(issues))
        self.assertIn("cache headers", messages(issues))
        self.assertIsNone(info["compression"])

    def test_gzip_and_cache_headers_clean(self):
        issues, info = auditor.performance_checks(
            page(), html_size=50_000,
            headers={"content-encoding": "gzip",
                     "cache-control": "max-age=3600"})
        self.assertNotIn("compression", messages(issues))
        self.assertEqual(info["compression"], "gzip")

    def test_render_blocking_head_assets(self):
        head = ("<link rel='stylesheet' href='/a.css'>"
                "<link rel='stylesheet' href='/b.css'>"
                "<link rel='stylesheet' href='/c.css'>"
                "<link rel='stylesheet' href='/d.css'>"
                "<script src='/app.js'></script>"
                "<script src='/deferred.js' defer></script>")
        issues, info = auditor.performance_checks(page(head=head))
        self.assertIn("render-blocking stylesheets", messages(issues))
        self.assertIn("render-blocking script", messages(issues))
        self.assertEqual(info["render_blocking_js"], 1)

    def test_oversized_image_and_unminified_js(self):
        samples = [
            {"kind": "IMG", "url": "https://example.com/hero.png",
             "status": 200, "size": 1_400_000,
             "headers": {"cache-control": "max-age=1"}},
            {"kind": "JS", "url": "https://example.com/app.js",
             "status": 200, "size": 300_000,
             "headers": {"cache-control": "max-age=1"}},
        ]
        issues, _ = auditor.performance_checks(page(), asset_samples=samples)
        self.assertIn("Oversized image", messages(issues))
        self.assertIn("unminified", messages(issues))

    def test_large_dom_and_slow_ttfb(self):
        body = "<div></div>" * 1600
        issues, info = auditor.performance_checks(page(body=body),
                                                  ttfb_ms=2000)
        self.assertIn("DOM", messages(issues))
        self.assertIn("TTFB", messages(issues))
        self.assertGreater(info["dom_elements"], 1500)

    def test_page_weight_and_request_estimate(self):
        samples = [{"kind": "IMG", "url": f"https://e.com/{i}.jpg",
                    "status": 200, "size": 400_000, "headers": {}}
                   for i in range(10)]
        issues, info = auditor.performance_checks(
            page(), html_size=100_000, asset_samples=samples)
        self.assertIn("page weight", messages(issues))
        self.assertGreater(info["page_weight_sampled_bytes"], 3_000_000)


class BugCheckTests(unittest.TestCase):
    def test_broken_anchor(self):
        parser = page(body="<a href='#pricing'>Pricing</a>"
                           "<a href='#top'>Top</a><div id='about'></div>")
        issues = auditor.bug_checks(parser, "https://example.com/")
        self.assertIn("Broken anchor #pricing", messages(issues))
        self.assertNotIn("#top", messages(issues))

    def test_valid_anchor_ok(self):
        parser = page(body="<a href='#about'>About</a><div id='about'></div>")
        issues = auditor.bug_checks(parser, "https://example.com/")
        self.assertNotIn("Broken anchor", messages(issues))

    def test_mixed_content(self):
        parser = page(body="<img src='http://cdn.example.com/x.png' alt='x'>"
                           "<script src='https://cdn.example.com/a.js'>"
                           "</script>")
        issues = auditor.bug_checks(parser, "https://example.com/")
        mixed = [i for i in issues if "Mixed content" in i[2]]
        self.assertEqual(len(mixed), 1)
        self.assertEqual(mixed[0][1], "Security")

    def test_no_mixed_content_on_http_page(self):
        parser = page(body="<img src='http://cdn.example.com/x.png' alt='x'>")
        issues = auditor.bug_checks(parser, "http://example.com/")
        self.assertNotIn("Mixed content", messages(issues))

    def test_duplicate_ids(self):
        parser = page(body="<div id='card'></div><div id='card'></div>")
        issues = auditor.bug_checks(parser, "https://example.com/")
        self.assertIn("Duplicate id", messages(issues))
        self.assertIn("card", messages(issues))

    def test_missing_lang_and_charset(self):
        parser = auditor.parse_html(
            "<html><head><title>x</title></head><body>y</body></html>")
        issues = auditor.bug_checks(parser, "https://example.com/")
        self.assertIn("lang", messages(issues))
        self.assertIn("charset", messages(issues))


class SeoCheckTests(unittest.TestCase):
    def test_heading_order_skip(self):
        parser = page(body="<h1>Main</h1><h3>Skipped h2</h3>")
        issues = auditor.heading_order_issues(parser)
        self.assertIn("H1 -> H3", messages(issues))

    def test_heading_order_ok(self):
        parser = page(body="<h1>A</h1><h2>B</h2><h3>C</h3><h2>D</h2>")
        self.assertEqual(auditor.heading_order_issues(parser), [])

    def test_generic_image_filenames(self):
        parser = page(body="<img src='/img/IMG_1234.jpg' alt='a'>"
                           "<img src='/img/red-running-shoes.jpg' alt='b'>")
        issues = auditor.image_filename_issues(parser)
        self.assertIn("IMG_1234.jpg", messages(issues))
        self.assertNotIn("red-running-shoes", messages(issues))

    def test_duplicate_title_and_meta_across_pages(self):
        pages = [
            {"url": "https://e.com/", "path": "/", "title": "Same Title",
             "meta_description": "Same description",
             "internal_links": 5, "inbound": 1},
            {"url": "https://e.com/a", "path": "/a", "title": "Same Title",
             "meta_description": "Same description",
             "internal_links": 5, "inbound": 2},
            {"url": "https://e.com/b", "path": "/b", "title": "Other",
             "meta_description": "Different",
             "internal_links": 5, "inbound": 0},
        ]
        issues = auditor.cross_page_checks(pages)
        self.assertIn("Duplicate title", messages(issues))
        self.assertIn("Duplicate meta description", messages(issues))
        self.assertIn("orphan", messages(issues))

    def test_internal_link_count(self):
        parser = page(body="<a href='/a'>a</a><a href='https://e.com/b'>b</a>"
                           "<a href='https://other.com/'>c</a>")
        self.assertEqual(
            auditor.internal_link_count(parser, "https://e.com/"), 2)


class ScoringAndEngineTests(unittest.TestCase):
    def test_per_category_cap_and_info_free(self):
        issues = [("minor", "Fonts", "x")] * 50
        score, deductions = auditor.score_issues(issues)
        self.assertEqual(deductions["Fonts"], auditor.CATEGORY_CAPS["Fonts"])
        self.assertEqual(score, 100 - auditor.CATEGORY_CAPS["Fonts"])
        score, _ = auditor.score_issues([("info", "Bugs", "bot wall")])
        self.assertEqual(score, 100)

    def test_invalid_url_friendly_error(self):
        with self.assertRaises(auditor.AuditError):
            auditor.run_audit("not a url with spaces!!")
        with self.assertRaises(auditor.AuditError):
            auditor.run_audit("")

    def test_desktop_import_headless_and_self_test(self):
        # Importing desktop_app must not need a display (already imported).
        self.assertTrue(hasattr(desktop_app, "main"))
        self.assertEqual(desktop_app.self_test(), 0)


if __name__ == "__main__":
    unittest.main()
