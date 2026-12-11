from pathlib import Path

import pytest

from rnw import aggregates, readme

ROOT = Path(__file__).resolve().parents[1]


def test_readme_has_no_placeholders_left():
    """Fails while README.md still contains any {{RESULT_x}} placeholder. Skipped only before README.md exists."""
    f = ROOT / "README.md"
    if not f.exists():
        pytest.skip("README.md not rendered yet (scripts/render_readme.py after real results)")
    assert readme.remaining(f.read_text()) == []


def test_synthetic_render_fills_everything_but_live_url_and_run_facts():
    R, _ = aggregates.load(prefer_real=False)
    text = readme.render((ROOT / "README.template.md").read_text(), readme.values(R, "https://example.streamlit.app"))
    left = set(readme.remaining(text))
    import subprocess
    for t, ph in (("prereg-v1.4", "{{RESULT_PREREG_V14}}"),):      # tag created by Nat after review
        if subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{t}"], cwd=ROOT).returncode != 0:
            left.discard(ph)
    # these come from the real run (blinded_counts.json / ledger) and are absent from synthetic aggregates
    # ATTRIBUTION_BOX is empty unless the attribution is "neither" (synthetic: a USD wall)
    assert left <= {"{{RESULT_COVERAGE}}", "{{RESULT_CALLS}}", "{{RESULT_SNAPSHOT}}", "{{RESULT_COHORT_SOURCE}}",
                    "{{RESULT_ATTRIBUTION_BOX}}"}, left


def test_missing_value_keeps_placeholder():
    assert readme.render("a {{RESULT_W}} b {{RESULT_X}}", {"W": "1.20"}) == "a 1.20 b {{RESULT_X}}"
    assert readme.remaining("x {{RESULT_LIVE_URL}}") == ["{{RESULT_LIVE_URL}}"]


def test_template_has_required_sections():
    t = (ROOT / "README.template.md").read_text()
    for s in ("How CoinGecko API is used", "How Solana is used", "prereg-v1.1", "Limitations",
              "Built 9–11 Dec 2026", "AI assistance", "separate, unrelated entry to the Trading track",
              "Data by [CoinGecko API]"):
        assert s in t, s


def test_demo_and_thread_drafts_exist_with_slots():
    demo = (ROOT / "notes" / "DEMO_SCRIPT.md").read_text()
    thread = (ROOT / "notes" / "X_THREAD.md").read_text()
    assert "base rate, not a forecast, not advice" in demo.lower().replace("a base", "base")
    assert thread.count("**") >= 10 and all(f"**{i}/5**" in thread for i in range(1, 6))
    assert "Data by CoinGecko API" in thread
    if (ROOT / "results" / "aggregates.json").exists():        # final text: filled, reviewed wording only
        from rnw import display
        for name, t in (("demo", demo), ("thread", thread)):
            body = t.split("\n", 3)[-1]
            assert "{{RESULT_" not in body, name
            assert not display.banned_words(body), (name, display.banned_words(body))
            assert "vanish" not in body and "not about the number" not in body, name


def test_x_posts_fit_280_chars():
    import re
    thread = (ROOT / "notes" / "X_THREAD.md").read_text()
    posts = re.split(r"\*\*\d/5\*\*[^\n]*\n", thread)[1:]
    assert len(posts) == 5
    for i, p in enumerate(posts, 1):
        n = len(re.sub(r"https?://\S+|\{\{[A-Z_]+\}\}", "x" * 23, p.strip()))   # X counts every link as 23
        assert n <= 280, (i, n)


def test_public_links_filled():
    app, repo = "https://round-number-walls.streamlit.app", "https://github.com/Natpaphonnn/round-number-walls"
    assert f"**Live app:** {app}" in (ROOT / "README.md").read_text()
    form = (ROOT / "notes" / "SUBMIT_FORM.md").read_text()
    assert f"## 1. Link to Your Submission *\n{app}" in form and f"## 3. Public GitHub repository *\n{repo}" in form
    last = (ROOT / "notes" / "X_THREAD.md").read_text().split("**5/5**")[1]
    assert app in last and repo in last and "{{" not in last
