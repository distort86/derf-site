import path from "node:path";
import { fileURLToPath } from "node:url";

const agentBotDir = path.dirname(fileURLToPath(import.meta.url));

/** Repository root (derf-site) containing brand/short-clips and tools/. */
export function repoRoot(): string {
  return path.resolve(agentBotDir, "../../../..");
}

export function shortsCliPath(): string {
  return path.join(repoRoot(), "tools", "short-clips");
}