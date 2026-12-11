# ربط رادار الجفاف بواتساب

الموقع والبوت كلهم على Netlify (مجاني). البوت جاهز على الرابط:
`https://YOUR-SITE.netlify.app/api/whatsapp`

الخطوات اللي باقية يسويها صاحب المشروع بحسابه:

1. سوّ حساب مطور في Meta for Developers (developers.facebook.com)، ثم تطبيق جديد من نوع Business، وأضف له منتج WhatsApp.
2. من صفحة WhatsApp > API Setup خذ:
   - **Phone number ID**
   - **Access token** (للتجربة مؤقت 24 ساعة، وللتشغيل الدائم سو System User token من Business Settings)
   - من App settings > Basic خذ **App secret**
3. في Netlify: Site configuration > Environment variables، أضف (النطاق Functions):
   - `WHATSAPP_TOKEN` = الـ Access token
   - `WHATSAPP_PHONE_ID` = Phone number ID
   - `WHATSAPP_VERIFY_TOKEN` = أي كلمة سر تختارها
   - `WHATSAPP_APP_SECRET` = App secret
   ثم اعمل Redeploy.
4. في Meta: WhatsApp > Configuration > Webhook:
   - Callback URL: `https://YOUR-SITE.netlify.app/api/whatsapp`
   - Verify token: نفس `WHATSAPP_VERIFY_TOKEN`
   - اشترك في حقل `messages`.
5. التقرير الأسبوعي يطلع كل خميس الساعة 7 الصبح بتوقيت الرياض. لأنه يوصل بعد أكثر من 24 ساعة من آخر رسالة للمزارع، واتساب يطلب **قالب رسالة معتمد**:
   - في WhatsApp Manager > Message templates سو قالب اسمه `drought_weekly`، الفئة Utility، اللغة Arabic، والنص:
     `تقرير مزرعتك الأسبوعي من رادار الجفاف: {{1}} للتفاصيل اكتب: حالة`
   - بعد ما ينقبل أضف في Netlify: `WHATSAPP_TEMPLATE` = `drought_weekly`
6. للتجربة: رقم Meta التجريبي يرسل بس للأرقام اللي تضيفها في قائمة المستلمين. للإطلاق للكل تحتاج رقم واتساب أعمال حقيقي وتوثيق النشاط التجاري عند Meta.

ملاحظات:
- لا تحط أي توكن أو كلمة سر في الكود أو في المحادثات. مكانها إعدادات Netlify فقط.
- Meta تحاسب على بعض أنواع الرسائل حسب الدولة. راجع أسعار Meta الحالية قبل التوسع.
- أرقام المزارعين ومواقعهم تنحفظ في Netlify Blobs (مخزن خاص للموقع)، وما يعرضها أي رابط.

---

## English summary
Site and bot both run on Netlify. Create a Meta developer app with the WhatsApp product, put `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_VERIFY_TOKEN` and `WHATSAPP_APP_SECRET` in Netlify environment variables (Functions scope), redeploy, then register `https://YOUR-SITE.netlify.app/api/whatsapp` as the webhook and subscribe to `messages`. For the weekly report, get a Utility template with one `{{1}}` variable approved and set `WHATSAPP_TEMPLATE`. The Python package in `bot/` mirrors the same logic for command-line use and self-hosting.
