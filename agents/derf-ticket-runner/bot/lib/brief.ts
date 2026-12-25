import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { TrackedIssue } from "./queue.js";

const skillPath = join(
  dirname(fileURLToPath(import.meta.url)),
  "../skills/issue-worker.md",
);

/** Prompt for the one cloud agent that implements `issue`. */
export function issueBrief(issue: TrackedIssue): string {
  const skill = readFileSync(skillPath, "utf8");
  return `${skill}

## This issue

- Number: ${issue.number}
- Title: ${issue.title}
- URL: ${issue.url}
- Issues live on: https://github.com/DERFBand/derf-site
- Push the branch to: https://github.com/distort86/derf-site
- Pull request base repository: DERFBand/derf-site
- Pull request base branch: main
- Pull request head: distort86:issue-${issue.number}
- Branch to push: issue-${issue.number}
`;
}
