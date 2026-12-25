import { defineSchedule } from "@grok/agent-sdk/schedules";

/** One queue step every half hour. A running cloud agent makes the step a no-op. */
export default defineSchedule({
  cron: "*/30 * * * *",
  async run({ callTool }) {
    const outcome = await callTool("walk_issues", {});
    if (outcome.isError) {
      throw new Error(outcome.errorMessage ?? "walk_issues failed");
    }
  },
});
