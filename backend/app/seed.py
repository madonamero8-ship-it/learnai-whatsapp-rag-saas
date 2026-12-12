"""Idempotent seed data for demo accounts, bilingual clinic/commerce KB, and sample bookings."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import hash_password
from app.models import Booking, KnowledgeDoc, User

DEFAULT_USERS = [
    {
        "email": "admin@learnai.academy",
        "full_name": "Admin Operator (Learn AI Reference)",
        "role": "admin",
        "password": "AdminPassword123!",
    },
    {
        "email": "agent@learnai.academy",
        "full_name": "Support & Booking Agent",
        "role": "agent",
        "password": "AgentPassword123!",
    },
    {
        "email": "viewer@learnai.academy",
        "full_name": "Read-Only Auditor",
        "role": "viewer",
        "password": "ViewerPassword123!",
    },
]

DEFAULT_KB_DOCS = [
    {
        "title": "مواعيد العمل والفروع | Working Hours & Branches",
        "category": "clinic",
        "language": "bilingual",
        "tags": "مواعيد,ساعات العمل,فروع,عنوان,hours,branches,location",
        "content": (
            "ساعات العمل الرسمية في العيادة والمتجر من السبت إلى الخميس من 9:00 صباحاً حتى 10:00 مساءً، "
            "ويوم الجمعة من 4:00 عصراً حتى 10:00 مساءً. "
            "الفروع المتاحة: فرع القاهرة (مدينة نصر - شارع عباس العقاد) وفرع الرياض (حي العليا - طريق الملك فهد). "
            "Working hours: Saturday to Thursday 9:00 AM - 10:00 PM, Friday 4:00 PM - 10:00 PM. "
            "Branches located in Cairo (Nasr City) and Riyadh (Olaya District)."
        ),
    },
    {
        "title": "أسعار خدمات عيادة الأسنان | Dental Services Pricing",
        "category": "clinic",
        "language": "bilingual",
        "tags": "اسعار,اسنان,تنظيف,تبييض,تقويم,كشف,dental,pricing,cleaning,whitening",
        "content": (
            "قائمة أسعار عيادة الأسنان المعتمدة: "
            "الكشف والاستشارة مع الأشعة البانورامية: 150 ريال (أو 500 جنيه مصري). "
            "تنظيف وتلميع الأسنان وإزالة الجير بالموجات فوق الصوتية: 250 ريال (أو 950 جنيه). "
            "تبييض الأسنان بالليزر (جلسة واحدة): 650 ريال. "
            "Dental consultation with X-ray is 150 SAR, ultrasonic scaling & cleaning is 250 SAR, "
            "and laser teeth whitening is 650 SAR."
        ),
    },
    {
        "title": "جلسات الجلدية والليزر | Dermatology & Laser Pricing",
        "category": "clinic",
        "language": "bilingual",
        "tags": "ليزر,جلديه,بشره,نضاره,ازاله شعر,dermatology,laser,skin",
        "content": (
            "خدمات قسم الجلدية والليزر: "
            "جلسة إزالة الشعر بالليزر لكامل الجسم مع الرتوش المجاني خلال 14 يوماً: 480 ريال. "
            "جلسة تنظيف البشرة العميق (HydraFacial) مع ماسك النضارة: 320 ريال. "
            "استشارة أخصائي الجلدية: 180 ريال. "
            "Full-body laser hair removal is 480 SAR including a complimentary 14-day touch-up; "
            "HydraFacial deep skin cleansing is 320 SAR."
        ),
    },
    {
        "title": "سياسة الحجز والإلغاء وإعادة الجدولة | Booking & Cancellation Policy",
        "category": "booking",
        "language": "bilingual",
        "tags": "حجز,موعد,الغاء,تعديل,تأكيد,booking,appointment,cancellation,reschedule",
        "content": (
            "يمكن حجز موعد فوري عبر واتساب أو الموقع الإلكتروني بتحديد الخدمة واليوم والوقت المناسب. "
            "يتم تأكيد الحجز تلقائياً برسالة تحتوي على كود الحجز (BKG). "
            "يمكن تعديل أو إلغاء الموعد مجاناً قبل الموعد بـ 6 ساعات على الأقل دون أي رسوم. "
            "Appointments can be booked instantly via WhatsApp with a confirmation code (BKG). "
            "Free cancellation or rescheduling is allowed up to 6 hours before the appointment."
        ),
    },
    {
        "title": "التأمين الطبي وطرق الدفع والتقسيط | Insurance & Payment Methods",
        "category": "policy",
        "language": "bilingual",
        "tags": "تامين,بوبا,التعاونيه,دفع,تقسيط,تابي,تمارا,فيزا,insurance,payment,installment",
        "content": (
            "نقبل التأمين الطبي المعتمد لشركات بوبا (Bupa) والتعاونية (Tawuniya) وميدغلف (MedGulf) للخدمات العلاجية. "
            "طرق الدفع المتاحة: كاش، بطاقات مدى وفيزا وماستركارد، Apple Pay، بالإضافة إلى التقسيط بدون فوائد على 4 دفعات عبر تابي (Tabby) وتمارا (Tamara). "
            "We accept Bupa, Tawuniya, and MedGulf medical insurance for covered treatments. "
            "Payments accepted: Cash, Mada, Visa/Mastercard, Apple Pay, and 4 interest-free installments via Tabby & Tamara."
        ),
    },
    {
        "title": "سياسة الشحن والتوصيل والاسترجاع للمتجر | Commerce Shipping & Return Policy",
        "category": "commerce",
        "language": "bilingual",
        "tags": "شحن,توصيل,استرجاع,استبدال,ضمان,متجر,shipping,delivery,return,refund,warranty",
        "content": (
            "الشحن السريع لمنتجات العناية الطبية داخل المدينة خلال 24 ساعة مجاناً للطلبات فوق 250 ريال (و25 ريال للطلبات الأقل). "
            "التوصيل لباقي المحافظات والمدن خلال 2 إلى 4 أيام عمل. "
            "سياسة الاسترجاع والاستبدال: يمكن استرجاع أو استبدال أي منتج غير مفتوح وبحالته الأصلية خلال 14 يوماً من الاستلام مع استرداد كامل المبلغ خلال 3 أيام عمل. "
            "Express shipping takes 24 hours (free above 250 SAR, otherwise 25 SAR); regional delivery takes 2-4 business days. "
            "Unopened products can be returned or exchanged within 14 days for a full refund."
        ),
    },
]

DEFAULT_BOOKINGS = [
    {
        "booking_code": "BKG-1001",
        "customer_name": "عميل تجريبي - قناة واتساب #1",
        "customer_phone": "+966500001001",
        "service_name": "تنظيف وتلميع الأسنان / Dental Scaling & Polishing",
        "preferred_date": "2026-12-15",
        "preferred_time": "17:00",
        "channel": "whatsapp",
        "status": "confirmed",
        "notes": "Demo reference booking synced via n8n WhatsApp webhook.",
    },
    {
        "booking_code": "BKG-1002",
        "customer_name": "Demo Commerce & Clinic Client #2",
        "customer_phone": "+201000001002",
        "service_name": "جلسة نضارة البشرة والجلدية / Dermatology Skin Care",
        "preferred_date": "2026-12-16",
        "preferred_time": "19:30",
        "channel": "web",
        "status": "pending",
        "notes": "Awaiting confirmation via WhatsApp.",
    },
]


def seed_database(db: Session) -> None:
    """Insert initial RBAC users, bilingual KB documents, and sample bookings if empty."""
    for u in DEFAULT_USERS:
        existing = db.execute(select(User).where(User.email == u["email"])).scalar_one_or_none()
        if existing is None:
            db.add(
                User(
                    email=u["email"],
                    full_name=u["full_name"],
                    role=u["role"],
                    password_hash=hash_password(u["password"]),
                    is_active=True,
                )
            )

    existing_docs = db.execute(select(KnowledgeDoc.id)).first()
    if existing_docs is None:
        for d in DEFAULT_KB_DOCS:
            db.add(
                KnowledgeDoc(
                    title=d["title"],
                    category=d["category"],
                    language=d["language"],
                    tags=d["tags"],
                    content=d["content"],
                    is_active=True,
                    created_by="admin@learnai.academy",
                )
            )

    existing_bookings = db.execute(select(Booking.id)).first()
    if existing_bookings is None:
        for b in DEFAULT_BOOKINGS:
            db.add(Booking(**b))

    db.commit()
