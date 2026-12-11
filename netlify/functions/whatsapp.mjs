// WhatsApp Cloud API webhook: https://YOUR-SITE.netlify.app/api/whatsapp
// Env vars (set in Netlify > Site configuration > Environment variables, scope Functions):
//   WHATSAPP_TOKEN, WHATSAPP_PHONE_ID, WHATSAPP_VERIFY_TOKEN, WHATSAPP_APP_SECRET (recommended)
import { getStore } from "@netlify/blobs";
import { handleMessage, parseWebhook } from "../../web/radar.mjs";
import { farmStore, sendText } from "../lib/wa.mjs";

async function validSignature(raw, header) {
  const secret = Netlify.env.get("WHATSAPP_APP_SECRET");
  if (!secret) return true; // optional, but strongly recommended
  if (!header?.startsWith("sha256=")) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(raw)));
  const hex = [...sig].map((b) => b.toString(16).padStart(2, "0")).join("");
  return hex === header.slice(7);
}

export default async (req, context) => {
  const url = new URL(req.url);
  if (req.method === "GET") {
    const ok = url.searchParams.get("hub.mode") === "subscribe" &&
      url.searchParams.get("hub.verify_token") === Netlify.env.get("WHATSAPP_VERIFY_TOKEN");
    return ok ? new Response(url.searchParams.get("hub.challenge") || "") : new Response("forbidden", { status: 403 });
  }
  const raw = await req.text();
  if (!(await validSignature(raw, req.headers.get("x-hub-signature-256")))) return new Response("bad signature", { status: 401 });
  let payload;
  try { payload = JSON.parse(raw); } catch { return new Response("bad json", { status: 400 }); }

  const work = (async () => {
    const seen = getStore({ name: "seen-messages", consistency: "strong" });
    const store = farmStore();
    for (const msg of parseWebhook(payload)) {
      const { modified } = await seen.set(msg.id, "1", { onlyIfNew: true }); // Meta retries: answer once
      if (!modified) continue;
      try {
        await sendText(msg.from, await handleMessage(msg, store));
      } catch (e) {
        console.error("reply failed", e);
      }
    }
  })();
  context.waitUntil(work); // reply 200 fast; satellite reads can take a few seconds
  return new Response("ok");
};

export const config = { path: "/api/whatsapp", method: ["GET", "POST"] };
