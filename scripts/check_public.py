"""Deployment check: the committed page may contain only synthetic rows."""
from pathlib import Path
import json
import re
site = Path(__file__).resolve().parents[1] / "public"
assert sorted(p.name for p in site.iterdir()) == ["index.html"]
h = (site / "index.html").read_text(encoding="utf-8")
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
assert not re.search(r"user\.library|ibk_[a-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}", h)
print(f"OK: {len(rows)} synthetic rows; no real snapshot in Pages output")
