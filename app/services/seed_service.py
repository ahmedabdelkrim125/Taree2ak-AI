import json
import logging

from sqlalchemy.orm import Session

from app.core.constants import HazardCategory, ReportSeverity, ReportStatus, UserRole
from app.core.security import hash_password
from app.models.knowledge import KnowledgeDocument
from app.models.report import Location, Report, ReportComment, ReportEvent
from app.models.user import User
from app.services.ai.embeddings import compute_embedding

logger = logging.getLogger(__name__)


def seed_database(db: Session) -> None:
    """Idempotent seed for demo users, Greater Cairo/Giza hazard reports, and RAG knowledge docs."""
    # Users
    citizen = db.query(User).filter(User.email == "ahmed@example.com").first()
    if not citizen:
        citizen = User(
            id="usr_citizen_01",
            full_name="Ahmed Mohamed",
            email="ahmed@example.com",
            password_hash=hash_password("StrongPassword123"),
            role=UserRole.CITIZEN.value,
        )
        db.add(citizen)

    reviewer = db.query(User).filter(User.email == "reviewer@taree2ak.example.com").first()
    if not reviewer:
        reviewer = User(
            id="usr_reviewer_01",
            full_name="Sara Hassan (Reviewer)",
            email="reviewer@taree2ak.example.com",
            password_hash=hash_password("ReviewerPass123!"),
            role=UserRole.REVIEWER.value,
        )
        db.add(reviewer)

    admin = db.query(User).filter(User.email == "admin@taree2ak.example.com").first()
    if not admin:
        admin = User(
            id="usr_admin_01",
            full_name="Omar Khaled (Admin)",
            email="admin@taree2ak.example.com",
            password_hash=hash_password("AdminPass123!"),
            role=UserRole.ADMIN.value,
        )
        db.add(admin)

    db.flush()

    # Seed Knowledge Documents (RAG)
    if db.query(KnowledgeDocument).count() == 0:
        docs = [
            (
                "ما هو مشروع طريقك AI؟",
                "docs/RFC-001.md#1-executive-summary",
                "Taree2ak AI هو منصة ذكية مساعدة للإبلاغ عن أخطار الطرق وتتبعها باللغة العربية واللهجة المصرية. يحوّل المساعد المحادثة لبلاغ منظم مع اقتراح التصنيف وفحص التكرارات، بينما يظل المراجع البشري وقواعد الـ Backend مسؤولين عن القرار النهائي.",
            ),
            (
                "هل ترسل المنصة البلاغات للحكومة أو الطوارئ؟",
                "docs/RFC-001.md#1-3-scope-and-important-limitation",
                "لا. النسخة الأولية (MVP) نموذج أولي مستقل تماماً، ولا ترسل البلاغات للجهات الحكومية المصرية ولا تتصل بالطوارئ ولا تضمن تنفيذ الإصلاحات. عند وجود خطر فوري مثل سلك كهرباء مكشوف، يجب عدم الاقتراب والاتصال بالطوارئ مباشرة.",
            ),
            (
                "كيف يتم اكتشاف البلاغات المكررة؟",
                "docs/RFC-001.md#6-5-duplicate-detection",
                "يعتمد كشف التكرار على إشارتين معاً: القرب الجغرافي (Haversine محلياً وPostGIS في الإنتاج) والتشابه الدلالي عبر Vector Embeddings (pgvector في الإنتاج). النظام يقترح المرشحين فقط ولا يدمج البلاغات تلقائياً أبداً.",
            ),
            (
                "دورة حياة البلاغ والصلاحيات",
                "docs/RFC-001.md#8-report-workflow",
                "يمر البلاغ بحالات مثل submitted و pending_review و verified و assigned و in_progress و resolved أو rejected أو duplicate أو cancelled. كل انتقال يُسجل في report_events بوقت وفاعل وملاحظة، ولا يمكن للمواطن توثيق أو إغلاق البلاغ.",
            ),
            (
                "تحليل الصور والذكاء الاصطناعي الآمن",
                "docs/RFC-001.md#6-4-image-analysis",
                "يتم التحقق من نوع الصورة الحقيقي وأبعادها وحجمها وحفظها في تخزين خاص خارج المجلد العام. تحليل الصورة إشارة مساعدة فقط ولا يؤكد أبعاد الخطر أو الخطورة الإنشائية دون مراجعة بشرية.",
            ),
        ]
        for title, source, chunk in docs:
            db.add(
                KnowledgeDocument(
                    title=title,
                    source=source,
                    chunk_text=chunk,
                    embedding_json=json.dumps(compute_embedding(f"{title} {chunk}")),
                )
            )

    # Seed realistic Greater Cairo / Giza reports
    if db.query(Report).count() == 0:
        sample_reports = [
            {
                "ref": "TR-000101",
                "title": "حفرة كبيرة في شارع الهرم قرب محطة الطالبية",
                "desc": "حفرة عميقة في الحارة اليمين بشارع الهرم بجوار محطة الطالبية تؤثر على حركة السيارات وتسبب تباطؤ شديد.",
                "cat": HazardCategory.POTHOLE.value,
                "sev": ReportSeverity.HIGH.value,
                "status": ReportStatus.PENDING_REVIEW.value,
                "lat": 29.9873,
                "lng": 31.1454,
                "addr": "El Haram Street near El Talbeya station, Giza",
                "area": "Giza - El Haram",
            },
            {
                "ref": "TR-000102",
                "title": "رصيف متضرر ومكسور أمام مدرسة في المعادي",
                "desc": "بلاط الرصيف مكسور وغير مستوٍ مما يصعب حركة المشاة وكبار السن.",
                "cat": HazardCategory.DAMAGED_SIDEWALK.value,
                "sev": ReportSeverity.MEDIUM.value,
                "status": ReportStatus.VERIFIED.value,
                "lat": 29.9605,
                "lng": 31.2572,
                "addr": "Street 9, Maadi, Cairo",
                "area": "Cairo - Maadi",
            },
            {
                "ref": "TR-000103",
                "title": "عمود إنارة معطل في شارع الدقي",
                "desc": "ثلاثة أعمدة إنارة لا تعمل ليلاً مما يجعل الطريق مظلماً وخطراً للمشاة.",
                "cat": HazardCategory.BROKEN_STREETLIGHT.value,
                "sev": ReportSeverity.MEDIUM.value,
                "status": ReportStatus.ASSIGNED.value,
                "lat": 30.0384,
                "lng": 31.2118,
                "addr": "El Dokki Street, Giza",
                "area": "Giza - Dokki",
                "assignee": reviewer.id,
            },
            {
                "ref": "TR-000104",
                "title": "تجمع مياه كبير في مدينة نصر",
                "desc": "طفح مياه يغطي جزءاً من الطريق الرئيسي قرب تقاطع مكرم عبيد ويعيق المرور.",
                "cat": HazardCategory.FLOODING_OR_WATER_ACCUMULATION.value,
                "sev": ReportSeverity.HIGH.value,
                "status": ReportStatus.IN_PROGRESS.value,
                "lat": 30.0512,
                "lng": 31.3358,
                "addr": "Makram Ebeid St, Nasr City, Cairo",
                "area": "Cairo - Nasr City",
                "assignee": reviewer.id,
            },
            {
                "ref": "TR-000105",
                "title": "كابل كهرباء مكشوف بجوار الرصيف",
                "desc": "كابل كهرباء ظاهر ومكشوف على الأرض بجوار عمود في المهندسين — يحتاج مراجعة عاجلة.",
                "cat": HazardCategory.EXPOSED_CABLE_OR_UTILITY.value,
                "sev": ReportSeverity.CRITICAL.value,
                "status": ReportStatus.PENDING_REVIEW.value,
                "lat": 30.0561,
                "lng": 31.2005,
                "addr": "Gameat El Dewal St, Mohandessin, Giza",
                "area": "Giza - Mohandessin",
            },
            {
                "ref": "TR-000106",
                "title": "لافتة مرورية مائلة وتالفة بالزمالك",
                "desc": "لافتة تحديد السرعة مائلة ولا تظهر بوضوح للسائقين.",
                "cat": HazardCategory.DAMAGED_TRAFFIC_SIGN.value,
                "sev": ReportSeverity.LOW.value,
                "status": ReportStatus.RESOLVED.value,
                "lat": 30.0621,
                "lng": 31.2194,
                "addr": "26th of July St, Zamalek, Cairo",
                "area": "Cairo - Zamalek",
                "assignee": reviewer.id,
            },
        ]
        for item in sample_reports:
            rep = Report(
                public_reference=item["ref"],
                user_id=citizen.id,
                assignee_id=item.get("assignee"),
                title=item["title"],
                description=item["desc"],
                hazard_type=item["cat"],
                severity=item["sev"],
                suggested_severity=item["sev"],
                status=item["status"],
                area=item["area"],
                embedding_json=json.dumps(compute_embedding(f"{item['title']} {item['desc']} {item['addr']}")),
            )
            db.add(rep)
            db.flush()
            db.add(
                Location(
                    report_id=rep.id,
                    latitude=item["lat"],
                    longitude=item["lng"],
                    address=item["addr"],
                    area=item["area"],
                )
            )
            db.add(
                ReportEvent(
                    report_id=rep.id,
                    old_status=None,
                    new_status=ReportStatus.SUBMITTED.value,
                    changed_by=citizen.id,
                    note="Initial report submitted (seeded demo record)",
                )
            )
            db.add(
                ReportEvent(
                    report_id=rep.id,
                    old_status=ReportStatus.SUBMITTED.value,
                    new_status=ReportStatus.PENDING_REVIEW.value,
                    changed_by=citizen.id,
                    note="Queued for review",
                )
            )
            if item["status"] != ReportStatus.PENDING_REVIEW.value:
                db.add(
                    ReportEvent(
                        report_id=rep.id,
                        old_status=ReportStatus.PENDING_REVIEW.value,
                        new_status=item["status"],
                        changed_by=reviewer.id,
                        note=f"Seeded demo transition to {item['status']}",
                    )
                )
            if item["ref"] == "TR-000101":
                db.add(
                    ReportComment(
                        report_id=rep.id,
                        user_id=citizen.id,
                        comment="الحفرة قريبة من ممر المشاة أمام المحطة مباشرة.",
                    )
                )

    db.commit()
    logger.info("Database seed completed successfully.")
