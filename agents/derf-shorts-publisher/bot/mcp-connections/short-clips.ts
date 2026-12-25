import { defineConnection } from "@grok/agent-sdk/connections";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");

export default defineConnection({
  command: "python3",
  args: ["-m", "tools.short_clips", "mcp"],
  cwd: repoRoot,
  advertiseTools: true,
});