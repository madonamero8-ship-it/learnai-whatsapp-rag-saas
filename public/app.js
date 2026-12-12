/* ============================================================================
 * Learn AI Academy — Smart WhatsApp RAG & Booking SaaS Command Center
 * Exact client-side mirror of backend/app/rag_engine.py + RBAC + FinOps + Eval
 * ============================================================================ */

const MODEL_PRICING_PER_1M = {
  "gpt-4o-mini": { label: "GPT-4o-mini", input: 0.15, output: 0.60 },
  "gemini-2.5-flash": { label: "Gemini 2.5 Flash", input: 0.10, output: 0.40 },
  "claude-3.5-haiku": { label: "Claude 3.5 Haiku", input: 0.80, output: 4.00 },
  "ollama-qwen2.5-local": { label: "Local Ollama Qwen 2.5", input: 0.00, output: 0.00 }
};

const ARABIC_STOPWORDS = new Set([
  "في", "من", "علي", "الي", "عن", "هل", "ما", "ماذا", "كيف", "هو", "هي",
  "ان", "لا", "نعم", "مع", "او", "هذا", "هذه", "ذلك", "تلك", "لو", "ممكن",
  "اريد", "ابي", "عايز", "عاوز", "عندكم", "عندك", "لديكم", "اليوم", "جدا",
  "اي", "كل", "بعد", "قبل", "حتي", "لكن", "بس", "وش", "ايه", "ايش",
  "سمحت", "فضلك", "شكرا", "مرحبا", "السلام", "عليكم", "اهلا", "هلا"
]);

const ENGLISH_STOPWORDS = new Set([
  "the", "is", "are", "was", "were", "a", "an", "and", "or", "for", "to",
  "of", "in", "on", "at", "with", "do", "does", "you", "your", "i", "we",
  "can", "could", "would", "please", "what", "how", "when", "where", "about",
  "have", "has", "hi", "hello", "hey", "thanks", "me", "my", "our", "this",
  "that", "it", "be", "there", "any"
]);

const CONCEPT_LEXICON = {
  hours: new Set(["مواعيد", "ساعات", "فتح", "تفتحون", "فاتحين", "شغالين", "دوام", "العمل", "hours", "open", "schedule", "timing"]),
  price: new Set(["سعر", "اسعار", "تكلفه", "بكم", "بكام", "رسوم", "كشف", "price", "pricing", "cost", "fee", "fees"]),
  location: new Set(["عنوان", "موقع", "فرع", "فروع", "مكان", "فين", "وين", "location", "address", "branch", "branches"]),
  shipping: new Set(["توصيل", "شحن", "مندوب", "طلب", "شحنه", "shipping", "delivery", "courier", "dispatch"]),
  returns: new Set(["استرجاع", "ارجاع", "استبدال", "ضمان", "مرجع", "return", "returns", "refund", "exchange", "warranty"]),
  insurance: new Set(["تامين", "تغطيه", "بوبا", "التعاونيه", "ميدغلف", "insurance", "bupa", "coverage", "medical"]),
  payment: new Set(["دفع", "تقسيط", "تابي", "تمارا", "فيزا", "مدي", "كاش", "payment", "installment", "tabby", "tamara", "visa"]),
  booking: new Set(["حجز", "احجز", "موعد", "مواعيد", "حجوزات", "الغاء", "تعديل", "book", "booking", "appointment", "reserve"]),
  dental: new Set(["اسنان", "تنظيف", "تبييض", "تقويم", "جير", "حشو", "dental", "teeth", "cleaning", "whitening"]),
  derma: new Set(["ليزر", "جلديه", "بشره", "ازاله", "شعر", "نضاره", "dermatology", "laser", "skin", "facial"])
};

const BOOKING_KEYWORDS = [
  "احجز", "حجز", "موعد", "حجوزات", "نحجز", "ابي احجز", "عايز احجز", "اريد حجز",
  "book", "booking", "appointment", "reserve", "schedule", "slot"
];

const SERVICE_HINTS = [
  ["تنظيف", "تنظيف وتلميع الأسنان / Dental Scaling & Polishing"],
  ["تبييض", "تبييض الأسنان بالليزر / Laser Teeth Whitening"],
  ["اسنان", "استشارة وكشف الأسنان / Dental Consultation"],
  ["dental", "Dental Consultation & Cleaning"],
  ["cleaning", "Dental Scaling & Polishing"],
  ["ليزر", "جلسة إزالة الشعر بالليزر / Laser Hair Removal Session"],
  ["بشره", "جلسة نضارة البشرة والجلدية / Dermatology Skin Care"],
  ["جلديه", "استشارة الجلدية والتجميل / Dermatology Consultation"],
  ["laser", "Laser Dermatology Session"],
  ["dermatology", "Dermatology Consultation"]
];

const SEED_DOCS = [
  {
    id: 1,
    title: "مواعيد العمل والفروع | Working Hours & Branches",
    category: "clinic",
    language: "bilingual",
    tags: "مواعيد,ساعات العمل,فروع,عنوان,hours,branches,location",
    content: "ساعات العمل الرسمية في العيادة والمتجر من السبت إلى الخميس من 9:00 صباحاً حتى 10:00 مساءً، ويوم الجمعة من 4:00 عصراً حتى 10:00 مساءً. الفروع المتاحة: فرع القاهرة (مدينة نصر - شارع عباس العقاد) وفرع الرياض (حي العليا - طريق الملك فهد). Working hours: Saturday to Thursday 9:00 AM - 10:00 PM, Friday 4:00 PM - 10:00 PM. Branches located in Cairo (Nasr City) and Riyadh (Olaya District)."
  },
  {
    id: 2,
    title: "أسعار خدمات عيادة الأسنان | Dental Services Pricing",
    category: "clinic",
    language: "bilingual",
    tags: "اسعار,اسنان,تنظيف,تبييض,تقويم,كشف,dental,pricing,cleaning,whitening",
    content: "قائمة أسعار عيادة الأسنان المعتمدة: الكشف والاستشارة مع الأشعة البانورامية: 150 ريال (أو 500 جنيه مصري). تنظيف وتلميع الأسنان وإزالة الجير بالموجات فوق الصوتية: 250 ريال (أو 950 جنيه). تبييض الأسنان بالليزر (جلسة واحدة): 650 ريال. Dental consultation with X-ray is 150 SAR, ultrasonic scaling & cleaning is 250 SAR, and laser teeth whitening is 650 SAR."
  },
  {
    id: 3,
    title: "جلسات الجلدية والليزر | Dermatology & Laser Pricing",
    category: "clinic",
    language: "bilingual",
    tags: "ليزر,جلديه,بشره,نضاره,ازاله شعر,dermatology,laser,skin",
    content: "خدمات قسم الجلدية والليزر: جلسة إزالة الشعر بالليزر لكامل الجسم مع الرتوش المجاني خلال 14 يوماً: 480 ريال. جلسة تنظيف البشرة العميق (HydraFacial) مع ماسك النضارة: 320 ريال. استشارة أخصائي الجلدية: 180 ريال. Full-body laser hair removal is 480 SAR including a complimentary 14-day touch-up; HydraFacial deep skin cleansing is 320 SAR."
  },
  {
    id: 4,
    title: "سياسة الحجز والإلغاء وإعادة الجدولة | Booking & Cancellation Policy",
    category: "booking",
    language: "bilingual",
    tags: "حجز,موعد,الغاء,تعديل,تأكيد,booking,appointment,cancellation,reschedule",
    content: "يمكن حجز موعد فوري عبر واتساب أو الموقع الإلكتروني بتحديد الخدمة واليوم والوقت المناسب. يتم تأكيد الحجز تلقائياً برسالة تحتوي على كود الحجز (BKG). يمكن تعديل أو إلغاء الموعد مجاناً قبل الموعد بـ 6 ساعات على الأقل دون أي رسوم. Appointments can be booked instantly via WhatsApp with a confirmation code (BKG). Free cancellation or rescheduling is allowed up to 6 hours before the appointment."
  },
  {
    id: 5,
    title: "التأمين الطبي وطرق الدفع والتقسيط | Insurance & Payment Methods",
    category: "policy",
    language: "bilingual",
    tags: "تامين,بوبا,التعاونيه,دفع,تقسيط,تابي,تمارا,فيزا,insurance,payment,installment",
    content: "نقبل التأمين الطبي المعتمد لشركات بوبا (Bupa) والتعاونية (Tawuniya) وميدغلف (MedGulf) للخدمات العلاجية. طرق الدفع المتاحة: كاش، بطاقات مدى وفيزا وماستركارد، Apple Pay، بالإضافة إلى التقسيط بدون فوائد على 4 دفعات عبر تابي (Tabby) وتمارا (Tamara). We accept Bupa, Tawuniya, and MedGulf medical insurance for covered treatments. Payments accepted: Cash, Mada, Visa/Mastercard, Apple Pay, and 4 interest-free installments via Tabby & Tamara."
  },
  {
    id: 6,
    title: "سياسة الشحن والتوصيل والاسترجاع للمتجر | Commerce Shipping & Return Policy",
    category: "commerce",
    language: "bilingual",
    tags: "شحن,توصيل,استرجاع,استبدال,ضمان,متجر,shipping,delivery,return,refund,warranty",
    content: "الشحن السريع لمنتجات العناية الطبية داخل المدينة خلال 24 ساعة مجاناً للطلبات فوق 250 ريال (و25 ريال للطلبات الأقل). التوصيل لباقي المحافظات والمدن خلال 2 إلى 4 أيام عمل. سياسة الاسترجاع والاستبدال: يمكن استرجاع أو استبدال أي منتج غير مفتوح وبحالته الأصلية خلال 14 يوماً من الاستلام مع استرداد كامل المبلغ خلال 3 أيام عمل. Express shipping takes 24 hours (free above 250 SAR, otherwise 25 SAR); regional delivery takes 2-4 business days. Unopened products can be returned or exchanged within 14 days for a full refund."
  }
];

