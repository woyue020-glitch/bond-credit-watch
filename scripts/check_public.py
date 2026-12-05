"""Deployment check: committed Pages output must contain no real snapshot.

Structure (since the real-data page went live):
- public/index.html — the real page. It fetches data at runtime from
  /api/data behind the password gate; it must NOT embed any bond rows
  and must NOT contain secrets or a hardcoded password.
- public/demo.html — the simulated demo. It embeds ONLY synthetic rows
  (DEMO ids, sample issuers), exactly as the old check required.
- functions/api/data.js — the Function. It must reference the password
  only via env.BOND_PASSWORD and must not contain R2 credentials.
"""
from pathlib import Path
import json
import re

root = Path(__file__).resolve().parents[1]
site = root / "public"
assert sorted(p.name for p in site.iterdir()) == ["demo.html", "index.html"]

# --- demo.html: synthetic rows only (the old check, moved off index.html) ---
h = (site / "demo.html").read_text(encoding="utf-8")
m = re.search(r'<script type="application/json" id="payload">(.+?)</script>', h, flags=re.S)
assert m and "全部为模拟数据" in h
d = json.loads(m.group(1))
rows = d["rows"]
assert 0 < len(rows) == len({a["id"] for a in rows})
assert any(x["state"] != "可排名" for x in rows)
for a in rows:
    assert re.fullmatch(r"DEMO[0-9]{5}", a["id"])
    assert a["issuer"].startswith("示例发行人 ") and not a["link"]
    if a["state"] == "可排名":
        assert a["chg"] == a["s1"] - a["s0"]

# --- index.html (real page): no embedded rows, no secrets, no hardcoded password ---
idx = (site / "index.html").read_text(encoding="utf-8")
assert '<script type="application/json" id="payload">' not in idx, "real page must not embed a data payload"
assert "api/data" in idx, "real page must fetch /api/data"

# --- shared secret scan (both pages + the Function) ---
secret_re = re.compile(r"user\.library|ibk_[a-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|R2_ACCESS_KEY_ID|R2_SECRET_ACCESS_KEY")
for f in [site / "index.html", site / "demo.html", root / "functions" / "api" / "data.js"]:
    text = f.read_text(encoding="utf-8")
    assert not secret_re.search(text), f"secret pattern in {f.name}"
    assert not re.search(r'BOND_PASSWORD\s*=\s*["\']', text), f"hardcoded BOND_PASSWORD in {f.name}"

print(f"OK: demo has {len(rows)} synthetic rows; real page embeds no data; no secrets or hardcoded password")
