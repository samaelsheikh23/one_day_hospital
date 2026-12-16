// Server-to-server access only. The browser never receives the Worker token.
const model = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";

export default {
  async fetch(request, env) {
    if (request.method !== "POST" || new URL(request.url).pathname !== "/chat") {
      return new Response(null, { status: 404 });
    }
    const auth = request.headers.get("Authorization");
    if (!env.ASSISTANT_TOKEN || auth !== "Bearer " + env.ASSISTANT_TOKEN) {
      return new Response(null, { status: 401 });
    }
    const body = await request.json().catch(() => null);
    if (typeof body?.question !== "string" || body.question.length > 1000 ||
        typeof body?.context !== "string" || body.context.length > 12000) {
      return new Response(null, { status: 400 });
    }
    try {
      const result = await env.AI.run(model, {
        messages: [
          { role: "system", content: body.context },
          { role: "user", content: body.question },
        ],
        max_tokens: 280,
        temperature: 0.15,
      });
      return Response.json({ reply: result.response }, { headers: { "Cache-Control": "no-store" } });
    } catch {
      return new Response(null, { status: 503 });
    }
  },
};