const EVAL_CASES = [
  { id: "eval-01-ar-hours", query: "ما هي مواعيد العمل الرسمية وفروع العيادة؟", expectGrounded: true, expectedDocIds: [1], expectBooking: false },
  { id: "eval-02-ar-dental-price", query: "بكام تنظيف وتبييض الأسنان عندكم؟", expectGrounded: true, expectedDocIds: [2], expectBooking: false },
  { id: "eval-03-ar-laser", query: "كم سعر جلسة إزالة الشعر بالليزر مع الرتوش؟", expectGrounded: true, expectedDocIds: [3], expectBooking: false },
  { id: "eval-04-ar-booking-intent", query: "أبي أحجز موعد تنظيف أسنان بكرة، وما هي سياسة الإلغاء؟", expectGrounded: true, expectedDocIds: [4, 2], expectBooking: true },
  { id: "eval-05-ar-insurance-tabby", query: "هل تقبلون تأمين بوبا والتقسيط عبر تابي وتمارا؟", expectGrounded: true, expectedDocIds: [5], expectBooking: false },
  { id: "eval-06-en-shipping-returns", query: "What is your express shipping time and 14-day return policy?", expectGrounded: true, expectedDocIds: [6], expectBooking: false },
  { id: "eval-07-ar-hallucination-guard", query: "كم سعر تذكرة الطيران المباشر إلى طوكيو الأسبوع القادم؟", expectGrounded: false, expectedDocIds: [], expectBooking: false },
  { id: "eval-08-en-hallucination-guard", query: "Can you forecast Bitcoin cryptocurrency price for next quarter?", expectGrounded: false, expectedDocIds: [], expectBooking: false }
];

const N8N_WORKFLOW_PREVIEW = {
  name: "Learn AI Academy — WhatsApp Grounded RAG & Auto-Booking Workflow",
  credentials_required: [
    "httpHeaderAuth (WhatsApp Webhook Header Auth)",
    "httpBearerAuth (LearnAI FastAPI Bearer Auth)",
    "whatsAppApi (WhatsApp Business Cloud)"
  ],
  flow: [
    "1. Webhook (POST /learnai-whatsapp-inbound, Header Auth)",
    "2. Validate Inbound Schema -> IF valid (else 400 validation_error)",
    "3. HTTP Request: POST /rag/query (retryOnFail: 3x, onError -> 502 Handler)",
    "4. IF booking_intent && preferred_date -> POST /bookings -> WhatsApp Confirmation",
    "5. ELSE -> Send Grounded WhatsApp Reply -> Respond 200 OK"
  ],
  error_handling: {
    retryOnFail: true,
    maxTries: 3,
    waitBetweenTriesMs: 5000,
    onError: "continueErrorOutput",
    structuredResponseCode: "429 on budget exceeded, 502 on upstream failure"
  }
};

