"""The published scripts and stylesheets go out without their comments (build_site.lean_assets)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402


def test_comments_go_and_code_stays(tmp_path):
    (tmp_path / "preview").mkdir()
    (tmp_path / "vendor").mkdir()
    (tmp_path / "a.js").write_text("// about\nconst u = 'https://x';   // kept: after code\nconst t = `\n// in a template\n`;\n")
    (tmp_path / "preview" / "b.css").write_text("/* about */\n\n\n.a { color: red; }\n")
    (tmp_path / "sw.js").write_text("// the worker\n")
    (tmp_path / "vendor" / "v.js").write_text("// licence\n")
    (tmp_path / "lab" / "x").mkdir(parents=True)
    (tmp_path / "lab" / "x" / "c.js").write_text("// a note\nrun();\n")
    build_site.lean_assets(tmp_path)
    assert (tmp_path / "lab" / "x" / "c.js").read_text() == "run();\n"
    assert (tmp_path / "a.js").read_text() == "const u = 'https://x';   // kept: after code\nconst t = `\n// in a template\n`;\n"
    assert (tmp_path / "preview" / "b.css").read_text() == "\n.a { color: red; }\n"
    assert (tmp_path / "sw.js").read_text() == "// the worker\n"
    assert (tmp_path / "vendor" / "v.js").read_text() == "// licence\n"


def test_html_comments_go_and_scripts_stay(tmp_path):
    (tmp_path / "spot" / "a").mkdir(parents=True)
    page = tmp_path / "spot" / "a" / "index.html"
    page.write_text("<!-- a note about <script> -->\n<p>kept</p><!--two\nlines-->\n"
                    "<script>var s = '<!-- not a comment -->';</script>\n<style>/* <!-- */</style>\n")
    build_site.lean_assets(tmp_path)
    assert page.read_text() == ("\n<p>kept</p>\n<script>var s = '<!-- not a comment -->';</script>\n"
                                "<style>/* <!-- */</style>\n")
