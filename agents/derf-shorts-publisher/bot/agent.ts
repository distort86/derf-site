import { defineAgent } from "@grok/agent-sdk";
import { fileURLToPath } from "node:url";
import path from "node:path";

const agentDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(agentDir, "../../..");

export default defineAgent({
  name: "D.E.R.F. Shorts",
  description:
    "Daily concert short: propose the best unpublished clip, agree SEO captions with you, render, and publish TikTok → YouTube → VK → Instagram.",
  model: {
    id: "grok-4.7",
    params: [
      { id: "reasoning_effort", value: "high" },
      { id: "fast", value: "true" },
    ],
  },
  local: {
    cwd: repoRoot,
  },
});