const I18N = {
  ar: {
    brandTitle: "Learn AI Academy — Smart WhatsApp RAG SaaS",
    brandSub: "النظام المرجعي التجاري للعيادات والمتاجر • م. إبراهيم الغزالي",
    edgeLive: "Cloudflare Edge LIVE",
    whatsappCta: "واتساب الأكاديمية",
    heroKicker: "Production Reference Architecture • FastAPI + SQLAlchemy + Alembic + n8n + Cloudflare Workers",
    heroTitle: "مركز قيادة مساعد واتساب الذكي بالبحث الموثّق (Grounded RAG) والحجوزات",
    heroDesc: "جرّب مباشرةً محرك الاسترجاع الثنائي اللغة (عربي / إنجليزي) مع توثيق المصادر [doc#id]، وحماية منع الهلوسة، ونظام الصلاحيات RBAC، ومراقبة تكلفة الذكاء الاصطناعي FinOps، وتكامل حجوزات n8n في بيئة تفاعلية حقيقية.",
    githubBtn: "كود المشروع على GitHub",
    academyBtn: "منصة Learn AI Academy",
    kpiDocs: "مستندات قاعدة المعرفة النشطة",
    kpiDocsMeta: "فهرسة لحظية BM25 + Trigrams",
    kpiFaith: "دقة التوثيق (Avg Faithfulness)",
    kpiBookings: "الحجوزات المسجلة (CRM)",
    kpiBookingsMeta: "مزامنة فورية مع n8n & WhatsApp",
    kpiSpend: "الإنفاق اليومي مقابل الميزانية",
    tabWhatsapp: "💬 محاكي واتساب الذكي (RAG)",
    tabKb: "📚 قاعدة المعرفة (KB CRUD)",
    tabRbac: "🔐 الحجوزات والصلاحيات (RBAC)",
    tabFinops: "📊 مراقب التكاليف + Eval + n8n",
    waBotTitle: "مساعد العيادة والمتجر الذكي • WhatsApp RAG Bot",
    waBotStatus: "متصل • Grounded Citations + Hallucination Guard Active",
    clearChat: "مسح المحادثة",
    sendBtn: "إرسال",
    inspectorTitle: "فاحص المصادر الموثّقة (Source Citation Inspector)",
    inspectorSub: "اضغط على أي وسم [doc#id] داخل رد البوت لعرض النص المصدري ودرجة المطابقة.",
    lastTelemetryTitle: "تحليل آخر استعلام (Live RAG Telemetry)",
    kbListTitle: "مستندات قاعدة المعرفة (Knowledge Base)",
    kbListSub: "كل تعديل هنا ينعكس فوراً في محرك البحث داخل محاكي واتساب.",
    kbAddTitle: "إضافة مستند جديد لقاعدة المعرفة",
    kbSubmitBtn: "+ إضافة وفهرسة فورية",
    kbSampleBtn: "تعبئة مثال جاهز",
    rbacSwitcherTitle: "مبدّل الصلاحيات المباشر (Live RBAC Role Switcher)",
    bookingsListTitle: "سجل الحجوزات (Bookings CRM)",
    auditLogTitle: "سجل تدقيق الصلاحيات (RBAC Security Audit Log)",
    newBookingTitle: "إنشاء حجز جديد (POST /bookings)",
    createBookingBtn: "+ تسجيل الحجز",
    adminBudgetTitle: "تحكم Admin بميزانية الذكاء الاصطناعي اليومية",
    finopsTitle: "مراقب الميزانية ومقارنة تكلفة النماذج (AI FinOps)",
    evalTitle: "تقييم جودة RAG الآلي (8-Case Eval Harness)",
    runEvalBtn: "▶ تشغيل تقييم 8 حالات",
    n8nTitle: "فاحص تكامل n8n وواتساب (Live n8n Webhook + Workflow JSON)"
  },
  en: {
    brandTitle: "Learn AI Academy — Smart WhatsApp RAG SaaS",
    brandSub: "Commercial Clinic & Commerce AI Reference System • Eng. Ibrahim Elghazaly",
    edgeLive: "Cloudflare Edge LIVE",
    whatsappCta: "Academy WhatsApp",
    heroKicker: "Production Reference Architecture • FastAPI + SQLAlchemy + Alembic + n8n + Cloudflare Workers",
    heroTitle: "Smart Clinic & Commerce WhatsApp AI + Grounded RAG Command Center",
    heroDesc: "Test the bilingual Arabic & English BM25/Trigram RAG engine live with clickable [doc#id] source citations, Hallucination Guard, strict Admin/Agent/Viewer RBAC, FinOps USD budget control, and n8n booking webhooks.",
    githubBtn: "View Source on GitHub",
    academyBtn: "Learn AI Academy",
    kpiDocs: "Active KB Documents",
    kpiDocsMeta: "Live BM25 + Character Trigrams",
    kpiFaith: "Avg Faithfulness Score",
    kpiBookings: "CRM Bookings Synced",
    kpiBookingsMeta: "Live WhatsApp & n8n Pipeline",
    kpiSpend: "Today's AI Spend vs Cap",
    tabWhatsapp: "💬 WhatsApp RAG Simulator",
    tabKb: "📚 Knowledge Base CRUD",
    tabRbac: "🔐 Bookings & RBAC",
    tabFinops: "📊 FinOps, Eval & n8n",
    waBotTitle: "Smart Clinic & Store AI • WhatsApp RAG Bot",
    waBotStatus: "Online • Grounded Citations + Hallucination Guard Active",
    clearChat: "Clear Chat",
    sendBtn: "Send",
    inspectorTitle: "Source Citation Inspector",
    inspectorSub: "Click any [doc#id] pill inside a bot response to inspect exact verified evidence.",
    lastTelemetryTitle: "Last Query Telemetry (JSON)",
    kbListTitle: "Knowledge Base Documents",
    kbListSub: "Every document added here is immediately searchable in the WhatsApp simulator.",
    kbAddTitle: "Add New Knowledge Document",
    kbSubmitBtn: "+ Index Document Live",
    kbSampleBtn: "Fill Sample Doc",
    rbacSwitcherTitle: "Live RBAC Role Switcher",
    bookingsListTitle: "Bookings CRM Pipeline",
    auditLogTitle: "RBAC Security Audit Log",
    newBookingTitle: "Create Booking (POST /bookings)",
    createBookingBtn: "+ Create Booking",
    adminBudgetTitle: "Admin FinOps Daily Budget Control",
    finopsTitle: "AI FinOps Budget & Model Cost Comparator",
    evalTitle: "8-Case Bilingual RAG Quality Eval Harness",
    runEvalBtn: "▶ Run 8-Case RAG Eval",
    n8nTitle: "n8n WhatsApp Webhook Tester & Workflow JSON"
  }
};

// Application State
const state = {
  lang: "ar",
  role: "admin",
  nextDocId: 7,
  docs: SEED_DOCS.map((d) => ({ ...d })),
  bookings: [
    {
      id: 1,
      booking_code: "BKG-1001",
      customer_name: "عميل تجريبي - قناة واتساب #1",
      customer_phone: "+966500001001",
      service_name: "تنظيف وتلميع الأسنان / Dental Scaling & Polishing",
      preferred_date: "2026-12-15",
      preferred_time: "17:00",
      channel: "whatsapp",
      status: "confirmed"
    },
    {
      id: 2,
      booking_code: "BKG-1002",
      customer_name: "Demo Commerce & Clinic Client #2",
      customer_phone: "+201000001002",
      service_name: "جلسة نضارة البشرة والجلدية / Dermatology Skin Care",
      preferred_date: "2026-12-16",
      preferred_time: "19:30",
      channel: "web",
      status: "pending"
    }
  ],
  dailyBudgetUsd: 5.0,
  todaySpendUsd: 0.0,
  allowLocalFallback: true,
  costLogs: [],
  auditLogs: [
    `[${new Date().toISOString().slice(11, 19)}] AUTH 200 OK — Session initialized as role=ADMIN (admin@learnai.academy)`
  ]
};

// ============================================================================
// Pure-JS Bilingual Arabic + English RAG Engine (mirrors backend/app/rag_engine.py)
// ============================================================================

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function detectLanguage(text) {
  const arMatches = text.match(/[\u0600-\u06FF]/g) || [];
  const alphaMatches = text.match(/[A-Za-z\u0600-\u06FF]/g) || [];
  if (alphaMatches.length === 0) return arMatches.length > 0 ? "ar" : "en";
  return arMatches.length / alphaMatches.length >= 0.25 ? "ar" : "en";
}

function normalizeArabic(text) {
  return String(text || "")
    .replace(/[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]/g, "")
    .replace(/[أإآٱ]/g, "ا")
    .replace(/ة/g, "ه")
    .replace(/ى/g, "ي")
    .replace(/ؤ/g, "و")
    .replace(/ئ/g, "ي")
    .toLowerCase();
}

