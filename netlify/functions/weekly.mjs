// Every Thursday 04:00 UTC = 07:00 Riyadh. Scheduled functions stop after 30 s,
// so this only starts the background job that does the work.
export default async (req, context) => {
  const key = Netlify.env.get("WHATSAPP_VERIFY_TOKEN");
  if (!key) return;
  await fetch(`${context.site.url}/.netlify/functions/weekly-run`, { method: "POST", headers: { "x-weekly-key": key } });
};
export const config = { schedule: "0 4 * * 4" };
