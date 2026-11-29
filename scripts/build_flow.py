#!/usr/bin/env python3
"""Builds docs/flow.html (the site's interactive page) from the full interactive page.

Usage: python3 scripts/build_flow.py <source.html>
Drops the LinkedIn section, wraps the page in a full HTML document and re-injects the shared scene.
"""
import re, subprocess, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
s = Path(sys.argv[1]).read_text()
s = re.sub(r'\n  <section class="col">\n    <h2>LinkedIn post</h2>.*?</section>\n', '\n', s, flags=re.S)
s = re.sub(r'\n  // Post: character count \+ copy.*?\n  \}\);\n', '\n', s, flags=re.S)
assert "post-text" not in s
s = s.replace('<p class="meta">Tested on', '<p class="meta"><a href="./">Back to the full walkthrough</a> · Tested on')
s = s.replace('.meta { font:', '.meta a { color: var(--accent) }\n.meta { font:', 1)
i = s.index('</style>') + len('</style>')
s = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
     '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
     + s[:i] + '\n</head>\n<body>' + s[i:] + '\n</body>\n</html>\n')
out = root / "docs" / "flow.html"
out.write_text(s)
subprocess.run([sys.executable, str(root / "scripts" / "make_svgs.py"), "--inject", str(out)], check=True)
