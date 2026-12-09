// functions/api/data.js — password-gated real snapshot API for bond-credit-watch.
// Reads a snapshot manifest + snapshot JSON from the private R2 bucket via the
// BOND_R2 binding. Without ?date= it serves the latest snapshot; with
// ?date=YYYY-MM-DD it serves that archived snapshot. The response includes
// the list of available snapshot dates (from listing daily/manifests/, so
// new dates appear automatically) and a per-row `change` (spread vs the
// previous snapshot, null when there is no previous snapshot or either
// spread is missing). The browser never holds R2 credentials and never talks
// to R2 directly. The password is checked against the BOND_PASSWORD Pages
// secret (set via wrangler / dashboard; never committed to the repo). The
// gate applies to everything, including the dates list.
function json(body, status) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
  });
}

async function loadSnapshot(env, manifestKey) {
  const manifestObj = await env.BOND_R2.get(manifestKey);
  if (!manifestObj) return null;
  const manifest = await manifestObj.json();
  const snapshotKey =
    manifest && manifest.files && manifest.files.snapshot && manifest.files.snapshot.key;
  if (!snapshotKey) return null;
  const snapObj = await env.BOND_R2.get(snapshotKey);
  if (!snapObj) return null;
  const snap = await snapObj.json();
  return { manifest, snap };
}

export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);

  // --- Password gate ---
  const supplied =
    request.headers.get('X-Bond-Password') || url.searchParams.get('pw') || '';
  if (!env.BOND_PASSWORD || supplied !== env.BOND_PASSWORD) {
    return json({ error: 'Unauthorized' }, 401);
  }

  if (!env.BOND_R2) {
    return json({ error: 'R2 binding not configured' }, 500);
  }

  // --- Optional ?date=YYYY-MM-DD (strict format; must be an archived date) ---
  const dateParam = url.searchParams.get('date');
  if (dateParam !== null && !/^\d{4}-\d{2}-\d{2}$/.test(dateParam)) {
    return json({ error: 'Invalid date, expected YYYY-MM-DD' }, 400);
  }

  try {
    const listed = await env.BOND_R2.list({ prefix: 'daily/manifests/', limit: 1000 });
    const keys = (listed.objects || [])
      .map((o) => o.key)
      .filter((k) => /daily\/manifests\/\d{4}-\d{2}-\d{2}\.json$/.test(k))
      .sort();
    if (!keys.length) {
      return json({ error: 'No snapshot manifest found in R2' }, 404);
    }
    const dates = keys.map((k) => k.slice('daily/manifests/'.length, -'.json'.length));
    const idx = dateParam === null ? dates.length - 1 : dates.indexOf(dateParam);
    if (idx < 0) {
      return json({ error: 'No snapshot for date ' + dateParam }, 404);
    }

    const loaded = await loadSnapshot(env, keys[idx]);
    if (!loaded) {
      return json({ error: 'Snapshot not found in R2' }, 404);
    }
    const { manifest, snap } = loaded;

    // --- Previous snapshot (for the change column), if any ---
    const prevAsof = idx > 0 ? dates[idx - 1] : null;
    let prevSpread = null;
    if (prevAsof) {
      const prev = await loadSnapshot(env, keys[idx - 1]);
      if (prev) {
        prevSpread = new Map();
        for (const r of prev.snap.rows || []) {
          if (r.cusip && r.spread != null) prevSpread.set(r.cusip, r.spread);
        }
      }
    }

    const rows = (snap.rows || []).map((r) => {
      const before = prevSpread ? prevSpread.get(r.cusip) : undefined;
      const change =
        r.spread != null && before != null
          ? Math.round((r.spread - before) * 10) / 10
          : null;
      return { ...r, change };
    });

    // Return the snapshot rows plus the manifest counts (authoritative),
    // the available dates for the selector, and the previous date.
    return json(
      {
        asof: snap.asof || manifest.asof,
        prev_asof: prevAsof,
        dates,
        fetched: snap.fetched || null,
        source_count: manifest.source_count ?? rows.length,
        ranked_count: manifest.ranked_count ?? rows.filter((r) => !r.reason).length,
        rows,
      },
      200
    );
  } catch (e) {
    return json({ error: 'R2 read failed: ' + String((e && e.message) || e) }, 500);
  }
}
