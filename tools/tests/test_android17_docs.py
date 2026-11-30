import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "android17_docs.py"
SPEC = importlib.util.spec_from_file_location("android17_docs", SCRIPT)
docs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = docs
SPEC.loader.exec_module(docs)


PAGE = """
<html><body>
<nav>Android Developers Essentials Releases</nav>
<article>
  <h1>Behavior changes</h1>
  <p>Apps targeting <strong>Android 17</strong> get
     <a href="/about/versions/17/behavior-changes-17#static-final-fields">static final fields</a>.</p>
  <ul>
    <li>First item</li>
    <li>Second <code>item</code></li>
  </ul>
  <pre><code>val x = 1
val y = 2</code></pre>
  <table>
    <tr><th>Change</th><th>Scope</th></tr>
    <tr><td>Memory limits</td><td>All apps</td></tr>
  </table>
  <script>var analytics = 1;</script>
  <img alt="img-altandroid-17-wordmark" src="/x.png">
</article>
<footer>Content and code samples are licensed</footer>
</body></html>
"""


class ArticleConversionTest(unittest.TestCase):
    def setUp(self):
        self.markdown = docs.convert(PAGE)

    def test_navigation_scripts_and_footer_are_dropped(self):
        for noise in ("Essentials", "analytics", "Content and code samples"):
            self.assertNotIn(noise, self.markdown)

    def test_headings_text_and_emphasis_survive(self):
        self.assertIn("# Behavior changes", self.markdown)
        self.assertIn("**Android 17**", self.markdown)
        self.assertIn("[static final fields](/about/versions/17/behavior-changes-17#static-final-fields)", self.markdown)

    def test_lists_code_blocks_and_tables_survive(self):
        self.assertIn("- First item", self.markdown)
        self.assertIn("- Second `item`", self.markdown)
        # A pre block must keep its own newlines: the two statements are two lines.
        self.assertIn("```\nval x = 1\nval y = 2\n```", self.markdown)
        self.assertIn("| Change | Scope", self.markdown)
        self.assertIn("| Memory limits | All apps", self.markdown)

    def test_generated_image_alt_text_is_not_emitted(self):
        self.assertNotIn("![", self.markdown)

    def test_a_link_wrapped_over_a_source_line_break_has_no_padded_label(self):
        # The doc site breaks `<a href="…">\nName</a>` across lines everywhere; the newline
        # must not survive as a leading space inside the label.
        markdown = docs.convert('<article><p>See <a href="/x">\nShortcuts</a>.</p></article>')
        self.assertIn("[Shortcuts](/x)", markdown)

    def test_table_rows_start_with_the_first_cell(self):
        # A `| ` prefix plus the cell's own opener used to produce an empty leading cell.
        markdown = docs.convert(
            '<article><table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table></article>'
        )
        self.assertIn("| A | B |", markdown)
        self.assertIn("| 1 | 2 |", markdown)
        self.assertNotIn("|  |", markdown)

    def test_every_page_in_the_snapshot_list_is_a_versioned_url(self):
        self.assertTrue(docs.PAGES)
        for path, stem in docs.PAGES:
            self.assertTrue(path.startswith("/about/versions/17"), path)
            self.assertRegex(stem, r"^\d\d-[a-z0-9-]+$")


if __name__ == "__main__":
    unittest.main()
