import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";
import { listOpenIssues } from "../lib/github.js";
import {
  QUEUE_KEY,
  blockingFailure,
  pickNextIssue,
  readQueueState,
} from "../lib/queue.js";

export default defineTool({
  description:
    "Read the DERFBand/derf-site issue queue. Does not launch an agent or write to GitHub.",
  effect: "read",
  inputSchema: z.object({}),
  async execute(_input, ctx) {
    if (ctx.session.purpose === "eval") {
      return {
        action: "eval",
        nextIssue: 11,
        title: "Add the two December 2026 shows from the VK wall",
      };
    }
    const [issues, stored] = await Promise.all([
      listOpenIssues(),
      ctx.host.kv.get(QUEUE_KEY),
    ]);
    const state = readQueueState(stored);
    const blocked = blockingFailure(issues);
    const next = pickNextIssue(issues);
    return {
      action: "preview",
      active: state.active ?? null,
      blockedIssue: blocked?.number ?? null,
      nextIssue: next?.number ?? null,
      nextTitle: next?.title ?? null,
      openIssues: issues.map((issue) => issue.number),
    };
  },
});
