# استوديو استخراج الويب ببايثون | Python Web Scraping Studio

**المبرمج مرتضى / Programmer Mortada**

## العربية

أداة حقيقية لاستخراج البيانات من HTML بمحددات CSS، تعمل بالكامل في المتصفح، مع أداة بايثون CLI حقيقية (`scraper_studio.py`، مكتبة قياسية فقط).

### الميزات الحقيقية
- الصق HTML أو ارفعه أو حمّل نموذجاً تجريبياً مُعلَّماً بوضوح (شارة SAMPLE ظاهرة قرب لوحة التحكم والنتائج حتى تعدّل HTML أو ترفع/تجلب غيره، والتصدير من النموذج ينبّهك)؛ HTML الملصق/المرفوع يُحلَّل محلياً بـ `DOMParser` ويبقى على جهازك، أما الجلب بالرابط فيتصل بالموقع المستهدف والأسئلة العامة لصابونة AI تُرسل إلى خادم صابونة (بيانات مشروعك المحلية لا تُرسل).
- منشئ حقول: اسم + محدد CSS + نوع استخراج (نص / سمة / innerHTML) + تنظيف Regex اختياري (دلالة Regex: مجموعة الالتقاط ١ إن وُجدت ومطابقت، وإلا حذف كل المطابقات)، مع محدد صف للعناصر المتكررة. أخطاء المحددات والـRegex والأسماء المكررة/الفارغة تظهر بصدق ولا تُستبدل بنجاح مزيّف، والجدول والتصدير يعتمدان لقطة الاستخراج (مع تنبيه «قديم» عند تغيير الحقول بعده).
- لوحة تحكم بارزة: 8 مؤشرات محسوبة فعلياً (صفوف، حقول، اكتمال ٪ برقم عشري، خلايا فارغة، مكررات، متوسط طول النص، متانة المحددات، حجم HTML/عدد العناصر) + رسم أعمدة لاكتمال كل حقل + رسم دائري لأنواع الاستخراج + سجل أحداث.
- تقييم متانة كل محدد (الحقول + محدد الصف) مع الأسباب — تقدير إرشادي (heuristic) لثبات المحدد، ليس قياساً مضموناً (id وdata-testid يكافآن؛ nth-* والسلاسل العميقة والوسوم العامة تُخصم).
- كشف الصفوف المكررة وخيار إزالتها عند التصدير.
- فاحص `robots.txt` حقيقي: مجموعات User-agent (مطابقة رمز المجموعة داخل سلسلة UA، الأطول يفوز، `*` احتياطي، دمج المجموعات المكررة لنفس الوكيل)، أطول قاعدة Allow/Disallow مطابقة (Allow تتغلب عند التعادل)، Crawl-delay (غير الصالح/السالب يُتجاهل مع تنبيه)، وحكم مسموح/محظور مع القاعدة المطابقة. القواعد المعبأة مسبقاً في الواجهة مثال توضيحي فقط.
- مخطط صفحات: نمط `{page}` + بداية/نهاية/خطوة/تأخير ← قائمة روابط حقيقية (حد 5000 رابط) وطلبات ووقت مقدّران (الوقت بين أول وآخر طلب).
- توليد كود: BeautifulSoup وScrapy وstdlib من حقولك الحالية، يشمل تنظيف Regex وحلقة الصفحات مع التأخير وإزالة المكرر إن فعّلتها، نسخ وتنزيل `.py`.
- تصدير CSV (BOM ‏UTF-8 واقتباس صحيح وحماية من حقن الصيغ) وJSON، تصدير/استيراد إعدادات JSON مع تحقق كامل قبل أي تغيير، حفظ/تحميل `localStorage` (الإعدادات فقط، لا البيانات).
- محاولة جلب بالرابط (http/https فقط، مهلة 15 ثانية، حد 5MB) مع رسالة CORS/HTTP صادقة عند الفشل — لا نجاح مزيّف أبداً.
- ثنائي اللغة عربي RTL / إنجليزي LTR بالكامل، ومساعد صابونة AI (كرة حمراء بعينين تتبعان المؤشر) يجيب عن المشروع وبياناتك الحالية محلياً، والأسئلة العامة عبر خادم صابونة.
- أخلاقياً: احترم دائماً `robots.txt` وشروط استخدام المواقع وحدود المعدل.

