// Background job (up to 15 min): one report per saved farm.
import { evaluate, oneLine, readFarm } from "../../web/radar.mjs";
import { farmStore, sendWeekly } from "../lib/wa.mjs";

export default async (req) => {
  const key = Netlify.env.get("WHATSAPP_VERIFY_TOKEN");
  if (!key || req.headers.get("x-weekly-key") !== key) return;
  for (const [phone, farm] of await farmStore().all()) {
    if (!farm) continue;
    try {
      await sendWeekly(phone, oneLine(evaluate(await readFarm(farm.lat, farm.lon))));
    } catch (e) {
      console.error("weekly failed for one farm", e.message);
    }
    await new Promise((r) => setTimeout(r, 1500)); // gentle on the free data services
  }
};
export const config = { background: true };
