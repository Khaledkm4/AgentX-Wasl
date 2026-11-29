// وصل — vanilla JS client for the FastAPI backend (/api/*)
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x) => Math.round((x || 0) * 100);

// ================================================================ i18n
// Static markup carries Arabic as its default text; elements tagged data-i18n / data-i18n-ph get their English
// from I18N.en (the Arabic is captured from the DOM on first switch). Dynamic UI strings live in both dictionaries.
// monochrome inline icons (currentColor), only where a control or marker needs a glyph
const ic = (d) => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const IC = {
  close: ic('<path d="M6 6l12 12M18 6L6 18"/>'), check: ic('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
  info: ic('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.6v.1"/>'),
  pin: ic('<path d="M9 3h6l-1 6 3 4H7l3-4zM12 13v8"/>'), flag: ic('<path d="M5 21V4h13l-3 4.5 3 4.5H5"/>'),
  zoom: ic('<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>'),
  expand: ic('<path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/>'),
  mic: ic('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>'),
  stop: ic('<rect x="7" y="7" width="10" height="10" fill="currentColor"/>'),
};
const I18N = {
  ar: {
    title: "وصل — الصندوق الثقافي", langBtn: "English", arrow: "←", sarUnit: "ريال",
    welcome: "أهلاً بك في وصل! وش المشروع الثقافي اللي تبي تسويه؟ اشرح لي فكرتك بكلامك العادي، وأنا أساعدك نكمّل التفاصيل ونبني لك الفريق المناسب.",
    starters: ["فيلم وثائقي قصير", "عرض أزياء تراثي", "معرض أو جناح تراثي"],
    intakeDone: "تمام! جمعت الصورة الكاملة. راجع شجرة الاحتياجات تحت، وعدّل أو استبعد اللي ما تحتاجه، واقترح عضو لو تبي، ثم اضغط «ابنِ الفريق الآن» أسفل الشجرة.",
    intakeOver: "راجع شجرة الاحتياجات واضغط «ابنِ الفريق الآن» — بعدها تقدر تكمل المحادثة معي كمستشار لمشروعك.",
    adv: { ready: "فريقك جاهز. المحادثة ما تقفل: اسألني عن تسلسل العمل بين الفريق، توزيع الميزانية، التصاريح، أو أي تعديل تفكر فيه.",
           readyInf: "ما اكتمل الفريق بالشروط الحالية، بس المحادثة مفتوحة: اسألني وش أفضل تنازل أو كيف نعدّل الخطة.",
           ld: "أراجع مشروعك وأجهّز لك الرد…",
           starters: ["وش تسلسل العمل بين الفريق؟", "كيف أوزع الميزانية المتبقية؟", "وش التصاريح المطلوبة؟"] },
    ct: { kicker: "بيانات التواصل", person: "التواصل المباشر", company: "الجهة / الشركة", phone: "الجوال", tel: "الهاتف", email: "البريد",
          web: "الموقع", call: "اتصال", mail: "مراسلة", visit: "زيارة", portfolio: "عرض ملف الأعمال ←", open: "بيانات التواصل",
          none: "لا تتوفر بيانات تواصل لهذا العضو لأنه مقترح من خارج قاعدة وصل.", self: "هذه جهة (شركة) — بياناتها أدناه.",
          noCompany: "لا توجد جهة مرتبطة.", demo: "بيانات تجريبية لأغراض العرض فقط." },
    noServer: "تعذر الاتصال بالخادم. تأكد أنه شغال.", errCode: "خطأ {n}",
    ld: { start: "أقرأ فكرتك وأحلل المشروع…", msg: "أفهم ردّك…", build: "أبحث في قاعدة الممارسين وأبني أفضل فريق… (قد يأخذ لحظات)",
          wi: "أعيد الحساب…", conc: "أطبّق التنازل وأعيد البناء…", reject: "العضو اعتذر… أبدّله بالبديل",
          card: "أحدّث التواريخ وأعيد حساب الجدول والفريق والمواعيد الحرجة…", lang: "أحوّل المشروع للعربية…" },
    health: { ok: "النظام جاهز", cold: "النماذج غير محمّلة", nollm: " · بدون LLM", down: "الخادم غير متصل", checking: "… جارِ الفحص",
      oldApi: "الخادم قديم: بدون وضع الإنجليزي", oldApiTip: "نسخة الخادم المنشورة أقدم من وضع اللغة الإنجليزية، فالبيانات تظهر بالعربي. أعد نشر الخادم." },
    FIELDS: { sector: "المجال", fund_fit: "الملاءمة للصندوق", stage: "المرحلة", budget: "الميزانية", funding: "التمويل", city: "المدينة", start_date: "تاريخ البدء", deadline: "التسليم",
              show_date: "تاريخ يوم العرض الرسمي", style: "طابع العمل", team_mode: "تكوين الفريق" },
    TEAM_MODE: { individuals: "أفراد مستقلون", company: "شركة تنفيذ كاملة", hybrid: "مزيج: أفراد + شركة متخصصة" },
    ENTITY: { specialized_agency: "شركة متخصصة", full_company: "شركة تنفيذ كاملة" },
    dl: { empty: "تظهر هنا تلقائياً المواعيد الحرجة (التصاريح، توفر الفريق، يوم العرض) بمجرد تحديد التواريخ والفريق.", n: "{n} حرجة",
          kind: { availability: "توفر الفريق", permit: "تصريح", show: "يوم العرض" } },
    mx: { budget: "الميزانية", loc: "الموقع", avail: "التوفر", exp: "التخصص والخبرة", ofBudget: "من الميزانية",
          local: "مناسب — {city}", remote: "عن بُعد", remoteFrom: "عن بُعد · {city}", oos: "خارج النطاق (+{p}%)",
          full: "متوفر خلال فترة المشروع كاملة", win: "متوفر من {a} إلى {b}", role: "فترة دوره: {a} ← {b}",
          notCover: "لا يغطي فترة دوره بالكامل", works: "{n} أعمال موثقة", since: "خبرة منذ {y}", match: "من نفس المجال" },
    emblem: { male: "العقال المقصب", female: "الهامة التراثية الذهبية" },
    editHint: "قابل للتعديل",
    SECTORS: { film: "إنتاج أفلام", fashion: "أزياء", heritage: "تراث ومعارض" },
    STAGES: { planning: "تخطيط", pre_production: "ما قبل الإنتاج", design: "التصميم" },
    fd: { open: "افتح نموذج طلب التمويل", after: "ملحوظة: نموذج طلب التمويل يتفعّل بعد ما يخلص بناء الفريق، وبعبّيه لك بالبيانات والفريق.",
          readyNow: "فريقك جاهز. تقدر الحين تفتح نموذج طلب التمويل، عبّيته لك بالبيانات والفريق.", team: "الفريق", teamCost: "تكلفة الفريق", ld: "أجهّز لك نموذج طلب التمويل…", sending: "أجهّز طلبك…",
          note: "عبّيت لك النموذج من كلامك وبطاقة المشروع. راجعه وعدّل اللي تبيه، وبعدها وافق على الشروط وأرسل.",
          s1: "بيانات المشروع", s2: "وصف الطلب", s3: "قبل ما ترسل الطلب", ai: "(معبّأ من الوكيل)",
          title: "عنوان المشروع", sector: "المجال", city: "المدينة", start: "تاريخ البدء", end: "تاريخ التسليم",
          budget: "الميزانية الإجمالية (ريال)", amount: "المبلغ المطلوب من الصندوق (ريال)", summary: "وصف المشروع",
          objectives: "الأهداف (كل هدف في سطر)", impact: "الأثر المتوقع", est: "تقدير وصل لتكلفة الفريق: {lo} – {hi} ريال",
          permit: "تصريح", doc: "مستند", due: "قبل {d}", prog: "{n} من {t}",
          ckNote: "قائمة مبدئية مبنية على قطاع مشروعك؛ تأكد من الشروط الرسمية في موقع الصندوق قبل التقديم.",
          agree: "أقر بأني اطلعت على {t} وأوافق عليها", terms: "الشروط والأحكام", tPermits: "التصاريح المطلوبة", tDocs: "المستندات المطلوبة",
          tPledge: "بموافقتك تتعهد بـ:", accepted: "وافق على الشروط والأحكام", needAgree: "وافق على الشروط والأحكام عشان تقدر ترسل", ready: "كل شي جاهز", submit: "إرسال الطلب", later: "أكمل لاحقاً",
          done: "تم تجهيز طلب التمويل", ref: "الرقم المرجعي", date: "تاريخ التجهيز",
          demo: "نسخة تجريبية: الطلب ما ينرسل فعلياً للصندوق، احفظه PDF وقدّمه عبر بوابة الصندوق الرسمية.",
          print: "طباعة / حفظ PDF", close: "إغلاق", chat: "جهزت طلب التمويل برقم {ref}. تقدر تفتحه وتطبعه من الزر:", view: "عرض طلب التمويل" },
    FIT: { fit: "مناسب مبدئياً", partial: "مناسب جزئياً", unfit: "غير مناسب" },
    FUNDING: { requested: "طلب تمويل", not_needed: "لا يحتاج تمويل", undecided: "لم يحدد" },
    PHASES: { pre_production: "ما قبل الإنتاج", production: "الإنتاج", post_production: "ما بعد الإنتاج", distribution: "التوزيع",
      design: "التصميم", show: "العرض", marketing: "التسويق", research: "البحث", build: "التنفيذ", operation: "التشغيل", full_project: "كامل المشروع" },
    STATUS: { clarifying: "محادثة", needs_review: "مراجعة الاحتياجات", built: "الفريق جاهز", infeasible: "غير ممكن حالياً" },
    SCORE: { specialty: "التخصص", past_work_similarity: "تشابه الأعمال", location: "الموقع", budget: "الميزانية", availability: "التوفر" },
    PILL: { known: "معروف", assumed: "مفترض", missing: "ناقص" },
    TYPE: { individual: "فرد", company: "شركة" },
    none: "لا يوجد", noEvents: "لا يوجد بعد", tipsLead: "اقتراح إضافي (خارج أدوار الدليل):",
    build: "ابنِ الفريق الآن ←", rebuild: "أعد بناء الفريق",
    tree: { root: "المشروع", core: "أدوار أساسية", important: "أدوار مهمة", optional: "أدوار مكملة",
            coreEn: "Core / Mandatory", importantEn: "Important", optionalEn: "Optional",
            mentioned: "ذكرته", inferred: "مستنتج", remote: "عن بُعد", conf: "الثقة", imp: "الأهمية", drop: "استبعد",
            risk: "لو تجاهلته:", pinned: "مثبّت:",
            lvl: { core: "أساسي", important: "مهم", optional: "مكمّل" }, nNeeds: "{n} احتياجات", budget: "الميزانية",
            needs: "الاحتياجات", due: "التسليم", period: "الفترة", level: "المستوى", source: "المصدر", place: "العمل عن بُعد",
            yes: "ممكن", no: "حضوري", back: "رجوع للشجرة", restore: "أعد الدور", dropped: "مستبعد",
            hint: "اضغط أي مرحلة أو دور للتكبير عليه · اسحب للتحريك · Ctrl + عجلة الماوس للتكبير",
            zin: "تكبير", zout: "تصغير", zreset: "عرض الشجرة كاملة", full: "الشجرة كاملة",
            aria: "شجرة الاحتياجات. اضغط مرحلة أو دوراً للتكبير عليه، Escape أو صفر للعودة للشجرة كاملة، الأسهم للتحريك، + و − للتكبير والتصغير." },
    card: { fit: "ملاءمة", rising: "موهبة صاعدة", collab: "عمل مشترك", licensed: "مرخص", backup: "البديل:",
            reject: "محاكاة رفض العضو", pinned: "مقترح منك", external: "من خارج القاعدة",
            oos: "خارج نطاقه المعتاد", oosBase: "الأتعاب الأساسية", oosFee: "إضافة",
            extNote: "عضو اقترحته من خارج قاعدة الممارسين: ثبّتناه في الدور وخصمنا أتعابه من الميزانية، وبنينا بقية الفريق حوله.",
            custom: "دور مخصص", covers: "يغطي طاقمها:", contact: "بيانات تواصل الشركة" },
    sum: { cost: "التكلفة:", budget: "الميزانية:", left: "المتبقي:", ok: "اجتاز الفحص النهائي", warn: "ملاحظات بالفحص" },
    inf: { head: "ما قدرنا نكوّن فريق بالشروط الحالية", conc: "أقل تنازل يحل المشكلة (اختر واحد):", tryWi: "جرّب تعديل الميزانية أو الجدول من شريط «ماذا لو؟»." },
    copy: "نسخ", copied: "تم النسخ", copyFail: "تعذّر النسخ، انسخ النص يدوياً.", micFail: "ما قدرت أسمعك، جرّب مرة ثانية أو اكتب.",
    pin: { title: "اقترح عضواً ونبني الفريق حوله", sub: "اختياري — يُثبَّت العضو في دوره كشرط إلزامي، ويُحسب الباقي حول ميزانيته وتوفره وشبكة تعاوناته.",
           db: "من قاعدة الممارسين", custom: "اسم من خارجها", role: "الدور", search: "ابحث بالاسم أو التخصص أو المدينة…",
           name: "اسم الشخص", cost: "الأتعاب التقديرية (اختياري)", add: "ثبّت", empty: "لا يوجد أعضاء مقترحون بعد.",
           noRes: "لا نتائج", needSel: "اختر ممارساً من القائمة أولاً.", needName: "اكتب اسم الشخص.", ext: "خارجي",
           other: "غير ذلك", crole: "اكتب اسم الدور المطلوب...", needRole: "اكتب اسم الدور المطلوب." },
    rp: { service: "خدمة تشكيل الفرق الثقافية — الصندوق الثقافي", kicker: "تقرير تنفيذي", title: "التقرير النهائي للمشروع",
          generated: "تاريخ الإصدار", ref: "المرجع", card: "بطاقة المشروع", budget: "تفصيل الميزانية", total: "الميزانية الكلية",
          teamCost: "تكلفة الفريق", left: "المتبقي", share: "من الميزانية", perRole: "التكلفة حسب الدور", team: "الفريق والبدلاء",
          role: "الدور", member: "العضو", cost: "التكلفة", fit: "الملاءمة", backup: "البديل", why: "مبررات الاختيار",
          timeline: "الجدول الزمني المرحلي", phase: "المرحلة", period: "الفترة",
          gt: { days: "{n} يوم", today: "اليوم", ms: "مواعيد مهمة", show: "يوم العرض الرسمي", delivery: "تسليم المشروع", before: "قبل", permit: "تصريح مطلوب", event: "حدث رئيسي", urgent: "عاجل",
                due: "آخر موعد", date: "التاريخ", showTip: "اليوم اللي يطلع فيه مشروعك للناس.", deliveryTip: "آخر يوم لتسليم كل أعمال المشروع.",
                hint: "كل شريط مرحلة من مشروعك: من متى تبدأ لين متى تنتهي، وتحته الفريق اللي يشتغل فيها. واضغط على أي رقم تحت عشان تعرف وش الموعد." }, permits: "التصاريح المطلوبة", brief: "موجز المشروع",
          noPermits: "لا توجد تصاريح مسجلة لهذا القطاع.", checkOk: "اجتاز الفريق الفحص النهائي الآلي (الميزانية، التوفر، الموقع، صحة البيانات).",
          checkWarn: "ملاحظات الفحص النهائي:", foot: "أُعدّ هذا التقرير آلياً بواسطة وصل من بيانات تجريبية؛ التكاليف تقديرية وتخضع للتفاوض.",
          style: "طابع العمل", idea: "الفكرة", deadlines: "المواعيد الحرجة والالتزامات", noDeadlines: "لا توجد مواعيد حرجة حالياً." },
    pf: { kicker: "ملف الممارس", fee: "نطاق الأتعاب", collab: "تعاونات سابقة", works: "معرض الأعمال", remote: "يعمل عن بُعد",
          verified: "ترخيص موثّق", rising: "موهبة صاعدة", inTeam: "في فريقك: ", noWorks: "لا توجد أعمال مسجلة في قاعدة وصل لهذا العضو.",
          extNote: "هذا العضو مقترح من خارج قاعدة الممارسين، لذلك لا يتوفر له ملف أعمال موثّق.", with: "بالتعاون مع", unknownFee: "غير محدد", zoom: "عرض الصورة بالحجم الكامل" },
  },
  en: {
    title: "Wasl — Cultural Development Fund", langBtn: "العربية", arrow: "→", sarUnit: "SAR",
    welcome: "Welcome to Wasl! What cultural project do you have in mind? Describe it in your own words and I'll fill in the details and build the right team.",
    starters: ["Short documentary", "Heritage fashion show", "Heritage exhibition or pavilion"],
    intakeDone: "Great — I have the full picture. Review the needs tree below, drop what you don't need, optionally suggest a member, then press “Build the team” under the tree.",
    intakeOver: "Review the needs tree and press “Build the team” — after that you can keep chatting with me as your project advisor.",
    adv: { ready: "Your team is ready. The chat stays open: ask me about the workflow between members, how to use the remaining budget, permits, or any change you're considering.",
           readyInf: "No team fits the current constraints yet, but the chat stays open: ask me which concession makes most sense or how to adjust the plan.",
           ld: "Reviewing your project…",
           starters: ["What's the workflow between members?", "How should I use the remaining budget?", "Which permits do I need?"] },
    ct: { kicker: "CONTACT DETAILS", person: "Direct contact", company: "Company / affiliation", phone: "Mobile", tel: "Phone", email: "Email",
          web: "Website", call: "Call", mail: "Email", visit: "Visit", portfolio: "View portfolio →", open: "Contact details",
          none: "No contact details: this member was suggested from outside the Wasl database.", self: "This is a company — its details are below.",
          noCompany: "No affiliated company.", demo: "Demo data for illustration only." },
    noServer: "Can't reach the server. Make sure it is running.", errCode: "Error {n}",
    ld: { start: "Reading your idea and analysing the project…", msg: "Understanding your reply…", build: "Searching practitioners and building the best team… (may take a moment)",
          wi: "Recalculating…", conc: "Applying the concession and rebuilding…", reject: "Member declined… swapping in the backup",
          card: "Updating dates and recalculating schedule, team and critical deadlines…", lang: "Switching the project to English…" },
    health: { ok: "System ready", cold: "Models not loaded", nollm: " · no LLM", down: "Server offline", checking: "… checking",
      oldApi: "Outdated backend: no English mode", oldApiTip: "The deployed backend predates English mode, so chat, tree and report data stay in Arabic. Redeploy the backend." },
    FIELDS: { sector: "Sector", fund_fit: "Fund fit", stage: "Stage", budget: "Budget", funding: "Funding", city: "City", start_date: "Start date", deadline: "Deadline",
              show_date: "Official show / launch date", style: "Work style", team_mode: "Team setup" },
    TEAM_MODE: { individuals: "Independent individuals", company: "Full-service company", hybrid: "Mixed: individuals + specialized agency" },
    ENTITY: { specialized_agency: "Specialized Agency", full_company: "Full-Service Company" },
    dl: { empty: "Critical deadlines (permits, team availability, show day) appear here automatically once dates and the team are set.", n: "{n} critical",
          kind: { availability: "Team availability", permit: "Permit", show: "Show day" } },
    mx: { budget: "Budget", loc: "Location", avail: "Availability", exp: "Specialty & experience", ofBudget: "of budget",
          local: "Good fit — {city}", remote: "Remote", remoteFrom: "Remote · {city}", oos: "Out of scope (+{p}%)",
          full: "Available for the whole project period", win: "Available {a} – {b}", role: "Role window: {a} → {b}",
          notCover: "Doesn't fully cover the role window", works: "{n} documented works", since: "Since {y}", match: "Same sector" },
    emblem: { male: "Iqal Muqassab (gold-threaded iqal)", female: "Golden heritage Hama (headpiece)" },
    editHint: "Editable",
    SECTORS: { film: "Film production", fashion: "Fashion", heritage: "Heritage & exhibitions" },
    STAGES: { planning: "Planning", pre_production: "Pre-production", design: "Design" },
    fd: { open: "Open the funding application", after: "Note: the funding application opens once the team is built; I'll fill it in with your project details and team.",
          readyNow: "Your team is ready. You can now open the funding application — I've filled it in with your details and team.", team: "Team", teamCost: "Team cost", ld: "Preparing your funding application…", sending: "Preparing your application…",
          note: "I filled in the form from our chat and the project card. Review and edit anything, then accept the terms and submit.",
          s1: "Project details", s2: "Application text", s3: "Before you submit", ai: "(filled by the agent)",
          title: "Project title", sector: "Sector", city: "City", start: "Start date", end: "Delivery date",
          budget: "Total budget (SAR)", amount: "Amount requested from the fund (SAR)", summary: "Project description",
          objectives: "Objectives (one per line)", impact: "Expected impact", est: "Wasl's team-cost estimate: SAR {lo} – {hi}",
          permit: "Permit", doc: "Document", due: "by {d}", prog: "{n} of {t}",
          ckNote: "A preliminary list based on your project's sector; check the fund's official requirements before applying.",
          agree: "I have read and accept the {t}", terms: "terms and conditions", tPermits: "Required permits", tDocs: "Required documents",
          tPledge: "By accepting, you commit to:", accepted: "Terms and conditions accepted", needAgree: "Accept the terms and conditions to submit", ready: "All set", submit: "Submit application", later: "Finish later",
          done: "Funding application ready", ref: "Reference", date: "Prepared on",
          demo: "Demo: the application is not actually sent to the fund. Save it as PDF and submit it through the fund's official portal.",
          print: "Print / save PDF", close: "Close", chat: "Your funding application {ref} is ready. You can open and print it here:", view: "View funding application" },
    FIT: { fit: "Likely fit", partial: "Partial fit", unfit: "Not a fit" },
    FUNDING: { requested: "Funding request", not_needed: "No funding needed", undecided: "Undecided" },
    PHASES: { pre_production: "Pre-production", production: "Production", post_production: "Post-production", distribution: "Distribution",
      design: "Design", show: "Show", marketing: "Marketing", research: "Research", build: "Build", operation: "Operation", full_project: "Full project" },
    STATUS: { clarifying: "Chat", needs_review: "Needs review", built: "Team ready", infeasible: "Not feasible yet" },
    SCORE: { specialty: "Specialty", past_work_similarity: "Past-work fit", location: "Location", budget: "Budget", availability: "Availability" },
    PILL: { known: "Known", assumed: "Assumed", missing: "Missing" },
    TYPE: { individual: "Individual", company: "Company" },
    none: "None", noEvents: "Nothing yet", tipsLead: "Extra suggestion (outside the playbook roles):",
    build: "Build the team →", rebuild: "Rebuild the team",
    tree: { root: "PROJECT", core: "Core roles", important: "Important roles", optional: "Optional roles",
            coreEn: "أدوار أساسية", importantEn: "أدوار مهمة", optionalEn: "أدوار مكملة",
            mentioned: "You mentioned", inferred: "Inferred", remote: "Remote", conf: "Confidence", imp: "Importance", drop: "Drop",
            risk: "If ignored:", pinned: "Pinned:",
            lvl: { core: "Core", important: "Important", optional: "Optional" }, nNeeds: "{n} needs", budget: "Budget",
            needs: "Needs", due: "Delivery", period: "Period", level: "Level", source: "Source", place: "Remote work",
            yes: "Possible", no: "On-site", back: "Back to tree", restore: "Restore role", dropped: "Dropped",
            hint: "Click any phase or role to zoom in · Drag to pan · Ctrl + wheel to zoom",
            zin: "Zoom in", zout: "Zoom out", zreset: "Show the full tree", full: "Full tree",
            aria: "Needs tree. Click a phase or a role to zoom in on it; Escape or 0 returns to the full tree; arrow keys pan; + and − zoom." },
    card: { fit: "Fit", rising: "Rising talent", collab: "Worked together", licensed: "Licensed", backup: "Backup:",
            reject: "Simulate decline", pinned: "Your pick", external: "External",
            oos: "Outside usual scope", oosBase: "Base fee", oosFee: "Extra",
            extNote: "A person you suggested from outside the practitioner database: locked into this role, fee deducted from the budget, the rest of the team built around them.",
            custom: "Custom role", covers: "Its crew covers:", contact: "Company contact details" },
    sum: { cost: "Cost:", budget: "Budget:", left: "Remaining:", ok: "Passed final check", warn: "Check notes" },
    inf: { head: "We couldn't form a team under the current constraints", conc: "Smallest concession that fixes it (pick one):", tryWi: "Try adjusting budget or schedule in the What-If bar." },
    copy: "Copy", copied: "Copied", copyFail: "Couldn't copy — please copy manually.", micFail: "Couldn't hear you — try again or type.",
    pin: { title: "Suggest a member to build the team around", sub: "Optional — the member is locked into their role as a hard constraint; the rest is optimised around their fee, availability and collaborator network.",
           db: "From practitioners", custom: "External name", role: "Role", search: "Search by name, specialty or city…",
           name: "Person's name", cost: "Estimated fee (optional)", add: "Pin", empty: "No suggested members yet.",
           noRes: "No results", needSel: "Pick a practitioner from the list first.", needName: "Type the person's name.", ext: "external",
           other: "Other", crole: "Enter custom role name...", needRole: "Enter the custom role name." },
    rp: { service: "Cultural team-building service — Cultural Development Fund", kicker: "EXECUTIVE REPORT", title: "Final Project Report",
          generated: "Issued", ref: "Reference", card: "Project card", budget: "Budget breakdown", total: "Total budget",
          teamCost: "Team cost", left: "Remaining", share: "of budget", perRole: "Cost by role", team: "Team & backups",
          role: "Role", member: "Member", cost: "Cost", fit: "Fit", backup: "Backup", why: "Justification",
          timeline: "Phased timeline", phase: "Phase", period: "Period",
          gt: { days: "{n} days", today: "Today", ms: "Key dates", show: "Official show day", delivery: "Project delivery", before: "by", permit: "Required permit", event: "Key event", urgent: "urgent",
                due: "Deadline", date: "Date", showTip: "The day your project goes public.", deliveryTip: "The last day to hand over all project work.",
                hint: "Each bar is a phase of your project, from when it starts to when it ends, with the team working on it underneath. Click any number to see what that date is." }, permits: "Required permits", brief: "Project brief",
          noPermits: "No permits recorded for this sector.", checkOk: "The team passed the automated final check (budget, availability, location, data integrity).",
          checkWarn: "Final-check notes:", foot: "Generated automatically by Wasl from demo data; costs are estimates and subject to negotiation.",
          style: "Work style", idea: "Idea", deadlines: "Critical deadlines & constraints", noDeadlines: "No critical deadlines right now." },
    pf: { kicker: "PRACTITIONER PROFILE", fee: "Fee range", collab: "Past collaborators", works: "Portfolio", remote: "Works remotely",
          verified: "Verified license", rising: "Rising talent", inTeam: "In your team: ", noWorks: "No works recorded in the Wasl database for this member.",
          extNote: "This member was suggested from outside the practitioner database, so no verified portfolio is available.", with: "With", unknownFee: "Not set", zoom: "View full-size photo" },
    // static markup
    "stamp.official": "An official website of the Government of Saudi Arabia", "stamp.how": "How to verify",
    "stamp.t1": 'Official Saudi websites end with <span class="text-ok" dir="ltr">gov.sa</span>',
    "stamp.d1": 'All official government websites in Saudi Arabia end with <span dir="ltr">gov.sa</span>',
    "stamp.t2": 'Government websites use the <span class="text-ok" dir="ltr">HTTPS</span> protocol',
    "stamp.d2": 'Secure websites in Saudi Arabia use <span dir="ltr">HTTPS</span> encryption.',
    "nav.funding": "Cultural Funding", "nav.invest": "Investment", "nav.namaa": "Namaa Enablement Services", "nav.accel": "Accelerators",
    "nav.incent": "Incentives", "nav.vouchers": "Vouchers", "nav.consult": "Consulting → Wasl", "nav.more": "More", "nav.about": "About the Fund",
    "nav.contact": "Contact us", "nav.stories": "Success stories", "nav.news": "News", "nav.login": "Log in", "nav.new": "+ New project",
    "bc.home": "Home", "bc.consult": "Consulting", "bc.wasl": "Wasl",
    "hero.kicker": "Ask for advice..", "hero.title": "Wasl — your smart advisor for building cultural teams",
    "hero.sub": "Describe your project in plain words; Wasl identifies its needs and assembles the best-fit team within your budget and timeline.",
    "demo.film": "Documentary in Al-Ahsa", "demo.fashion": "Fashion show in Riyadh", "demo.heritage": "Heritage pavilion in AlUla", "demo.tight": "Tight-budget scenario",
    "s1.step": "STEP 1", "s1.title": "Describe the project", "btn.send": "Send",
    "ph.input": "Type your idea or answer here…",
    "s2.step": "STEP 2", "s2.title": "Review the needs", "s2.sub": "Needs tree by project phase",
    "wi.title": "What if?", "wi.budget": "Budget", "wi.sar": "SAR", "wi.shift": "Shift schedule", "wi.days": "days", "wi.remote": "Remote work",
    "wi.apply": "Apply", "wi.pin": "Suggest a member", "rp.open": "View & export final report", "rp.bar": "Final report", "rp.print": "Print / Save PDF",
    "fd.bar": "Funding application — Cultural Development Fund", "fd.btn": "Funding application", "tab.timeline": "Timeline", "tab.brief": "Project brief", "card.title": "Project card",
    "st.known": "Known", "st.assumed": "Assumed", "st.missing": "Missing", "dl.title": "Critical Deadlines",
    "ft.about": "The Cultural Development Fund was founded in 2021 to empower the cultural sector and strengthen its sustainability, in support of Saudi Vision 2030.",
    "ft.who": "Who we are", "ft.services": "Our services", "ft.wasl": "Wasl", "ft.support": "Support", "ft.faq": "FAQ", "ft.privacy": "Privacy policy",
    "ft.note": "Wasl — illustrative prototype of a cultural team-building service (demo data)",
  },
};
let LANG = (() => { try { return localStorage.getItem("wasl.lang") === "en" ? "en" : "ar"; } catch { return "ar"; } })();
const T = (path, vars) => {
  const get = (d) => path.split(".").reduce((o, k) => (o == null ? o : o[k]), d);
  let s = get(I18N[LANG]); if (s === undefined) s = get(I18N.ar); if (s === undefined) s = path;
  if (vars && typeof s === "string") for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, v);
  return s;
};
const tm = (map, v) => (v == null ? v : T(map)?.[v] ?? v);
const sar = (n) => (n == null ? "—" : LANG === "ar" ? Number(n).toLocaleString("ar-SA") + " ريال" : "SAR " + Number(n).toLocaleString("en-US"));
const num = (n) => Number(n).toLocaleString(LANG === "ar" ? "ar-SA" : "en-US");
// share of budget, 1 decimal (e.g. 18.5% / ١٨٫٥٪)
const share = (x) => (x == null || !isFinite(x) ? "—" : new Intl.NumberFormat(LANG === "ar" ? "ar-SA" : "en-US", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(x));
// Gregorian dates in both languages (ar-SA defaults to the Hijri calendar, so pin gregory)
const fmtDate = (d) => { if (!d) return "—"; const x = new Date(d + "T00:00:00");
  return isNaN(x) ? d : x.toLocaleDateString(LANG === "ar" ? "ar-SA-u-ca-gregory" : "en-GB", { day: "numeric", month: "short", year: "numeric" }); };
const bdi = (s) => `<bdi>${esc(s)}</bdi>`;

// ---------------------------------------------------------------- heritage emblems (inline SVG, CDF palette)
// Male: العقال المقصب — double black cord wrapped in gold thread (qasab), front knot, hanging tassels.
// Female: الهامة التراثية الذهبية — arched golden headpiece of linked discs, central ruby medallion, coin fringe.
const GOLD = "#C8A27A", GOLD_D = "#8C6239", GOLD_L = "#E9D9C6", INK = "#0D121C";
function emblem(gender, cls = "") {
  const title = esc(T("emblem." + gender));
  if (gender === "male") {
    const ring = (cy) => `
      <ellipse cx="32" cy="${cy}" rx="21" ry="7.2" fill="none" stroke="${INK}" stroke-width="5"/>
      <ellipse cx="32" cy="${cy}" rx="21" ry="7.2" fill="none" stroke="${GOLD}" stroke-width="3.2" stroke-dasharray="2.6 1.6"/>
      <ellipse cx="32" cy="${cy}" rx="21" ry="7.2" fill="none" stroke="${GOLD_L}" stroke-width=".7" stroke-dasharray="1 3.2" stroke-dashoffset="1"/>`;
    const tassel = (x, y, len) => `
      <path d="M${x} ${y} q 1.2 ${len * .5} 0 ${len}" stroke="${INK}" stroke-width="1.6" fill="none"/>
      <path d="M${x - 2.4} ${y + len} h4.8 l-.9 7.5 h-3 z" fill="${GOLD}" stroke="${INK}" stroke-width=".8"/>
      <path d="M${x - 1.6} ${y + len + 7.5} v3 M${x} ${y + len + 7.5} v3.6 M${x + 1.6} ${y + len + 7.5} v3" stroke="${INK}" stroke-width=".9"/>`;
    return `<svg class="emblem ${cls}" viewBox="0 0 64 64" role="img" aria-label="${title}"><title>${title}</title>
      <rect width="64" height="64" fill="#F6EFE7"/>
      <path d="M0 56h64v8H0z" fill="${INK}"/>
      <path d="M2 60l3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3" stroke="${GOLD}" stroke-width="1" fill="none"/>
      ${tassel(46.5, 30, 10)}${tassel(50.5, 29, 13)}
      ${ring(22)}${ring(31)}
      <rect x="29" y="34.2" width="6" height="6" transform="rotate(45 32 37.2)" fill="${GOLD}" stroke="${INK}" stroke-width="1"/>
      <circle cx="32" cy="37.2" r="1.1" fill="${INK}"/></svg>`;
  }
  if (gender === "female") {
    const pts = [...Array(9)].map((_, i) => { const t = i / 8, x = 9 + 46 * t, y = 35 - 13 * Math.sin(Math.PI * t); return [x, y]; });
    const fringe = pts.filter((_, i) => i !== 4).map(([x, y]) => `
      <path d="M${x.toFixed(1)} ${(y + 3).toFixed(1)} v6" stroke="${GOLD_D}" stroke-width=".8"/>
      <circle cx="${x.toFixed(1)}" cy="${(y + 10.5).toFixed(1)}" r="1.8" fill="${GOLD}" stroke="${GOLD_D}" stroke-width=".6"/>`).join("");
    const discs = pts.map(([x, y], i) => i === 4 ? "" : `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3.1" fill="${GOLD}" stroke="${INK}" stroke-width=".9"/><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="1" fill="${GOLD_L}"/>`).join("");
    const chain = `M${pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(" L")}`;
    return `<svg class="emblem ${cls}" viewBox="0 0 64 64" role="img" aria-label="${title}"><title>${title}</title>
      <rect width="64" height="64" fill="#F6EFE7"/>
      <path d="M0 56h64v8H0z" fill="${INK}"/>
      <path d="M2 60l3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3" stroke="${GOLD}" stroke-width="1" fill="none"/>
      <path d="M27 12 l5 -5 l5 5 l-5 4z" fill="${GOLD}" stroke="${INK}" stroke-width=".9"/>
      <path d="${chain}" fill="none" stroke="${INK}" stroke-width="2.2"/>
      <path d="${chain}" fill="none" stroke="${GOLD}" stroke-width="1" stroke-dasharray="1.4 1.2"/>
      ${fringe}${discs}
      <path d="M32 31.5 v4" stroke="${GOLD_D}" stroke-width=".9"/>
      <path d="M32 35 l3 4.5 l-3 3.5 l-3 -3.5z" fill="${GOLD}" stroke="${INK}" stroke-width=".8"/>
      <circle cx="32" cy="23.5" r="7.6" fill="${GOLD}" stroke="${INK}" stroke-width="1.1"/>
      <circle cx="32" cy="23.5" r="5.4" fill="none" stroke="${GOLD_D}" stroke-width=".7" stroke-dasharray=".9 1.1"/>
      <circle cx="32" cy="23.5" r="3.1" fill="#B42318" stroke="${INK}" stroke-width=".7"/>
      <circle cx="31" cy="22.5" r=".9" fill="#fff" fill-opacity=".8"/></svg>`;
  }
  return "";
}
// emblem for a person, initials tile for companies / unknown
const avatar = (p, cls = "") => (p?.gender ? emblem(p.gender, cls) : `<div class="emblem-co ${cls === "lg" ? "!w-[72px] !h-[72px] text-2xl" : ""}">${esc(initials(p?.name))}</div>`);

function applyStatic() {
  const html = document.documentElement;
  html.lang = LANG; html.dir = LANG === "ar" ? "rtl" : "ltr";
  document.title = T("title");
  $$("[data-i18n]").forEach((el) => {
    if (el.dataset.ar === undefined) el.dataset.ar = el.innerHTML;
    el.innerHTML = LANG === "ar" ? el.dataset.ar : I18N.en[el.dataset.i18n] ?? el.dataset.ar;
  });
  $$("[data-i18n-ph]").forEach((el) => {
    if (el.dataset.arPh === undefined) el.dataset.arPh = el.placeholder;
    el.placeholder = LANG === "ar" ? el.dataset.arPh : I18N.en[el.dataset.i18nPh] ?? el.dataset.arPh;
  });
  const lt = $("#langToggle");
  lt.textContent = T("langBtn"); lt.lang = LANG === "ar" ? "en" : "ar"; lt.dir = LANG === "ar" ? "ltr" : "rtl";
  $("#copy").textContent = T("copy");
}
async function setLang(l) {
  LANG = l; try { localStorage.setItem("wasl.lang", l); } catch {}
  applyStatic(); renderHealth();
  if (S) {  // tell the backend at once: questions, chips, team, explanations, brief and report switch language
    renderView(S);
    while (busy) await new Promise((ok) => setTimeout(ok, 100));  // never drop the switch while a request is in flight
    if (LANG !== l) return;
    const r = await api(`/api/sessions/${S.session_id}/lang`, { lang: l }, T("ld.lang"));
    if (r && LANG === l) {
      S = r;
      if (r.status === "clarifying") { if (r.question) bubble("bot", esc(r.question)); chips(r.quick_replies); }
      else if (r.status === "built" || r.status === "infeasible") chips(T("adv.starters"));
      else chips([]);
      renderView(r);
    }
  } else reset();
  await loadPrs();
  renderPinHosts();
  if (!$("#reportModal").hidden) renderReport();
  if (!$("#pfModal").hidden && PF_OPEN) openPortfolio(PF_OPEN);
  if (!$("#ctModal").hidden && CT_OPEN) openContact(...CT_OPEN);
}

// ================================================================ state
const DEMOS = {
  // the work style is no longer typed in a notes box: the Clarifier asks for it as the final intake step
  film: "أبغى أسوي فيلم وثائقي قصير عن الحرف اليدوية في الأحساء والميزانية 120 ألف ريال",
  fashion: "عرض أزياء في الرياض لمجموعة مستوحاة من التراث السعودي، الميزانية 150 ألف ريال من 2027-02-01 إلى 2027-04-20",
  heritage: "جناح معرض تراثي في العلا يعرض قطع أثرية بلوحات ثنائية اللغة، الميزانية 100 ألف ريال من 2027-02-15 إلى 2027-04-25",
  tight: "جناح معرض تراثي في العلا بميزانية 40 ألف ريال من 2027-02-15 إلى 2027-04-25",
};
const DEMOS_EN = {
  film: "I want to make a short documentary about handicrafts in Al-Ahsa with a budget of 120k SAR",
  fashion: "A fashion show in Riyadh for a collection inspired by Saudi heritage, budget 150k SAR from 2027-02-01 to 2027-04-20",
  heritage: "A heritage exhibition pavilion in AlUla showing artefacts with bilingual panels, budget 100k SAR from 2027-02-15 to 2027-04-25",
  tight: "A heritage exhibition pavilion in AlUla with a budget of 40k SAR from 2027-02-15 to 2027-04-25",
};
let S = null;        // last session view
let busy = false;
let PRS = {};        // practitioner id -> public profile (GET /api/practitioners)
let PINS = [];       // [{need_id, practitioner_id?, name?, estimated_cost?}]
let PF_OPEN = null;  // practitioner id shown in the portfolio modal
let CT_OPEN = null;  // [practitioner id, focus] shown in the contact modal
let ADV_SEEN = 0;    // consultation messages already rendered in the chat
let HEALTH;          // last /api/health payload (null = offline)

// ================================================================ api
async function api(path, body, label) {
  if (busy) return null;
  busy = true; setLoading(label);
  const t0 = performance.now();
  try {
    if (body && typeof body === "object" && !Array.isArray(body) && body.lang === undefined) body = { ...body, lang: LANG };
    if (body !== undefined && /\/reject\//.test(path)) path += (path.includes("?") ? "&" : "?") + "lang=" + LANG;
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : T("errCode", { n: r.status }));
    data._ms = Math.round(performance.now() - t0);
    $("#error").classList.add("hidden");
    return data;
  } catch (e) {
    showError(e.message === "Failed to fetch" ? T("noServer") : e.message);
    return null;
  } finally { busy = false; setLoading(null); }
}
let PRS_LANG = null;  // language the practitioner cache was loaded in
async function loadPrs() {
  if (Object.keys(PRS).length && PRS_LANG === LANG) return PRS;
  try { const want = LANG; const list = await (await fetch(`/api/practitioners?lang=${want}`)).json();
    if (want === LANG) { PRS = Object.fromEntries(list.map((p) => [p.id, p])); PRS_LANG = want; } } catch {}
  return PRS;
}
function showError(m) { $("#errorText").textContent = m; $("#error").classList.remove("hidden"); }
function setLoading(label) {
  $$("button").forEach((b) => (b.disabled = !!label && !b.closest("#error")));
  $("#loading")?.remove();
  if (label) bubble("bot", `<span class="inline-flex items-center gap-2 text-muted"><span class="spin"></span>${esc(label)}</span>`, "loading");
}

// ================================================================ chat
function bubble(who, html, id) {
  const d = document.createElement("div");
  d.className = who === "me" ? "flex justify-start" : "flex justify-end";
  if (id) d.id = id;
  d.innerHTML = `<div class="max-w-[85%] px-3.5 py-2.5 text-sm leading-7 ${who === "me" ? "bg-ink text-white" : "bg-canvas border border-line"}">${html}</div>`;
  $("#chat").appendChild(d); $("#chat").scrollTop = 1e9;
}
function chips(list) {  // quick replies are shown and sent exactly as given, in the active UI language
  $("#chips").innerHTML = (list || []).map((q) => `<button class="chip" data-q="${esc(q)}" dir="auto">${esc(q)}</button>`).join("");
}
async function send(text) {
  text = text.trim();
  if (!text) return;
  if (S && S.status === "needs_review") return showError(T("intakeOver"));
  const consulting = S && (S.status === "built" || S.status === "infeasible");
  bubble("me", esc(text)); $("#input").value = ""; chips([]);
  const r = S ? await api(`/api/sessions/${S.session_id}/message`, { text }, consulting ? T("adv.ld") : T("ld.msg"))
              : await api("/api/sessions", { idea: text, lang: LANG }, T("ld.start"));
  if (r) render(r);
}

// ================================================================ render
function render(r) {  // new server state: chat side effects + view
  const prev = S; S = r;
  // agent notes (preliminary fund-fit read, budget warnings, funding ack) come before the next question
  if (r.status === "clarifying" || (r.status === "needs_review" && (!prev || prev.status === "clarifying")))
    (r.notices || []).forEach((n) => bubble("bot", esc(n)));
  if (prev && prev.card?.funding?.value !== "requested" && r.card?.funding?.value === "requested" && !r.funding_request)
    bubble("bot", `<button type="button" class="fund-btn" data-fund>${T("fd.open")}</button><div class="fund-note">${T("fd.after")}</div>`);
  if (prev && prev.status !== "built" && r.status === "built" && r.card?.funding?.value === "requested" && !r.funding_request)
    bubble("bot", `${esc(T("fd.readyNow"))}<br><button type="button" class="fund-btn" data-fund>${T("fd.open")}</button>`);
  if (r.status === "clarifying") {
    if (r.question) bubble("bot", esc(r.question));
    chips(r.quick_replies);
  } else if (r.status === "built" || r.status === "infeasible") {
    const n = r.consultation_count || 0, fresh = n > ADV_SEEN;
    if (fresh) {  // new Advisor answer(s): the user's own bubble is already shown by send()
      (r.consultation || []).slice(-(n - ADV_SEEN)).filter((m) => m.role === "assistant")
        .forEach((m) => bubble("bot", esc(m.text).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/^\s*[-*]\s+/gm, "• ").replace(/\n/g, "<br>")));
      ADV_SEEN = n;
    } else if (!prev || (prev.status !== "built" && prev.status !== "infeasible")) {
      bubble("bot", esc(T(r.status === "built" ? "adv.ready" : "adv.readyInf")));
    }
    chips(fresh && (r.advisor_quick_replies || []).length ? r.advisor_quick_replies : T("adv.starters"));
  } else {
    chips([]);
    if (prev?.status === "clarifying" || !prev) {
      if (r.style_rationale) bubble("bot", esc(r.style_rationale));  // tailored creative direction ("اقترح لي طابع")
      bubble("bot", esc(T("intakeDone")));
    }
  }
  if (r.status === "built" || r.status === "infeasible") PINS = (r.pins || []).map((p) => ({ ...p }));
  renderView(r);
  syncFundButtons();
}
function renderView(r) {  // pure re-render (also used on language switch)
  $("#statusPill").textContent = tm("STATUS", r.status);
  renderCard(r.card);
  renderDeadlines(r.deadlines);
  $("#needsSec").classList.toggle("hidden", r.status === "clarifying");
  if (r.status !== "clarifying") { renderNeeds(r); renderPinHosts(); }
  const res = r.status === "built" || r.status === "infeasible";
  $("#teamSec").classList.toggle("hidden", !res);
  if (res) renderResults(r);
}

