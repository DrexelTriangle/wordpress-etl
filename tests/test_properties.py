"""Property tests: Hypothesis generates the inputs and shrinks any failure.

Hypothesis is not a runtime dependency, so these skip without it. Run with:

    uv run --with hypothesis python -m unittest tests.test_properties
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from hypothesis import example, given, settings, strategies as st
except ImportError:
    raise unittest.SkipTest("hypothesis is not installed")

from Formatter.Formatter import Formatter
from Utils.CommentSpam import SPAM_STATUS, mark_spam
from Utils.MediaURL import canonicalize_media_url, rewrite_media_urls_in_html
from Utils.Utility import Utility
from Utils.WPContentSanitization import (
    add_missing_paragraph_tags,
    convert_caption_shortcodes,
    convert_puzzleme_shortcodes,
)
from Utils.WPPolls import load_wordpress_polls

BASE = "https://media.example.net"
FILE = "wp-content/uploads/2016/03/a.jpg"

text = st.text(max_size=80)
# Text likely to hit the parsers' own syntax.
markup = st.lists(
    st.one_of(
        st.sampled_from([
            "[caption", ' id="a"', ' width="10"', ' align="x"', "]", "[/caption]", "<img src='x'>", "<p>", "</p>",
            "[puzzleme", ' set="s"', ' type="crossword"', "<strong>", "</strong>", "\n\n", "\r", "<!--", "<figure>",
            "https://www.thetriangle.org/", "/", FILE, '"', " ",
        ]),
        st.text(max_size=5),
    ),
    max_size=15,
).map("".join)
label = st.from_regex(r"[a-z][a-z0-9]{0,8}", fullmatch=True)


def read_sql_literal(sql):
    """Reads a quoted literal the way MariaDB does, without NO_BACKSLASH_ESCAPES."""
    assert sql[0] == "'"
    out, i = [], 1
    while sql[i] != "'" or sql[i + 1:i + 2] == "'":
        if sql[i] in "\\'":
            i += 1
        out.append(sql[i])
        i += 1
    return "".join(out), sql[i + 1:]


class SQL(unittest.TestCase):
    @given(st.text(alphabet=st.one_of(st.sampled_from("\\'\"%_;-"), st.characters())))
    def test_escaped_strings_read_back_unchanged(self, value):
        sql = Formatter([])._esc(value)
        if sql == "NULL":
            self.assertRegex(value, r"^0000-00-00")
            return
        self.assertEqual(read_sql_literal(sql), (value, ""))


class MediaURLs(unittest.TestCase):
    @given(markup)
    def test_rewriting_twice_is_rewriting_once(self, html):
        once = rewrite_media_urls_in_html(html, base=BASE)
        self.assertEqual(rewrite_media_urls_in_html(once, base=BASE), once)

    @given(label)
    @example("not")
    def test_a_host_that_only_ends_like_ours_is_left_alone(self, prefix):
        url = f"https://{prefix}thetriangle.org/{FILE}"
        self.assertEqual(canonicalize_media_url(url, base=BASE), url)
        html = f'<img src="{url}">'
        self.assertEqual(rewrite_media_urls_in_html(html, base=BASE), html)

    @given(label)
    def test_our_name_elsewhere_in_another_sites_url_is_not_our_host(self, host):
        for url in (
            f"https://{host}.example/{FILE}?ref=thetriangle.org",
            f"https://thetriangle.org.{host}.example/{FILE}",
        ):
            self.assertEqual(canonicalize_media_url(url, base=BASE), url)

    def test_a_trailing_dot_is_still_our_host(self):
        self.assertEqual(canonicalize_media_url(f"https://thetriangle.org./{FILE}", base=BASE), f"{BASE}/{FILE}")


class Shortcodes(unittest.TestCase):
    @given(markup)
    def test_converting_twice_is_converting_once(self, content):
        for convert in (convert_caption_shortcodes, convert_puzzleme_shortcodes, add_missing_paragraph_tags):
            once = convert(content)
            self.assertEqual(convert(once), once, convert.__name__)

    @given(text)
    def test_paragraphs_keep_every_word(self, content):
        out = add_missing_paragraph_tags(content)
        self.assertEqual(out.replace("<p>", " ").replace("</p>", " ").split(),
                         content.replace("<p>", " ").replace("</p>", " ").split())


class Slugs(unittest.TestCase):
    @given(st.lists(st.sampled_from(["", "a", "A!", "a-1", "a-2", "a-1-1", "article-2", "é"]), max_size=8))
    def test_article_slugs_are_unique_and_canonical(self, slugs):
        articles = [{"id": i + 1, "slug": s, "title": ""} for i, s in enumerate(slugs)]
        Utility.canonicalizeArticleSlugs(articles)
        got = [a["slug"] for a in articles]
        self.assertEqual(len(set(got)), len(got), got)
        for slug in got:
            self.assertRegex(slug, r"^[a-z0-9]+(-[a-z0-9]+)*$")


class Comments(unittest.TestCase):
    @given(st.lists(st.fixed_dictionaries({
        "authorName": text,
        "authorURL": st.one_of(st.none(), text, label.map(lambda h: f"http://{h}.example/")),
        "content": st.one_of(st.none(), text),
        "status": st.sampled_from(["approved", "pending", "spam"]),
    }), max_size=6))
    def test_only_flagged_comments_change(self, comments):
        before = [c["status"] for c in comments]
        flagged = mark_spam(comments)
        changed = [(b, c["status"]) for b, c in zip(before, comments) if b != c["status"]]
        self.assertEqual(len(changed), len(flagged))
        self.assertTrue(all(after == SPAM_STATUS for _, after in changed))


class Polls(unittest.TestCase):
    field = st.text(alphabet=st.characters(exclude_characters="\t\n\r", exclude_categories=["Cs"]), max_size=20)
    number = st.one_of(st.integers(-10, 5).map(str), st.integers().map(str), field)

    @settings(deadline=None)
    @given(st.lists(st.tuples(number, number, number, field, field, field), max_size=4),
           st.lists(st.tuples(number, number, number, field), max_size=6))
    @example([("1", str(10**15), "0", "0", "0", "Question?")], [("1", "1", "0", "Yes")])
    @example([("1", str(-10**15), "0", "0", "0", "Question?")], [("1", "1", "0", "Yes")])
    def test_a_bad_row_never_stops_the_import(self, questions, answers):
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for name, rows in (("q", questions), ("a", answers)):
                paths.append(os.path.join(d, name))
                with open(paths[-1], "w", encoding="utf-8", newline="") as f:
                    f.writelines("\t".join(row) + "\n" for row in rows)
            for poll in load_wordpress_polls(*paths):
                self.assertTrue(poll["question"])
                self.assertTrue(poll["options"])


if __name__ == "__main__":
    unittest.main()
