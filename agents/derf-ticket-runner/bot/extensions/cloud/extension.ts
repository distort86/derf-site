import cursorCloudAgents from "@grok/agent-sdk/extensions/cursor-cloud-agents";

const repository = "https://github.com/distort86/derf-site";

export default cursorCloudAgents({
  needsApproval: false,
  model: {
    id: "grok-4.7",
    params: [{ id: "reasoning_effort", value: "high" }],
  },
  cloud: {
    repos: [{ url: repository, startingRef: "main" }],
    autoCreatePR: false,
    skipReviewerRequest: true,
  },
  refuseSession: (session) =>
    session.purpose === "eval"
      ? "Eval sessions cannot launch cloud agents."
      : undefined,
});