const DATE_FIELDS = ["start_date", "deadline", "show_date"];
function fmtField(k, v) {
  return v == null ? "—" : k === "budget" ? sar(v) : k === "sector" ? tm("SECTORS", v) : k === "stage" ? (T("STAGES")[v] || tm("PHASES", v))
    : k === "fund_fit" ? (T("FIT")[v] || v) : k === "funding" ? (T("FUNDING")[v] || v) : k === "team_mode" ? (T("TEAM_MODE")[v] || v)
    : DATE_FIELDS.includes(k) ? fmtDate(v) : v;
}
const PILL_CLS = { known: "bg-ok-soft text-ok", assumed: "bg-accent-soft text-accent", missing: "bg-slate-soft text-slate" };
function renderCard(c) {
  const editable = !!S;  // dates are editable as soon as a session exists; the backend re-plans everything
  $("#card").innerHTML = Object.entries(T("FIELDS")).map(([k, label]) => {
    const f = c?.[k] || { status: "missing" };
    const extra = k === "sector" && (c?.secondary_sectors || []).length ? " + " + c.secondary_sectors.map((s) => tm("SECTORS", s)).join(" + ") : "";
    const val = editable && DATE_FIELDS.includes(k)
      ? `<input type="date" class="card-date" data-card="${k}" value="${esc(f.value || "")}" aria-label="${esc(label)}" title="${esc(T("editHint"))}">`
      : `<span class="${k === "style" ? "max-w-[11rem] truncate" : ""}" title="${esc(fmtField(k, f.value) + extra)}">${esc(fmtField(k, f.value) + extra)}</span>`;
    return `<div class="flex items-center justify-between gap-2"><dt class="text-muted">${label}</dt><dd class="flex items-center gap-2 font-medium text-end min-w-0">${val}<span class="pill ${PILL_CLS[f.status]}">${T("PILL")[f.status]}</span></dd></div>`;
  }).join("") + (editable ? `<div class="card-edit-hint pt-1">${T("editHint")}: ${DATE_FIELDS.map((k) => T("FIELDS")[k]).join(" · ")}</div>` : "");
}
async function editCard(field, value) {
  if (!S || !value) return;
  const r = await api(`/api/sessions/${S.session_id}/card`, { [field]: value }, T("ld.card"));
  if (!r) return renderCard(S.card);  // refused (e.g. show date before start): restore the previous value
  S = r;
  if (r.status === "built" || r.status === "infeasible") PINS = (r.pins || []).map((p) => ({ ...p }));
  renderView(r);
  if (!$("#reportModal").hidden) renderReport();
}