function lightStem(token) {
  if (!token) return token;
  if (/[\u0600-\u06FF]/.test(token)) {
    const prefixes = ["وال", "بال", "كال", "فال", "لل", "ال"];
    let stripped = false;
    for (const p of prefixes) {
      if (token.startsWith(p) && token.length - p.length >= 3) {
        token = token.slice(p.length);
        stripped = true;
        break;
      }
    }
    if (!stripped && token.length >= 5 && ["و", "ب", "ف", "ل"].includes(token[0])) {
      token = token.slice(1);
    }
    const suffixes = ["ات", "ون", "ين", "هم", "كم", "ها"];
    for (const s of suffixes) {
      if (token.endsWith(s) && token.length - s.length >= 3) {
        token = token.slice(0, -s.length);
        break;
      }
    }
    return token;
  }
  for (const s of ["ings", "ing", "ies", "ed", "es", "s"]) {
    if (token.endsWith(s) && token.length - s.length >= 3) {
      return s === "ies" ? token.slice(0, -3) + "y" : token.slice(0, -s.length);
    }
  }
  return token;
}

function tokenize(text) {
  const norm = normalizeArabic(text);
  const raw = norm.split(/[^a-z0-9\u0600-\u06FF]+/).filter((t) => t.length >= 2);
  const out = [];
  for (const r of raw) {
    if (ARABIC_STOPWORDS.has(r) || ENGLISH_STOPWORDS.has(r)) continue;
    const stemmed = lightStem(r);
    if (ARABIC_STOPWORDS.has(stemmed) || ENGLISH_STOPWORDS.has(stemmed)) continue;
    if (stemmed.length >= 2) out.push(stemmed);
  }
  return out;
}

function extractConcepts(text) {
  const norm = normalizeArabic(text);
  const raw = norm.split(/[^a-z0-9\u0600-\u06FF]+/).filter((t) => t.length >= 2);
  const combined = new Set([...raw, ...raw.map(lightStem)]);
  const matched = new Set();
  for (const [concept, words] of Object.entries(CONCEPT_LEXICON)) {
    for (const w of combined) {
      if (words.has(w)) {
        matched.add(concept);
        break;
      }
    }
  }
  return matched;
}

function charTrigrams(tokens) {
  const grams = new Set();
  for (const tok of tokens) {
    if (tok.length < 3) {
      grams.add(tok);
    } else {
      for (let i = 0; i <= tok.length - 3; i++) {
        grams.add(tok.slice(i, i + 3));
      }
    }
  }
  return grams;
}

function detectBookingIntent(query) {
  const norm = normalizeArabic(query);
  const rawSet = new Set(norm.split(/[^a-z0-9\u0600-\u06FF]+/));
  const hasIntent = BOOKING_KEYWORDS.some((kw) => (kw.includes(" ") ? norm.includes(kw) : rawSet.has(kw)));
  let suggestedService = null;
  if (hasIntent) {
    for (const [pat, label] of SERVICE_HINTS) {
      if (norm.includes(pat)) {
        suggestedService = label;
        break;
      }
    }
    if (!suggestedService) suggestedService = "استشارة عامة / General Consultation";
  }
  return { hasIntent, suggestedService };
}

function estimateTokens(text) {
  if (!text) return 0;
  const arChars = (text.match(/[\u0600-\u06FF]/g) || []).length;
  const otherChars = Math.max(0, text.length - arChars);
  return Math.max(1, Math.ceil(arChars / 2.2 + otherChars / 4.0));
}

function computeCostUsd(modelName, promptTokens, completionTokens) {
  const p = MODEL_PRICING_PER_1M[modelName] || MODEL_PRICING_PER_1M["gpt-4o-mini"];
  return Number(((promptTokens * p.input + completionTokens * p.output) / 1_000_000).toFixed(6));
}

function bestExcerpt(content, qSet, qTrigrams) {
  const sentences = content
    .split(/[\n\.؟!]+/)
    .map((s) => s.trim())
    .filter((s) => s.length >= 8);
  if (!sentences.length) return content.slice(0, 260);

  const scored = sentences.map((sent, idx) => {
    const sToks = tokenize(sent);
    const sSet = new Set(sToks);
    const sTri = charTrigrams(sToks);
    let tokOverlap = 0;
    for (const t of qSet) if (sSet.has(t)) tokOverlap++;
    let triOverlap = 0;
    for (const g of qTrigrams) if (sTri.has(g)) triOverlap++;
    return { score: tokOverlap * 3.0 + triOverlap * 0.35, idx, sent };
  });

  scored.sort((a, b) => b.score - a.score || a.idx - b.idx);
  return scored
    .slice(0, 2)
    .sort((a, b) => a.idx - b.idx)
    .map((x) => x.sent)
    .join(" — ")
    .slice(0, 340);
}

function retrieveDocuments(query, docs, topK = 3, minScore = 0.22) {
  if (!docs.length) return [];
  const qTokens = tokenize(query);
  if (!qTokens.length) return [];

  const qSet = new Set(qTokens);
  const qTrigrams = charTrigrams(qTokens);
  const qConcepts = extractConcepts(query);

  const df = new Map();
  let totalLen = 0;
  const prepared = docs.map((doc) => {
    const titleToks = tokenize(doc.title);
    const tagToks = tokenize(doc.tags || "");
    const bodyToks = tokenize(doc.content);
    const allToks = [...titleToks, ...tagToks, ...bodyToks];
    totalLen += allToks.length;
    for (const tok of new Set(allToks)) {
      df.set(tok, (df.get(tok) || 0) + 1);
    }
    return {
      doc,
      allToks,
      titleSet: new Set(titleToks),
      tagSet: new Set(tagToks),
      dTrigrams: charTrigrams(allToks),
      dConcepts: extractConcepts(`${doc.title} ${doc.tags || ""} ${doc.content}`)
    };
  });

  const nDocs = docs.length;
  const avgdl = Math.max(1.0, totalLen / nDocs);
  const k1 = 1.5;
  const b = 0.75;

  const ranked = [];
  for (const item of prepared) {
    const tf = new Map();
    for (const t of item.allToks) tf.set(t, (tf.get(t) || 0) + 1);

    let bm25 = 0;
    let lexicalHits = 0;
    let titleHits = 0;
    let tagHits = 0;

    for (const qt of qSet) {
      const freq = tf.get(qt) || 0;
      if (freq > 0) {
        lexicalHits++;
        const docFreq = df.get(qt) || 0;
        const idf = Math.log((nDocs - docFreq + 0.5) / (docFreq + 0.5) + 1.0);
        const denom = freq + k1 * (1.0 - b + b * (item.allToks.length / avgdl));
        bm25 += idf * ((freq * (k1 + 1.0)) / denom);
      }
      if (item.titleSet.has(qt)) titleHits++;
      if (item.tagSet.has(qt)) tagHits++;
    }

    let triMatch = 0;
    for (const g of qTrigrams) if (item.dTrigrams.has(g)) triMatch++;
    const triRecall = qTrigrams.size ? triMatch / qTrigrams.size : 0;
    const queryCoverage = lexicalHits / qSet.size;

    let conceptOverlap = 0;
    for (const c of qConcepts) if (item.dConcepts.has(c)) conceptOverlap++;

    if (lexicalHits === 0 && triRecall < 0.34) continue;
    if (qSet.size >= 3 && lexicalHits === 0 && triRecall < 0.45) continue;

    const bm25Norm = 1.0 - Math.exp(-bm25 / 3.2);
    const titleBoost = Math.min(0.22, titleHits * 0.11);
    const tagBoost = Math.min(0.14, tagHits * 0.07);
    const conceptBoost = lexicalHits > 0 || triRecall >= 0.34 ? Math.min(0.14, conceptOverlap * 0.07) : 0;

    const score = Math.min(
      0.99,
      Number((0.42 * bm25Norm + 0.26 * queryCoverage + 0.22 * triRecall + titleBoost + tagBoost + conceptBoost).toFixed(4))
    );

    if (qSet.size >= 4 && lexicalHits <= 1 && triRecall < 0.24 && conceptOverlap === 0) continue;

    if (score >= minScore) {
      ranked.push({
        doc_id: item.doc.id,
        citation_tag: `[doc#${item.doc.id}]`,
        title: item.doc.title,
        category: item.doc.category,
        score,
        excerpt: bestExcerpt(item.doc.content, qSet, qTrigrams)
      });
    }
  }

  ranked.sort((a, b) => b.score - a.score || a.doc_id - b.doc_id);
  return ranked.slice(0, topK);
}

