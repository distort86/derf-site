import { defineSchedule } from "@grok/agent-sdk/schedules";

/** 10:00 Europe/Moscow — prepare today's proposal in KV (07:00 UTC). */
export default defineSchedule({
  cron: "0 7 * * *",
  async run({ callTool }) {
    const outcome = await callTool("propose_daily_short", { persist: true });
    if (outcome.isError) {
      throw new Error(outcome.errorMessage ?? "propose_daily_short failed");
    }
  },
});