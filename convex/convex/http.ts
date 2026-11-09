import { httpRouter } from "convex/server";
import { httpAction } from "./_generated/server";
import { internal } from "./_generated/api";

// Encrypted Kakara PMS backups. Every route requires the shared secret in the X-Backup-Secret header.
// The files are AES-256-GCM encrypted on the clinic server; Convex never sees the key or patient data.
const http = httpRouter();

function authorized(req: Request): boolean {
  const secret = process.env.BACKUP_SECRET;
  const got = req.headers.get("x-backup-secret") ?? "";
  if (!secret || got.length !== secret.length) return false;
  let diff = 0;
  for (let i = 0; i < secret.length; i++) diff |= secret.charCodeAt(i) ^ got.charCodeAt(i);
  return diff === 0;
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

async function sha256hex(buf: ArrayBuffer): Promise<string> {
  const d = await crypto.subtle.digest("SHA-256", buf);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

http.route({
  path: "/backup",
  method: "POST",
  handler: httpAction(async (ctx, req) => {
    if (!authorized(req)) return json({ error: "unauthorized" }, 401);
    const filename = req.headers.get("x-filename") ?? "";
    if (!/^kakara-[0-9TZ-]+\.db\.gz\.kkb$/.test(filename)) return json({ error: "bad filename" }, 400);
    const buf = await req.arrayBuffer();
    const sha = await sha256hex(buf);
    const claimed = req.headers.get("x-sha256");
    if (claimed && claimed !== sha) return json({ error: "checksum mismatch" }, 400);
    const storageId = await ctx.storage.store(new Blob([buf], { type: "application/octet-stream" }));
    const ts = new Date().toISOString();
    await ctx.runMutation(internal.backups.record, { filename, size: buf.byteLength, sha256: sha, ts, storageId });
    return json({ ok: true, filename, size: buf.byteLength, sha256: sha, ts });
  }),
});

http.route({
  path: "/backups",
  method: "GET",
  handler: httpAction(async (ctx, req) => {
    if (!authorized(req)) return json({ error: "unauthorized" }, 401);
    return json({ backups: await ctx.runQuery(internal.backups.list, {}) });
  }),
});

http.route({
  path: "/backup",
  method: "GET",
  handler: httpAction(async (ctx, req) => {
    if (!authorized(req)) return json({ error: "unauthorized" }, 401);
    const filename = new URL(req.url).searchParams.get("filename") ?? "";
    const row = await ctx.runQuery(internal.backups.byFilename, { filename });
    if (!row) return json({ error: "not found" }, 404);
    const blob = await ctx.storage.get(row.storageId);
    if (!blob) return json({ error: "file missing" }, 404);
    return new Response(blob, {
      headers: { "content-type": "application/octet-stream", "x-sha256": row.sha256, "x-filename": row.filename },
    });
  }),
});

export default http;
