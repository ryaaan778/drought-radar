# مصادر البيانات / Data sources

| Source | Used for | Key needed | Resolution | Notes |
|---|---|---|---|---|
| Sentinel-2 L2A (Planetary Computer STAC + data API) | NDVI (B08,B04), NDMI (B08,B11) | No | 10-20 m, every ~5 days | Cloud filter < 20%, last 75 days, mean over a ~300 m square around the pin |
| ERA5-Land via Open-Meteo archive | Soil moisture 0-7 cm and 28-100 cm | No | ~9 km, ~5 day delay | Regional signal only |
| Esri World Imagery | Map background on the website | No | - | Attribution shown on the map |

## المياه الجوفية (GRACE) / Groundwater

GRACE / GRACE-FO من NASA يقيس تغير مخزون المياه (بما فيها الجوفية) بدقة تقريبا 300 كم. التحميل من NASA Earthdata (PO.DAAC) يحتاج حساب Earthdata مجاني، لذلك ما انضاف تلقائيا. الخطوة الجاية:
1. صاحب المشروع يسوي حساب Earthdata مجاني.
2. سكربت شهري يحمّل GRACE Mascon ويحسب اتجاه كل منطقة إدارية.
3. يظهر سطر واحد في التقرير مثل: «مخزون المياه في منطقتك نازل مقارنة بالسنة الماضية».

حتى ذلك الحين، البوت يقرأ رطوبة الطبقة العميقة 28-100 سم من ERA5-Land كمؤشر مساعد.

GRACE needs a free NASA Earthdata login, so it is planned, not automatic. Until then, ERA5-Land 28-100 cm soil moisture is collected as a helper signal.
