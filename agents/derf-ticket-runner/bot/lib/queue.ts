/** One open GitHub issue the runner can see. */
export type TrackedIssue = {
  number: number;
  title: string;
  url: string;
  labels: readonly string[];
};

/** Work the runner has already handed to one cloud agent. */
export type ActiveWork = {
  issueNumber: number;
  agentId: string;
  phase: "running" | "awaiting-merge";
  prUrl?: string;
};

export const SKIP_LABEL = "agent:skip";
export const RUNNING_LABEL = "agent:running";
export const FAILED_LABEL = "agent:failed";
export const DONE_LABEL = "agent:done";

export const QUEUE_KEY = "queue";

/**
 * Issues the runner starts first. Issue 11 is the concert on 19 December 2026.
 * Issue 8 closes unauthenticated catalog writes before later tickets add
 * content through those routes. Issues 16 and 17 land before 18 because the
 * four-language ticket rewrites the same dictionaries. Issue 10 untracks
 * node_modules last, so earlier pull requests do not conflict with a
 * repository-wide deletion.
 */
export const PRIORITY_ORDER = [
  11, 8, 1, 3, 2, 4, 5, 6, 7, 9, 12, 13, 14, 15, 16, 17, 18, 10,
] as const;

const BLOCKING_LABELS = [SKIP_LABEL, DONE_LABEL, FAILED_LABEL, RUNNING_LABEL];

/** The open issue that stops the queue until a person labels it agent:skip. */
export function blockingFailure(
  issues: readonly TrackedIssue[],
): TrackedIssue | undefined {
  return issues.find(
    (issue) =>
      issue.labels.includes(FAILED_LABEL) && !issue.labels.includes(SKIP_LABEL),
  );
}

/** The next issue that has no runner label. Unknown numbers follow the list, in numeric order. */
export function pickNextIssue(
  issues: readonly TrackedIssue[],
): TrackedIssue | undefined {
  const ready = issues.filter(
    (issue) => !BLOCKING_LABELS.some((label) => issue.labels.includes(label)),
  );
  return ready.sort(byPriority)[0];
}

function byPriority(left: TrackedIssue, right: TrackedIssue): number {
  const leftRank = rank(left.number);
  const rightRank = rank(right.number);
  if (leftRank !== rightRank) {
    return leftRank - rightRank;
  }
  return left.number - right.number;
}

function rank(issueNumber: number): number {
  const index = PRIORITY_ORDER.indexOf(
    issueNumber as (typeof PRIORITY_ORDER)[number],
  );
  return index === -1 ? PRIORITY_ORDER.length + issueNumber : index;
}

/** Read the durable queue record. A malformed record is an empty queue. */
export function readQueueState(value: unknown): { active?: ActiveWork } {
  if (value === null || typeof value !== "object" || !("active" in value)) {
    return {};
  }
  const active = value.active;
  if (active === null || typeof active !== "object") {
    return {};
  }
  if (
    !("issueNumber" in active) ||
    typeof active.issueNumber !== "number" ||
    !("agentId" in active) ||
    typeof active.agentId !== "string" ||
    !("phase" in active) ||
    (active.phase !== "running" && active.phase !== "awaiting-merge")
  ) {
    return {};
  }
  const prUrl =
    "prUrl" in active && typeof active.prUrl === "string"
      ? active.prUrl
      : undefined;
  return {
    active: {
      issueNumber: active.issueNumber,
      agentId: active.agentId,
      phase: active.phase,
      ...(prUrl === undefined ? {} : { prUrl }),
    },
  };
}

/** Pull-request number from a GitHub pull request URL. */
export function pullNumber(url: string): number | undefined {
  const match = /\/pull\/(\d+)(?:$|[^\d])/.exec(url);
  if (match === null) {
    return undefined;
  }
  return Number(match[1]);
}
