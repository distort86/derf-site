import { defineEval } from "@grok/agent-sdk/evals";

export default defineEval({
  tags: ["smoke"],
  description: "A status question reads the queue and does not launch an agent.",
  async test(t) {
    await t.send(
      "What issue would the queue start next? Use the preview_queue tool and reply with the issue number.",
    );
    t.succeeded();
    t.calledTool("preview_queue");
  },
});
