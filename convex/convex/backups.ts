import { internalMutation, internalQuery } from "./_generated/server";
import { v } from "convex/values";

const KEEP = 30; // same as the clinic server's local copies

export const record = internalMutation({
  args: { filename: v.string(), size: v.number(), sha256: v.string(), ts: v.string(), storageId: v.id("_storage") },
  handler: async (ctx, a) => {
    const old = await ctx.db.query("backups").withIndex("by_filename", (q) => q.eq("filename", a.filename)).unique();
    if (old) {
      await ctx.storage.delete(old.storageId);
      await ctx.db.delete(old._id);
    }
    const id = await ctx.db.insert("backups", a);
    const all = await ctx.db.query("backups").withIndex("by_ts").order("desc").collect();
    for (const r of all.slice(KEEP)) {
      await ctx.storage.delete(r.storageId);
      await ctx.db.delete(r._id);
    }
    return id;
  },
});

export const list = internalQuery({
  args: {},
  handler: async (ctx) => {
    const rows = await ctx.db.query("backups").withIndex("by_ts").order("desc").take(500);
    return rows.map((r) => ({ filename: r.filename, size: r.size, sha256: r.sha256, ts: r.ts }));
  },
});

export const byFilename = internalQuery({
  args: { filename: v.string() },
  handler: async (ctx, { filename }) =>
    await ctx.db.query("backups").withIndex("by_filename", (q) => q.eq("filename", filename)).unique(),
});
