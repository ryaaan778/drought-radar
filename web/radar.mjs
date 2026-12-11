// Drought Radar core logic, shared by the website and the WhatsApp functions.
// Free, keyless data: Sentinel-2 (Microsoft Planetary Computer) and ERA5-Land (Open-Meteo).
// The Python package in bot/ mirrors these rules for command-line use.

export const TITLES = {
  green: "الحقل بخير",
  amber: "انتبه للحقل",
  red: "تنبيه جفاف",
  bare: "ما في زرع واضح",
  unknown: "ما قدرنا نقرأ الأرض",
};

// General, well-established water-saving practices. No fertilizer or pesticide advice.
export const ACTIONS = {
  green: ["استمر على جدول الري الحالي.", "افحص خطوط التنقيط مرة في الأسبوع."],
  amber: ["اسقِ في الليل أو الصبح بدري عشان يقل التبخر.", "افحص خطوط التنقيط والرشاشات وصلّح أي تسريب."],
  red: [
    "زد الري على هذا الحقل هالأسبوع، ويكون في الليل أو الصبح بدري.",
    "افحص المضخة وخطوط الري اليوم، وغطِّ التربة حول النبات بقش أو مخلفات نباتية عشان تحفظ الرطوبة.",
  ],
  bare: ["إذا كان الحقل مزروع، أرسل الموقع من وسط الحقل."],
  unknown: ["بنحاول مرة ثانية قريب."],
};

export const GUIDANCE_NOTE =
  "هذي نصائح عامة. لنصيحة تناسب محصولك تواصل مع مكتب الإرشاد الزراعي في وزارة البيئة والمياه والزراعة.";

const OPEN_METEO = "https://archive-api.open-meteo.com/v1/archive";
const PC_SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search";
const PC_STATS = "https://planetarycomputer.microsoft.com/api/data/v1/item/statistics";

const ymd = (d) => d.toISOString().slice(0, 10);
const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;

async function getJSON(url, body) {
  const r = await fetch(url, body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {});
  if (!r.ok) throw new Error(`${r.status} ${url.split("?")[0]}`);
  return r.json();
}

// ---------- soil moisture (ERA5-Land via Open-Meteo, ~9 km, ~5 day delay) ----------
export function summarizeSoil(hourly) {
  const months = {}, vals = [];
  hourly.time.forEach((t, i) => {
    const v = hourly.soil_moisture_0_to_7cm[i];
    if (v == null) return;
    (months[t.slice(0, 7)] ??= []).push(v);
    vals.push(v);
  });
  const monthly = Object.keys(months).sort().map((k) => [k, +mean(months[k]).toFixed(4)]);
  return {
    monthly,
    now: vals.length ? +mean(vals.slice(-168)).toFixed(4) : null,
    avg: monthly.length ? mean(monthly.map((m) => m[1])) : null,
  };
}

export async function soil(lat, lon, today = new Date()) {
  const end = new Date(today.getTime() - 6 * 864e5);
  const start = new Date(Date.UTC(end.getUTCFullYear(), end.getUTCMonth() - 11, 1));
  const q = new URLSearchParams({
    latitude: lat.toFixed(4), longitude: lon.toFixed(4),
    start_date: ymd(start), end_date: ymd(end),
    hourly: "soil_moisture_0_to_7cm", timezone: "GMT",
  });
  return summarizeSoil((await getJSON(`${OPEN_METEO}?${q}`)).hourly);
}

// ---------- vegetation (Sentinel-2 L2A via Planetary Computer, 10-20 m) ----------
export function fieldPolygon(lat, lon, r = 150) {
  const a = r / 111320, b = r / (111320 * Math.max(Math.cos((lat * Math.PI) / 180), 0.2));
  return { type: "Polygon", coordinates: [[[lon - b, lat - a], [lon + b, lat - a], [lon + b, lat + a], [lon - b, lat + a], [lon - b, lat - a]]] };
}

export function firstMean(o) {
  if (o && typeof o === "object") {
    if (typeof o.mean === "number") return o.mean;
    for (const v of Object.values(o)) {
      const m = firstMean(v);
      if (m != null) return m;
    }
  }
  return null;
}

async function indexMean(id, geom, a, b) {
  const base = `${PC_STATS}?collection=sentinel-2-l2a&item=${encodeURIComponent(id)}&assets=${a}&assets=${b}`;
  const tries = [
    `${base}&asset_as_band=true&expression=${encodeURIComponent(`(${a}-${b})/(${a}+${b})`)}`,
    `${base}&expression=${encodeURIComponent(`(${a}_b1-${b}_b1)/(${a}_b1+${b}_b1)`)}`,
  ];
  for (const u of tries) {
    try {
      const m = firstMean(await getJSON(u, { type: "Feature", properties: {}, geometry: geom }));
      if (m != null && m >= -1 && m <= 1) return +m.toFixed(3);
    } catch { /* try the next expression style */ }
  }
  return null;
}

export async function vegetation(lat, lon, maxScenes = 4) {
  const end = new Date(), start = new Date(Date.now() - 75 * 864e5);
  const s = await getJSON(PC_SEARCH, {
    collections: ["sentinel-2-l2a"],
    intersects: { type: "Point", coordinates: [lon, lat] },
    datetime: `${ymd(start)}T00:00:00Z/${ymd(end)}T23:59:59Z`,
    query: { "eo:cloud_cover": { lt: 20 } },
    sortby: [{ field: "datetime", direction: "desc" }],
    limit: 8,
  });
  const geom = fieldPolygon(lat, lon), out = [];
  for (const f of (s.features || []).slice(0, maxScenes)) {
    const ndvi = await indexMean(f.id, geom, "B08", "B04");
    if (ndvi == null) continue;
    out.push({ date: f.properties.datetime.slice(0, 10), ndvi, ndmi: await indexMean(f.id, geom, "B08", "B11") });
  }
  return out;
}

