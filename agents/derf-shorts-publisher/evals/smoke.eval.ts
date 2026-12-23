import { defineEval, includes } from "@grok/agent-sdk/evals";

export default defineEval({
  tags: ["smoke", "shorts"],
  cases: [
    {
      id: "propose",
      description: "Daily proposal stores KV without publishing.",
      async test(t) {
        await t.send(
          "Подготовь сегодняшний шорт: предложи один клип и покажи SEO для TikTok и YouTube. Не публикуй.",
        );
        t.succeeded();
        t.calledTool("propose_daily_short");
        t.notCalledTool("publish_short_wave");
        t.check(t.reply, includes(/SEO|TikTok|YouTube|Schmerz|D\.E\.R\.F\./i));
      },
    },
  ],
});