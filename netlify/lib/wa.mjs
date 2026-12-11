import { getStore } from "@netlify/blobs";

const GRAPH = "https://graph.facebook.com/v21.0";

// Farmers' phone numbers and farm locations. Private: never exposed by any function.
export function farmStore() {
  const s = getStore({ name: "farms", consistency: "strong" });
  return {
    get: (id) => s.get(id, { type: "json" }),
    put: (id, farm) => s.setJSON(id, farm),
    del: (id) => s.delete(id),
    async all() {
      const { blobs } = await s.list();
      const out = [];
      for (const b of blobs) out.push([b.key, await s.get(b.key, { type: "json" })]);
      return out;
    },
  };
}

async function post(body) {
  const r = await fetch(`${GRAPH}/${Netlify.env.get("WHATSAPP_PHONE_ID")}/messages`, {
    method: "POST",
    headers: { Authorization: `Bearer ${Netlify.env.get("WHATSAPP_TOKEN")}`, "Content-Type": "application/json" },
    body: JSON.stringify({ messaging_product: "whatsapp", ...body }),
  });
  if (!r.ok) throw new Error(`WhatsApp ${r.status}: ${await r.text()}`);
}

export const sendText = (to, text) => post({ to, type: "text", text: { body: text.slice(0, 4000) } });

// Weekly messages arrive outside WhatsApp's 24-hour window, so they need an approved template
// with one body variable {{1}}. Name and language come from env (default: drought_weekly, ar).
export const sendWeekly = (to, line) => {
  const name = Netlify.env.get("WHATSAPP_TEMPLATE");
  if (!name) return sendText(to, line);
  return post({
    to, type: "template",
    template: {
      name, language: { code: Netlify.env.get("WHATSAPP_TEMPLATE_LANG") || "ar" },
      components: [{ type: "body", parameters: [{ type: "text", text: line.slice(0, 900) }] }],
    },
  });
};