// ---------------------------------------------------------------- critical deadlines & constraints
const DL_ICON = {
  availability: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>`,
  permit: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 2h9l5 5v15H6z"/><path d="M9 13l2 2 4-4"/></svg>`,
  show: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>`,
};
const dlItem = (a) => `<li class="dl-item ${a.severity}"><span class="dl-ic">${DL_ICON[a.kind] || ""}</span>
  <div class="min-w-0"><div>${esc(LANG === "ar" ? a.ar : a.en)}</div>
    <div class="dl-when">${esc(T("dl.kind")[a.kind] || a.kind)}${a.date ? ` · ${fmtDate(a.date)}` : ""}</div></div></li>`;
function renderDeadlines(list) {
  list = list || [];
  const crit = list.filter((a) => a.severity === "high").length;
  $("#dlCount").textContent = crit ? T("dl.n", { n: num(crit) }) : "";
  $("#deadlines").innerHTML = list.length ? list.map(dlItem).join("") : `<li class="text-xs text-muted leading-6 px-2">${T("dl.empty")}</li>`;
}

// ---------------------------------------------------------------- 1) needs tree
const level = (imp) => (imp >= 0.85 ? "core" : imp >= 0.6 ? "important" : "optional");
const pinName = (p) => (p.practitioner_id ? PRS[p.practitioner_id]?.name || p.practitioner_id : p.name);
// 2D needs tree: root = project, one dark box per phase (sorted by date), one arch card per need. Flat SVG/HTML on a
// transparent stage that blends into the page. Click a phase to zoom onto its branch, click a role to zoom onto it
// (details panel opens), click the project / "show full tree" / Escape to zoom back out. Drag pans, Ctrl+wheel zooms.
// State survives re-renders: current focus and dropped needs (mirrored into hidden .drop inputs for buildTeam).
const NT = { focus: null, dropped: new Set(), layout: null, resize: null };
const NT_COL = 270, NT_GAP = 60, NT_ROLE_Y = 360, NT_STEP = 100;
const NT_ARCH = "M0 84V36C0 15 72 20 125 0C178 20 250 15 250 36V84Z";
const ntClamp = (v, a, b) => Math.max(a, Math.min(b, v));
function ntPhases(needs) {
  const by = new Map();
  needs.forEach((n, i) => {
    const g = by.get(n.phase) || { phase: n.phase, order: i, start: null, end: null, needs: [] };
    const [s, e] = n.phase_window || [];
    if (s && (!g.start || s < g.start)) g.start = s;
    if (e && (!g.end || e > g.end)) g.end = e;
    g.needs.push(n); by.set(n.phase, g);
  });
  return [...by.values()].sort((a, b) => (a.start && b.start && a.start !== b.start ? (a.start < b.start ? -1 : 1) : a.order - b.order));
}
function renderNeeds(r) {
  const locked = r.status !== "needs_review";
  $("#build").textContent = locked ? T("rebuild") : T("build");
  const ids = new Set(r.needs.map((n) => n.id));
  NT.dropped = new Set([...NT.dropped].filter((id) => ids.has(id)));
  const rtl = LANG === "ar", c = r.card || {}, phases = ntPhases(r.needs), n = Math.max(phases.length, 1);
  const total = n * NT_COL + (n - 1) * NT_GAP, W = Math.max(total + 80, 460);
  const H = NT_ROLE_Y + Math.max(1, ...phases.map((g) => g.needs.length)) * NT_STEP, mid = W / 2, start = (W - total) / 2;
  NT.layout = { W, H, rtl, phases };
  let nodes = "", edges = `<path class="nt-edge" d="M${mid} 180 V210"/><circle class="nt-joint" cx="${mid}" cy="210" r="5"/>`;
  phases.forEach((g, gi) => {
    const x = rtl ? W - start - NT_COL - gi * (NT_COL + NT_GAP) : start + gi * (NT_COL + NT_GAP);
    const cx = x + NT_COL / 2, side = rtl ? x + NT_COL + 5 : x - 5, s = rtl ? 1 : -1, cardEdge = rtl ? x + 260 : x + 10;
    const lastY = NT_ROLE_Y + (g.needs.length - 1) * NT_STEP;
    const dates = g.start ? `${fmtDate(g.start)}${g.end && g.end !== g.start ? ` ${T("arrow")} ${fmtDate(g.end)}` : ""}` : "";
    edges += `<path class="nt-edge" d="M${mid} 210 H${cx} V245"/><g class="nt-branch" data-g="${gi}">
      <path class="nt-edge" d="M${cx} 323 V337 Q${cx} 344 ${cx + 8 * s} 344 H${side - 8 * s} Q${side} 344 ${side} 352 V${lastY + 58}"/>`;
    nodes += `<section class="nt-node nt-group" data-g="${gi}" role="button" tabindex="0" style="left:${x}px" aria-label="${esc(tm("PHASES", g.phase) || "—")}">
      <h3>${esc(tm("PHASES", g.phase) || "—")}</h3><small>${dates ? `<bdi>${dates}</bdi> · ` : ""}${T("tree.nNeeds", { n: num(g.needs.length) })}</small><span class="nt-toggle" aria-hidden="true">${IC.zoom}</span></section>`;
    g.needs.forEach((nd, i) => {
      const y = NT_ROLE_Y + i * NT_STEP, lv = level(nd.importance), pin = PINS.find((p) => p.need_id === nd.id);
      nodes += `<section class="nt-node nt-role lvl-${lv}${nd.mentioned ? "" : " suggested"}${NT.dropped.has(nd.id) ? " dropped" : ""}" data-g="${gi}" data-need="${esc(nd.id)}"
          role="button" tabindex="0" style="left:${x + 10}px;top:${y}px" aria-label="${esc(nd.role)}">
        <svg class="nt-shape" viewBox="0 0 250 84" aria-hidden="true"><path d="${NT_ARCH}"/></svg>
        ${nd.mentioned ? "" : `<span class="nt-badge">${T("tree.inferred")}</span>`}${pin ? `<span class="nt-pin" title="${esc(pinName(pin))}">${IC.pin}</span>` : ""}
        <h4 dir="auto">${esc(nd.role)}</h4>
        <div class="nt-details"><span>${T("tree.lvl." + lv)}</span><strong>${num(pct(nd.importance))}%</strong></div></section>`;
      edges += `<path class="nt-edge" d="M${side} ${y + 58} H${cardEdge}"/><circle class="nt-joint" cx="${side}" cy="${y + 58}" r="3"/>`;
    });
    edges += "</g>";
  });
  const sectors = [c.sector?.value, ...(c.secondary_sectors || [])].filter(Boolean).map((s) => tm("SECTORS", s)).join(" + ") || "—";
  const due = c.show_date?.value || c.deadline?.value;
  $("#needs").innerHTML = `
    <div class="nt-stage-box" tabindex="0" aria-label="${T("tree.aria")}">
      <div class="nt-tree" style="width:${W}px;height:${H}px">
        <svg class="nt-links" viewBox="0 0 ${W} ${H}" aria-hidden="true">${edges}</svg>
        <section class="nt-node nt-root" role="button" tabindex="0" style="left:${mid - 190}px" aria-label="${T("tree.zreset")}">
          <small>${T("tree.root")}${c.city?.value ? " · " + esc(c.city.value) : ""}</small><h2>${esc(sectors)}</h2>
          <div class="nt-meta"><span>${T("tree.budget")}<b>${c.budget?.value ? sar(c.budget.value) : "—"}</b></span>
            <span>${T("tree.needs")}<b>${num(r.needs.length)}</b></span><span>${T("tree.due")}<b>${due ? fmtDate(due) : "—"}</b></span></div></section>
        ${nodes}
      </div>
      <aside class="nt-panel" aria-live="polite"></aside>
      <div class="nt-ctl"><button type="button" data-ntz="in" aria-label="${T("tree.zin")}" title="${T("tree.zin")}">+</button><button type="button" data-ntz="out" aria-label="${T("tree.zout")}" title="${T("tree.zout")}">−</button><button type="button" data-ntz="reset" class="nt-reset" title="${T("tree.zreset")}">${IC.expand} <span>${T("tree.full")}</span></button></div>
      <div class="nt-hint">${T("tree.hint")}</div>
    </div>
    <div hidden>${r.needs.map((nd) => `<input type="checkbox" class="drop" value="${esc(nd.id)}" ${NT.dropped.has(nd.id) ? "checked" : ""}>`).join("")}</div>`;
  ntWire(r);
  const tips = r.tips || [];
  $("#tips").innerHTML = tips.length ? `${T("tipsLead")} ` + tips.map(esc).join(" · ") : "";
}
function ntWire(r) {
  const box = $("#needs .nt-stage-box"), tree = box.querySelector(".nt-tree"), panel = box.querySelector(".nt-panel");
  const { W, H, rtl, phases } = NT.layout;
  const cam = { k: 1, x: 0, y: 0 };
  let home = { k: 1, x: 0, y: 0 }, flyT, drag = null;
  const draw = () => { tree.style.transform = `translate(${cam.x}px,${cam.y}px) scale(${cam.k})`; box.classList.toggle("zoomed", !!NT.focus || Math.abs(cam.k - home.k) > 0.01 || Math.abs(cam.x - home.x) > 1); };
  const fly = () => { tree.classList.add("fly"); clearTimeout(flyT); flyT = setTimeout(() => tree.classList.remove("fly"), 700); };
  const fitHome = () => { const bw = box.clientWidth, bh = box.clientHeight, k = Math.min((bw - 32) / W, (bh - 56) / H, 1.15);
    home = { k, x: (bw - W * k) / 2, y: Math.max(12, (bh - 44 - H * k) / 2) }; };
  const rect = (el) => ({ x: parseFloat(el.style.left) || 0, y: parseFloat(el.style.top) || el.offsetTop, w: el.offsetWidth, h: el.offsetHeight });
  const union = (els) => { const rs = els.map(rect), x = Math.min(...rs.map((q) => q.x)), y = Math.min(...rs.map((q) => q.y));
    return { x, y, w: Math.max(...rs.map((q) => q.x + q.w)) - x, h: Math.max(...rs.map((q) => q.y + q.h)) - y }; };
  // zoom so `b` (tree coords) fills the free area of the stage (minus the details panel when it is open)
  const zoomTo = (b, withPanel) => {
    const bw = box.clientWidth, bh = box.clientHeight, narrow = bw <= 760, pad = 28;
    const pw = withPanel && !narrow ? 340 : 0, ph = withPanel && narrow ? bh * 0.5 : 0;
    const aw = bw - pw - pad * 2, ah = bh - ph - pad * 2 - 40;
    const k = ntClamp(Math.min(aw / b.w, ah / b.h), 0.35, withPanel ? 2.2 : 1.9);
    const ax = (rtl ? pw : 0) + pad, ay = pad;  // the panel sits at the inline end: keep the target in the other part
    Object.assign(cam, { k, x: ax + (aw - b.w * k) / 2 - b.x * k, y: ay + (ah - b.h * k) / 2 - b.y * k });
  };
  const setFocus = (f) => {
    NT.focus = f;
    tree.classList.toggle("focused", !!f);
    box.querySelectorAll(".nt-node.active,.nt-branch.active").forEach((e) => e.classList.remove("active", "selected"));
    panel.classList.remove("open");
    if (!f) return;
    if (f.type === "group") {
      box.querySelectorAll(`.nt-group[data-g="${f.g}"],.nt-role[data-g="${f.g}"],.nt-branch[data-g="${f.g}"]`).forEach((e) => e.classList.add("active"));
    } else {
      const el = box.querySelector(`.nt-role[data-need="${CSS.escape(f.need)}"]`);
      el?.classList.add("active", "selected"); if (el) { fill(el); panel.classList.add("open"); }
    }
  };
  const focusGroup = (g) => {
    const els = [...box.querySelectorAll(`.nt-group[data-g="${g}"],.nt-role[data-g="${g}"]`)];
    if (!els.length) return reset();
    setFocus({ type: "group", g: String(g) }); fly(); zoomTo(union(els), false); draw();
  };
  const focusRole = (el) => { setFocus({ type: "role", need: el.dataset.need, g: el.dataset.g }); fly(); zoomTo(rect(el), true); draw(); };
  const reset = () => { setFocus(null); fly(); Object.assign(cam, home); draw(); };
  const fill = (el) => {
    const g = phases[el.dataset.g], nd = g.needs.find((x) => x.id === el.dataset.need), pin = PINS.find((p) => p.need_id === nd.id);
    const dropped = NT.dropped.has(nd.id), lv = level(nd.importance);
    const row = (k, v) => `<div><dt>${k}</dt><dd>${v}</dd></div>`;
    panel.innerHTML = `<p>${esc(tm("PHASES", g.phase) || "")}</p><h3 dir="auto">${esc(nd.role)}</h3>
      <dl>${row(T("tree.period"), nd.phase_window ? `<bdi>${fmtDate(nd.phase_window[0])} ${T("arrow")} ${fmtDate(nd.phase_window[1])}</bdi>` : "—")}
        ${row(T("tree.level"), T("tree.lvl." + lv))}
        ${row(T("tree.source"), nd.mentioned ? T("tree.mentioned") : T("tree.inferred"))}
        ${row(T("tree.place"), nd.remote_ok ? T("tree.yes") : T("tree.no"))}
        ${pin ? row(T("tree.pinned"), esc(pinName(pin))) : ""}
        ${row(T("tree.imp"), `${num(pct(nd.importance))}%`)}</dl>
      <div class="nt-bar"><i></i></div>
      ${nd.reason ? `<p class="nt-why" dir="auto">${esc(nd.reason)}</p>` : ""}
      ${nd.consequence_if_ignored ? `<p class="nt-risk" dir="auto">${T("tree.risk")} ${esc(nd.consequence_if_ignored)}</p>` : ""}
      <div class="nt-actions"><button type="button" class="nt-drop${dropped ? " on" : ""}">${dropped ? T("tree.restore") : T("tree.drop")}</button>
        <button type="button" class="nt-back">${T("tree.back")}</button></div>`;
    requestAnimationFrame(() => requestAnimationFrame(() => { const b = panel.querySelector(".nt-bar i"); if (b) b.style.width = pct(nd.importance) + "%"; }));
    panel.querySelector(".nt-back").onclick = () => reset();
    panel.querySelector(".nt-drop").onclick = () => {
      const on = !NT.dropped.has(nd.id); on ? NT.dropped.add(nd.id) : NT.dropped.delete(nd.id);
      el.classList.toggle("dropped", on);
      const cb = $$("#needs .drop").find((x) => x.value === nd.id); if (cb) cb.checked = on;
      fill(el);
    };
  };
  const tap = (el) => {
    if (!el || el.classList.contains("nt-root")) return reset();
    if (el.classList.contains("nt-role")) return NT.focus?.need === el.dataset.need ? focusGroup(el.dataset.g) : focusRole(el);
    if (el.classList.contains("nt-group")) return NT.focus?.type === "group" && NT.focus.g === el.dataset.g ? reset() : focusGroup(el.dataset.g);
  };
  const zoomAt = (f, px, py) => {  // zoom by factor f around stage point (px, py)
    const k = ntClamp(cam.k * f, 0.3, 3); cam.x = px - (px - cam.x) * (k / cam.k); cam.y = py - (py - cam.y) * (k / cam.k); cam.k = k; draw();
  };
  const inUi = (e) => e.target.closest(".nt-panel,.nt-ctl");
  box.addEventListener("pointerdown", (e) => {
    if (inUi(e) || e.button !== 0) return;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, cx: cam.x, cy: cam.y, moved: false, el: e.target.closest(".nt-node") };
    tree.classList.remove("fly");
  });
  box.addEventListener("pointermove", (e) => {
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    if (!drag.moved) { drag.moved = true; box.setPointerCapture(e.pointerId); box.classList.add("panning"); }
    cam.x = drag.cx + dx; cam.y = drag.cy + dy; draw();
  });
  const end = (e) => { if (!drag || drag.id !== e.pointerId) return;
    const d = drag; drag = null; box.classList.remove("panning");
    if (!d.moved && e.type === "pointerup") tap(d.el); };
  box.addEventListener("pointerup", end); box.addEventListener("pointercancel", end);
  // plain wheel keeps scrolling the page; Ctrl/Cmd + wheel (and trackpad pinch) zooms the tree around the pointer
  box.addEventListener("wheel", (e) => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); tree.classList.remove("fly");
    const b = box.getBoundingClientRect(); zoomAt(Math.exp(-e.deltaY * 0.002), e.clientX - b.left, e.clientY - b.top); }, { passive: false });
  box.addEventListener("dblclick", (e) => { if (!e.target.closest(".nt-node,.nt-panel,.nt-ctl")) reset(); });
  box.querySelector(".nt-ctl").addEventListener("click", (e) => {
    const z = e.target.closest("[data-ntz]")?.dataset.ntz; if (!z) return;
    if (z === "reset") return reset();
    fly(); zoomAt(z === "in" ? 1.25 : 0.8, box.clientWidth / 2, box.clientHeight / 2);
  });
  box.addEventListener("keydown", (e) => {
    if (inUi(e)) return;
    const node = e.target.closest(".nt-node");
    if (node && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); return tap(node); }
    if (e.key === "Escape" || e.key === "0") { e.preventDefault(); return reset(); }
    const step = 40, k = { ArrowLeft: () => (cam.x += step), ArrowRight: () => (cam.x -= step), ArrowUp: () => (cam.y += step), ArrowDown: () => (cam.y -= step),
      "+": () => zoomAt(1.15, box.clientWidth / 2, box.clientHeight / 2), "=": () => zoomAt(1.15, box.clientWidth / 2, box.clientHeight / 2),
      "-": () => zoomAt(1 / 1.15, box.clientWidth / 2, box.clientHeight / 2) }[e.key];
    if (k) { e.preventDefault(); k(); draw(); }
  });
  const refocus = () => {  // after a resize / re-render: keep the same focus
    const f = NT.focus;
    const el = f?.type === "role" && box.querySelector(`.nt-role[data-need="${CSS.escape(f.need)}"]`);
    if (el) { setFocus(f); zoomTo(rect(el), true); }
    else if (f?.type === "group" && box.querySelector(`.nt-group[data-g="${f.g}"]`)) { setFocus(f); zoomTo(union([...box.querySelectorAll(`.nt-group[data-g="${f.g}"],.nt-role[data-g="${f.g}"]`)]), false); }
    else { setFocus(null); Object.assign(cam, home); }
    draw();
  };
  NT.resize = () => { if (!box.clientWidth) return; box.classList.toggle("nt-narrow", box.clientWidth <= 760); fitHome(); refocus(); };
  NT.resize();
}
window.addEventListener("resize", () => { if (!$("#needsSec").classList.contains("hidden")) NT.resize?.(); });

// ---------------------------------------------------------------- 3) pin editor (needs step + What-If bar)
function renderPinHosts() { $$("[data-pinhost]").forEach(renderPinHost); $("#wiPinCount").textContent = PINS.length ? `(${num(PINS.length)})` : ""; }
function renderPinHost(host) {
  if (!S || !S.needs) { host.innerHTML = ""; return; }
  const mode = host.dataset.mode || "db";
  const roleSel = host.querySelector(".pin-role")?.value, crole = host.querySelector(".pin-crole")?.value || "";
  const other = mode === "custom" && roleSel === OTHER_ROLE;
  const roles = S.needs.filter((n) => !n.custom).map((n) => `<option value="${esc(n.id)}" ${n.id === roleSel ? "selected" : ""}>${esc(n.role)}</option>`).join("")
    + (mode === "custom" ? `<option value="${OTHER_ROLE}" ${other ? "selected" : ""}>${T("pin.other")}</option>` : "");
  const nameOf = (p) => S.needs.find((n) => n.id === p.need_id)?.role || p.role || p.need_id;
  host.innerHTML = `
    <div class="flex flex-wrap items-start justify-between gap-3 mb-3">
      <div class="max-w-xl"><div class="font-bold text-sm text-ink">${T("pin.title")}</div><div class="text-xs text-muted leading-5 mt-0.5">${T("pin.sub")}</div></div>
      <div class="seg" role="tablist"><button type="button" data-pinmode="db" class="${mode === "db" ? "on" : ""}">${T("pin.db")}</button><button type="button" data-pinmode="custom" class="${mode === "custom" ? "on" : ""}">${T("pin.custom")}</button></div>
    </div>
    <div class="grid gap-2 items-start ${mode === "db" ? "md:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]" : "md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)_minmax(0,.9fr)_auto]"} text-ink">
      <div class="space-y-2 min-w-0"><select class="pin-field pin-role" aria-label="${T("pin.role")}">${roles}</select>
        <input class="pin-field pin-crole" maxlength="60" placeholder="${T("pin.crole")}" aria-label="${T("pin.crole")}" value="${esc(crole)}" ${other ? "" : "hidden"}></div>
      ${mode === "db"
        ? `<div class="relative"><input class="pin-field pin-q" autocomplete="off" placeholder="${T("pin.search")}" value="${esc(host.dataset.sel ? PRS[host.dataset.sel]?.name || "" : "")}"><div class="pin-results" hidden></div></div>`
        : `<input class="pin-field pin-name" placeholder="${T("pin.name")}"><input class="pin-field pin-cost" type="number" min="0" step="500" placeholder="${T("pin.cost")}">`}
      <button type="button" class="btn btn-primary" data-pinadd>${T("pin.add")}</button>
    </div>
    <div class="flex flex-wrap gap-2 mt-3">${PINS.length ? PINS.map((p) => `
      <span class="pin-chip"><span><b>${esc(pinName(p))}</b>${p.practitioner_id ? "" : ` <span class="text-muted">(${T("pin.ext")})</span>`} ${T("arrow")} ${esc(nameOf(p))}${p.estimated_cost != null ? ` · ${sar(p.estimated_cost)}` : ""}</span>
        <button type="button" data-unpin="${esc(p.need_id)}" aria-label="remove">${IC.close}</button></span>`).join("")
      : `<span class="text-xs text-muted">${T("pin.empty")}</span>`}</div>`;
}
function renderPinResults(host) {
  const box = host.querySelector(".pin-results"), q = host.querySelector(".pin-q").value.trim().toLowerCase();
  const sector = S?.card?.sector?.value, need = S?.needs?.find((n) => n.id === host.querySelector(".pin-role").value);
  const sec = need?.sector || sector;
  const list = Object.values(PRS)
    .filter((p) => !q || `${p.name} ${p.specialty} ${p.city}`.toLowerCase().includes(q))
    .sort((a, b) => (b.sectors.includes(sec) - a.sectors.includes(sec)) || a.name.localeCompare(b.name, LANG))
    .slice(0, 8);
  box.innerHTML = list.length ? list.map((p) => `
    <button type="button" data-pinpick="${esc(p.id)}" class="${host.dataset.sel === p.id ? "on" : ""}">
      <span class="min-w-0"><b>${esc(p.name)}</b>${p.is_rising_talent ? ` <span class="text-[11px] text-accent font-normal">${T("card.rising")}</span>` : ""}<span class="block text-xs text-muted truncate">${esc(p.specialty)} · ${esc(p.city)}</span></span>
      <span class="text-xs text-muted whitespace-nowrap">${sar(p.typical_fee_min)} – ${num(p.typical_fee_max)}</span></button>`).join("")
    : `<div class="p-3 text-xs text-muted">${T("pin.noRes")}</div>`;
  box.hidden = false;
}
const OTHER_ROLE = "__other";
async function addPin(host) {
  let need_id = host.querySelector(".pin-role").value, role = null;
  let pin;
  if (need_id === OTHER_ROLE) {  // "غير ذلك" / "Other": a custom role typed by the owner becomes a new need
    role = host.querySelector(".pin-crole").value.trim();
    if (!role) return showError(T("pin.needRole"));
    need_id = "x" + Date.now().toString(36);
  }
  if ((host.dataset.mode || "db") === "db") {
    const id = host.dataset.sel;
    if (!id) return showError(T("pin.needSel"));
    pin = { need_id, practitioner_id: id };
  } else {
    const name = host.querySelector(".pin-name").value.trim(), cost = parseInt(host.querySelector(".pin-cost").value, 10);
    if (!name) return showError(T("pin.needName"));
    pin = { need_id, name, ...(cost >= 0 ? { estimated_cost: cost } : {}), ...(role ? { role } : {}) };
  }
  PINS = PINS.filter((p) => p.need_id !== need_id && (!pin.practitioner_id || p.practitioner_id !== pin.practitioner_id));
  PINS.push(pin); delete host.dataset.sel;
  const ci = host.querySelector(".pin-crole"); if (ci) ci.value = "";
  await pinsChanged();
}
async function pinsChanged() {
  renderPinHosts(); if (S) renderNeeds(S);
  if (S && (S.status === "built" || S.status === "infeasible")) await whatIf({ pins: true });
}

// ---------------------------------------------------------------- results
const nameBtn = (id, name, cls = "") => `<button type="button" class="pname ${cls}" data-contact="${esc(id)}">${esc(name)}</button>`;
const companyBtn = (id, name) => `<button type="button" class="cname" data-contact="${esc(id)}" data-focus="company">${esc(name)}</button>`;
const entityPill = (m) => (m.entity_label ? `<span class="pill bg-brand text-white">${esc(T("ENTITY")[m.entity_type] || m.entity_label)}</span>` : "");
function companyContact(m) {  // agencies / full-service companies: phone, email, website + full contact card
  const p = m.practitioner, c = p.contact || {}, co = c.company || {};
  if (!m.entity_label) return "";
  const tel = co.phone || c.phone, mail = co.email || c.email, web = safeUrl(co.website);
  return `<div class="co-contact text-xs flex flex-wrap items-center gap-x-3 gap-y-1">
    <button type="button" class="cname" data-contact="${esc(p.id)}" data-focus="company">${T("card.contact")}</button>
    ${tel ? `<a href="${esc(telHref(tel))}" dir="ltr">${esc(tel)}</a>` : ""}${mail ? `<a href="mailto:${esc(mail)}" dir="ltr">${esc(mail)}</a>` : ""}
    ${web ? `<a href="${esc(web)}" target="_blank" rel="noopener noreferrer" dir="ltr">${esc(web.replace(/^https?:\/\//, ""))}</a>` : ""}</div>
    ${(p.services || []).length ? `<div class="text-xs text-muted">${T("card.covers")} ${p.services.map(esc).join(LANG === "ar" ? "، " : ", ")}</div>` : ""}`;
}
const contactOf = (id) => PRS[id]?.contact || S?.team?.find((m) => m.practitioner.id === id)?.practitioner?.contact || null;
function collabIds(r) {
  return new Set((r.notes || []).filter((n) => n.startsWith("collaboration bonus")).flatMap((n) => n.replace(/^collaboration bonus: | worked together before$/g, "").split(" & ")));
}
// Actionable, bar-free member metrics: exact budget share, location status pill, concrete availability, tags.
const MX_IC = {
  budget: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 3v9l6 5"/></svg>`,
  loc: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s7-7.5 7-13a7 7 0 0 0-14 0c0 5.5 7 13 7 13z"/><circle cx="12" cy="9" r="2.5"/></svg>`,
  avail: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="5" width="18" height="16"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>`,
  exp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2l3 6.5 7 .8-5.2 4.8 1.4 7L12 17.6 5.8 21l1.4-7L2 9.3l7-.8z"/></svg>`,
};
function memberMetrics(m, sector) {
  const p = m.practitioner, a = m.availability || {}, loc = m.location || {};
  const row = (k, body) => `<div class="mx"><span class="mx-k">${MX_IC[k]}${T("mx." + k)}</span><div class="min-w-0">${body}</div></div>`;
  const locTxt = loc.kind === "out_of_scope" ? T("mx.oos", { p: num(loc.surcharge_pct ?? 5) })
    : loc.kind === "remote" ? T("mx.remoteFrom", { city: esc(loc.city || "") }) : T("mx.local", { city: esc(loc.city || p.city || "—") });
  const availTxt = a.full ? `<span class="avail-full">${T("mx.full")}</span>`
    : a.from ? `<span class="avail-win">${T("mx.win", { a: fmtDate(a.from), b: fmtDate(a.to) })}</span>` : "—";
  const tags = [...(p.specialties || []).slice(0, 3).map((s) => `<span class="tag">${esc(s)}</span>`),
    p.works_count ? `<span class="tag gold">${T("mx.works", { n: num(p.works_count) })}</span>` : "",
    p.since ? `<span class="tag gold">${T("mx.since", { y: esc(p.since) })}</span>` : "",
    sector && (p.sectors || []).includes(sector) ? `<span class="tag">${T("mx.match")}</span>` : ""].filter(Boolean).join(" ");
  return `<div class="border-y border-line py-1">
    ${row("budget", `<span class="mx-big">${share(m.budget_share)}</span> <span class="text-muted text-xs">${T("mx.ofBudget")}</span> <span class="text-xs text-sub">· ${sar(m.estimated_cost)}</span>`)}
    ${row("loc", `<span class="loc ${esc(loc.kind || "local")}"><i></i>${locTxt}</span>`)}
    ${row("avail", `${availTxt}<div class="text-[11px] text-muted mt-0.5">${T("mx.role", { a: fmtDate(a.role_from), b: fmtDate(a.role_to) })}${a.covers_role === false ? ` · <span class="text-danger">${T("mx.notCover")}</span>` : ""}</div>`)}
    ${row("exp", `<div class="flex flex-wrap gap-1">${tags || "—"}</div>`)}
  </div>`;
}
function renderResults(r) {
  if (document.activeElement?.id !== "wiBudget") { $("#wiBudget").value = r.budget ?? ""; $("#wiRange").value = r.budget ?? 100000; }
  $("#wiShift").value = r.overrides?.shift_days ?? 0;
  $("#wiRemote").checked = (r.overrides?.remote_needs || []).length > 0;

  const inf = $("#infeasible");
  inf.classList.toggle("hidden", r.status !== "infeasible");
  if (r.status === "infeasible") {
    inf.innerHTML = `<div class="font-bold text-danger mb-2">${T("inf.head")}</div>
      <ul class="text-sm space-y-1 mb-3">${r.blocking.map((b) => `<li>• ${esc(b)}</li>`).join("")}</ul>
      ${r.concessions.length ? `<div class="text-sm font-semibold mb-2">${T("inf.conc")}</div>
      <div class="flex flex-wrap gap-2">${r.concessions.map((c) => `<button class="btn btn-primary !py-1.5 text-xs" data-conc="${esc(c.id)}">${esc(c.label)}</button>`).join("")}</div>` : `<div class="text-sm">${T("inf.tryWi")}</div>`}`;
  }
  const built = r.status === "built";
  $("#openReport").classList.toggle("hidden", !built);
  $("#openFund").classList.toggle("hidden", !(built && r.card?.funding?.value === "requested"));
  $("#summary").innerHTML = built ? `
    <span class="card px-3 py-2">${T("sum.cost")} <b>${sar(r.total_cost)}</b></span>
    <span class="card px-3 py-2">${T("sum.budget")} <b>${sar(r.budget)}</b></span>
    <span class="card px-3 py-2">${T("sum.left")} <b class="text-ok">${sar(r.budget - r.total_cost)}</b></span>
    <span class="card px-3 py-2">${r.check?.ok ? `<span class='text-ok'>${T("sum.ok")}</span>` : `<span class='text-danger'>${T("sum.warn")}</span>`}</span>` : "";
  $("#extraSec").classList.toggle("hidden", !built);
  if (!built) { $("#team").innerHTML = ""; return; }

  const collab = collabIds(r), ar = T("arrow");
  const sector = r.card?.sector?.value;
  $("#team").innerHTML = r.team.map((m) => {
    const p = m.practitioner;
    return `<div class="card p-4 space-y-3 ${m.pinned ? "!border-accent" : ""}">
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-start gap-3 min-w-0">${avatar(p)}
        <div class="min-w-0"><div class="text-xs text-accent font-semibold">${esc(m.role)}</div><div class="font-bold text-lg">${nameBtn(p.id, p.name)}</div>
          ${p.contact?.company && p.type !== "company" ? `<div class="mt-0.5">${companyBtn(p.id, p.contact.company.name)}</div>` : ""}
          <div class="text-xs text-muted">${esc(p.city || "—")} · ${esc(tm("PHASES", m.phase))}</div></div></div>
        <div class="text-end shrink-0"><div class="font-bold">${sar(m.estimated_cost)}</div>${m.out_of_scope ? `<div class="text-[11px] text-muted whitespace-nowrap">${T("card.oosBase")} ${sar(m.out_of_scope.base_cost)} + ${num(m.out_of_scope.surcharge)}</div>` : ""}${m.external ? "" : `<div class="text-xs text-muted">${T("card.fit")} ${num(pct(m.score))}%</div>`}</div>
      </div>
      ${m.out_of_scope ? `<div class="oos-note" dir="${LANG === "ar" ? "rtl" : "ltr"}"><b>${T("card.oos")}</b> — ${esc(LANG === "ar" ? m.out_of_scope.note_ar : m.out_of_scope.note_en)}</div>` : ""}
      <div class="flex flex-wrap gap-1">
        ${entityPill(m)}
        ${m.custom_role ? `<span class="pill bg-accent-soft text-accent">${T("card.custom")}</span>` : ""}
        ${m.pinned ? `<span class="pill bg-accent text-white">${T("card.pinned")}</span>` : ""}
        ${m.external ? `<span class="pill bg-slate-soft text-slate">${T("card.external")}</span>` : ""}
        ${p.is_rising_talent ? `<span class="pill bg-accent-soft text-accent">${T("card.rising")}</span>` : ""}
        ${collab.has(p.id) ? `<span class="pill bg-slate-soft text-ink">${T("card.collab")}</span>` : ""}
        ${p.verified_license ? `<span class="pill bg-ok-soft text-ok">${T("card.licensed")}</span>` : ""}
      </div>
      ${m.external ? `<p class="text-xs text-muted leading-5">${T("card.extNote")}</p>` : ""}
      ${companyContact(m)}
      ${memberMetrics(m, sector)}
      <p class="text-sm leading-7 bg-canvas border-s-2 border-ink p-3" dir="auto">${esc(m.explanation)}</p>
      <div class="flex items-center justify-between gap-2 text-xs">
        <span class="text-muted">${T("card.backup")} ${m.backup ? `<b class="text-ink">${nameBtn(m.backup.id, m.backup.name)}</b> (${sar(m.backup.estimated_cost)})` : T("none")}</span>
        <button class="btn btn-danger !py-1 !px-2 text-xs shrink-0" data-reject="${esc(m.need_id)}">${T("card.reject")}</button>
      </div></div>`;
  }).join("");

  const ids = Object.fromEntries(r.team.map((m) => [m.practitioner.name, m.practitioner.id]));
  $("#tab-timeline").innerHTML = `<ol class="relative border-s-2 border-line ms-2 space-y-4">${r.timeline.map((t) => `
    <li class="ps-4 relative"><span class="absolute -start-[7px] top-1.5 w-3 h-3 bg-ink"></span>
      <div class="font-bold">${esc(tm("PHASES", t.phase) || (LANG === "ar" ? t.phase_ar : t.phase_en))} <span class="text-xs text-muted font-normal" dir="ltr">${esc(t.start)} ${ar} ${esc(t.end)}</span></div>
      <div class="text-sm text-muted">${t.roles.map((x, i) => `${esc(x)}: <b class="text-ink">${ids[t.members[i]] ? nameBtn(ids[t.members[i]], t.members[i]) : esc(t.members[i])}</b>`).join(" · ")}</div></li>`).join("")}</ol>`;
  $("#brief").textContent = r.brief || ""; $("#brief").dir = LANG === "ar" ? "rtl" : "ltr";
}

