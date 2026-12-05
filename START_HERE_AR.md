# بداية العمل — GOTHI Intelligence

هذه نسخة تأسيسية (0.0.1) مختبرة محليًا، تعمل ببيانات اصطناعية فقط. الهدف التالي هو Sprint 1، وليس نشر النظام رسميًا.

1. فك ضغط الحزمة وافتح مجلد gothi-intelligence في VS Code.
2. راجع README.md وAGENTS.md وdocs/POV_SPEC.md. افتح Terminal في المجلد.
3. شغّل `python -m venv .venv` ثم في PowerShell `.\.venv\Scripts\Activate.ps1`من المجلد الحالي، ثم `python -m pip install -r requirements-dev.txt` و`python -m pytest -q`.
4. شغّل `python -m uvicorn backend.gothi.api:app --host 127.0.0.1 --port 8000`، وافتح http://127.0.0.1:8000/docs. نفذ POST /v1/demo/run.
5. بعد مراجعة الملفات والتأكد من الإذن باستخدام الحساب الشخصي، أنشئ مستودعًا Private. تحقق من `gh auth status` و`gh api user --jq .login` ووجود الاسم المقترح قبل الإنشاء. نفّذ:

```powershell
git init -b main
git add .
git diff --cached --stat
git commit -m "chore: bootstrap synthetic GOTHI PoV core"
gh repo create Sleem13/gothi-intelligence --private --source=. --remote=origin --push
git switch -c develop
git push -u origin develop
```

إذا كان المستودع موجودًا بالفعل، توقف قبل الإنشاء أو الدفع وراجع محتواه وصلاحياته. إذا لم يكن GitHub CLI متاحًا، أنشئ مستودعًا فارغًا Private من واجهة GitHub ثم اربطه باستخدام git remote add origin بعد التحقق من عنوانه. لا تضف الملفات الداخلية أو بيانات المرضى.

6. افتح Codex من نفس المجلد وأرسل نص CODEX_START.md. اتبع خطة Sprint 1 واستخدم فرع feature/sprint-1-vertical-slice من develop. راجع الاختبارات والـ Pull Request قبل الدمج.