### طريقة الاستخدام
1. افتح `index.html` في المتصفح (أو رابط المعاينة بعد النشر).
2. الصق HTML أو ارفع ملفاً أو اضغط «تحميل نموذج تجريبي».
3. حدّد محدد الصف (مثل `.product`) وأضف الحقول بمحدداتها وأنواعها.
4. اضغط «استخراج البيانات» وراجع لوحة التحكم والجدول ومتانة المحددات.
5. صدّر CSV/JSON، أو افحص robots.txt، أو خطّط الصفحات، أو ولّد كود بايثون وانسخه/نزّله.

### أداة بايثون CLI
```bash
python3 scraper_studio.py --file page.html --row ".product" \
  --field "title=.title" --field "price=.price" --field "link=a.link:href" \
  --format csv --out output.csv

python3 scraper_studio.py --url "https://example.com/products" --row ".product" \
  --field "title=.title" --format json --delay 1 --robots-check

# الحقول الكاملة (نوع/سمة/Regex) وإزالة المكرر:
python3 scraper_studio.py --file page.html --row ".product" --dedupe \
  --fields-json '[{"name":"price","selector":".price","type":"text","regex":"([0-9.]+)"},{"name":"desc","selector":".desc","type":"html"}]' \
  --format csv --out output.csv
```
يدعم محرك محددات CSS فرعياً حقيقياً: الوسم، `*`، `.class`، `#id`، `tag.class`، `[attr]` (شاملاً السمات المنطقية)، `[attr=value]` (اقتباس مزدوج/مفرد/بدون)، `[attr*=v]`، `[attr^=v]`، `[attr$=v]`، `[attr~=v]`، `[attr|=v]`، النسل، الابن `>`، مجموعات الفاصلة بترتيب المستند، `:nth-of-type(n)`، `:nth-child(n)`، `:first-child`، `:last-child` — وغير المدعوم يعطي خطأ نظيفاً (خروج 2، بلا traceback). صيغة `--field name=selector[:attr]` قديمة للتوافق؛ عند أي التباس استخدم `--fields-json`.
سلوك robots بالضبط: عند `--url` يُفحص `robots.txt` دائماً إلا مع `--ignore-robots` (يطبع تحذيراً ويتخطى الفحص)؛ `--robots-check` هو الشكل الصريح لنفس الفحص. إذا حظر robots الرابط رُفض الجلب (خروج 2). إذا تعذّرت قراءة robots طُبع تحذير صريح، ويستمر الجلب فقط إذا لم يُعطَ `--robots-check` صراحة، ويُرفض إذا أُعطي. Crawl-delay الصالح يرفع التأخير الفعلي إلى الأكبر بين `--delay` وقيمته. روابط http/https فقط، وحد الاستجابة/الملف 10MB. CSV بترميز UTF-8 مع BOM وحماية من حقن الصيغ.

### رابط المعاينة
https://murtaza-omr.github.io/python-web-scraping-studio/

---

## English

A real HTML data-extraction tool using CSS selectors, running fully in the browser, plus a real Python CLI (`scraper_studio.py`, stdlib only).

