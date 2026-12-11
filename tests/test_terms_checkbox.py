"""The register-form script ticks required agreements and leaves
optional email sign-ups off. Runs in Chrome when it is installed."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from renewer import ACCEPT_TERMS_JS, newsletter_changes_to_restore

CHROME = shutil.which("google-chrome") or shutil.which("chromium")

FORM = """<!DOCTYPE html>
<html><body>
<div>
  <input type="checkbox" id="1130800050-0" {offer}>
  <label for="1130800050-0"><div>I would like to receive updates and
  special offers from Dow Jones and affiliates, including The Wall Street
  Journal. I can unsubscribe at any time.</div></label>
</div>
<div>
  <input type="checkbox" id="multiplePrivacyPolicy-0">
  <label for="multiplePrivacyPolicy-0"><div>I agree to the Dow Jones
  Terms of Use, and acknowledge I have read the Dow Jones Privacy
  Notice.</div></label>
</div>
<pre id="out"></pre>
<script>
document.getElementById('out').textContent = JSON.stringify(
  {result: {script},
   offer: document.getElementById('1130800050-0').checked,
   terms: document.getElementById('multiplePrivacyPolicy-0').checked});
</script>
</body></html>
"""


def _run(tmp_path: Path, offer_checked: bool) -> dict:
    page = tmp_path / "form.html"
    page.write_text(
        FORM.replace("{offer}", "checked" if offer_checked else "")
            .replace("{script}", ACCEPT_TERMS_JS)
    )
    out = subprocess.check_output(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
         "--dump-dom", page.as_uri()],
        stderr=subprocess.DEVNULL, timeout=30)
    html = out.decode()
    start = html.index('<pre id="out">') + len('<pre id="out">')
    end = html.index("</pre>", start)
    return json.loads(html[start:end])


@pytest.mark.skipif(not CHROME, reason="needs Chrome")
def test_terms_are_accepted_and_offers_stay_off(tmp_path):
    got = _run(tmp_path, offer_checked=False)
    assert got["terms"] is True
    assert got["offer"] is False
    assert "multiplePrivacyPolicy-0" in got["result"]["accepted"]
    assert got["result"]["declined"] == []


@pytest.mark.skipif(not CHROME, reason="needs Chrome")
def test_a_checked_offer_box_is_turned_off(tmp_path):
    got = _run(tmp_path, offer_checked=True)
    assert got["terms"] is True
    assert got["offer"] is False
    assert "1130800050-0" in got["result"]["declined"]


def test_newsletter_restore_puts_back_only_what_changed():
    before = {"subscriptions": [
        {"id": 197, "opt_in": False},
        {"id": 12, "opt_in": True},
        {"id": 5, "opt_in": False},
    ]}
    after = {"subscriptions": [
        {"id": 197, "opt_in": True},
        {"id": 12, "opt_in": True},
        {"id": 5, "opt_in": False},
        {"id": 9, "opt_in": True},
    ]}
    assert newsletter_changes_to_restore(before, after) == {"197": False}
