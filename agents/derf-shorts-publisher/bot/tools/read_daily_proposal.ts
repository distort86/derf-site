import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";
import { DAILY_APPROVAL_KEY, DAILY_PROPOSAL_KEY } from "../lib/daily-state.js";

export default defineTool({
  description: "Read the stored daily short proposal and whether the owner already approved it.",
  effect: "read",
  inputSchema: z.object({}),
  async execute(_input, ctx) {
    const [proposal, approval] = await Promise.all([
      ctx.host.kv.get(DAILY_PROPOSAL_KEY),
      ctx.host.kv.get(DAILY_APPROVAL_KEY),
    ]);
    return { proposal: proposal ?? null, approval: approval ?? null };
  },
});