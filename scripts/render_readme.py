"""Render README.md from README.template.md + results/aggregates.json.
Refuses to write README.md from synthetic results (use --out elsewhere to preview)."""
import argparse
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rnw import aggregates, readme  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--live-url")
ap.add_argument("--out", default=str(ROOT / "README.md"))
ap.add_argument("--synthetic", action="store_true", help="preview with synthetic results (never into README.md)")
a = ap.parse_args()
R, real = aggregates.load(prefer_real=not a.synthetic)
out = Path(a.out).resolve()
if not real and out == (ROOT / "README.md").resolve():
    sys.exit("refusing to write README.md from SYNTHETIC results; pass --out <preview path>")
text = readme.render((ROOT / "README.template.md").read_text(), readme.values(R, a.live_url))
out.write_text(text)
left = readme.remaining(text)
print(f"wrote {out}; placeholders left: {left or 'none'}")
sys.exit(1 if left else 0)
