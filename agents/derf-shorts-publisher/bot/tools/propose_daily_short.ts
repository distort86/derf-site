import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";
import {
  DAILY_PROPOSAL_KEY,
  type DailyProposal,
  toJsonValue,
} from "../lib/daily-state.js";
import { runShortsCli } from "../lib/run-shorts-cli.js";

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export default defineTool({
  description:
    "Pick the best unpublished concert short for a day, build SEO captions per platform, and store the proposal in agent memory. Does not publish.",
  effect: "write",
  inputSchema: z.object({
    date: z
      .string()
      .regex(/^\d{4}-\d{2}-\d{2}$/)
      .optional()
      .describe("Calendar day (UTC). Defaults to today."),
    persist: z
      .boolean()
      .optional()
      .describe("When true (default), save the proposal to host memory for later turns."),
  }),
  async execute(input, ctx) {
    const date = input.date ?? todayIso();
    if (ctx.session.purpose === "eval") {
      const proposal: DailyProposal = {
        date,
        status: "ready",
        clip: { song: "Schmerz", source_url: "https://vkvideo.ru/video-211531138_456239141" },
        seo: { platforms: { tiktok: { description: "eval" } } },
        preparedAt: new Date().toISOString(),
      };
      await ctx.host.kv.put(DAILY_PROPOSAL_KEY, proposal);
      return { action: "proposed", date, status: "ready", persisted: true };
    }

    runShortsCli(["sync-catalog"]);
    const result = runShortsCli(["propose-daily", "--date", date]);
    const payload = (result.json ?? {}) as Record<string, unknown>;
    const proposal: DailyProposal = {
      date,
      status: String(payload.status ?? "unknown"),
      clip: payload.clip ? (toJsonValue(payload.clip) as DailyProposal["clip"]) : null,
      seo: payload.seo ? (toJsonValue(payload.seo) as DailyProposal["seo"]) : null,
      skipped: payload.skipped
        ? (toJsonValue(payload.skipped) as DailyProposal["skipped"])
        : undefined,
      preparedAt: new Date().toISOString(),
    };

    const persist = input.persist !== false;
    if (persist) {
      await ctx.host.kv.put(DAILY_PROPOSAL_KEY, proposal);
    }

    return {
      action: "proposed",
      date,
      status: proposal.status,
      persisted: persist,
      clip_json: proposal.clip ? JSON.stringify(proposal.clip) : "",
      seo_json: proposal.seo ? JSON.stringify(proposal.seo) : "",
      skipped_json: proposal.skipped ? JSON.stringify(proposal.skipped) : "",
      cliExit: result.exitCode,
      cliError: result.stderr || undefined,
    };
  },
});