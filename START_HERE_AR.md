# بداية العمل — GOTHI Intelligence

<div dir="rtl" lang="ar">

هذا إثبات قيمة محلي ببيانات اصطناعية فقط. يتضمن Sprint 1 لوحة السعة، واستيراد الملفات، ومراجعة جودة البيانات، وسجل التشغيلات المحفوظة.

</div>

## تشغيل الخدمة المحلية

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000 --limit-concurrency 16 --no-access-log
```

<div dir="rtl" lang="ar">

في نافذة طرفية ثانية، نفّذ الأمرين التاليين من مجلد المشروع.

</div>

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

<div dir="rtl" lang="ar">

افتح <a href="http://127.0.0.1:5173/">لوحة السعة المحلية</a> واختر <strong>تشغيل العرض الاصطناعي</strong>. افتح <strong>جودة البيانات</strong> لمراجعة السجلات ومشاكل التحقق. يوضح <a href="README.md">دليل المشروع</a> خطوات استيراد ملف اصطناعي وأوامر التحقق.

تبقى النتائج مسودات للمراجعة البشرية. يتطلب استخدام البيانات المؤسسية أو نشر النظام أو رفع الكود إلى GitHub تفويضًا صريحًا.

</div>
