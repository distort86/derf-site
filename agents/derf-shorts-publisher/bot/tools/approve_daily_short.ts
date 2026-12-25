import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";
import fs from "node:fs";
import path from "node:path";
import {
  DAILY_APPROVAL_KEY,
  DAILY_PROPOSAL_KEY,
  type DailyApproval,
} from "../lib/daily-state.js";
import { repoRoot } from "../lib/repo.js";

const PLATFORMS = ["tiktok", "youtube", "vk", "instagram"] as const;

export default defineTool({
  description:
    "Record owner approval for today's short and mark the daily plan row approved. Required before render or publish.",
  effect: "write",
  inputSchema: z.object({
    approved: z.boolean(),
    date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
    owner_note: z.string().optional(),
    platforms: z
      .array(z.enum(PLATFORMS))
      .optional()
      .describe("Platforms to include in the publish wave. Defaults to all four."),
  }),
  async execute(input, ctx) {
    const stored = await ctx.host.kv.get(DAILY_PROPOSAL_KEY);
    const date =
      input.date ??
      (stored && typeof stored === "object" && "date" in stored
        ? String((stored as { date: string }).date)
        : new Date().toISOString().slice(0, 10));

    const approval: DailyApproval = {
      date,
      approved: input.approved,
      approvedAt: new Date().toISOString(),
      ownerNote: input.owner_note,
      platforms: input.platforms ?? [...PLATFORMS],
    };
    await ctx.host.kv.put(DAILY_APPROVAL_KEY, approval);

    if (input.approved) {
      const planPath = path.join(repoRoot(), "brand", "short-clips", "daily-plan.yaml");
      if (fs.existsSync(planPath)) {
        const text = fs.readFileSync(planPath, "utf-8");
        const patched = text.replace("approved: false", "approved: true");
        fs.writeFileSync(planPath, patched, "utf-8");
      }
    }

    return { action: input.approved ? "approved" : "rejected", approval };
  },
});