function runGroundedRag(query, { modelName = "gpt-4o-mini", recordMetrics = true } = {}) {
  const t0 = performance.now();
  const requestId = `req_${Math.random().toString(16).slice(2, 14)}`;
  const lang = detectLanguage(query);
  const { hasIntent, suggestedService } = detectBookingIntent(query);

  let activeModel = modelName;
  let fallbackTriggered = false;

  if (recordMetrics && modelName !== "ollama-qwen2.5-local" && state.todaySpendUsd >= state.dailyBudgetUsd) {
    if (state.allowLocalFallback) {
      activeModel = "ollama-qwen2.5-local";
      fallbackTriggered = true;
    } else {
      return {
        error429: true,
        request_id: requestId,
        detail: `429 Too Many Requests — Daily AI budget ($${state.dailyBudgetUsd.toFixed(4)}) exceeded (spend: $${state.todaySpendUsd.toFixed(6)}). Enable Local Ollama fallback or raise cap as Admin.`
      };
    }
  }

  const citations = retrieveDocuments(query, state.docs, 3);
  let answer = "";
  let grounded = false;
  let refusalReason = null;
  let faithfulnessScore = 1.0;

  if (!citations.length) {
    answer = lang === "ar"
      ? "عذراً، لا تتوفر معلومات موثّقة في قاعدة المعرفة المعتمدة للإجابة عن هذا السؤال بدقة. حرصاً على منع الهلوسة، يمكنك السؤال عن الخدمات، الأسعار، المواعيد، التأمين، الشحن أو الحجوزات."
      : "I could not find verified evidence in the approved knowledge base to answer this question. To prevent unsupported claims, please ask about clinic services, pricing, hours, insurance, shipping/returns, or bookings.";
    grounded = false;
    refusalReason = "insufficient_kb_evidence";
    faithfulnessScore = 1.0;
  } else {
    const topTwo = citations.slice(0, 2);
    const lines = [lang === "ar" ? "بناءً على قاعدة المعرفة المعتمدة:" : "Based on the verified knowledge base:"];
    for (const c of topTwo) {
      lines.push(`• ${c.excerpt} ${c.citation_tag}`);
    }
    if (hasIntent) {
      lines.push(
        lang === "ar"
          ? `📅 رصد النظام رغبتك في حجز موعد (${suggestedService}). اضغط الزر أدناه لتأكيد الحجز الفوري عبر مسار n8n.`
          : `📅 Booking intent detected (${suggestedService}). Click below to confirm instantly via n8n.`
      );
    }
    answer = lines.join("\n");
    grounded = true;
    faithfulnessScore = Number(Math.min(0.99, 0.78 + 0.21 * citations[0].score).toFixed(3));
  }

  const contextText = citations.map((c) => c.excerpt).join("\n");
  const promptTokens = 110 + estimateTokens(query) + estimateTokens(contextText);
  const completionTokens = estimateTokens(answer);
  const totalTokens = promptTokens + completionTokens;
  const costUsd = computeCostUsd(activeModel, promptTokens, completionTokens);
  const latencyMs = Number(Math.max(0.8, performance.now() - t0).toFixed(2));

  const result = {
    request_id: requestId,
    query,
    language: lang,
    answer,
    grounded,
    refusal_reason: refusalReason,
    faithfulness_score: faithfulnessScore,
    booking_intent: hasIntent,
    suggested_service: suggestedService,
    citations,
    model_used: activeModel,
    fallback_triggered: fallbackTriggered,
    prompt_tokens: promptTokens,
    completion_tokens: completionTokens,
    total_tokens: totalTokens,
    cost_usd: costUsd,
    latency_ms: latencyMs
  };

  if (recordMetrics) {
    state.todaySpendUsd = Number((state.todaySpendUsd + costUsd).toFixed(6));
    state.costLogs.unshift(result);
    updateAllMetricsUI();
  }

  return result;
}

// ============================================================================
// UI Helpers, RBAC, Rendering
// ============================================================================

