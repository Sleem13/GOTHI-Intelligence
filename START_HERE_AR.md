# بداية العمل — GOTHI Intelligence

<div dir="rtl" lang="ar">

هذا إثبات قيمة محلي ببيانات اصطناعية فقط. يضيف Sprint 2 حسابات محلية ودليل مؤشرات وتقارير عربية مرتبطة بالأدلة، مع مراجعة بشرية وتصدير PDF وExcel.

</div>

## تشغيل الخدمة المحلية

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
$env:GOTHI_BOOTSTRAP_ADMIN = 'demo-admin'
$secret = Read-Host 'اختر كلمة مرور محلية جديدة لا تقل عن 14 حرفاً' -AsSecureString
$env:GOTHI_BOOTSTRAP_PASSWORD = [Net.NetworkCredential]::new('', $secret).Password
python -m uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000 --limit-concurrency 16 --no-access-log
Remove-Item Env:GOTHI_BOOTSTRAP_PASSWORD
```

<div dir="rtl" lang="ar">

في نافذة طرفية ثانية، نفّذ الأمرين التاليين من مجلد المشروع.

</div>

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

<div dir="rtl" lang="ar">

افتح <a href="http://127.0.0.1:5173/">لوحة السعة المحلية</a> وسجّل الدخول بحساب العرض المحلي. اختر <strong>تشغيل العرض الاصطناعي</strong>، ثم افتح <strong>جودة البيانات</strong> لمراجعة السجلات ومشاكل التحقق. يوضح <a href="README.md">دليل المشروع</a> طريقة استيراد ملف اصطناعي وإرسال تقرير إلى حساب مراجع مستقل.

يُعتمد التقرير في نطاق العرض التجريبي فقط. يتطلب استخدام البيانات المؤسسية أو نشر النظام تفويضاً مستقلاً.

</div>
