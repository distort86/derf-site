import { githubChannel } from "@grok/agent-sdk/channels/github";

/**
 * The schedule walks issues. Pull request and comment events do not start a
 * second conversation: a cloud agent already owns the branch.
 */
export default githubChannel({
  botName: "derf-ticket-runner",
  cursorAccount: {
    repos: ["DERFBand/derf-site"],
    permissions: "pr-write",
  },
  onPullRequest: () => null,
  onComment: () => null,
});