### Real features
- Paste/upload HTML or load a clearly-labeled sample (a SAMPLE badge stays by the dashboard/results until you edit/upload/fetch other HTML, and exporting from the sample warns you); pasted/uploaded HTML is parsed locally with `DOMParser` and stays on your device, while fetch-by-URL contacts the target site and general Sabouna AI questions go to the Sabouna server (your local project data is not sent).
- Field builder: name + CSS selector + extraction type (text / attribute / innerHTML) + optional regex cleanup (regex semantics: capture group 1 if present and matched, otherwise remove all matches), with a row selector for repeating items. Selector/regex/duplicate-or-empty-name errors are shown honestly, never overwritten by fake success, and table/export use the extraction snapshot (with a stale note if you change fields afterwards).
- Prominent dashboard: 8 truly computed metrics (rows, fields, completeness % to one decimal, empty cells, duplicates, avg text length, selector robustness, HTML size/element count) + per-field completeness bar chart + extraction-type donut + event log.
- Per-selector robustness scoring (fields + row selector) with reasons — a heuristic estimate of selector stability, not a guaranteed measurement (id/data-testid rewarded; nth-*, deep chains, generic tags penalized).
- Duplicate-row detection with dedupe-on-export toggle.
- Real `robots.txt` checker: User-agent groups (group token contained in the UA string, longest token wins, `*` fallback, duplicate groups for the same agent merged), longest-match Allow/Disallow (Allow wins ties), Crawl-delay (invalid/negative ignored with a note), allowed/blocked verdict with matched rule. The prefilled rules in the UI are only an example.
- Pagination planner: `{page}` pattern + start/end/step/delay → real URL list (5000-URL cap), estimated requests and first-to-last-request time.
- Code generation: BeautifulSoup, Scrapy, and stdlib scripts from your current fields, including regex cleanup, the pagination loop with delay, and dedupe if enabled; copy + download `.py`.
- CSV export (UTF-8 BOM, proper quoting, formula-injection guard) and JSON; config export/import JSON validated fully before any state changes; `localStorage` save/load (config only, not data).
- Fetch-by-URL attempt (http/https only, 15s timeout, 5 MB cap) with an honest CORS/HTTP error on failure — never faked success.
- Fully bilingual Arabic RTL / English LTR, with the Sabouna AI assistant (red ball, eyes follow the pointer) answering project and live-data questions locally, general questions via the Sabouna server.
- Ethics: always respect `robots.txt`, site Terms of Service, and rate limits.

### How to use
1. Open `index.html` in a browser (or the preview link after publishing).
2. Paste HTML, upload a file, or click "Load labeled sample".
3. Set the row selector (e.g. `.product`) and add fields with selectors/types.
4. Click "Extract data" and review the dashboard, table, and selector robustness.
5. Export CSV/JSON, check robots.txt, plan pagination, or generate Python code to copy/download.

### Python CLI
```bash
python3 scraper_studio.py --file page.html --row ".product" \
  --field "title=.title" --field "price=.price" --field "link=a.link:href" \
  --format csv --out output.csv

python3 scraper_studio.py --url "https://example.com/products" --row ".product" \
  --field "title=.title" --format json --delay 1 --robots-check

# Full fields (type/attr/regex) and dedupe:
python3 scraper_studio.py --file page.html --row ".product" --dedupe \
  --fields-json '[{"name":"price","selector":".price","type":"text","regex":"([0-9.]+)"},{"name":"desc","selector":".desc","type":"html"}]' \
  --format csv --out output.csv
```
Real CSS-selector subset engine: tag, `*`, `.class`, `#id`, `tag.class`, `[attr]` (including boolean attrs), `[attr=value]` (double/single/unquoted), `[attr*=v]`, `[attr^=v]`, `[attr$=v]`, `[attr~=v]`, `[attr|=v]`, descendant, child `>`, comma groups in document order, `:nth-of-type(n)`, `:nth-child(n)`, `:first-child`, `:last-child` — anything unsupported is a clean error (exit 2, no traceback). Legacy `--field name=selector[:attr]` is kept for compatibility; use `--fields-json` for anything ambiguous.
Exact robots behaviour: for `--url`, robots.txt is always checked unless `--ignore-robots` is given (prints a warning and skips the check); `--robots-check` is the explicit form of the same check. If robots disallows the URL, fetching is refused (exit 2). If robots.txt cannot be read, a loud warning is printed; fetching then proceeds only when `--robots-check` was NOT given explicitly, and is refused when it was. A valid Crawl-delay raises the effective delay to max(`--delay`, crawl-delay). http/https URLs only; response/file cap 10 MB. CSV is UTF-8 with BOM and formula-injection guard.

### Preview link
https://murtaza-omr.github.io/python-web-scraping-studio/

---

## التواصل | Contact
- Instagram: [@hd34](https://instagram.com/hd34)
- هاتف / Phone: [+17633422732](tel:+17633422732)
- هاتف / Phone: [+447576061496](tel:+447576061496)

**المبرمج مرتضى / Programmer Mortada**