// ================================================================ report Gantt chart
// Phases as summary bars, each role as a sub-row with its own window, permits / show day / delivery as milestones,
// month + week scale and a "today" line. Positions use inset-inline-start, so time runs right-to-left in Arabic.
function ganttHTML(r) {
  const DAY = 864e5, d = (x) => Date.parse(String(x).slice(0, 10) + "T00:00:00Z");
  const c = r.card || {}, gt = T("rp.gt");
  const fmt = (x, o) => new Intl.DateTimeFormat(LANG === "ar" ? "ar-SA-u-ca-gregory-nu-latn" : "en-GB", { timeZone: "UTC", ...o }).format(x);
  const day = (x) => fmt(x, { day: "numeric", month: "long" });
  const phaseName = (t) => tm("PHASES", t.phase) || (LANG === "ar" ? t.phase_ar : t.phase_en) || t.phase;
  // milestones: permits (with their deadline), official show day, delivery
  const ms = [];
  (r.deadlines || []).filter((a) => a.kind === "permit" && a.date).forEach((a) => ms.push({ at: d(a.date), sev: a.severity, pre: gt.before,
    kind: gt.permit, tip: LANG === "ar" ? a.ar : a.en,
    label: (LANG === "ar" ? a.permit : (String(a.en || "").match(/[“"]([^”"]+)[”"]/) || [])[1]) || T("dl.kind")[a.kind] || a.kind }));
  if (c.show_date?.value) ms.push({ at: d(c.show_date.value), label: gt.show, sev: "info", kind: gt.event, tip: gt.showTip });
  if (c.deadline?.value && c.deadline.value !== c.show_date?.value) ms.push({ at: d(c.deadline.value), label: gt.delivery, sev: "info", kind: gt.event, tip: gt.deliveryTip });
  ms.sort((a, b) => a.at - b.at);
  const pts = [...r.timeline.flatMap((t) => [d(t.start), d(t.end)]), ...ms.map((x) => x.at)];
  const t0 = Math.min(...pts) - 2 * DAY, t1 = Math.max(...pts) + 4 * DAY, span = t1 - t0;
  const pos = (x) => ((x - t0) / span) * 100;
  // months only on the scale, light week lines in the background
  let months = "", lines = "";
  for (let m = new Date(t0); m < t1; m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1))) {
    const a = Math.max(t0, Date.UTC(m.getUTCFullYear(), m.getUTCMonth(), 1)), b = Math.min(t1, Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1));
    months += `<div class="gs-mon" style="inset-inline-start:${pos(a)}%;width:${pos(b) - pos(a)}%">${esc(fmt(a, { month: "long" }))}</div>`;
    if (a > t0) lines += `<i class="m" style="inset-inline-start:${pos(a)}%"></i>`;
  }
  for (let w = t0 + 7 * DAY; w < t1; w += 7 * DAY) lines += `<i style="inset-inline-start:${pos(w)}%"></i>`;
  const now = Date.now(), showNow = now >= t0 && now <= t1;
  if (showNow) lines += `<i class="now" style="inset-inline-start:${pos(now)}%"><span>${gt.today}</span></i>`;
  const rows = r.timeline.map((t, i) => {
    const s = d(t.start), e = d(t.end), n = Math.round((e - s) / DAY) + 1;
    const team = r.team.filter((m) => m.phase === t.phase).map((m) => `${esc(m.role)}: <b>${esc(m.practitioner.name)}</b>`).join(" · ");
    const left = pos(s), w = Math.max(3, pos(e + DAY) - left);
    return `<div class="gs-row">
      <div class="gs-lab"><span class="gs-n">${num(i + 1)}</span><div><b>${esc(phaseName(t))}</b><small>${gt.days.replace("{n}", num(n))}</small></div></div>
      <div class="gs-tr"><div class="gs-bar c${i % 4}" style="inset-inline-start:${left}%;width:${w}%">${esc(day(s))} ${T("arrow")} ${esc(day(e))}</div>
        ${team ? `<div class="gs-team" style="${left + w / 2 > 55 ? `padding-inline-end:${Math.max(0, 100 - left - w)}%;text-align:end` : `padding-inline-start:${left}%`}">${team}</div>` : ""}</div></div>`;
  }).join("");
  const msRow = ms.length ? `<div class="gs-row gs-msrow"><div class="gs-lab"><span class="gs-n gs-flag">${IC.flag}</span><div><b>${gt.ms}</b></div></div>
      <div class="gs-tr">${ms.map((x, i) => { const p = pos(x.at + DAY / 2), side = p < 22 ? "s" : p > 78 ? "e" : "c";
        return `<span class="gs-ms" style="inset-inline-start:${p}%">
          <button type="button" class="gs-pin ${x.sev}" aria-expanded="false" aria-label="${esc(x.label)}">${num(i + 1)}</button>
          <span class="gs-pop ${side}" role="dialog"><span class="gs-pop-k">${esc(x.kind || "")}${x.sev === "high" ? ` · <em>${gt.urgent}</em>` : ""}</span>
            <b>${esc(x.label)}</b><span class="gs-pop-d">${x.pre ? gt.due : gt.date}: <b>${esc(day(x.at))}</b></span>
            ${x.tip ? `<span class="gs-pop-t" dir="auto">${esc(x.tip)}</span>` : ""}</span></span>`; }).join("")}</div></div>` : "";
  const msList = ms.length ? `<ol class="gs-mslist print-only">${ms.map((x, i) => `<li><span class="gs-pin ${x.sev}">${num(i + 1)}</span><span>${esc(x.label)}</span><b>${x.pre ? x.pre + " " : ""}${esc(day(x.at))}</b></li>`).join("")}</ol>` : "";
  return `<p class="gs-hint">${gt.hint}</p>
    <div class="gs">
      <div class="gs-row gs-head"><div class="gs-lab"></div><div class="gs-tr gs-scale">${months}</div></div>
      <div class="gs-body"><div class="gs-grid">${lines}</div>${rows}${msRow}</div>
    </div>${msList}`;
}

function closeGsPins(except) {
  $$(".gs-ms.open").forEach((m) => { if (m !== except) { m.classList.remove("open"); m.querySelector(".gs-pin").setAttribute("aria-expanded", "false"); } });
}
document.addEventListener("click", (e) => {
  const pin = e.target.closest(".gs-pin");
  if (!pin || !pin.closest(".gs-ms")) { if (!e.target.closest(".gs-pop")) closeGsPins(); return; }
  const m = pin.closest(".gs-ms"), open = !m.classList.contains("open");
  closeGsPins(m);
  m.classList.toggle("open", open);
  pin.setAttribute("aria-expanded", String(open));
});
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeGsPins(); });

// ================================================================ 4) executive report
function renderReport() {
  const r = S; if (!r || r.status !== "built") return;
  const c = r.card || {}, ar = T("arrow"), collab = collabIds(r);
  const used = Math.min(100, Math.round((r.total_cost / r.budget) * 100));
  const today = new Date().toLocaleDateString(LANG === "ar" ? "ar-SA" : "en-GB", { year: "numeric", month: "long", day: "numeric" });
  const dates = r.timeline.flatMap((t) => [new Date(t.start), new Date(t.end)]);
  const t0 = Math.min(...dates), span = Math.max(1, Math.max(...dates) - t0);
  const badge = (m) => [entityPill(m), m.custom_role && `<span class="pill bg-accent-soft text-accent">${T("card.custom")}</span>`,
    m.pinned && `<span class="pill bg-accent text-white">${T("card.pinned")}</span>`,
    m.external && `<span class="pill bg-slate-soft text-slate">${T("card.external")}</span>`,
    m.practitioner.is_rising_talent && `<span class="pill bg-accent-soft text-accent">${T("card.rising")}</span>`,
    collab.has(m.practitioner.id) && `<span class="pill bg-slate-soft text-ink">${T("card.collab")}</span>`,
    m.practitioner.verified_license && `<span class="pill bg-ok-soft text-ok">${T("card.licensed")}</span>`].filter(Boolean).join(" ");
  $("#reportBody").innerHTML = `
    <header class="flex flex-wrap items-center justify-between gap-6 pb-6 border-b-2 border-ink">
      <div class="flex items-center gap-4">
        <img src="/static/assets/cdf-logo.svg" width="153" height="26" alt="CDF">
        <span class="w-px h-9 bg-line2"></span>
        <div><div class="text-xl font-bold leading-6">${LANG === "ar" ? `وصل <span class="text-muted font-medium text-sm">Wasl</span>` : "Wasl"}</div><div class="text-xs text-muted">${T("rp.service")}</div></div>
      </div>
      <div class="text-xs text-muted leading-6 text-end"><div>${T("rp.generated")}: <b class="text-ink">${today}</b></div><div>${T("rp.ref")}: <b class="text-ink font-mono" dir="ltr">WSL-${esc(r.session_id).toUpperCase()}</b></div></div>
    </header>

    <section class="rp-sec py-7">
      <div class="step tracking-wider">${T("rp.kicker")}</div>
      <h1 id="rpTitle" class="display-sm-bold mt-1">${T("rp.title")}</h1>
      <p class="text-md-regular text-sub mt-3 leading-7" dir="auto">${esc(r.idea || "")}</p>
      ${c.style?.value || r.style_notes ? `<p class="text-sm text-muted mt-1">${T("rp.style")}: <b class="text-ink">${esc(c.style?.value || r.style_notes)}</b></p>` : ""}
      ${c.team_mode?.value ? `<p class="text-sm text-muted mt-1">${T("FIELDS").team_mode}: <b class="text-ink">${esc(T("TEAM_MODE")[c.team_mode.value] || c.team_mode.value)}</b>${r.team_composition ? ` — <span dir="auto">${esc(r.team_composition)}</span>` : ""}</p>` : ""}
    </section>

    <section class="rp-sec pb-7">
      <h3>${T("rp.card")}</h3>
      <div class="grid grid-cols-2 md:grid-cols-3 border-t border-s border-line">${Object.entries(T("FIELDS")).map(([k, label]) => { const f = c[k] || { status: "missing" };
        return `<div class="border-b border-e border-line p-3"><div class="text-xs text-muted flex items-center justify-between gap-2">${label}<span class="pill ${PILL_CLS[f.status]}">${T("PILL")[f.status]}</span></div><div class="font-semibold mt-1">${esc(fmtField(k, f.value))}</div></div>`; }).join("")}</div>
    </section>

    <section class="rp-sec pb-7">
      <h3>${T("rp.budget")}</h3>
      <div class="grid sm:grid-cols-3 gap-3">
        <div class="kpi"><div class="step">${T("rp.total")}</div><div class="v">${sar(r.budget)}</div></div>
        <div class="kpi" style="border-top:3px solid #0D121C"><div class="step">${T("rp.teamCost")}</div><div class="v">${sar(r.total_cost)}</div><div class="text-xs text-muted">${num(used)}% ${T("rp.share")}</div></div>
        <div class="kpi" style="border-top:3px solid #1B8354"><div class="step">${T("rp.left")}</div><div class="v text-ok">${sar(r.budget - r.total_cost)}</div><div class="text-xs text-muted">${num(100 - used)}% ${T("rp.share")}</div></div>
      </div>
      <div class="flex h-3 mt-4 bg-ok-soft"><i class="block h-full bg-brand" style="width:${used}%"></i></div>
      <div class="mt-5 text-xs text-muted mb-2">${T("rp.perRole")}</div>
      <div class="space-y-2">${r.team.map((m) => `
        <div class="grid grid-cols-[minmax(0,15rem)_1fr_auto] items-center gap-3 text-sm"><span class="min-w-0">${esc(m.role)} <span class="pct-tag">(${share(m.estimated_cost / r.budget)})</span></span>
          <div class="h-2 bg-canvas"><i class="block h-full ${m.pinned ? "bg-accent" : "bg-brand"}" style="width:${Math.round((m.estimated_cost / r.budget) * 100)}%"></i></div>
          <b class="whitespace-nowrap">${sar(m.estimated_cost)}</b></div>`).join("")}</div>
    </section>

    <section class="pb-7">
      <h3>${T("rp.team")}</h3>
      <div class="overflow-x-auto"><table>
        <thead><tr><th>${T("rp.role")}</th><th>${T("rp.member")}</th><th>${T("rp.cost")}</th><th>${T("rp.fit")}</th><th>${T("rp.backup")}</th><th class="min-w-[16rem]">${T("rp.why")}</th></tr></thead>
        <tbody>${r.team.map((m) => `<tr>
          <td><b>${esc(m.role)}</b> <span class="pct-tag">(${share(m.estimated_cost / r.budget)})</span><div class="text-xs text-muted">${esc(tm("PHASES", m.phase))}</div></td>
          <td><b>${esc(m.practitioner.name)}</b><div class="text-xs text-muted">${esc(m.practitioner.city || "")}${m.practitioner.contact?.company && m.practitioner.type !== "company" ? " · " + esc(m.practitioner.contact.company.name) : ""}</div>${m.entity_label ? `<div class="text-xs text-muted" dir="ltr">${esc([m.practitioner.contact?.company?.phone, m.practitioner.contact?.company?.email].filter(Boolean).join(" · "))}</div>` : ""}<div class="flex flex-wrap gap-1 mt-1">${badge(m)}</div></td>
          <td class="whitespace-nowrap font-semibold">${sar(m.estimated_cost)}${m.out_of_scope ? `<div class="text-xs text-warn font-normal">${T("card.oos")} (+${num(m.out_of_scope.surcharge)})</div>` : ""}</td>
          <td>${m.external ? "—" : pct(m.score) + "%"}</td>
          <td>${m.backup ? `${esc(m.backup.name)}<div class="text-xs text-muted whitespace-nowrap">${sar(m.backup.estimated_cost)}</div>` : T("none")}</td>
          <td class="leading-6 text-sub" dir="auto">${esc(m.explanation)}</td></tr>`).join("")}</tbody>
      </table></div>
    </section>

    <section class="pb-7">
      <h3>${T("rp.timeline")}</h3>
      ${ganttHTML(r)}
    </section>

    <section class="rp-sec pb-7">
      <h3>${T("rp.deadlines")}</h3>
      ${(r.deadlines || []).length ? `<ul class="space-y-2 text-sm">${r.deadlines.map(dlItem).join("")}</ul>` : `<p class="text-sm text-muted">${T("rp.noDeadlines")}</p>`}
    </section>

    <section class="rp-sec pb-7">
      <h3>${T("rp.permits")}</h3>
      ${(r.permits || []).length ? `<ol class="grid sm:grid-cols-2 gap-2">${r.permits.map((p, i) => `<li class="flex items-start gap-3 border border-line p-3 text-sm"><span class="w-6 h-6 bg-brand text-white text-xs font-bold flex items-center justify-center shrink-0">${num(i + 1)}</span>${esc(p)}</li>`).join("")}</ol>`
        : `<p class="text-sm text-muted">${T("rp.noPermits")}</p>`}
    </section>

    <section class="pb-7">
      <h3>${T("rp.brief")}</h3>
      <pre class="whitespace-pre-wrap font-sans text-sm leading-7 bg-canvas border border-line p-5" dir="${LANG === "ar" ? "rtl" : "ltr"}">${esc(r.brief || "")}</pre>
    </section>

    <footer class="rp-sec pt-5 border-t-2 border-ink text-xs text-muted space-y-1">
      <p class="${r.check?.ok ? "text-ok" : "text-danger"} font-medium">${r.check?.ok ? T("rp.checkOk") : `${T("rp.checkWarn")} ${esc((r.check?.issues || []).join("; "))}`}</p>
      <p>${T("rp.foot")}</p>
    </footer>`;
}

// ================================================================ 5) portfolio modal + offline poster art
function hash(s) { let h = 2166136261; for (const ch of String(s)) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
function rng(seed) { return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function poster(sector, key, year) {
  const R = rng(hash(key)), id = "p" + hash(key).toString(36), f = (x) => x.toFixed(1);
  const yr = (y = 66) => `<text x="376" y="${y}" text-anchor="end" direction="ltr" style="direction:ltr" font-family="IBM Plex Sans Arabic, sans-serif" font-size="56" font-weight="700" fill="none" stroke-width="1.2"`;
  const alt = hash(key) % 2 === 1;  // second motif per sector for variety
  if (sector === "film" && alt) {  // contact sheet: three frames of a horizon with a sun
    const sunX = 0.2 + R() * 0.6, hz = 0.55 + R() * 0.15;
    const frame = (x, i) => { const w = 112, h = 150, y = 75, s = sunX + (i - 1) * 0.12;
      return `<g><rect x="${x}" y="${y}" width="${w}" height="${h}" fill="#1F2A37"/>
        <circle cx="${f(x + w * s)}" cy="${f(y + h * (hz - 0.18))}" r="${f(12 + i * 3)}" fill="#C8A27A" fill-opacity="${f(0.55 + i * 0.2)}"/>
        <path d="M${x} ${f(y + h * hz)} Q ${f(x + w * .5)} ${f(y + h * (hz - .1 + R() * .2))} ${x + w} ${f(y + h * hz)} V${y + h} H${x}Z" fill="#8C6239" fill-opacity=".75"/>
        <rect x="${x}" y="${y}" width="${w}" height="${h}" fill="none" stroke="#F3F4F6" stroke-opacity=".6"/>
        <text x="${x + 6}" y="${y + h + 16}" direction="ltr" style="direction:ltr" font-size="10" fill="#C8A27A" font-family="monospace">${String(i + 1).padStart(2, "0")}A</text></g>`; };
    return `<svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="400" height="300" fill="#0D121C"/>${[20, 144, 268].map(frame).join("")}
      <path d="M${f(40 + R() * 300)} 70 l14 0 l-14 14 z" fill="#B42318"/>
      ${yr(58)} stroke="#ffffff40">${year}</text></svg>`;
  }
  if (sector === "fashion" && alt) {  // pattern-cutting board: stacked fabric folds + tape measure
    const folds = [...Array(5)].map((_, i) => { const y = 60 + i * 42 + R() * 10, c = ["#0D121C", "#1F2A37", "#8C6239", "#C8A27A", "#E9D9C6"][i];
      return `<path d="M-10 ${f(y)} C 120 ${f(y - 30 + R() * 60)}, 260 ${f(y + 40 - R() * 60)}, 410 ${f(y)} V${f(y + 60)} H-10Z" fill="${c}"/>`; }).join("");
    const ticks = [...Array(26)].map((_, i) => `<path d="M${16 + i * 15} 22 v${i % 2 ? 6 : 11}" stroke="#0D121C"/>`).join("");
    return `<svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="400" height="300" fill="#F6EFE7"/>${folds}
      <rect x="0" y="14" width="400" height="22" fill="#F3E2C3"/>${ticks}
      <circle cx="${f(60 + R() * 280)}" cy="${f(110 + R() * 90)}" r="18" fill="none" stroke="#F6EFE7" stroke-width="3" stroke-dasharray="4 4"/>
      ${yr(96)} stroke="#F6EFE7cc">${year}</text></svg>`;
  }
  if (sector === "film") {
    const cx = 120 + R() * 160, cy = 150 + (R() - .5) * 30, rot = R() * 60, rad = 62 + R() * 18;
    const blades = [...Array(6)].map((_, i) => { const a = (i * 60 + rot) * Math.PI / 180, b = a + 1.05;
      return `<path d="M${f(Math.cos(a) * rad * .38)} ${f(Math.sin(a) * rad * .38)} L${f(Math.cos(b) * rad)} ${f(Math.sin(b) * rad)}" stroke="#C8A27A" stroke-width="1.6"/>`; }).join("");
    const hexa = [...Array(6)].map((_, i) => { const a = (i * 60 + rot) * Math.PI / 180; return `${f(Math.cos(a) * rad * .38)},${f(Math.sin(a) * rad * .38)}`; }).join(" ");
    const perf = (y) => [...Array(20)].map((_, i) => `<rect x="${i * 20 + 5}" y="${y}" width="10" height="9" fill="#F3F4F6" opacity=".75"/>`).join("");
    return `<svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs>
      <linearGradient id="${id}b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
      <radialGradient id="${id}g" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#8C6239" stop-opacity=".55"/><stop offset="1" stop-color="#8C6239" stop-opacity="0"/></radialGradient></defs>
      <rect width="400" height="300" fill="#0D121C"/>
      <path d="M${f(cx + 40)} -10 L${f(cx + 230)} 310 L${f(cx - 120)} 310 Z" fill="url(#${id}b)"/>
      <circle cx="${f(cx)}" cy="${f(cy)}" r="${f(rad * 1.9)}" fill="url(#${id}g)"/>
      <g transform="translate(${f(cx)} ${f(cy)})"><circle r="${f(rad)}" fill="none" stroke="#C8A27A" stroke-width="2"/><circle r="${f(rad + 9)}" fill="none" stroke="#C8A27A" stroke-opacity=".35" stroke-dasharray="2 6"/>
        ${blades}<polygon points="${hexa}" fill="#8C6239" fill-opacity=".35" stroke="#C8A27A" stroke-width="1.2"/></g>
      <rect width="400" height="26" fill="#000"/>${perf(8)}<rect y="274" width="400" height="26" fill="#000"/>${perf(282)}
      ${yr()} stroke="#ffffff59">${year}</text></svg>`;
  }
  if (sector === "fashion") {
    const x = 150 + R() * 100, w = 34 + R() * 12, hem = 90 + R() * 30, tilt = (R() - .5) * 8;
    return `<svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs>
      <pattern id="${id}s" width="14" height="14" patternUnits="userSpaceOnUse"><path d="M0 0V14" stroke="#8C6239" stroke-opacity=".14"/></pattern></defs>
      <rect width="400" height="300" fill="#F6EFE7"/><rect width="400" height="300" fill="url(#${id}s)"/>
      <circle cx="${f(x + 10)}" cy="128" r="${f(96 + R() * 20)}" fill="#E9D9C6"/>
      <path d="M-10 ${f(200 + R() * 40)} C 110 ${f(120 + R() * 60)}, 250 ${f(260 - R() * 50)}, 410 ${f(150 + R() * 40)}" fill="none" stroke="#8C6239" stroke-width="1.6" stroke-dasharray="6 5"/>
      <g transform="rotate(${f(tilt)} ${f(x)} 160)">
        <circle cx="${f(x)}" cy="52" r="11" fill="#0D121C"/><rect x="${f(x - 2)}" y="62" width="4" height="10" fill="#0D121C"/>
        <polygon points="${f(x - w * .75)},74 ${f(x + w * .75)},74 ${f(x + w * .45)},140 ${f(x - w * .45)},140" fill="#0D121C"/>
        <rect x="${f(x - w * .5)}" y="136" width="${f(w)}" height="8" fill="#8C6239"/>
        <polygon points="${f(x - w * .5)},144 ${f(x + w * .5)},144 ${f(x + hem)},282 ${f(x - hem)},282" fill="#1F2A37"/>
        <polygon points="${f(x)},144 ${f(x + hem * .35)},282 ${f(x - hem * .15)},282" fill="#0D121C"/>
      </g>
      ${["#0D121C", "#8C6239", "#C8A27A"].map((c, i) => `<rect x="24" y="${96 + i * 30}" width="22" height="22" fill="${c}"/>`).join("")}
      ${yr()} stroke="#0D121C59">${year}</text></svg>`;
  }
  // heritage (default): arches, mashrabiya stars, dunes
  const n = R() > .5 ? 3 : 1, sun = 60 + R() * 280;
  const arch = (cx, hw, top) => `M${f(cx - hw)} 300 V${f(top)} A${f(hw)} ${f(hw)} 0 0 1 ${f(cx + hw)} ${f(top)} V300 Z`;
  const arches = n === 1 ? [arch(200 + (R() - .5) * 60, 78, 150)] : [arch(110, 46, 170), arch(200, 52, 150), arch(290, 46, 170)];
  return `<svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><defs>
    <pattern id="${id}m" width="28" height="28" patternUnits="userSpaceOnUse"><g fill="none" stroke="#C8A27A" stroke-width="1" stroke-opacity=".7">
      <rect x="7" y="7" width="14" height="14"/><rect x="7" y="7" width="14" height="14" transform="rotate(45 14 14)"/></g></pattern></defs>
    <rect width="400" height="300" fill="#EADFCD"/>
    <circle cx="${f(sun)}" cy="${f(70 + R() * 30)}" r="${f(26 + R() * 12)}" fill="#8C6239" fill-opacity=".85"/>
    <path d="M0 ${f(230 + R() * 20)} Q 120 ${f(190 + R() * 30)} 230 ${f(225 + R() * 15)} T 400 ${f(210 + R() * 20)} V300 H0Z" fill="#D9C6A8"/>
    ${arches.map((d) => `<path d="${d}" fill="#1F2A37"/><path d="${d}" fill="url(#${id}m)"/>`).join("")}
    <path d="M0 ${f(262 + R() * 10)} Q 140 ${f(240 + R() * 20)} 260 ${f(265)} T 400 ${f(255 + R() * 10)} V300 H0Z" fill="#C9B08A"/>
    ${yr()} stroke="#1F2A3766">${year}</text></svg>`;
}
// photo failed to load (missing file, offline CDN, ...): fall back to the generated poster and disable the zoom
function pfImgFail(img) {
  const b = img.closest(".pf-photo"); if (!b) return;
  img.outerHTML = poster(b.dataset.sector, b.dataset.key, b.dataset.year);
  b.disabled = true; b.querySelector(".pf-zoom")?.remove();  // keep .pf-photo so the 16:9 frame matches its neighbours
}
function openZoom(src, cap) {
  const img = $("#pfZoomImg");
  img.src = src; img.alt = cap; $("#pfZoomCap").textContent = cap; $("#pfZoomCap").dir = "auto";
  openModal("#pfZoom");
}
const initials = (name) => String(name || "?").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join(" ");
async function openPortfolio(id) {
  await loadPrs();
  const tm_ = S?.team?.find((m) => m.practitioner.id === id || m.backup?.id === id);
  const ext = tm_ && tm_.practitioner.id === id && tm_.external;
  const p = PRS[id] || (ext ? { id, name: tm_.practitioner.name, type: "individual", specialty: (tm_.practitioner.specialties || []).join(LANG === "ar" ? "، " : ", "),
    sectors: [], city: tm_.practitioner.city, past_works: [], collaborators: [], typical_fee_min: tm_.estimated_cost, typical_fee_max: tm_.estimated_cost } : null);
  if (!p) return;
  PF_OPEN = id;
  const sector = p.sectors?.[0] || S?.card?.sector?.value || "heritage";
  const roles = (S?.team || []).filter((m) => m.practitioner.id === id).map((m) => m.role);
  const fee = p.typical_fee_min ? (p.typical_fee_min === p.typical_fee_max ? sar(p.typical_fee_min) : `${sar(p.typical_fee_min)} – ${num(p.typical_fee_max)}`) : T("pf.unknownFee");
  const nm = (cid) => PRS[cid]?.name || cid;
  $("#pfBody").innerHTML = `
    <div class="p-6 md:p-8 border-b border-line flex flex-wrap gap-5 items-start pe-16">
      ${avatar(p, "lg")}
      <div class="flex-1 min-w-[220px] space-y-2">
        <div class="step tracking-wider">${T("pf.kicker")} · ${tm("TYPE", p.type)}</div>
        <h2 id="pfName" class="display-xs-bold">${esc(p.name)}</h2>
        <div class="text-sm text-sub">${esc(p.specialty)}${p.city ? " · " + esc(p.city) : ""}</div>
        <div class="flex flex-wrap gap-1">
          ${p.verified_license ? `<span class="pill bg-ok-soft text-ok">${T("pf.verified")}</span>` : ""}
          ${p.is_rising_talent ? `<span class="pill bg-accent-soft text-accent">${T("pf.rising")}</span>` : ""}
          ${p.remote_ok ? `<span class="pill bg-slate-soft text-slate">${T("pf.remote")}</span>` : ""}
          ${(p.sectors || []).map((s) => `<span class="pill bg-slate-soft text-slate">${esc(tm("SECTORS", s))}</span>`).join("")}
          ${ext ? `<span class="pill bg-slate-soft text-slate">${T("card.external")}</span>` : ""}
          ${roles.length ? `<span class="pill bg-brand text-white">${T("pf.inTeam")}${roles.map(esc).join(LANG === "ar" ? "، " : ", ")}</span>` : ""}
        </div>
      </div>
      <div class="space-y-2 min-w-[200px]"><div class="kpi"><div class="step">${T("pf.fee")}</div><div class="v !text-lg">${fee}</div></div>
        ${ext ? "" : `<button type="button" class="ct-act w-full justify-center" data-contact="${esc(id)}">${T("ct.open")}</button>`}</div>
    </div>
    ${(p.collaborators || []).length ? `<div class="px-6 md:px-8 py-4 border-b border-line bg-canvas text-sm flex flex-wrap items-center gap-x-3 gap-y-1">
      <span class="text-muted">${T("pf.collab")}:</span>${p.collaborators.map((c) => `<b>${nameBtn(c.id, c.name)}</b>`).join('<span class="text-line2">/</span>')}</div>` : ""}
    <div class="p-6 md:p-8">
      <h3 class="font-bold mb-4 flex items-center gap-2"><span class="w-2.5 h-2.5 bg-ink"></span>${T("pf.works")} <span class="text-muted font-normal text-sm">(${num((p.past_works || []).length)})</span></h3>
      ${(p.past_works || []).length ? `<div class="grid sm:grid-cols-2 gap-4">${p.past_works.map((w) => `
        <article class="pf-work">
          ${w.image_url ? `<button type="button" class="pf-art pf-photo group" data-zoom="${esc(w.image_url)}" data-zoomcap="${esc(`${w.title} · ${w.year} · ${w.role}`)}"
              data-sector="${esc(sector)}" data-key="${esc(p.id + w.title)}" data-year="${esc(w.year)}" aria-label="${esc(w.title)} — ${T("pf.zoom")}">
              <img src="${esc(w.image_url)}" alt="${esc(w.title)} — ${esc(w.description)}" loading="lazy" decoding="async"
                class="aspect-video w-full object-cover rounded-xl transition-transform duration-500 ease-out group-hover:scale-105" onerror="pfImgFail(this)">
              <span class="pf-zoom" aria-hidden="true">${IC.expand}</span>`
            : `<div class="pf-art">${poster(sector, p.id + w.title, w.year)}`}
            <div class="cap"><div class="text-xs opacity-80">${esc(w.year)} · ${esc(w.role)}</div><div class="font-bold text-lg leading-7">${esc(w.title)}</div></div>
          ${w.image_url ? "</button>" : "</div>"}
          <div class="p-4 space-y-2 flex-1">
            <p class="text-sm text-sub leading-6">${esc(w.description)}</p>
            ${(w.collaborator_ids || []).length ? `<div class="text-xs text-muted">${T("pf.with")}: ${w.collaborator_ids.map((c) => (PRS[c] ? nameBtn(c, nm(c)) : esc(c))).join(LANG === "ar" ? "، " : ", ")}</div>` : ""}
          </div></article>`).join("")}</div>`
        : `<div class="border border-dashed border-line2 p-8 text-center text-sm text-muted">${ext ? T("pf.extNote") : T("pf.noWorks")}</div>`}
    </div>`;
  openModal("#pfModal");
  $("#pfModal").scrollTop = 0;
  $("#ctModal").hidden = true; CT_OPEN = null;  // swap, don't stack
}

// ---------------------------------------------------------------- contact modal (practitioner + company)
const telHref = (n) => "tel:" + String(n).replace(/[^\d+]/g, "");
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);
function ctRow(label, value, href, action, ext) {
  if (!value) return "";
  return `<div class="ct-row"><span class="k">${label}</span><span class="v">${esc(value)}</span>
    ${href ? `<a class="ct-act" href="${esc(href)}"${ext ? ' target="_blank" rel="noopener noreferrer"' : ""}>${action}</a>` : ""}</div>`;
}
async function openContact(id, focus = "person") {
  await loadPrs();
  const tmem = S?.team?.find((m) => m.practitioner.id === id);
  const p = PRS[id] || tmem?.practitioner;
  if (!p) return;
  CT_OPEN = [id, focus];
  const c = contactOf(id), co = c?.company, isCo = p.type === "company";
  const roles = (S?.team || []).filter((m) => m.practitioner.id === id).map((m) => m.role);
  const person = isCo ? `<p class="text-sm text-muted">${T("ct.self")}</p>`
    : c && (c.phone || c.email) ? ctRow(T("ct.phone"), c.phone, c.phone && telHref(c.phone), T("ct.call")) + ctRow(T("ct.email"), c.email, c.email && "mailto:" + c.email, T("ct.mail"))
    : `<p class="text-sm text-muted">${T("ct.none")}</p>`;
  const company = co ? `<div class="font-bold mb-1">${esc(co.name)}</div>`
      + ctRow(T("ct.tel"), co.phone, co.phone && telHref(co.phone), T("ct.call"))
      + ctRow(T("ct.email"), co.email, co.email && "mailto:" + co.email, T("ct.mail"))
      + ctRow(T("ct.web"), co.website, safeUrl(co.website), T("ct.visit"), true)
    : `<p class="text-sm text-muted">${c ? T("ct.noCompany") : T("ct.none")}</p>`;
  const sec = (key, title, body) => `<section class="ct-sec ${focus === key || (isCo && key === "company") ? "focus" : ""}" id="ct-${key}">
    <div class="step mb-2">${title}</div>${body}</section>`;
  $("#ctBody").innerHTML = `
    <div class="p-6 border-b border-line flex gap-4 items-center pe-16">
      ${avatar(p)}
      <div class="min-w-0"><div class="step tracking-wider">${T("ct.kicker")} · ${tm("TYPE", p.type)}</div>
        <h2 id="ctName" class="text-xl font-bold leading-7">${esc(p.name)}</h2>
        <div class="text-xs text-muted">${esc(p.specialty || (p.specialties || []).join(LANG === "ar" ? "، " : ", "))}${p.city ? " · " + esc(p.city) : ""}</div>
        ${roles.length ? `<span class="pill bg-brand text-white mt-1">${T("pf.inTeam")}${roles.map(esc).join(LANG === "ar" ? "، " : ", ")}</span>` : ""}</div>
    </div>
    <div class="p-6 space-y-4">
      ${isCo ? "" : sec("person", T("ct.person"), person)}
      ${sec("company", T("ct.company"), company)}
      <div class="flex items-center justify-between gap-3 pt-1">
        <span class="text-[11px] text-muted">${T("ct.demo")}</span>
        ${PRS[id] ? `<button type="button" class="btn btn-ghost !min-h-[34px] text-sm" data-pf="${esc(id)}">${T("ct.portfolio")}</button>` : ""}
      </div>
    </div>`;
  openModal("#ctModal");
  $("#pfModal").hidden = true; PF_OPEN = null;  // swap, don't stack
  $("#ct-" + focus)?.scrollIntoView({ block: "nearest" });
}

// ---------------------------------------------------------------- funding application (popup on the same page)
let FD = null;
function syncFundButtons() {  // the funding application is available only once the team is built
  const ready = S?.status === "built";
  $$("#chat [data-fund]").forEach((b) => { b.disabled = !ready; });
  $$("#chat .fund-note").forEach((n) => { n.hidden = ready; });
}
async function openFund() {
  if (!S) return;
  const r = await api(`/api/sessions/${S.session_id}/funding-draft?lang=${LANG}`, undefined, T("fd.ld"));
  if (!r) return;
  FD = r; renderFund(); openModal("#fundModal"); $("#fundModal").scrollTop = 0;
}
function renderFund() {
  const r = FD, f = T("fd"), body = $("#fundBody");
  const reqs = r.requirements || r.checklist || [];  // a backend one version behind sends `checklist`
  if (r.submitted || S?.funding_request) return renderFundDone(r.submitted || S.funding_request);
  const field = (id, label, val, o = {}) => `<label class="fd-f ${o.full ? "fd-full" : ""}">${label}${o.ai ? `<span class="fd-ai">${f.ai}</span>` : ""}
    ${o.area ? `<textarea id="${id}" dir="auto">${esc(val ?? "")}</textarea>` : `<input id="${id}" type="${o.type || "text"}" dir="auto" value="${esc(val ?? "")}" ${o.ro ? "readonly" : ""} ${o.type === "number" ? 'min="1" step="1000"' : ""}>`}</label>`;
  const sector = [r.sector, ...(r.secondary_sectors || [])].filter(Boolean).map((x) => tm("SECTORS", x)).join(" + ");
  const est = r.budget_estimate?.low ? `<small class="fd-full text-xs text-muted">${f.est.replace("{lo}", num(r.budget_estimate.low)).replace("{hi}", num(r.budget_estimate.high))}</small>` : "";
  body.innerHTML = `
    <div class="fd-note"><span>${IC.info}</span><span>${f.note}</span></div>
    <div class="fd-sec"><h4>${f.s1}</h4><div class="fd-grid">
      ${field("fdTitleIn", f.title, r.title, { full: true, ai: true })}
      ${field("fdSector", f.sector, sector, { ro: true })}${field("fdCity", f.city, r.city)}
      ${field("fdStart", f.start, r.start_date, { type: "date" })}${field("fdEnd", f.end, r.end_date, { type: "date" })}
      ${field("fdBudget", f.budget, r.budget, { type: "number" })}${field("fdAmount", f.amount, r.requested_amount, { type: "number" })}${est}
      ${(r.team || []).length ? `<div class="fd-full fd-team"><span>${f.team} · ${f.teamCost}: <b>${sar(r.team_cost)}</b></span><div>${r.team.map((m) => `<span class="pill bg-slate-soft text-ink">${esc(m.role)}: ${esc(m.name)}</span>`).join(" ")}</div></div>` : ""}
    </div></div>
    <div class="fd-sec"><h4>${f.s2}</h4><div class="fd-grid">
      ${field("fdSummary", f.summary, r.summary, { full: true, area: true, ai: true })}
      ${field("fdObj", f.objectives, (r.objectives || []).join("\n"), { full: true, area: true, ai: true })}
      ${field("fdImpact", f.impact, r.impact, { full: true, area: true, ai: true })}
    </div></div>
    <div class="fd-sec"><h4>${f.s3}</h4>
      <label class="fd-agree"><input type="checkbox" id="fdAgree"><span>${f.agree.replace("{t}", `<button type="button" class="fd-terms-link" id="fdTermsBtn" aria-expanded="false" aria-controls="fdTerms">${f.terms}</button>`)}</span></label>
      <div id="fdTerms" class="fd-terms" hidden>
        ${reqs.some((c) => c.kind === "permit") ? `<h5>${f.tPermits}</h5><ul>${reqs.filter((c) => c.kind === "permit").map((c) => `<li><span>${esc(c.text)}</span>${c.due ? `<span class="tag due">${f.due.replace("{d}", fmtDate(c.due))}</span>` : ""}</li>`).join("")}</ul>` : ""}
        <h5>${f.tDocs}</h5><ul>${reqs.filter((c) => c.kind === "doc").map((c) => `<li><span>${esc(c.text)}</span></li>`).join("")}</ul>
        ${(r.terms || []).length ? `<h5>${f.tPledge}</h5><ul>${r.terms.map((t) => `<li><span>${esc(t)}</span></li>`).join("")}</ul>` : ""}
        <p class="text-xs text-muted mt-2 leading-5">${f.ckNote}</p>
      </div>
    </div>
    <div class="fd-act"><small id="fdLeft"></small><div class="flex gap-2">
      <button type="button" class="btn" data-close>${f.later}</button>
      <button type="button" class="btn btn-primary" id="fdSubmit" disabled>${f.submit}</button></div></div>`;
  $("#fdAgree").addEventListener("change", fundProgress);
  $("#fdTermsBtn").addEventListener("click", (e) => {
    e.preventDefault(); e.stopPropagation();  // open the terms without ticking the checkbox
    const box = $("#fdTerms"), open = box.hidden;
    box.hidden = !open; e.currentTarget.setAttribute("aria-expanded", String(open));
    if (open) box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  });
  $("#fdSubmit").onclick = submitFund;
  fundProgress();
}
function fundProgress() {
  const ok = $("#fdAgree").checked, f = T("fd");
  $("#fdAgree").closest(".fd-agree").classList.toggle("on", ok);
  $("#fdLeft").textContent = ok ? f.ready : f.needAgree;
  $("#fdSubmit").disabled = !ok;
}
async function submitFund() {
  const v = (id) => $("#" + id).value.trim();
  const fields = { title: v("fdTitleIn"), sector: v("fdSector"), city: v("fdCity"), start_date: v("fdStart"), end_date: v("fdEnd"),
    budget: parseInt(v("fdBudget"), 10) || null, requested_amount: parseInt(v("fdAmount"), 10) || 0,
    summary: v("fdSummary"), objectives: v("fdObj").split("\n").map((x) => x.trim()).filter(Boolean), impact: v("fdImpact") };
  // both fields: current backends read `accepted`, one version behind reads `checked`
  const accepted = $("#fdAgree").checked, checked = accepted ? (FD.requirements || FD.checklist || []).map((c) => c.id) : [];
  const r = await api(`/api/sessions/${S.session_id}/funding-request`, { fields, accepted, checked }, T("fd.sending"));
  if (!r) return;
  S = r; FD = { ...FD, submitted: r.funding_request }; renderFundDone(r.funding_request); $("#fundModal").scrollTop = 0;
  bubble("bot", `${esc(T("fd.chat").replace("{ref}", r.funding_request.ref))}<br><button type="button" class="fund-btn" data-fund>${T("fd.view")}</button>`);
}
function renderFundDone(q) {
  const f = T("fd"), x = q.fields || {};
  $("#fundBody").innerHTML = `
    <div class="fd-ok"><div class="big">${IC.check}</div><h3 class="text-lg font-bold">${f.done}</h3>
      <p class="text-sm text-muted mt-1">${f.ref}: <b class="text-ink font-mono" dir="ltr">${esc(q.ref)}</b> · ${f.date}: <b class="text-ink">${esc(fmtDate(q.submitted_at))}</b></p></div>
    <dl class="fd-sum">
      <dt>${f.title}</dt><dd dir="auto">${esc(x.title)}</dd><dt>${f.sector}</dt><dd>${esc(x.sector)}</dd>
      <dt>${f.city}</dt><dd>${esc(x.city || "—")}</dd><dt>${f.start}</dt><dd>${x.start_date ? esc(fmtDate(x.start_date)) : "—"}</dd>
      <dt>${f.end}</dt><dd>${x.end_date ? esc(fmtDate(x.end_date)) : "—"}</dd><dt>${f.budget}</dt><dd>${x.budget ? sar(x.budget) : "—"}</dd>
      <dt>${f.amount}</dt><dd>${sar(x.requested_amount)}</dd>
      ${(FD?.team || []).length ? `<dt>${f.team}</dt><dd class="font-normal leading-6">${FD.team.map((m) => `${esc(m.role)}: <b>${esc(m.name)}</b>`).join("<br>")}</dd><dt>${f.teamCost}</dt><dd>${sar(FD.team_cost)}</dd>` : ""}
      <dt>${f.summary}</dt><dd class="font-normal leading-6" dir="auto">${esc(x.summary)}</dd>
      <dt>${f.objectives}</dt><dd class="font-normal leading-6" dir="auto">${(x.objectives || []).map((o) => "• " + esc(o)).join("<br>")}</dd>
      <dt>${f.impact}</dt><dd class="font-normal leading-6" dir="auto">${esc(x.impact)}</dd>
      <dt>${f.terms}</dt><dd>${f.accepted}</dd>
    </dl>
    <div class="fd-note mt-5"><span>${IC.info}</span><span>${f.demo}</span></div>
    <div class="fd-act no-print"><span></span><div class="flex gap-2"><button type="button" class="btn" data-close>${f.close}</button>
      <button type="button" class="btn btn-primary" data-fund-print>${f.print}</button></div></div>`;
}
window.addEventListener("afterprint", () => document.body.classList.remove("fund-open"));

// ---------------------------------------------------------------- modal plumbing (X / Escape / backdrop)
let lastFocus = null;
function openModal(sel) {
  const m = $(sel); if ($$(".modal").every((x) => x.hidden)) lastFocus = document.activeElement;
  m.hidden = false; document.body.classList.add("modal-open");
  document.body.classList.toggle("report-open", !$("#reportModal").hidden);
  m.querySelector("[data-close]")?.focus({ preventScroll: true });
}
function closeModal(m) {
  m.hidden = true; if (m.id === "pfModal") PF_OPEN = null; if (m.id === "ctModal") CT_OPEN = null;
  if ($$(".modal").every((x) => x.hidden)) { document.body.classList.remove("modal-open"); lastFocus?.focus?.({ preventScroll: true }); }
  document.body.classList.toggle("report-open", !$("#reportModal").hidden);
}

// ================================================================ actions
async function buildTeam() {
  const drop = $$(".drop:checked").map((x) => x.value);
  const r = await api(`/api/sessions/${S.session_id}/build-team`, { drop_need_ids: drop, pins: PINS.filter((p) => !drop.includes(p.need_id)) }, T("ld.build"));
  if (r) { render(r); $("#teamSec").scrollIntoView({ behavior: "smooth" }); }
}
async function whatIf(opts = {}) {
  const budget = parseInt($("#wiBudget").value, 10);
  const body = { deadline_shift_days: parseInt($("#wiShift").value, 10) || 0, allow_remote: $("#wiRemote").checked };
  if (budget > 0) body.budget = budget;
  if (opts.pins) body.pins = PINS;
  const r = await api(`/api/sessions/${S.session_id}/what-if`, body, T("ld.wi"));
  if (r) { render(r); $("#latency").textContent = `${r._ms} ms`; }
  else if (opts.pins && S) { PINS = (S.pins || []).map((p) => ({ ...p })); renderPinHosts(); renderNeeds(S); }  // server refused: revert
}
function reset() {
  S = null; PINS = []; ADV_SEEN = 0; Object.assign(NT, { focus: null, dropped: new Set() }); $("#chat").innerHTML = ""; chips([]); $("#input").value = "";
  ["#needsSec", "#teamSec", "#error"].forEach((s) => $(s).classList.add("hidden"));
  $("#pinBoxWIWrap").hidden = true; $$("[data-pinhost]").forEach((h) => { h.innerHTML = ""; delete h.dataset.sel; });
  $("#latency").textContent = ""; $("#statusPill").textContent = tm("STATUS", "clarifying");
  renderCard({}); renderDeadlines([]);
  bubble("bot", esc(T("welcome")));
  chips(T("starters"));
}

document.addEventListener("click", async (e) => {
  const modal = e.target.closest(".modal");
  if (modal && (e.target === modal || e.target.closest("[data-close]"))) return closeModal(modal);
  if (!e.target.closest(".pin-q, .pin-results")) $$(".pin-results").forEach((b) => (b.hidden = true));
  const t = e.target.closest("button"); if (!t || t.disabled) return;
  const host = t.closest("[data-pinhost]");
  if (t.dataset.fund !== undefined) return openFund();
  if (t.dataset.fundPrint !== undefined) { document.body.classList.add("fund-open"); window.print(); return; }
  if (t.dataset.q) {
    if (!S) { $("#input").value = t.dataset.q + " "; $("#input").focus(); } else send(t.dataset.q);
  } else if (t.dataset.demo) {
    reset(); const idea = (LANG === "en" ? DEMOS_EN : DEMOS)[t.dataset.demo];
    $("#input").value = idea; $("#input").focus();
  } else if (t.dataset.conc) {
    const r = await api(`/api/sessions/${S.session_id}/apply-concession`, { concession_id: t.dataset.conc }, T("ld.conc"));
    if (r) render(r);
  } else if (t.dataset.reject) {
    const r = await api(`/api/sessions/${S.session_id}/reject/${t.dataset.reject}`, {}, T("ld.reject"));
    if (r) render(r);
  } else if (t.dataset.contact) {
    openContact(t.dataset.contact, t.dataset.focus || "person");
  } else if (t.dataset.pf) {
    openPortfolio(t.dataset.pf);
  } else if (t.dataset.zoom) {
    openZoom(t.dataset.zoom, t.dataset.zoomcap || "");
  } else if (t.dataset.tab) {
    $$("[data-tab]").forEach((b) => b.classList.toggle("tab-on", b === t));
    $("#tab-timeline").classList.toggle("hidden", t.dataset.tab !== "timeline");
    $("#tab-brief").classList.toggle("hidden", t.dataset.tab !== "brief");
  } else if (host && t.dataset.pinmode) {
    host.dataset.mode = t.dataset.pinmode; delete host.dataset.sel; renderPinHost(host);
  } else if (host && t.dataset.pinpick) {
    host.dataset.sel = t.dataset.pinpick; host.querySelector(".pin-q").value = PRS[t.dataset.pinpick]?.name || "";
    host.querySelector(".pin-results").hidden = true;
  } else if (host && t.hasAttribute("data-pinadd")) {
    addPin(host);
  } else if (host && t.dataset.unpin) {
    PINS = PINS.filter((p) => p.need_id !== t.dataset.unpin); pinsChanged();
  }
});
document.addEventListener("input", (e) => {
  const host = e.target.closest("[data-pinhost]");
  if (host && e.target.matches(".pin-q")) { delete host.dataset.sel; renderPinResults(host); }
});
document.addEventListener("focusin", async (e) => {
  if (e.target.matches?.(".pin-q")) { await loadPrs(); renderPinResults(e.target.closest("[data-pinhost]")); }
});
document.addEventListener("change", (e) => {
  if (e.target.matches(".card-date")) editCard(e.target.dataset.card, e.target.value);
  if (e.target.matches(".pin-role")) { const ci = e.target.closest("[data-pinhost]")?.querySelector(".pin-crole");
    if (ci) { ci.hidden = e.target.value !== OTHER_ROLE; if (!ci.hidden) ci.focus(); } }
  if (e.target.matches(".pin-role")) { const h = e.target.closest("[data-pinhost]"); if (h?.querySelector(".pin-q") && !h.querySelector(".pin-results").hidden) renderPinResults(h); }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { const open = $$(".modal").filter((m) => !m.hidden).pop(); if (open) { e.preventDefault(); closeModal(open); } }
  if (e.key === "Enter" && e.target.matches?.(".pin-q, .pin-name, .pin-cost, .pin-crole")) {
    e.preventDefault(); const h = e.target.closest("[data-pinhost]");
    if (e.target.matches(".pin-q") && !h.dataset.sel) { const first = h.querySelector("[data-pinpick]"); if (first) first.click(); return; }
    addPin(h);
  }
});
$("#chatForm").addEventListener("submit", (e) => { e.preventDefault(); send($("#input").value); });
$("#input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send($("#input").value); } });
$("#reset").onclick = reset;
$("#build").onclick = buildTeam;
$("#wiApply").onclick = () => whatIf();
$("#wiRange").oninput = (e) => ($("#wiBudget").value = e.target.value);
$("#wiRange").onchange = () => whatIf();
$("#wiRemote").onchange = () => whatIf();
$("#wiPinToggle").onclick = async () => {
  const w = $("#pinBoxWIWrap"); w.hidden = !w.hidden; $("#wiPinToggle").setAttribute("aria-expanded", !w.hidden);
  if (!w.hidden) { await loadPrs(); renderPinHost($("#pinBoxWI")); w.scrollIntoView({ behavior: "smooth", block: "nearest" }); }
};
$("#openFund").onclick = () => openFund();
$("#openReport").onclick = () => { renderReport(); openModal("#reportModal"); $("#reportModal").scrollTop = 0; };
$("#printReport").onclick = () => { document.body.classList.add("report-open"); window.print(); };
$("#langToggle").onclick = (e) => { e.preventDefault(); setLang(LANG === "ar" ? "en" : "ar"); };
$("#copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("#brief").textContent); $("#copy").textContent = T("copied"); }
  catch { showError(T("copyFail")); }
  setTimeout(() => ($("#copy").textContent = T("copy")), 1500);
};

// voice input (ar-SA); hidden when unsupported
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SR) {
  const rec = new SR(); rec.lang = "ar-SA"; rec.interimResults = false;
  const mic = $("#mic"); mic.classList.remove("hidden");
  let on = false;
  mic.onclick = () => { if (on) return rec.stop(); try { rec.lang = LANG === "en" ? "en-US" : "ar-SA"; rec.start(); on = true; mic.innerHTML = IC.stop; } catch {} };
  rec.onresult = (e) => { $("#input").value = ($("#input").value + " " + e.results[0][0].transcript).trim(); };
  rec.onend = () => { on = false; mic.innerHTML = IC.mic; };
  rec.onerror = (e) => { if (e.error !== "aborted") showError(T("micFail")); };
}

// health badge
function renderHealth() {
  const el = $("#health");
  if (HEALTH === undefined) { el.textContent = T("health.checking"); return; }
  if (!HEALTH) { el.className = "pill bg-white border border-danger text-danger me-2"; el.textContent = T("health.down"); return; }
  el.className = "pill me-2 " + (HEALTH.models_loaded ? "bg-ok-soft text-ok" : "bg-accent-soft text-accent");
  el.textContent = (HEALTH.models_loaded ? T("health.ok") : T("health.cold")) + (HEALTH.llm_configured ? "" : T("health.nollm"));
  el.title = "";
  if (LANG === "en" && !(HEALTH.langs || []).includes("en")) {  // backend built before English mode: say so instead of silently showing Arabic
    el.className = "pill bg-white border border-danger text-danger me-2"; el.textContent = T("health.oldApi"); el.title = T("health.oldApiTip");
  }
}
(async function health() {
  try { HEALTH = await (await fetch("/api/health")).json(); } catch { HEALTH = null; }
  renderHealth();
})();

applyStatic();
reset();
loadPrs();
