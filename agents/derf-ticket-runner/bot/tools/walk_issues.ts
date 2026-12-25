import {
  cancelCloudAgent,
  getCloudAgent,
  launchCloudAgent,
} from "@grok/agent-sdk/extensions/cursor-cloud-agents";
import { defineTool, type ToolContext } from "@grok/agent-sdk/tools";
import * as z from "zod/v4";
import { issueBrief } from "../lib/brief.js";
import {
  addLabel,
  commentOnce,
  ensureRunnerLabels,
  findPullRequest,
  launchedAgentId,
  listOpenIssues,
  pullRequest,
  removeLabel,
  type PullRequestState,
} from "../lib/github.js";
import {
  DONE_LABEL,
  FAILED_LABEL,
  QUEUE_KEY,
  RUNNING_LABEL,
  SKIP_LABEL,
  type ActiveWork,
  type TrackedIssue,
  blockingFailure,
  pickNextIssue,
  pullNumber,
  readQueueState,
} from "../lib/queue.js";

const REPOSITORY = "https://github.com/distort86/derf-site";

type Report = Record<string, string | number | null>;

export default defineTool({
  description:
    "Advance the DERFBand/derf-site issue queue by one step. The half-hour schedule calls this. A person calls it only to run the queue now.",
  effect: "write",
  inputSchema: z.object({}),
  async execute(_input, ctx) {
    if (ctx.session.purpose === "eval") {
      return { action: "skipped", reason: "eval" };
    }

    await ensureRunnerLabels();
    const issues = await listOpenIssues();
    const stored = readQueueState(await ctx.host.kv.get(QUEUE_KEY));
    const active = await currentWork(issues, stored.active);

    if (active.kind === "blocked") {
      return active.report;
    }
    if (active.kind === "working") {
      const step = await reconcile(ctx, issues, active.work);
      if (step.kind === "keep") {
        await ctx.host.kv.put(QUEUE_KEY, { active: step.work });
        return step.report;
      }
      await ctx.host.kv.delete(QUEUE_KEY);
      if (step.kind === "blocked") {
        return step.report;
      }
    }

    const blocked = blockingFailure(await listOpenIssues());
    if (blocked !== undefined) {
      return {
        action: "blocked",
        issue: blocked.number,
        reason: `${FAILED_LABEL} is set. Add ${SKIP_LABEL} on that issue to continue.`,
      };
    }

    const next = pickNextIssue(await listOpenIssues());
    if (next === undefined) {
      return { action: "idle" };
    }
    const launched = await startAgent(ctx, next, `bc-${crypto.randomUUID()}`);
    return {
      action: "launched",
      issue: next.number,
      agentId: launched.agentId,
      url: launched.url,
    };
  },
});

type Current =
  | { kind: "none" }
  | { kind: "working"; work: ActiveWork }
  | { kind: "blocked"; report: Report };

async function currentWork(
  issues: readonly TrackedIssue[],
  stored: ActiveWork | undefined,
): Promise<Current> {
  if (stored !== undefined) {
    return { kind: "working", work: stored };
  }
  const running = issues.find((issue) => issue.labels.includes(RUNNING_LABEL));
  if (running === undefined) {
    return { kind: "none" };
  }
  const agentId = await launchedAgentId(running.number);
  if (agentId === undefined) {
    return {
      kind: "blocked",
      report: {
        action: "blocked",
        issue: running.number,
        reason: `${RUNNING_LABEL} has no launch comment. Add ${SKIP_LABEL} or restore the cloud agent id.`,
      },
    };
  }
  return {
    kind: "working",
    work: { issueNumber: running.number, agentId, phase: "running" },
  };
}

type Step =
  | { kind: "keep"; work: ActiveWork; report: Report }
  | { kind: "clear" }
  | { kind: "blocked"; report: Report };

