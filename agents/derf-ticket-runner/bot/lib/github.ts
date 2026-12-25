import { execFile } from "node:child_process";
import { promisify } from "node:util";
import {
  DONE_LABEL,
  FAILED_LABEL,
  RUNNING_LABEL,
  SKIP_LABEL,
  type TrackedIssue,
} from "./queue.js";

const execFileAsync = promisify(execFile);

const OWNER = "DERFBand";
const REPO = "derf-site";
const ROOT = `repos/${OWNER}/${REPO}`;

export type PullRequestState = {
  number: number;
  url: string;
  merged: boolean;
  open: boolean;
};

const LABEL_COLORS: Record<string, string> = {
  [RUNNING_LABEL]: "1d76db",
  [FAILED_LABEL]: "b60205",
  [SKIP_LABEL]: "cfd3d7",
  [DONE_LABEL]: "0e8a16",
};

type GhResult = { stdout: string; stderr: string; code: number };

/** `gh api` as the signed-in GitHub user. A missing route returns code 1. */
async function gh(args: readonly string[]): Promise<GhResult> {
  try {
    const { stdout, stderr } = await execFileAsync("gh", ["api", ...args], {
      maxBuffer: 10_000_000,
    });
    return { stdout, stderr, code: 0 };
  } catch (error) {
    const failed = error as { stdout?: string; stderr?: string; code?: number };
    return {
      stdout: failed.stdout ?? "",
      stderr: failed.stderr ?? (error instanceof Error ? error.message : String(error)),
      code: failed.code ?? 1,
    };
  }
}

function json<T>(result: GhResult): T {
  if (result.code !== 0) {
    throw new Error(result.stderr.trim() || `gh api failed (${result.code})`);
  }
  return JSON.parse(result.stdout) as T;
}

type RawIssue = {
  number: number;
  title: string;
  html_url: string;
  pull_request?: unknown;
  labels: Array<{ name?: string } | string>;
};

/** Open issues only. Pull requests returned by the issues API are omitted. */
export async function listOpenIssues(): Promise<TrackedIssue[]> {
  const data = json<RawIssue[]>(
    await gh([`${ROOT}/issues?state=open&per_page=100`]),
  );
  return data
    .filter((issue) => issue.pull_request === undefined)
    .map((issue) => ({
      number: issue.number,
      title: issue.title,
      url: issue.html_url,
      labels: issue.labels.flatMap((label) => {
        if (typeof label === "string") {
          return [label];
        }
        return label.name === undefined ? [] : [label.name];
      }),
    }));
}

/** Create the runner labels when the repository does not have them yet. */
export async function ensureRunnerLabels(): Promise<void> {
  await Promise.all(
    Object.entries(LABEL_COLORS).map(async ([name, color]) => {
      const existing = await gh([`${ROOT}/labels/${encodeURIComponent(name)}`]);
      if (existing.code === 0) {
        return;
      }
      const created = await gh([
        "--method",
        "POST",
        `${ROOT}/labels`,
        "-f",
        `name=${name}`,
        "-f",
        `color=${color}`,
        "-f",
        "description=Set by derf-ticket-runner.",
      ]);
      if (created.code !== 0) {
        throw new Error(created.stderr.trim() || `could not create label ${name}`);
      }
    }),
  );
}

export async function addLabel(issueNumber: number, name: string): Promise<void> {
  const result = await gh([
    "--method",
    "POST",
    `${ROOT}/issues/${issueNumber}/labels`,
    "-f",
    `labels[]=${name}`,
  ]);
  if (result.code !== 0) {
    throw new Error(result.stderr.trim() || `could not add ${name}`);
  }
}

export async function removeLabel(issueNumber: number, name: string): Promise<void> {
  await gh([
    "--method",
    "DELETE",
    `${ROOT}/issues/${issueNumber}/labels/${encodeURIComponent(name)}`,
  ]);
}

type RawComment = { body?: string };

/**
 * Post `body` once. A later walk sees `marker` in an existing comment and
 * does not post again.
 */
export async function commentOnce(
  issueNumber: number,
  marker: string,
  body: string,
): Promise<void> {
  const comments = json<RawComment[]>(
    await gh([`${ROOT}/issues/${issueNumber}/comments?per_page=100`]),
  );
  if (comments.some((comment) => (comment.body ?? "").includes(marker))) {
    return;
  }
  const result = await gh([
    "--method",
    "POST",
    `${ROOT}/issues/${issueNumber}/comments`,
    "--raw-field",
    `body=${body}`,
  ]);
  if (result.code !== 0) {
    throw new Error(result.stderr.trim() || "could not comment");
  }
}

/** Cloud agent id recorded by an earlier launch comment, when the queue record was lost. */
export async function launchedAgentId(issueNumber: number): Promise<string | undefined> {
  const comments = json<RawComment[]>(
    await gh([`${ROOT}/issues/${issueNumber}/comments?per_page=100`]),
  );
  for (const comment of comments) {
    const match = /derf-ticket-runner: launched (bc-[0-9a-f-]+)/i.exec(comment.body ?? "");
    if (match !== null) {
      return match[1];
    }
  }
  return undefined;
}

type RawPull = {
  number: number;
  html_url: string;
  body: string | null;
  state: string;
  merged_at: string | null;
  merged?: boolean;
  head: { ref: string };
};

/** A pull request whose branch or body names this issue. */
export async function findPullRequest(
  issueNumber: number,
): Promise<PullRequestState | undefined> {
  const pulls = json<RawPull[]>(
    await gh([`${ROOT}/pulls?state=all&per_page=50&sort=updated&direction=desc`]),
  );
  const branch = `issue-${issueNumber}`;
  const marker = `Fixes #${issueNumber}`;
  const match = pulls.find(
    (pull) => pull.head.ref === branch || (pull.body ?? "").includes(marker),
  );
  if (match === undefined) {
    return undefined;
  }
  return toPull(match);
}

export async function pullRequest(pullNumber: number): Promise<PullRequestState> {
  return toPull(json<RawPull>(await gh([`${ROOT}/pulls/${pullNumber}`])));
}

function toPull(pull: RawPull): PullRequestState {
  return {
    number: pull.number,
    url: pull.html_url,
    merged: pull.merged === true || pull.merged_at !== null,
    open: pull.state === "open",
  };
}
