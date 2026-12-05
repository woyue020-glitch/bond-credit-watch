// functions/api/data.js — password-gated real snapshot API for bond-credit-watch.
// Reads the latest manifest + snapshot JSON from the private R2 bucket via the
// BOND_R2 binding. The browser never holds R2 credentials and never talks to
// R2 directly. The password is checked against the BOND_PASSWORD Pages secret
// (set via wrangler / dashboard; never committed to the repo).
export async function onRequest(context) {
  const { request, env } = context;
  const url = new URL(request.url);

  // --- Password gate ---
  const supplied =
    request.headers.get('X-Bond-Password') || url.searchParams.get('pw') || '';
  if (!env.BOND_PASSWORD || supplied !== env.BOND_PASSWORD) {
    return new Response(JSON.stringify({ error: 'Unauthorized' }), {
      status: 401,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
    });
  }

  // --- Read latest manifest from R2 ---
  if (!env.BOND_R2) {
    return new Response(JSON.stringify({ error: 'R2 binding not configured' }), {
      status: 500,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
    });
  }
  try {
    const listed = await env.BOND_R2.list({ prefix: 'daily/manifests/', limit: 1000 });
    const keys = (listed.objects || []).map((o) => o.key).filter((k) => /daily\/manifests\/\d{4}-\d{2}-\d{2}\.json$/.test(k)).sort();
    if (!keys.length) {
      return new Response(JSON.stringify({ error: 'No snapshot manifest found in R2' }), {
        status: 404,
        headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
      });
    }
    const manifestKey = keys[keys.length - 1];
    const manifestObj = await env.BOND_R2.get(manifestKey);
    if (!manifestObj) {
      return new Response(JSON.stringify({ error: 'Manifest not found in R2' }), {
        status: 404,
        headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
      });
    }
    const manifest = await manifestObj.json();
    const snapshotKey = manifest && manifest.files && manifest.files.snapshot && manifest.files.snapshot.key;
    if (!snapshotKey) {
      return new Response(JSON.stringify({ error: 'Manifest has no snapshot key' }), {
        status: 500,
        headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
      });
    }
    const snapObj = await env.BOND_R2.get(snapshotKey);
    if (!snapObj) {
      return new Response(JSON.stringify({ error: 'Snapshot not found in R2' }), {
        status: 404,
        headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
      });
    }
    const snap = await snapObj.json();
    // Return the snapshot rows plus the manifest counts (authoritative).
    return new Response(
      JSON.stringify({
        asof: snap.asof || manifest.asof,
        fetched: snap.fetched || null,
        source_count: manifest.source_count ?? snap.rows.length,
        ranked_count: manifest.ranked_count ?? snap.rows.filter((r) => !r.reason).length,
        rows: snap.rows || [],
      }),
      {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
      }
    );
  } catch (e) {
    return new Response(JSON.stringify({ error: 'R2 read failed: ' + String((e && e.message) || e) }), {
      status: 500,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
    });
  }
}
