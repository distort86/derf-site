import { defineTool } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";
import { DAILY_APPROVAL_KEY } from "../lib/daily-state.js";
import { repoRoot } from "../lib/repo.js";
import { runShortsCli } from "../lib/run-shorts-cli.js";
import path from "node:path";

export default defineTool({
  description:
    "Render the approved daily clip to vertical MP4 (ffmpeg). Requires owner approval and media files under media_root.",
  effect: "write",
  inputSchema: z.object({
    media_root: z
      .string()
      .describe("Directory of downloaded VK masters, e.g. /Users/you/derf-media/vk"),
    set_dir: z.string().optional().describe("Output clip set directory."),
    dry_run: z.boolean().optional(),
  }),
  async execute(input, ctx) {
    const approval = await ctx.host.kv.get(DAILY_APPROVAL_KEY);
    if (
      !approval ||
      typeof approval !== "object" ||
      !("approved" in approval) ||
      !(approval as { approved: boolean }).approved
    ) {
      return { action: "refused", reason: "owner approval missing; call approve_daily_short first" };
    }

    const planPath = path.join(repoRoot(), "brand", "short-clips", "daily-plan.yaml");
    const defaultSet = path.join(
      "/tmp/derf-short-clips",
      `daily-${new Date().toISOString().slice(0, 10)}`,
    );
    const setDir = input.set_dir ?? defaultSet;
    const args = [
      "render-set",
      "--plan",
      planPath,
      "--output-dir",
      setDir,
      "--media-root",
      input.media_root,
    ];
    if (input.dry_run) {
      args.push("--dry-run");
    }
    const result = runShortsCli(args);
    return {
      action: "render",
      ok: result.ok,
      set_dir: setDir,
      payload_json: JSON.stringify(result.json ?? result.stdout),
      stderr: result.stderr || undefined,
    };
  },
});