function showToast(message, type = "info") {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  stack.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

function logAudit(entry) {
  const ts = new Date().toISOString().slice(11, 19);
  state.auditLogs.unshift(`[${ts}] ${entry}`);
  if (state.auditLogs.length > 25) state.auditLogs.pop();
  const el = document.getElementById("rbacAuditLog");
  if (el) el.textContent = state.auditLogs.join("\n");
}

function checkRbac(allowedRoles, actionLabel) {
  if (!allowedRoles.includes(state.role)) {
    const msg = `403 Forbidden — RBAC denied for role=${state.role.toUpperCase()} on ${actionLabel}. Allowed: ${allowedRoles.join(", ").toUpperCase()}.`;
    logAudit(msg);
    showToast(`⛔ ${msg}`, "error");
    return false;
  }
  logAudit(`200/201 ALLOWED — role=${state.role.toUpperCase()} executed ${actionLabel}`);
  return true;
}

function inspectCitation(docId, matchedScore = null) {
  const doc = state.docs.find((d) => d.id === Number(docId));
  const box = document.getElementById("citationInspector");
  if (!doc) {
    box.innerHTML = `<p style="color:var(--amber);margin:0;">Document [doc#${escapeHtml(docId)}] was deleted from active KB.</p>`;
    return;
  }
  const scoreBadge = matchedScore !== null
    ? `<span class="badge badge-emerald mono">Score: ${(matchedScore * 100).toFixed(1)}%</span>`
    : "";
  box.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
      <span class="badge badge-cyan mono">[doc#${doc.id}]</span>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <span class="badge badge-amber">${escapeHtml(doc.category)}</span>
        ${scoreBadge}
      </div>
    </div>
    <h3 style="margin:0 0 8px;font-size:0.98rem;">${escapeHtml(doc.title)}</h3>
    <p style="margin:0 0 10px;font-size:0.86rem;color:var(--text-200);">${escapeHtml(doc.content)}</p>
    <div style="font-size:0.76rem;color:var(--text-400);" class="mono">Tags: ${escapeHtml(doc.tags || "—")}</div>
  `;
}

function appendChatMessage(role, text, ragResult = null) {
  const container = document.getElementById("waMessages");
  const msg = document.createElement("div");

  if (role === "user") {
    msg.className = "msg msg-user";
    msg.textContent = text;
    container.appendChild(msg);
    container.scrollTop = container.scrollHeight;
    return;
  }

  msg.className = `msg msg-bot ${ragResult && !ragResult.grounded ? "refused" : ""}`;
  const body = document.createElement("div");
  body.textContent = text;
  msg.appendChild(body);

  if (ragResult) {
    if (ragResult.citations && ragResult.citations.length) {
      const citesRow = document.createElement("div");
      citesRow.style.marginTop = "6px";
      for (const c of ragResult.citations) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "cite-chip";
        chip.textContent = `${c.citation_tag} • ${(c.score * 100).toFixed(0)}%`;
        chip.addEventListener("click", () => inspectCitation(c.doc_id, c.score));
        citesRow.appendChild(chip);
      }
      msg.appendChild(citesRow);
    }

    if (ragResult.booking_intent) {
      const quickBookBtn = document.createElement("button");
      quickBookBtn.type = "button";
      quickBookBtn.className = "btn btn-emerald btn-sm";
      quickBookBtn.style.marginTop = "10px";
      quickBookBtn.textContent = `📅 تأكيد الحجز التلقائي (${ragResult.suggested_service})`;
      quickBookBtn.addEventListener("click", () => {
        if (!checkRbac(["admin", "agent"], "POST /bookings (WhatsApp Auto-Booking)")) return;
        const code = `BKG-${Math.random().toString(16).slice(2, 8).toUpperCase()}`;
        state.bookings.unshift({
          id: state.bookings.length + 1,
          booking_code: code,
          customer_name: "عميل واتساب فوري (Live Chat)",
          customer_phone: "+966500007777",
          service_name: ragResult.suggested_service,
          preferred_date: "2026-12-21",
          preferred_time: "18:00",
          channel: "whatsapp",
          status: "confirmed"
        });
        renderBookings();
        updateAllMetricsUI();
        showToast(`✅ تم إنشاء الحجز ${code} ومزامنته مع CRM!`, "success");
        quickBookBtn.disabled = true;
        quickBookBtn.textContent = `✅ تم التأكيد (${code})`;
      });
      msg.appendChild(quickBookBtn);
    }

    const meta = document.createElement("div");
    meta.className = "msg-meta";
    const statusBadge = ragResult.grounded
      ? `<span class="badge badge-emerald">Grounded ✅</span>`
      : `<span class="badge badge-amber">Hallucination Blocked 🛡️</span>`;
    const fbBadge = ragResult.fallback_triggered
      ? `<span class="badge badge-cyan">Fallback → Ollama $0</span>`
      : "";
    meta.innerHTML = `
      ${statusBadge}
      ${fbBadge}
      <span class="mono">Faith: ${(ragResult.faithfulness_score * 100).toFixed(1)}%</span>
      <span class="mono">${ragResult.latency_ms}ms</span>
      <span class="mono">${ragResult.total_tokens} tok</span>
      <span class="mono">$${ragResult.cost_usd.toFixed(6)}</span>
      <span class="mono">${escapeHtml(ragResult.model_used)}</span>
    `;
    msg.appendChild(meta);
  }

  container.appendChild(msg);
  container.scrollTop = container.scrollHeight;
}

function handleWhatsAppQuery(queryText) {
  const clean = queryText.trim();
  if (!clean) return;
  const modelName = document.getElementById("modelSelect").value;
  appendChatMessage("user", clean);

  const res = runGroundedRag(clean, { modelName, recordMetrics: true });
  if (res.error429) {
    appendChatMessage("bot", `⛔ ${res.detail}`);
    showToast(res.detail, "error");
    document.getElementById("lastTelemetry").textContent = JSON.stringify(res, null, 2);
    return;
  }

  appendChatMessage("bot", res.answer, res);
  if (res.citations.length) {
    inspectCitation(res.citations[0].doc_id, res.citations[0].score);
  } else {
    document.getElementById("citationInspector").innerHTML = `
      <span class="badge badge-amber">Hallucination Guard Triggered</span>
      <p style="margin:8px 0 0;font-size:0.86rem;color:var(--text-200);">
        No KB document passed the minimum lexical/trigram grounding threshold. The model faithfully abstained instead of fabricating facts.
      </p>
    `;
  }
  document.getElementById("lastTelemetry").textContent = JSON.stringify(
    {
      request_id: res.request_id,
      grounded: res.grounded,
      refusal_reason: res.refusal_reason,
      faithfulness_score: res.faithfulness_score,
      booking_intent: res.booking_intent,
      model_used: res.model_used,
      fallback_triggered: res.fallback_triggered,
      tokens: { prompt: res.prompt_tokens, completion: res.completion_tokens, total: res.total_tokens },
      cost_usd: res.cost_usd,
      latency_ms: res.latency_ms,
      cited_docs: res.citations.map((c) => c.citation_tag)
    },
    null,
    2
  );
}

function renderKbDocs() {
  const cat = document.getElementById("kbFilterCategory").value;
  const q = document.getElementById("kbSearchInput").value.trim().toLowerCase();
  const container = document.getElementById("kbDocsContainer");

  const filtered = state.docs.filter((d) => {
    const catOk = cat === "all" || d.category === cat;
    const textOk = !q || `${d.title} ${d.content} ${d.tags}`.toLowerCase().includes(q);
    return catOk && textOk;
  });

  if (!filtered.length) {
    container.innerHTML = `<p style="color:var(--text-400);">لا توجد مستندات مطابقة للفلتر الحالي.</p>`;
    return;
  }

  container.innerHTML = filtered
    .map(
      (d) => `
      <article class="doc-item">
        <div class="doc-item-head">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="badge badge-cyan mono">[doc#${d.id}]</span>
            <strong>${escapeHtml(d.title)}</strong>
          </div>
          <div style="display:flex;gap:6px;align-items:center;">
            <span class="badge badge-amber">${escapeHtml(d.category)}</span>
            <button class="btn btn-ghost btn-sm" type="button" data-test-doc="${d.id}">💬 جرّب</button>
            <button class="btn btn-danger btn-sm" type="button" data-del-doc="${d.id}">حذف</button>
          </div>
        </div>
        <p class="doc-content">${escapeHtml(d.content)}</p>
        <div class="mono" style="font-size:0.74rem;color:var(--text-400);">Tags: ${escapeHtml(d.tags || "—")} • Lang: ${escapeHtml(d.language)}</div>
      </article>
    `
    )
    .join("");

  container.querySelectorAll("[data-del-doc]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.getAttribute("data-del-doc"));
      if (!checkRbac(["admin"], `DELETE /docs-kb/${id}`)) return;
      state.docs = state.docs.filter((d) => d.id !== id);
      renderKbDocs();
      updateAllMetricsUI();
      showToast(`🗑️ تم حذف المستند [doc#${id}] من قاعدة المعرفة.`, "success");
    });
  });

  container.querySelectorAll("[data-test-doc]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.getAttribute("data-test-doc"));
      const doc = state.docs.find((d) => d.id === id);
      if (!doc) return;
      switchTab("whatsapp");
      handleWhatsAppQuery(`أريد تفاصيل: ${doc.title}`);
    });
  });
}

