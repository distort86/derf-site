import { defineTool } from "@grok/agent-sdk/tools";
import { spawnSync } from "node:child_process";
import * as z from "zod/v4";
import path from "node:path";
import fs from "node:fs";
import { DAILY_APPROVAL_KEY, DAILY_PROPOSAL_KEY } from "../lib/daily-state.js";
import { repoRoot } from "../lib/repo.js";

const PLATFORMS = ["tiktok", "youtube", "vk", "instagram"] as const;

export default defineTool({
  description:
    "Preview or publish the rendered daily short to approved platforms. Live upload needs confirm=true and platform secrets. VK Russian promo beyond the clip caption still needs separate owner approval.",
  effect: "write",
  inputSchema: z.object({
    set_dir: z.string(),
    confirm: z.boolean().optional().describe("When true, actually upload. Default is preview only."),
    platforms: z.array(z.enum(PLATFORMS)).optional(),
    file: z.string().optional().describe("MP4 basename in out/. Defaults from daily plan."),
  }),
  async execute(input, ctx) {
    const approval = await ctx.host.kv.get(DAILY_APPROVAL_KEY);
    if (
      !approval ||
      typeof approval !== "object" ||
      !("approved" in approval) ||
      !(approval as { approved: boolean }).approved
    ) {
      return { action: "refused", reason: "owner approval missing" };
    }

    const platforms =
      input.platforms ??
      ((approval as { platforms?: string[] }).platforms as typeof PLATFORMS | undefined) ??
      [...PLATFORMS];

    const captionsPath = path.join(input.set_dir, "captions.json");
    if (!fs.existsSync(captionsPath)) {
      return { action: "refused", reason: `captions.json missing in ${input.set_dir}; render first` };
    }

    const proposal = await ctx.host.kv.get(DAILY_PROPOSAL_KEY);
    let file = input.file;
    if (!file && proposal && typeof proposal === "object" && "clip" in proposal) {
      const clip = (proposal as { clip?: { output_file?: string } }).clip;
      file = clip?.output_file;
    }
    if (!file) {
      const payload = JSON.parse(fs.readFileSync(captionsPath, "utf-8")) as {
        clips?: Array<{ file: string }>;
      };
      file = payload.clips?.[0]?.file;
    }
    if (!file) {
      return { action: "refused", reason: "could not resolve mp4 file name" };
    }

    const root = repoRoot();
    const args = [
      "-m",
      "tools.short_clips",
      "publish-set",
      "--set-dir",
      input.set_dir,
      ...platforms.flatMap((p) => ["--platform", p]),
    ];
    if (input.confirm) {
      args.push("--confirm");
    }

    const completed = spawnSync("python3", args, {
      cwd: root,
      encoding: "utf-8",
    });
    const stdout = (completed.stdout ?? "").trim();
    if (input.confirm && completed.status === 0) {
      const sync = spawnSync(
        path.join(root, "tools", "short-clips"),
        ["sync-ledger", "--set-dir", input.set_dir],
        { encoding: "utf-8", cwd: root },
      );
      return {
        action: "published",
        platforms: [...platforms],
        file,
        result_json: stdout,
        ledger_sync: sync.status === 0,
      };
    }

    return {
      action: input.confirm ? "publish_failed" : "preview",
      platforms: [...platforms],
      file,
      exitCode: completed.status ?? 1,
      result_json: stdout,
      stderr: completed.stderr?.trim() || undefined,
    };
  },
});