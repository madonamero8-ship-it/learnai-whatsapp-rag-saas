/**
 * Cloudflare Worker entrypoint for Learn AI Academy — WhatsApp RAG & Booking SaaS Demo.
 * Serves static command-center assets via ASSETS binding and provides structured JSON
 * edge health & architecture metadata endpoints.
 */

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const requestId = crypto.randomUUID();

    if (url.pathname === "/api/health") {
      const payload = {
        status: "ok",
        service: "Learn AI Academy — WhatsApp RAG & Booking SaaS",
        worker: "rag-whatsapp-saas-demo",
        edge_region: request.cf?.colo || "global",
        timestamp: new Date().toISOString(),
        request_id: requestId,
        repository: "https://github.com/madonamero8-ship-it/learnai-whatsapp-rag-saas",
        academy: "https://tantajobs.com"
      };
      console.log(
        JSON.stringify({
          level: "info",
          event: "edge_health_check",
          request_id: requestId,
          colo: payload.edge_region,
          path: url.pathname
        })
      );
      return new Response(JSON.stringify(payload, null, 2), {
        status: 200,
        headers: {
          "content-type": "application/json; charset=utf-8",
          "cache-control": "no-store",
          "x-request-id": requestId
        }
      });
    }

    const assetResponse = await env.ASSETS.fetch(request);
    if (assetResponse.status === 404 && !url.pathname.startsWith("/api/")) {
      const fallbackUrl = new URL("/index.html", url.origin);
      return env.ASSETS.fetch(new Request(fallbackUrl, request));
    }

    const headers = new Headers(assetResponse.headers);
    headers.set("x-content-type-options", "nosniff");
    headers.set("x-frame-options", "SAMEORIGIN");
    headers.set("referrer-policy", "strict-origin-when-cross-origin");

    return new Response(assetResponse.body, {
      status: assetResponse.status,
      statusText: assetResponse.statusText,
      headers
    });
  }
};