export async function readFarm(lat, lon) {
  const [so, sc] = await Promise.all([soil(lat, lon).catch(() => null), vegetation(lat, lon).catch(() => [])]);
  return { lat, lon, soil: so, scenes: sc };
}

// ---------- rules ----------
export function evaluate({ soil: so, scenes }) {
  const sc = (scenes || []).filter((s) => s.ndvi != null);
  const soilLow = !!(so && so.now != null && so.avg && so.now < 0.7 * so.avg);
  const base = { soilNow: so?.now ?? null };
  if (!sc.length) return { ...base, level: "unknown", reason: "الغيوم أو عطل مؤقت منعنا نشوف الحقل هالمرة." };
  const now = sc[0], old = sc.length > 1 ? sc[sc.length - 1] : null;
  const drop = old ? old.ndvi - now.ndvi : 0;
  Object.assign(base, { ndvi: now.ndvi, ndmi: now.ndmi, date: now.date });
  if (now.ndvi < 0.15 && (!old || old.ndvi < 0.15))
    return { ...base, level: "bare", reason: "الأرض في هذا الموقع شكلها بدون زرع حاليا." };
  const dry = now.ndmi != null && now.ndmi < 0;
  if ((dry && drop > 0.08) || drop > 0.15 || (soilLow && drop > 0.05))
    return { ...base, level: "red", reason: `خضرة الحقل نزلت ${Math.round(drop * 100)}% في آخر أسابيع، والنبات يبين عليه العطش.` };
  if (drop > 0.05 || (now.ndmi != null && now.ndmi < 0.1) || soilLow)
    return { ...base, level: "amber", reason: "النبات بدأ يبين عليه شوية عطش، أو التربة أجف من العادة." };
  return { ...base, level: "green", reason: "الخضرة ورطوبة النبات طبيعية." };
}

export function reportText(alert, farmName = "مزرعتك") {
  const acts = ACTIONS[alert.level].map((a, i) => `${i + 1}. ${a}`).join("\n");
  return `رادار الجفاف: ${farmName}\nالحالة: ${TITLES[alert.level]}\n${alert.reason}\n\nوش تسوي:\n${acts}\n\n${GUIDANCE_NOTE}`;
}

// One line, no newlines: WhatsApp template parameters can't hold line breaks.
export function oneLine(alert) {
  return `${TITLES[alert.level]}. ${alert.reason} ${ACTIONS[alert.level][0]}`.replace(/\s+/g, " ").trim();
}

// ---------- chat ----------
export const HELP =
  "هلا! أنا رادار الجفاف، خدمة مجانية.\n" +
  "أرسل لي موقع مزرعتك: اضغط المشبك ثم «الموقع» ثم «إرسال موقعك الحالي» وأنت داخل الحقل.\n" +
  "وأرسل لك كل أسبوع حالة الحقل ووش تسوي.";
export const SAVED = "تم حفظ مزرعتك. بيوصلك تقرير كل أسبوع. لإيقاف التقارير اكتب: إيقاف";
export const STOPPED = "تم إيقاف التقارير. أرسل موقعك في أي وقت عشان ترجع.";
export const NO_FARM = "ما عندي موقع مزرعتك. أرسل الموقع من داخل الحقل.";
const STATUS = new Set(["حالة", "الحالة", "تقرير", "status"]);
const STOP = new Set(["إيقاف", "ايقاف", "وقف", "stop"]);

// store: { get(id), put(id, farm), del(id) } (async). reader: (lat, lon) => reading.
export async function handleMessage(msg, store, reader = readFarm) {
  if (msg.lat != null && msg.lon != null) {
    if (!(msg.lat >= 16 && msg.lat <= 33 && msg.lon >= 34 && msg.lon <= 56))
      return "الموقع هذا خارج المملكة. الخدمة حاليا للمزارع داخل السعودية.";
    await store.put(msg.from, { lat: msg.lat, lon: msg.lon, since: new Date().toISOString() });
    return `${SAVED}\n\n${reportText(evaluate(await reader(msg.lat, msg.lon)))}`;
  }
  const word = (msg.text || "").trim().toLowerCase();
  if (STOP.has(word)) {
    await store.del(msg.from);
    return STOPPED;
  }
  if (STATUS.has(word)) {
    const farm = await store.get(msg.from);
    if (!farm) return NO_FARM;
    return reportText(evaluate(await reader(farm.lat, farm.lon)));
  }
  return HELP;
}

// WhatsApp Cloud API webhook payload -> [{ id, from, text? , lat?, lon? }]
export function parseWebhook(payload) {
  const out = [];
  for (const e of payload?.entry || [])
    for (const c of e.changes || [])
      for (const m of c.value?.messages || []) {
        if (m.type === "location") out.push({ id: m.id, from: m.from, lat: +m.location.latitude, lon: +m.location.longitude });
        else out.push({ id: m.id, from: m.from, text: m.type === "text" ? m.text.body : "" });
      }
  return out;
}
