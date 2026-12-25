import { defineAgent } from "@grok/agent-sdk";

export default defineAgent({
  name: "DERF ticket runner",
  description:
    "Walks open GitHub issues on DERFBand/derf-site and launches one Grok Build cloud agent per issue.",
  model: {
    id: "grok-4.7",
    params: [
      { id: "reasoning_effort", value: "high" },
      { id: "fast", value: "true" },
    ],
  },
});