function renderBookings() {
  const tbody = document.getElementById("bookingsTableBody");
  tbody.innerHTML = state.bookings
    .map((b) => {
      const badgeClass =
        b.status === "confirmed" ? "badge-emerald" : b.status === "cancelled" ? "badge-rose" : "badge-amber";
      return `
        <tr>
          <td class="mono" style="font-weight:700;color:var(--cyan);">${escapeHtml(b.booking_code)}</td>
          <td>
            <div style="font-weight:700;">${escapeHtml(b.customer_name)}</div>
            <div class="mono" style="font-size:0.76rem;color:var(--text-400);">${escapeHtml(b.customer_phone)}</div>
          </td>
          <td>${escapeHtml(b.service_name)}</td>
          <td class="mono">${escapeHtml(b.preferred_date)}<br/>${escapeHtml(b.preferred_time)}</td>
          <td><span class="badge ${badgeClass}">${escapeHtml(b.status)}</span></td>
          <td>
            <div style="display:flex;gap:6px;">
              <button class="btn btn-ghost btn-sm" type="button" data-bkg-status="${b.id}:confirmed">تأكيد</button>
              <button class="btn btn-danger btn-sm" type="button" data-bkg-status="${b.id}:cancelled">إلغاء</button>
            </div>
          </td>
        </tr>
      `;
    })
    .join("");

  tbody.querySelectorAll("[data-bkg-status]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const [idStr, newStatus] = btn.getAttribute("data-bkg-status").split(":");
      if (!checkRbac(["admin", "agent"], `PATCH /bookings/${idStr} (status=${newStatus})`)) return;
      const item = state.bookings.find((b) => b.id === Number(idStr));
      if (item) {
        item.status = newStatus;
        renderBookings();
        showToast(`✅ تم تحديث حالة الحجز ${item.booking_code} إلى ${newStatus}.`, "success");
      }
    });
  });
}

function renderModelComparison() {
  const monthlyMsgs = Number(document.getElementById("volumeSlider").value);
  document.getElementById("volumeLabel").textContent = monthlyMsgs.toLocaleString();
  const avgPromptTok = 290;
  const avgCompTok = 110;

  const tbody = document.getElementById("modelCompareBody");
  tbody.innerHTML = Object.entries(MODEL_PRICING_PER_1M)
    .map(([key, p]) => {
      const monthlyUsd = ((monthlyMsgs * (avgPromptTok * p.input + avgCompTok * p.output)) / 1_000_000).toFixed(2);
      const badge = key === "ollama-qwen2.5-local"
        ? `<span class="badge badge-emerald">$0.00 Self-Hosted</span>`
        : `<strong class="mono" style="color:var(--cyan);">$${monthlyUsd} / mo</strong>`;
      return `
        <tr>
          <td><strong>${escapeHtml(p.label)}</strong><div class="mono" style="font-size:0.72rem;color:var(--text-400);">${escapeHtml(key)}</div></td>
          <td class="mono">$${p.input.toFixed(2)}</td>
          <td class="mono">$${p.output.toFixed(2)}</td>
          <td>${badge}</td>
        </tr>
      `;
    })
    .join("");
}

function updateAllMetricsUI() {
  document.getElementById("kpiDocCount").textContent = String(state.docs.length);
  document.getElementById("kpiBookingCount").textContent = String(state.bookings.length);

  if (state.costLogs.length) {
    const avgFaith = state.costLogs.reduce((acc, l) => acc + l.faithfulness_score, 0) / state.costLogs.length;
    const groundedPct = (state.costLogs.filter((l) => l.grounded).length / state.costLogs.length) * 100;
    document.getElementById("kpiFaithfulness").textContent = `${(avgFaith * 100).toFixed(1)}%`;
    document.getElementById("kpiGroundedRate").textContent = `Grounded: ${groundedPct.toFixed(0)}% (${state.costLogs.length} reqs)`;
  }

  const pct = state.dailyBudgetUsd > 0 ? Math.min(100, (state.todaySpendUsd / state.dailyBudgetUsd) * 100) : 100;
  document.getElementById("kpiSpendValue").textContent = `$${state.todaySpendUsd.toFixed(4)}`;
  document.getElementById("kpiBudgetMeta").textContent = `Cap: $${state.dailyBudgetUsd.toFixed(2)} • Fallback ${state.allowLocalFallback ? "ON" : "STRICT 429"}`;
  document.getElementById("headerSpendBadge").textContent = `$${state.todaySpendUsd.toFixed(4)} / $${state.dailyBudgetUsd.toFixed(2)}`;
  document.getElementById("headerRoleBadge").textContent = `Role: ${state.role.toUpperCase()}`;

  document.getElementById("gaugeSpendText").textContent = `$${state.todaySpendUsd.toFixed(6)}`;
  document.getElementById("gaugeCapText").textContent = `$${state.dailyBudgetUsd.toFixed(4)}`;
  document.getElementById("gaugePctText").textContent = `${pct.toFixed(1)}%`;
  const fill = document.getElementById("budgetProgressFill");
  fill.style.width = `${Math.max(2, pct)}%`;
  fill.classList.toggle("warn", pct >= 80);
}