async function reconcile(
  ctx: ToolContext,
  issues: readonly TrackedIssue[],
  work: ActiveWork,
): Promise<Step> {
  const issue = issues.find((item) => item.number === work.issueNumber);
  if (issue === undefined) {
    await stopIfStillRunning(ctx, work.agentId);
    return { kind: "clear" };
  }
  if (work.phase === "awaiting-merge") {
    return reviewPullRequest(work);
  }

  try {
    const agent = await getCloudAgent(work.agentId);
    if (!isStopped(agent.status)) {
      return {
        kind: "keep",
        work,
        report: {
          action: "waiting",
          issue: work.issueNumber,
          agentId: work.agentId,
          status: agent.status,
          url: agent.url,
        },
      };
    }
    if (agent.status !== "finished") {
      return block(work, agent.status);
    }
    const pull =
      agent.prUrl === undefined
        ? await findPullRequest(work.issueNumber)
        : await namedPullRequest(agent.prUrl);
    if (pull === undefined) {
      return block(work, "no pull request");
    }
    return reviewPullRequest({ ...work, phase: "awaiting-merge", prUrl: pull.url });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    if (!/not found|404/i.test(message)) {
      throw error;
    }
    const launched = await startAgent(ctx, issue, work.agentId);
    return {
      kind: "keep",
      work,
      report: {
        action: "launched",
        issue: issue.number,
        agentId: launched.agentId,
        url: launched.url,
      },
    };
  }
}

async function reviewPullRequest(work: ActiveWork): Promise<Step> {
  const number = work.prUrl === undefined ? undefined : pullNumber(work.prUrl);
  const pull =
    number === undefined
      ? await findPullRequest(work.issueNumber)
      : await pullRequest(number);
  if (pull === undefined) {
    return block(work, "missing pull request");
  }
  if (pull.merged) {
    await removeLabel(work.issueNumber, RUNNING_LABEL);
    await addLabel(work.issueNumber, DONE_LABEL);
    await commentOnce(
      work.issueNumber,
      "derf-ticket-runner: merged",
      `derf-ticket-runner: merged ${pull.url}`,
    );
    return { kind: "clear" };
  }
  if (!pull.open) {
    return block(work, `${pull.url} closed without a merge`);
  }
  await commentOnce(
    work.issueNumber,
    "derf-ticket-runner: pull-request",
    `derf-ticket-runner: pull request ${pull.url}. The next issue starts after this one is merged.`,
  );
  return {
    kind: "keep",
    work: { ...work, phase: "awaiting-merge", prUrl: pull.url },
    report: { action: "awaiting-merge", issue: work.issueNumber, prUrl: pull.url },
  };
}

async function startAgent(
  ctx: ToolContext,
  issue: TrackedIssue,
  agentId: string,
): Promise<{ agentId: string; url: string }> {
  const work: ActiveWork = { issueNumber: issue.number, agentId, phase: "running" };
  await ctx.host.kv.put(QUEUE_KEY, { active: work });
  await addLabel(issue.number, RUNNING_LABEL);
  try {
    const launched = await launchCloudAgent(ctx, {
      agentId,
      name: `DERF issue #${issue.number}`,
      prompt: issueBrief(issue),
      cloud: {
        repos: [{ url: REPOSITORY, startingRef: "main" }],
        autoCreatePR: false,
        skipReviewerRequest: true,
      },
      model: {
        id: "grok-4.7",
        params: [{ id: "reasoning_effort", value: "high" }],
      },
    });
    await commentOnce(
      issue.number,
      `derf-ticket-runner: launched ${launched.agentId}`,
      [
        `derf-ticket-runner: launched ${launched.agentId}`,
        launched.url,
        "This is a separate Grok Build chat for this issue only. The next issue starts after its pull request is merged.",
      ].join("\n\n"),
    );
    return { agentId: launched.agentId, url: launched.url };
  } catch (error) {
    await removeLabel(issue.number, RUNNING_LABEL);
    await ctx.host.kv.delete(QUEUE_KEY);
    throw error;
  }
}

async function namedPullRequest(url: string): Promise<PullRequestState | undefined> {
  const number = pullNumber(url);
  if (number === undefined) {
    return undefined;
  }
  return pullRequest(number);
}

async function block(work: ActiveWork, reason: string): Promise<Step> {
  await removeLabel(work.issueNumber, RUNNING_LABEL);
  await addLabel(work.issueNumber, FAILED_LABEL);
  await commentOnce(
    work.issueNumber,
    `derf-ticket-runner: failed ${work.agentId}`,
    `derf-ticket-runner: failed ${work.agentId}. ${reason}. The queue is paused on this issue.`,
  );
  return {
    kind: "blocked",
    report: { action: "blocked", issue: work.issueNumber, reason },
  };
}

async function stopIfStillRunning(ctx: ToolContext, agentId: string): Promise<void> {
  try {
    const agent = await getCloudAgent(agentId);
    if (!isStopped(agent.status)) {
      await cancelCloudAgent(ctx, agentId);
    }
  } catch {
    // The agent is already gone. The queue can take the next issue.
  }
}

function isStopped(status: string): boolean {
  return status === "finished" || status === "error" || status === "expired";
}
