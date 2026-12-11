# ربط البوت بواتساب / Connecting WhatsApp

البوت جاهز من ناحية المنطق (`bot/drought_radar/bot.py`) ومحول WhatsApp Cloud API (`bot/drought_radar/whatsapp_cloud.py`). الخطوات اللي باقية يسويها صاحب المشروع بحسابه:

1. سوّ تطبيق في Meta for Developers وأضف منتج WhatsApp.
2. خذ رقم الهاتف التجريبي (Phone number ID) ورمز الوصول (Access token).
3. شغّل الخادم:
   ```bash
   cd bot && pip install flask
   export WHATSAPP_TOKEN=... WHATSAPP_PHONE_ID=... WHATSAPP_VERIFY_TOKEN=any-secret FARMS_FILE=farms.json
   python -m drought_radar.whatsapp_cloud
   ```
   أي استضافة مجانية تدعم Python تكفي في البداية (Render أو Railway أو Fly.io أو جهاز خاص).
4. في إعدادات Webhook عند Meta حط الرابط `https://YOUR-HOST/webhook` ونفس `WHATSAPP_VERIFY_TOKEN`، واشترك في `messages`.
5. التقرير الأسبوعي: شغّل `python -m drought_radar weekly --store farms.json --send` مرة في الأسبوع (cron).

ملاحظات:
- واتساب يسمح بالرد الحر خلال 24 ساعة من آخر رسالة للمزارع. التقرير الأسبوعي خارج هذي المدة يحتاج **قالب رسالة معتمد** من Meta. قدّم قالب بسيط مثل: «تقرير مزرعتك الأسبوعي جاهز: {{1}}».
- Meta تحاسب على بعض أنواع الرسائل حسب الدولة. راجع أسعار Meta الحالية قبل التشغيل الواسع.
- بديل بدون Meta: نفس `handle()` يشتغل مع Telegram أو SMS، تحتاج بس محول صغير.

English: the chat logic is platform-independent. Create your own Meta app, set the four environment variables above, run the Flask webhook, register it in Meta's webhook settings, and run the weekly job with cron. Proactive weekly messages outside the 24-hour window need an approved message template.
