import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

export default defineSchema({
  backups: defineTable({
    filename: v.string(),
    size: v.number(),
    sha256: v.string(),
    ts: v.string(),
    storageId: v.id("_storage"),
  }).index("by_ts", ["ts"]).index("by_filename", ["filename"]),
});