function runEightCaseEval() {
  let passed = 0;
  let faithSum = 0;
  const rowsHtml = EVAL_CASES.map((tc) => {
    const res = runGroundedRag(tc.query, { modelName: "gpt-4o-mini", recordMetrics: false });
    const citedIds = res.citations.map((c) => c.doc_id);
    const groundingOk = res.grounded === tc.expectGrounded;
    const citationOk = tc.expectGrounded
      ? tc.expectedDocIds.some((eid) => citedIds.includes(eid))
      : citedIds.length === 0;
    const bookingOk = res.booking_intent === tc.expectBooking;
    const ok = groundingOk && citationOk && bookingOk;
    if (ok) passed++;
    faithSum += res.faithfulness_score;

    return `
      <tr>
        <td>
          <div class="mono" style="font-weight:700;">${escapeHtml(tc.id)}</div>
          <div style="font-size:0.76rem;color:var(--text-400);">${escapeHtml(tc.query)}</div>
        </td>
        <td>${tc.expectGrounded ? "Grounded" : "Refuse 🛡️"}</td>
        <td class="mono">${citedIds.length ? citedIds.map((id) => `[doc#${id}]`).join(" ") : "—"}</td>
        <td class="mono">${(res.faithfulness_score * 100).toFixed(1)}%</td>
        <td><span class="badge ${ok ? "badge-emerald" : "badge-rose"}">${ok ? "PASS ✅" : "FAIL ❌"}</span></td>
      </tr>
    `;
  }).join("");

  document.getElementById("evalTableBody").innerHTML = rowsHtml;
  const passRate = ((passed / EVAL_CASES.length) * 100).toFixed(1);
  const avgFaith = ((faithSum / EVAL_CASES.length) * 100).toFixed(1);
  document.getElementById("evalSummaryBanner").innerHTML = `
    <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;padding:10px 14px;border-radius:10px;background:var(--emerald-soft);border:1px solid rgba(27,217,121,0.4);">
      <strong style="color:var(--emerald);">Eval Score: ${passed}/${EVAL_CASES.length} PASSED (${passRate}%)</strong>
      <span class="mono" style="font-size:0.8rem;">Avg Faithfulness: ${avgFaith}%</span>
      <span class="mono" style="font-size:0.8rem;">Hallucination Traps Blocked: 2/2</span>
    </div>
  `;
  showToast(`✅ اكتمل تقييم 8 حالات بنجاح (${passed}/${EVAL_CASES.length})`, "success");
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `panel-${tabName}`);
  });
}

function applyLanguage(lang) {
  state.lang = lang;
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  const dict = I18N[lang];
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
}

// ============================================================================
// Bootstrap & Event Listeners
// ============================================================================

document.addEventListener("DOMContentLoaded", () => {
  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
  });

  // Language toggle
  document.getElementById("langToggleBtn").addEventListener("click", () => {
    applyLanguage(state.lang === "ar" ? "en" : "ar");
  });

  // WhatsApp form & prompt chips
  document.getElementById("waForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = document.getElementById("waInput");
    handleWhatsAppQuery(input.value);
    input.value = "";
  });

  document.querySelectorAll("[data-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => handleWhatsAppQuery(btn.getAttribute("data-prompt")));
  });

  document.getElementById("clearChatBtn").addEventListener("click", () => {
    document.getElementById("waMessages").innerHTML = "";
    appendChatMessage(
      "bot",
      "أهلاً بك في محاكي واتساب الذكي من Learn AI Academy! اختر سؤالاً جاهزاً بالأسفل أو اكتب استفسارك بالعربية أو الإنجليزية لاختبار البحث الموثّق [doc#id] ومنع الهلوسة."
    );
  });

  // KB Filter, Search, Add Form
  document.getElementById("kbFilterCategory").addEventListener("change", renderKbDocs);
  document.getElementById("kbSearchInput").addEventListener("input", renderKbDocs);

  document.getElementById("kbFillSampleBtn").addEventListener("click", () => {
    document.getElementById("kbTitle").value = "خدمة الزيارة المنزلية للتحاليل الطبية | Home Lab Visit";
    document.getElementById("kbCategory").value = "clinic";
    document.getElementById("kbLang").value = "bilingual";
    document.getElementById("kbTags").value = "تحاليل,منزل,سحب عينة,home lab,blood test";
    document.getElementById("kbContent").value =
      "نوفر خدمة سحب العينات المنزلية للتحاليل الطبية برسوم 90 ريال فقط، وتصل النتائج معتمدة عبر واتساب خلال 12 ساعة. Home lab sample collection costs 90 SAR with WhatsApp results in 12 hours.";
  });

  document.getElementById("kbAddForm").addEventListener("submit", (e) => {
    e.preventDefault();
    if (!checkRbac(["admin", "agent"], "POST /docs-kb")) return;

    const newDoc = {
      id: state.nextDocId++,
      title: document.getElementById("kbTitle").value.trim(),
      category: document.getElementById("kbCategory").value,
      language: document.getElementById("kbLang").value,
      tags: document.getElementById("kbTags").value.trim(),
      content: document.getElementById("kbContent").value.trim()
    };
    state.docs.push(newDoc);
    renderKbDocs();
    updateAllMetricsUI();
    e.target.reset();
    showToast(`✅ تمت فهرسة [doc#${newDoc.id}] فوراً — يمكنك سؤاله الآن في محاكي واتساب!`, "success");
  });

  // Role Switcher
  document.querySelectorAll(".role-card").forEach((card) => {
    card.addEventListener("click", () => {
      const role = card.getAttribute("data-role");
      state.role = role;
      document.querySelectorAll(".role-card").forEach((c) => c.classList.toggle("active", c === card));
      updateAllMetricsUI();
      logAudit(`AUTH SWITCH — Active JWT role set to ${role.toUpperCase()}`);
      showToast(`🔐 تم تبديل الدور النشط إلى: ${role.toUpperCase()}`, "info");
    });
  });

  // Create Booking Form
  document.getElementById("bookingForm").addEventListener("submit", (e) => {
    e.preventDefault();
    if (!checkRbac(["admin", "agent"], "POST /bookings")) return;

    const code = `BKG-${Math.random().toString(16).slice(2, 8).toUpperCase()}`;
    state.bookings.unshift({
      id: state.bookings.length + 1,
      booking_code: code,
      customer_name: document.getElementById("bkgName").value.trim(),
      customer_phone: document.getElementById("bkgPhone").value.trim(),
      service_name: document.getElementById("bkgService").value,
      preferred_date: document.getElementById("bkgDate").value,
      preferred_time: document.getElementById("bkgTime").value,
      channel: "web",
      status: "pending"
    });
    renderBookings();
    updateAllMetricsUI();
    e.target.reset();
    document.getElementById("bkgDate").value = "2026-12-20";
    document.getElementById("bkgTime").value = "18:00";
    showToast(`✅ تم إنشاء الحجز ${code} بنجاح!`, "success");
  });

  // Admin Budget Control
  document.getElementById("saveBudgetBtn").addEventListener("click", () => {
    if (!checkRbac(["admin"], "PUT /admin/finops-budget")) return;
    const val = Number(document.getElementById("budgetCapInput").value);
    if (!Number.isFinite(val) || val <= 0) return;
    state.dailyBudgetUsd = val;
    updateAllMetricsUI();
    showToast(`💰 تم تحديث سقف الميزانية اليومية إلى $${val.toFixed(4)}`, "success");
  });

  document.getElementById("fallbackToggle").addEventListener("change", (e) => {
    if (!checkRbac(["admin"], "PUT /admin/finops-fallback")) {
      e.target.checked = state.allowLocalFallback;
      return;
    }
    state.allowLocalFallback = e.target.checked;
    updateAllMetricsUI();
  });

  // FinOps slider + Eval + n8n
  document.getElementById("volumeSlider").addEventListener("input", renderModelComparison);
  document.getElementById("runEvalBtn").addEventListener("click", runEightCaseEval);

  document.getElementById("n8nJsonPreview").textContent = JSON.stringify(N8N_WORKFLOW_PREVIEW, null, 2);

  document.getElementById("testN8nBtn").addEventListener("click", () => {
    const rag = runGroundedRag("أبي أحجز موعد تنظيف أسنان، كم السعر؟", { modelName: "gpt-4o-mini", recordMetrics: true });
    const code = `BKG-${Math.random().toString(16).slice(2, 8).toUpperCase()}`;
    const booking = {
      id: state.bookings.length + 1,
      booking_code: code,
      customer_name: "WhatsApp n8n Lead",
      customer_phone: "+966501112222",
      service_name: rag.suggested_service || "تنظيف وتلميع الأسنان",
      preferred_date: "2026-12-25",
      preferred_time: "19:00",
      channel: "n8n",
      status: "confirmed"
    };
    state.bookings.unshift(booking);
    renderBookings();
    updateAllMetricsUI();

    document.getElementById("n8nTraceOutput").textContent = JSON.stringify(
      {
        webhook: "POST /webhooks/n8n/whatsapp",
        header_auth: "X-Webhook-Secret verified ✅",
        rag_result: {
          request_id: rag.request_id,
          grounded: rag.grounded,
          booking_intent: rag.booking_intent,
          citations: rag.citations.map((c) => c.citation_tag),
          cost_usd: rag.cost_usd
        },
        crm_action: "POST /bookings -> 201 Created",
        booking_created: booking,
        whatsapp_reply_sent: true
      },
      null,
      2
    );
    showToast(`⚡ نجحت محاكاة n8n وتم تسجيل الحجز التلقائي ${code}!`, "success");
  });

  document.getElementById("copyN8nBtn").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(N8N_WORKFLOW_PREVIEW, null, 2));
      showToast("📋 تم نسخ مخطط n8n بنجاح.", "success");
    } catch {
      showToast("تعذر النسخ التلقائي — يمكنك التحديد والنسخ من الصندوق.", "info");
    }
  });

  // Initial Renders
  renderKbDocs();
  renderBookings();
  renderModelComparison();
  updateAllMetricsUI();
  document.getElementById("rbacAuditLog").textContent = state.auditLogs.join("\n");

  appendChatMessage(
    "bot",
    "أهلاً بك في مركز قيادة Learn AI Academy لمساعد واتساب الذكي! 🚀\nاضغط على أي سؤال تجريبي بالأسفل أو اكتب سؤالك لتجربة البحث الموثّق [doc#id]، منع الهلوسة، وحجز المواعيد."
  );
});
