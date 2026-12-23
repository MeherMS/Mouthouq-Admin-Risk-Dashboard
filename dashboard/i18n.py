"""Language support for the admin dashboard (English and Arabic).

Only display text is translated. API values (band keys such as "low",
account statuses, category and city values, filter values) stay in English,
because the API and database use them. Pages translate them for display
with t().

Usage:
    from i18n import t, factor_label, render_language_selector, apply_language_style
"""

import streamlit as st

LANGUAGES = {"en": "English", "ar": "العربية"}
DEFAULT_LANGUAGE = "en"
_STATE_KEY = "dashboard_language"
_WIDGET_KEY = "language_selector"


def get_language() -> str:
    lang = st.session_state.get(_STATE_KEY, DEFAULT_LANGUAGE)
    return lang if lang in LANGUAGES else DEFAULT_LANGUAGE


def _on_language_change() -> None:
    """Copy the selector's value into the language setting that persists across pages."""
    st.session_state[_STATE_KEY] = st.session_state[_WIDGET_KEY]


def render_language_selector() -> None:
    """Sidebar language switch. The choice is kept in session state across pages."""
    options = list(LANGUAGES)
    st.sidebar.selectbox(
        "Language / اللغة",
        options=options,
        index=options.index(get_language()),
        format_func=lambda code: LANGUAGES[code],
        key=_WIDGET_KEY,
        on_change=_on_language_change,
    )

def t(key: str, **kwargs) -> str:
    """Return the display text for a key in the current language.

    Falls back to English if the Arabic text is missing, and to the key
    itself if the key does not exist, so gaps are visible on screen.
    """
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(get_language()) or entry["en"]
    return text.format(**kwargs) if kwargs else text

def t_optional(key: str, fallback: str) -> str:
    """Translate a key if it exists, otherwise return the fallback text.

    Used for database values that may not be listed yet, so an unknown
    value shows its English name instead of a raw key.
    """
    if key not in STRINGS:
        return fallback
    return t(key)

    
def factor_label(name: str) -> str:
    """Plain-language label for a model feature name."""
    key = f"factor.{name}"
    return t(key) if key in STRINGS else name




_ARABIC_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Arabic:wght@400;600;700;800&display=swap');

.stApp, [data-testid="stSidebar"] { direction: rtl; }

.stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp li, .stApp button, .stApp input, .stApp textarea,
.stApp [data-testid="stMetricLabel"] {
    font-family: 'Noto Sans Arabic', 'Inter', system-ui, sans-serif;
}

/* Numbers, metric values, and code stay left-to-right */
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"],
.stApp code,
[data-testid="stCodeBlock"] { direction: ltr; }

/* Move accent borders to the leading edge in right-to-left layout */
[data-testid="stSidebar"] {
    border-right: none !important;
    border-left: 1px solid var(--border) !important;
}
.notice {
    border-left: none;
    border-right: 3px solid var(--medium);
}

/* Headers and section titles align to the reading start */
.app-header, .section-title, .score-card, .notice { text-align: right; }
.app-header .eyebrow { direction: ltr; text-align: left; }
</style>
"""

def apply_language_style() -> None:
    """Right-to-left layout and Arabic font. Emits nothing in English."""
    if get_language() == "ar":
        st.markdown(_ARABIC_CSS, unsafe_allow_html=True)


def _pair(en: str, ar: str) -> dict:
    return {"en": en, "ar": ar}


STRINGS = {
    # App and pages
    "app.title": _pair("Admin Risk Dashboard", "لوحة مخاطر المسؤول"),
    "page.overview": _pair("Overview", "نظرة عامة"),
    "page.customers": _pair("Customers", "العملاء"),
    "page.stores": _pair("Stores", "المتاجر"),
    "page.action_log": _pair("Action log", "سجل الإجراءات"),

    # Shared
    "common.placeholder": _pair(
        "<strong>Placeholder scores.</strong> These values are random, not model output.",
        "<strong>درجات تجريبية.</strong> هذه القيم عشوائية وليست ناتجة عن النموذج.",
    ),
    "common.model_line": _pair(
        "Model {version}  ·  computed {date}",
        "النموذج {version}  ·  تم الحساب {date}",
    ),
    "common.raw_data": _pair("Raw explanation data", "بيانات التفسير الخام"),
    "common.any": _pair("Any", "الكل"),
    "entity.customer": _pair("Customer", "عميل"),
    "entity.store": _pair("Store", "متجر"),

    # Column headers
    "col.type": _pair("Type", "النوع"),
    "col.id": _pair("ID", "المعرف"),
    "col.name": _pair("Name", "الاسم"),
    "col.phone": _pair("Phone", "الهاتف"),
    "col.email": _pair("Email", "البريد الإلكتروني"),
    "col.status": _pair("Status", "الحالة"),
    "col.created": _pair("Created", "تاريخ الإنشاء"),
    "col.model": _pair("Model", "النموذج"),
    "col.fraud_score": _pair("Fraud score", "درجة الاحتيال"),
    "col.default_score": _pair("Default score", "درجة التخلف عن السداد"),
    "col.default_percentile": _pair("Default percentile", "النسبة المئوية للتخلف عن السداد"),
    "col.fraud_band": _pair("Fraud band", "فئة الاحتيال"),
    "col.default_band": _pair("Default band", "فئة التخلف عن السداد"),
    "col.category": _pair("Category", "التصنيف"),
    "col.city": _pair("City", "المدينة"),
    "col.reg_no": _pair("Registration no.", "رقم السجل التجاري"),
    "col.deal_id": _pair("Deal ID", "رقم الصفقة"),
    "col.customer_id": _pair("Customer ID", "رقم العميل"),
    "col.store": _pair("Store", "المتجر"),
    "col.amount": _pair("Amount", "المبلغ"),
    "col.closed": _pair("Closed", "تاريخ الإغلاق"),

    # Bands and account statuses (display only; keys stay English)
    "band.low": _pair("Low", "منخفض"),
    "band.medium": _pair("Medium", "متوسط"),
    "band.high": _pair("High", "مرتفع"),
    "band.unscored": _pair("Unscored", "غير مقيّم"),
    "status.active": _pair("Active", "نشط"),
    "status.pending": _pair("Pending", "قيد الانتظار"),
    "status.frozen": _pair("Frozen", "مجمّد"),
    "status.rejected": _pair("Rejected", "مرفوض"),

    # Risk names
    "risk.fraud": _pair("Fraud risk", "مخاطر الاحتيال"),
    "risk.default": _pair("Default risk", "مخاطر التخلف عن السداد"),

    # Categories and cities (display only)
    "category.automotive": _pair("Automotive", "سيارات"),
    "category.education": _pair("Education", "تعليم"),
    "category.electronics": _pair("Electronics", "إلكترونيات"),
    "category.fashion": _pair("Fashion", "أزياء"),
    "category.furniture": _pair("Furniture", "أثاث"),
    "category.healthcare": _pair("Healthcare", "رعاية صحية"),
    "category.travel": _pair("Travel", "سفر"),
    "city.Dammam": _pair("Dammam", "الدمام"),
    "city.Jeddah": _pair("Jeddah", "جدة"),
    "city.Khobar": _pair("Khobar", "الخبر"),
    "city.Madinah": _pair("Madinah", "المدينة المنورة"),
    "city.Makkah": _pair("Makkah", "مكة المكرمة"),
    "city.Riyadh": _pair("Riyadh", "الرياض"),

    # Filters and sorting
    "filter.account_status": _pair("Account status", "حالة الحساب"),
    "filter.fraud_band": _pair("Fraud band", "فئة الاحتيال"),
    "filter.default_band": _pair("Default band", "فئة التخلف عن السداد"),
    "filter.category": _pair("Category", "التصنيف"),
    "filter.city": _pair("City", "المدينة"),
    "filter.sort_by": _pair("Sort by", "ترتيب حسب"),
    "filter.order": _pair("Order", "الاتجاه"),
    "order.asc": _pair("Ascending", "تصاعدي"),
    "order.desc": _pair("Descending", "تنازلي"),
    "sort.customer_id": _pair("Customer ID", "رقم العميل"),
    "sort.store_id": _pair("Store ID", "رقم المتجر"),
    "sort.name": _pair("Name", "الاسم"),
    "sort.created": _pair("Created", "تاريخ الإنشاء"),
    "sort.fraud_score": _pair("Fraud score", "درجة الاحتيال"),
    "sort.default_score": _pair("Default score", "درجة التخلف عن السداد"),

    # Pagination
    "pager.previous": _pair("Previous", "السابق"),
    "pager.next": _pair("Next", "التالي"),
    "pager.showing": _pair("Showing {start}–{end} of {total}", "عرض {start}–{end} من أصل {total}"),

    # Overview
    "overview.subtitle": _pair(
        "Risk counts, trend, and the riskiest entities. Read-only.",
        "أعداد المخاطر والاتجاهات والكيانات الأعلى خطورة. للعرض فقط.",
    ),
    "overview.notice_stores": _pair(
        "<strong>Stores are unscored.</strong> Store risk scores are not built yet. "
        "Default scores are percentile ranks among customers.",
        "<strong>المتاجر غير مقيّمة.</strong> لم يتم بناء درجات مخاطر المتاجر بعد. "
        "درجات التخلف عن السداد هي ترتيب مئوي بين العملاء.",
    ),
    "overview.no_scores": _pair(
        "<strong>No scores yet.</strong> Run the scoring job or the placeholder seed.",
        "<strong>لا توجد درجات بعد.</strong> شغّل مهمة التقييم أو بذور الدرجات التجريبية.",
    ),
    "kpi.total": _pair("Total", "الإجمالي"),
    "kpi.high_fraud": _pair("High fraud risk", "مخاطر احتيال مرتفعة"),
    "kpi.high_default": _pair("High default risk", "مخاطر تخلف مرتفعة"),
    "overview.distribution": _pair("Risk band distribution", "توزيع فئات المخاطر"),
    "chart.count": _pair("Count", "العدد"),
    "overview.no_scored": _pair("No scored entities yet.", "لا توجد كيانات مقيّمة بعد."),
    "overview.top_fraud": _pair("Top {n} by fraud score", "أعلى {n} حسب درجة الاحتيال"),
    "overview.top_fraud_caption": _pair(
        "Fraud scores are absolute (0 to 100). This list is ranked on fraud score only.",
        "درجات الاحتيال مطلقة (من 0 إلى 100). تُرتَّب هذه القائمة حسب درجة الاحتيال فقط.",
    ),
    "overview.top_default": _pair(
        "Top {n} by default percentile",
        "أعلى {n} حسب النسبة المئوية للتخلف عن السداد",
    ),
    "overview.top_default_caption": _pair(
        "Percentile rank among scored customers. This list is ranked on default only.",
        "ترتيب مئوي بين العملاء المقيّمين. تُرتَّب هذه القائمة حسب التخلف عن السداد فقط.",
    ),

    # Customers page
    "customers.subtitle": _pair(
        "Search and filter customers, then select a row to open the profile.",
        "ابحث في العملاء وصفِّ النتائج، ثم اختر صفاً لفتح الملف الشخصي.",
    ),
    "customers.search": _pair("Search name, phone or email", "ابحث بالاسم أو الهاتف أو البريد الإلكتروني"),
    "customers.no_match": _pair("No customers match these filters.", "لا يوجد عملاء يطابقون هذه الفلاتر."),
    "customers.select": _pair(
        "Select a row in the table to view the customer profile.",
        "اختر صفاً في الجدول لعرض الملف الشخصي للعميل.",
    ),
    "customers.no_score": _pair(
        "<strong>No risk score</strong> is available for this customer yet.",
        "<strong>لا تتوفر درجة مخاطر</strong> لهذا العميل بعد.",
    ),
    "customers.profile_caption": _pair(
        "ID {id}  ·  {phone}  ·  {email}  ·  Status {status}  ·  Created {date}",
        "المعرف {id}  ·  {phone}  ·  {email}  ·  الحالة {status}  ·  تاريخ الإنشاء {date}",
    ),
    "customers.no_deals": _pair("No deals for this customer.", "لا توجد صفقات لهذا العميل."),

    # Stores page
    "stores.subtitle": _pair(
        "Search and filter stores, then select a row to open the profile.",
        "ابحث في المتاجر وصفِّ النتائج، ثم اختر صفاً لفتح الملف الشخصي.",
    ),
    "stores.search": _pair("Search name or registration number", "ابحث بالاسم أو رقم السجل"),
    "stores.no_match": _pair("No stores match these filters.", "لا توجد متاجر تطابق هذه الفلاتر."),
    "stores.select": _pair(
        "Select a row in the table to view the store profile.",
        "اختر صفاً في الجدول لعرض الملف الشخصي للمتجر.",
    ),
    "stores.notice": _pair(
        "<strong>Stores are unscored.</strong> Store risk scores are not built yet, "
        "so every store shows as Unscored until the store model is added.",
        "<strong>المتاجر غير مقيّمة.</strong> لم يتم بناء نموذج مخاطر المتاجر بعد، "
        "لذا تظهر كل المتاجر كغير مقيّمة حتى يُضاف نموذج المتاجر.",
    ),
    "stores.unscored_profile": _pair(
        "<strong>Unscored.</strong> Store risk scoring is not built yet. This store has no risk score.",
        "<strong>غير مقيّم.</strong> لم يتم بناء تقييم مخاطر المتاجر بعد. لا توجد درجة مخاطر لهذا المتجر.",
    ),
    "stores.profile_caption": _pair(
        "ID {id}  ·  Registration {reg}  ·  {category}  ·  {city}  ·  Status {status}  ·  Created {date}",
        "المعرف {id}  ·  رقم السجل {reg}  ·  {category}  ·  {city}  ·  الحالة {status}  ·  تاريخ الإنشاء {date}",
    ),
    "stores.no_deals": _pair("No deals for this store.", "لا توجد صفقات لهذا المتجر."),
    "stores.stats_caption": _pair(
        "Refund rate = refunded deals / {count} deals with a payment record. "
        "Delivery failures are not shown yet, because the API does not return shipment data for stores.",
        "نسبة الاسترداد = الصفقات المستردة / {count} صفقة لها سجل دفع. "
        "لا تُعرض حالات فشل التسليم بعد، لأن الواجهة البرمجية لا تعيد بيانات الشحن للمتاجر.",
    ),
    "stores.approved": _pair("Store approved.", "تمت الموافقة على المتجر."),
    "stores.rejected": _pair("Store rejected.", "تم رفض المتجر."),
    "stores.flagged": _pair("Flagged for review.", "تم تعليم المتجر للمراجعة."),
    "action.approve_store": _pair("Approve store", "الموافقة على المتجر"),
    "action.reject_store": _pair("Reject store", "رفض المتجر"),
    "action.flag_review": _pair("Flag for review", "تعليم للمراجعة"),

    # Score cards and factors
    "score.fraud_note": _pair(
        "Absolute score from 0 to 100. Medium from 40, high from 70.",
        "درجة مطلقة من 0 إلى 100. متوسطة من 40، ومرتفعة من 70.",
    ),
    "score.fraud_rules_customer": _pair(
        "Rules: shared phone numbers and repeated cancellations.",
        "القواعد: أرقام هواتف مشتركة وإلغاءات متكررة.",
    ),
    "score.default_note": _pair(
        "Percentile among scored entities. High is the top 1%, medium the next 9%, low the rest.",
        "نسبة مئوية بين الكيانات المقيّمة. المرتفعة هي أعلى 1%، والمتوسطة التالية 9%، والباقي منخفض.",
    ),
    "factors.none_yet": _pair(
        "No explanations yet. The scoring job fills these in.",
        "لا توجد تفسيرات بعد. تملأها مهمة التقييم.",
    ),
    "factors.default_title": _pair("Default risk drivers", "عوامل مخاطر التخلف عن السداد"),
    "factors.default_none": _pair("No default factors above zero.", "لا توجد عوامل تخلف عن السداد أعلى من الصفر."),
    "factors.axis": _pair(
        "Log-odds contribution (higher means more risk)",
        "مساهمة لوغاريتم الاحتمالات (القيمة الأعلى تعني خطراً أكبر)",
    ),
    "factors.fraud_title": _pair("Fraud rules triggered", "قواعد الاحتيال المفعّلة"),
    "factors.fraud_none": _pair("No fraud rules triggered.", "لم تُفعَّل أي قواعد احتيال."),
    "factors.points": _pair("{points} pts", "{points} نقطة"),

    # Profile sections
    "section.find_customers": _pair("Find customers", "البحث عن عملاء"),
    "section.find_stores": _pair("Find stores", "البحث عن متاجر"),
    "section.risk_scores": _pair("Risk scores", "درجات المخاطر"),
    "section.why_score": _pair("Why this score", "لماذا هذه الدرجة"),
    "section.score_history": _pair("Score history", "سجل الدرجات"),
    "section.shipments": _pair("Shipments", "الشحنات"),
    "section.recent_deals": _pair("Recent deals", "أحدث الصفقات"),
    "section.transactions": _pair("Transactions", "المعاملات"),
    "section.admin_actions": _pair("Admin actions", "إجراءات المسؤول"),
    "section.history": _pair("History", "السجل"),
    "section.deal_stats": _pair("Deal statistics", "إحصاءات الصفقات"),

    # Store deal statistics
    "stats.total_deals": _pair("Total deals", "إجمالي الصفقات"),
    "stats.disputed": _pair("Disputed deals", "الصفقات المتنازع عليها"),
    "stats.dispute_rate": _pair("Dispute rate", "نسبة النزاع"),
    "stats.refunded": _pair("Refunded deals", "الصفقات المستردة"),
    "stats.refund_rate": _pair("Refund rate", "نسبة الاسترداد"),

    # Model factor names (from the API, used in charts)
    "factor.events_90d": _pair(
        "Payment activity in last 90 days (includes installment plans)",
        "نشاط الدفع خلال آخر 90 يوماً (يشمل خطط التقسيط)",
    ),
    "factor.missed_share_90d": _pair(
        "Share of missed payments in last 90 days",
        "نسبة الدفعات الفائتة خلال آخر 90 يوماً",
    ),
    "factor.trouble_share_90d": _pair(
        "Share of late, partial, or missed payments in last 90 days",
        "نسبة الدفعات المتأخرة أو الجزئية أو الفائتة خلال آخر 90 يوماً",
    ),
    "factor.late_share_90d": _pair(
        "Share of late payments in last 90 days",
        "نسبة الدفعات المتأخرة خلال آخر 90 يوماً",
    ),
    "factor.trouble_trend": _pair(
        "Change in late or missed payments versus prior 90 days",
        "التغير في الدفعات المتأخرة أو الفائتة مقارنة بالـ 90 يوماً السابقة",
    ),
    "factor.mean_amount_90d": _pair("Average deal size in last 90 days", "متوسط قيمة الصفقة خلال آخر 90 يوماً"),
    "factor.amount_ratio_recent": _pair(
        "Recent deal size compared with earlier deals",
        "قيمة الصفقات الأخيرة مقارنة بالصفقات السابقة",
    ),
    "factor.deals_30d": _pair("Deals opened in last 30 days", "الصفقات المفتوحة خلال آخر 30 يوماً"),
    "factor.deals_90d": _pair("Deals opened in last 90 days", "الصفقات المفتوحة خلال آخر 90 يوماً"),
    "factor.cancel_rate_90d": _pair(
        "Share of closed deals cancelled in last 90 days",
        "نسبة الصفقات المغلقة الملغاة خلال آخر 90 يوماً",
    ),
    "factor.dispute_rate_90d": _pair(
        "Share of closed deals disputed in last 90 days",
        "نسبة الصفقات المغلقة المتنازع عليها خلال آخر 90 يوماً",
    ),
    "factor.account_age_days": _pair("Account age in days", "عمر الحساب بالأيام"),

        # Sidebar and identity
    "sidebar.acting_as": _pair("Acting as", "التصرف كـ"),
    "sidebar.temp_identity": _pair(
        "Temporary identity. Replaced by real login later.",
        "هوية مؤقتة. سيتم استبدالها بتسجيل دخول حقيقي لاحقاً.",
    ),
    "admin.choice_admin": _pair("Admin (id 1)", "مسؤول (المعرف 1)"),
    "admin.choice_viewer": _pair("Viewer (id 2)", "مشاهد (المعرف 2)"),

    # Feedback and validation
    "feedback.frozen": _pair("Account frozen.", "تم تجميد الحساب."),
    "feedback.unfrozen": _pair("Account unfrozen.", "تم إلغاء تجميد الحساب."),
    "feedback.flagged": _pair("Flagged for review.", "تم تعليم السجل للمراجعة."),
    "feedback.note_saved": _pair("Note saved.", "تم حفظ الملاحظة."),
    "feedback.no_change": _pair(
        "No change: the record is already in that state.",
        "لا يوجد تغيير: السجل في هذه الحالة بالفعل.",
    ),
    "reason.too_short": _pair(
        "The reason must be at least 3 characters.",
        "يجب أن يكون السبب 3 أحرف على الأقل.",
    ),
    "reason.label": _pair(
        "Reason (required, at least 3 characters)",
        "السبب (مطلوب، 3 أحرف على الأقل)",
    ),

    # Action buttons and confirmation
    "action.freeze": _pair("Freeze account", "تجميد الحساب"),
    "action.unfreeze": _pair("Unfreeze account", "إلغاء تجميد الحساب"),
    "action.approve": _pair("Approve", "موافقة"),
    "action.reject": _pair("Reject", "رفض"),
    "action.add_note": _pair("Note", "ملاحظة"),
    "confirm.title": _pair("Confirm: {label}?", "تأكيد: {label}؟"),
    "confirm.reason": _pair("Reason", "السبب"),
    "confirm.recorded": _pair(
        "This is recorded in the action log and the audit trail.",
        "سيتم تسجيل ذلك في سجل الإجراءات وسجل التدقيق.",
    ),
    "confirm.yes": _pair("Yes, confirm", "نعم، تأكيد"),
    "confirm.cancel": _pair("Cancel", "إلغاء"),
    "review.button": _pair("Review: {label}", "مراجعة: {label}"),
    "viewer.actions_caption": _pair(
        "Viewer role cannot change records. Switch to Admin in the sidebar.",
        "دور المشاهد لا يستطيع تغيير السجلات. انتقل إلى دور المسؤول من الشريط الجانبي.",
    ),
    "viewer.notes_caption": _pair(
        "Viewer role cannot add notes. Switch to Admin in the sidebar.",
        "دور المشاهد لا يستطيع إضافة ملاحظات. انتقل إلى دور المسؤول من الشريط الجانبي.",
    ),
    "note.title": _pair("Add a note", "إضافة ملاحظة"),
    "note.label": _pair(
        "Note (at least 3 characters, max {max})",
        "الملاحظة (3 أحرف على الأقل، بحد أقصى {max})",
    ),
    "note.review": _pair("Review note", "مراجعة الملاحظة"),

    # History table
    "history.title": _pair("Action history", "سجل الإجراءات"),
    "history.none": _pair(
        "No actions or notes recorded for this record yet.",
        "لم يتم تسجيل أي إجراءات أو ملاحظات لهذا السجل بعد.",
    ),
    "history.more": _pair(
        "Showing the {shown} most recent of {total}. The full history is in the Action log.",
        "عرض أحدث {shown} من أصل {total}. السجل الكامل موجود في سجل الإجراءات.",
    ),
    "col.when": _pair("When", "التوقيت"),
    "col.action": _pair("Action", "الإجراء"),
    "col.admin_id": _pair("Admin ID", "معرف المسؤول"),
    "col.reason_note": _pair("Reason / note", "السبب / الملاحظة"),
    "col.reason": _pair("Reason", "السبب"),
    "common.of": _pair("of", "من"),

    # Score history chart
    "chart.computed_at": _pair("Computed at", "وقت الحساب"),
    "chart.score": _pair("Score", "الدرجة"),
    "chart.fraud_medium": _pair("Fraud medium ({n})", "احتيال متوسط ({n})"),
    "chart.fraud_high": _pair("Fraud high ({n})", "احتيال مرتفع ({n})"),
    "chart.default_medium": _pair("Default medium (top 10%)", "تخلف متوسط (أعلى 10%)"),
    "chart.default_high": _pair("Default high (top 1%)", "تخلف مرتفع (أعلى 1%)"),
    "score.one_run": _pair(
        "One score run so far, so the chart shows a single point.",
        "يوجد تشغيل واحد للتقييم حتى الآن، لذا يعرض الرسم نقطة واحدة.",
    ),
    "score.placeholder_history": _pair(
        "These historical scores are random placeholders, not model output.",
        "هذه الدرجات التاريخية قيم عشوائية تجريبية، وليست ناتجة عن النموذج.",
    ),

    # Transactions
    "txn.title": _pair("Transactions and payment timeline", "المعاملات والخط الزمني للدفع"),
    "txn.none": _pair(
        "No transactions recorded for this record yet.",
        "لم يتم تسجيل أي معاملات لهذا السجل بعد.",
    ),
    "txn.no_events": _pair(
        "These transactions have no payment events yet.",
        "لا توجد أحداث دفع لهذه المعاملات بعد.",
    ),
    "txn.more": _pair(
        "Showing the {shown} most recent of {total} transactions.",
        "عرض أحدث {shown} معاملة من أصل {total}.",
    ),
    "txn.method": _pair("Method", "طريقة الدفع"),
    "txn.failure": _pair("Failure reason", "سبب الفشل"),
    "txn.event_count": _pair("Payment events", "أحداث الدفع"),
    "txn.transaction_id": _pair("Transaction ID", "رقم المعاملة"),
    "txn.transaction_axis": _pair("Transaction", "المعاملة"),
    "txn.occurred": _pair("Occurred", "وقت الحدوث"),
    "txn.event": _pair("Event", "الحدث"),

    # Shipments
    "ship.title": _pair(
        "Shipment history (observed, not predicted)",
        "سجل الشحنات (ملاحظ، وليس متوقعاً)",
    ),
    "ship.none": _pair(
        "No physical-goods shipments for this customer.",
        "لا توجد شحنات بضائع مادية لهذا العميل.",
    ),
    "ship.shipments": _pair("Shipments", "الشحنات"),
    "ship.first_attempt": _pair("First-attempt success", "نجاح المحاولة الأولى"),
    "ship.on_time": _pair("Delivered on time", "تم التسليم في الموعد"),
    "ship.store_returned": _pair(
        "Store-marked deliveries returned",
        "التسليمات المعلَّمة من المتجر والمرتجعة",
    ),
    "ship.median": _pair(
        "Median delivery {delivery} days; median promised {promised} days.",
        "متوسط التسليم {delivery} أيام؛ متوسط الموعد المعلن {promised} أيام.",
    ),
    "ship.failed_first": _pair("Failed first attempts", "المحاولات الأولى الفاشلة"),
    "ship.low_sample": _pair(
        "Only {n} ordinary shipments. Rates are not reliable at this size.",
        "عدد الشحنات العادية {n} فقط. النسب غير موثوقة بهذا الحجم.",
    ),
    "ship.caption": _pair(
        "Counts from past shipments. Store-marked deliveries are shown separately "
        "because they can be a store-side problem.",
        "أعداد من الشحنات السابقة. تُعرض التسليمات المعلَّمة من المتجر بشكل منفصل "
        "لأنها قد تكون مشكلة من جهة المتجر.",
    ),
    "shipfail.address_not_found": _pair("Address not found", "العنوان غير موجود"),
    "shipfail.recipient_unavailable": _pair("Recipient unavailable", "المستلم غير متاح"),
    "shipfail.refused_by_customer": _pair("Refused by customer", "رفضه العميل"),

        # Backend wait message
    "backend.wait": _pair(
        "Please wait a moment. We're on a free hosting plan, so the backend "
        "may take up to a minute to wake up. ({elapsed}s)",
        "يرجى الانتظار لحظة. نحن على خطة استضافة مجانية، لذا قد يستغرق الخادم "
        "حتى دقيقة للاستيقاظ. ({elapsed} ث)",
    ),
    "backend.not_responding": _pair(
        "The backend is not responding yet. Please wait a minute and refresh the page.",
        "الخادم لا يستجيب بعد. يرجى الانتظار دقيقة ثم تحديث الصفحة.",
    ),

    # Transaction methods
    "txn.method.card": _pair("Card", "بطاقة"),
    "txn.method.bank_transfer": _pair("Bank transfer", "تحويل بنكي"),
    "txn.method.installment": _pair("Installment", "تقسيط"),

    # Transaction statuses (confirm the full list against the database)
    "txn.status.pending": _pair("Pending", "قيد الانتظار"),
    "txn.status.succeeded": _pair("Succeeded", "ناجحة"),
    "txn.status.failed": _pair("Failed", "فاشلة"),
    "txn.status.declined": _pair("Declined", "مرفوضة"),
    "txn.status.refunded": _pair("Refunded", "مستردة"),
    "txn.status.cancelled": _pair("Cancelled", "ملغاة"),

    # Payment event types
    "event.on_time": _pair("On time", "في الموعد"),
    "event.late": _pair("Late", "متأخر"),
    "event.missed": _pair("Missed", "فائت"),
    "event.partial": _pair("Partial", "جزئي"),
    "event.chargeback": _pair("Chargeback", "استرداد بنكي"),
    "event.refund": _pair("Refund", "استرداد"),

    # Transaction failure reasons (confirm the full list against the database)
    "txn.failure.insufficient_funds": _pair("Insufficient funds", "رصيد غير كافٍ"),
    "txn.failure.card_declined": _pair("Card declined", "رفض البطاقة"),
    "txn.failure.expired_card": _pair("Expired card", "بطاقة منتهية الصلاحية"),
    "txn.failure.network_error": _pair("Network error", "خطأ في الشبكة"),
    "txn.failure.fraud_check": _pair("Blocked by fraud check", "محظور بفحص الاحتيال"),

        # Action log page
    "log.subtitle": _pair(
        "Every admin action and note, newest first. Read-only.",
        "كل إجراء وملاحظة للمسؤول، من الأحدث إلى الأقدم. للعرض فقط.",
    ),
    "log.entity_filter": _pair("Entity type", "نوع الكيان"),
    "log.admin_filter": _pair("Admin", "المسؤول"),
    "log.entity_id": _pair("Entity ID (0 = any)", "معرف الكيان (0 = الكل)"),
    "log.none": _pair(
        "No actions match these filters.",
        "لا توجد إجراءات تطابق هذه الفلاتر.",
    ),
    "col.log_id": _pair("Log ID", "رقم السجل"),
    "col.entity": _pair("Entity", "الكيان"),
    "col.entity_id": _pair("Entity ID", "معرف الكيان"),
    "pager.no_results": _pair("No results", "لا توجد نتائج"),

        # Warnings page
    "page.warnings": _pair("Warnings", "الإنذارات"),
    "warn.subtitle": _pair(
        "Warnings issued by the rules detector, with the outcome observed afterwards. Read-only.",
        "الإنذارات الصادرة عن محرك القواعد، مع النتيجة المرصودة بعد ذلك. للعرض فقط.",
    ),
    "warn.synthetic_notice": _pair(
        "<strong>Synthetic data.</strong> Every outcome comes from the simulator's rules. "
        "These results are pipeline tests, not evidence of performance on real deals.",
        "<strong>بيانات تركيبية.</strong> كل النتائج مستمدة من قواعد المحاكاة. "
        "هذه النتائج اختبارات للمسار، وليست دليلاً على الأداء مع صفقات حقيقية.",
    ),
    "section.summary_by_type": _pair("Summary by warning type", "ملخص حسب نوع الإنذار"),
    "section.warning_list": _pair("Warning list", "قائمة الإنذارات"),
    "section.warning_detail": _pair("Warning detail", "تفاصيل الإنذار"),
    "warn.summary_caption_1": _pair(
        "Precision is the share of fires whose outcome was a problem. Median lead is measured "
        "from the fire time to the problem time, for warnings that fired first.",
        "الدقة هي نسبة الإطلاقات التي كانت نتيجتها مشكلة فعلية. يُقاس متوسط الإنذار المسبق "
        "من وقت الإطلاق إلى وقت المشكلة، للإنذارات التي أُطلقت أولاً.",
    ),
    "warn.summary_caption_2": _pair(
        "Store rules fire at a fixed offset from a trigger, so their lead time mostly shows that "
        "offset. It is not evidence that the rule works. Proxy outcomes (refund, cancellation, "
        "fraud) are indicative only. Actor response is not measured for any warning.",
        "قواعد المتاجر تُطلق عند إزاحة ثابتة من حدث محفّز، لذا يعكس وقت الإنذار المسبق هذه الإزاحة "
        "في الغالب، وليس دليلاً على نجاح القاعدة. النتائج البديلة (الاسترداد، الإلغاء، الاحتيال) "
        "إرشادية فقط. لم يُقَس رد فعل الجهة على أي إنذار.",
    ),
    "warn.filter_type": _pair("Warning type", "نوع الإنذار"),
    "warn.filter_problem": _pair("Problem observed", "تمت ملاحظة مشكلة"),
    "warn.option_problem": _pair("Problem observed", "تمت ملاحظة مشكلة"),
    "warn.option_no_problem": _pair("No problem observed", "لم تُلاحظ مشكلة"),
    "warn.none": _pair(
        "No warnings match these filters.",
        "لا توجد إنذارات تطابق هذه الفلاتر.",
    ),
    "warn.select_filter": _pair(
        "Select a filter that returns warnings to see details.",
        "اختر فلتراً يعرض إنذارات لرؤية التفاصيل.",
    ),
    "warn.choose": _pair("Choose a warning from this page", "اختر إنذاراً من هذه الصفحة"),
    "warn.option_label": _pair("#{id} · {label} · deal {deal}", "#{id} · {label} · الصفقة {deal}"),
    "warn.deal_caption": _pair(
        "Created {created}. Promised {promised}. Closed {closed}.",
        "أُنشئت في {created}. الموعد المعلن {promised}. أُغلقت في {closed}.",
    ),

    # Warning types (label and "fires when" text)
    "warn.type.store_not_accepting": _pair("Store not accepting", "المتجر لا يقبل الطلب"),
    "warn.type.packing_delay": _pair("Packing delay", "تأخر التغليف"),
    "warn.type.dispatch_delay": _pair("Dispatch delay", "تأخر الشحن"),
    "warn.type.delivery_delay": _pair("Delivery delay", "تأخر التسليم"),
    "warn.type.delivery_stuck": _pair("Delivery stuck", "الشحنة متوقفة"),
    "warn.type.rto_risk": _pair("Return risk", "خطر الإرجاع"),
    "warn.type.refund_anomaly": _pair("Refund anomaly", "شذوذ في الاسترداد"),
    "warn.type.cancellation_abuse": _pair("Cancellation abuse", "إساءة استخدام الإلغاء"),
    "warn.type.fraud_signal": _pair("Fraud signal", "إشارة احتيال"),

    "warn.timing.store_not_accepting": _pair(
        "Fires 2 store hours after the order, if the store has not accepted.",
        "يُطلق بعد ساعتين عمل من الطلب، إذا لم يقبل المتجر الطلب.",
    ),
    "warn.timing.packing_delay": _pair(
        "Fires 3 store hours after acceptance, if packing has not started.",
        "يُطلق بعد 3 ساعات عمل من القبول، إذا لم يبدأ التغليف.",
    ),
    "warn.timing.dispatch_delay": _pair(
        "Fires 2 hours before the store's dispatch cutoff, if packed but not dispatched.",
        "يُطلق قبل ساعتين من موعد قطع الشحن للمتجر، إذا تم التغليف ولم يُشحن الطلب.",
    ),
    "warn.timing.delivery_delay": _pair(
        "Fires when the carrier's ETA is later than the promised date.",
        "يُطلق عندما يكون الموعد المتوقع من شركة الشحن بعد الموعد المعلن.",
    ),
    "warn.timing.delivery_stuck": _pair(
        "Fires after 12 carrier business hours with no movement.",
        "يُطلق بعد 12 ساعة عمل لشركة الشحن دون أي حركة.",
    ),
    "warn.timing.rto_risk": _pair(
        "Fires at the first refusal or address failure, or at the second failed attempt.",
        "يُطلق عند أول رفض أو فشل في العنوان، أو عند المحاولة الثانية الفاشلة.",
    ),
    "warn.timing.refund_anomaly": _pair(
        "Fires at a refund request when the customer made an earlier refund request in 90 days.",
        "يُطلق عند طلب استرداد إذا قدّم العميل طلب استرداد سابقاً خلال 90 يوماً.",
    ),
    "warn.timing.cancellation_abuse": _pair(
        "Fires at a cancellation request when the customer cancelled earlier in 30 days.",
        "يُطلق عند طلب إلغاء إذا ألغى العميل طلباً سابقاً خلال 30 يوماً.",
    ),
    "warn.timing.fraud_signal": _pair(
        "Fires at order time when the phone number is shared with an earlier account.",
        "يُطلق عند إنشاء الطلب إذا كان رقم الهاتف مشتركاً مع حساب سابق.",
    ),

    # Table columns
    "col.issued": _pair("Issued", "تاريخ الإصدار"),
    "col.warning": _pair("Warning", "الإنذار"),
    "col.problem_observed": _pair("Problem observed", "تمت ملاحظة مشكلة"),
    "col.problem_at": _pair("Problem at", "وقت المشكلة"),
    "col.lead_h": _pair("Lead (h)", "الإنذار المسبق (ساعات)"),
    "col.measured_against": _pair("Measured against", "يُقاس مقابل"),
    "col.fires": _pair("Fires", "الإطلاقات"),
    "col.problems_observed": _pair("Problems observed", "المشكلات الملاحظة"),
    "col.precision": _pair("Precision", "الدقة"),
    "col.caught_early": _pair("Caught early", "رُصدت مبكراً"),
    "col.median_lead": _pair("Median lead (h)", "متوسط الإنذار المسبق (ساعات)"),
    "col.fires_when": _pair("Fires when", "يُطلق عند"),
    "col.actor_response": _pair("Actor response", "رد فعل الجهة"),
    "col.store_id": _pair("Store ID", "معرف المتجر"),
    "common.yes": _pair("Yes", "نعم"),
    "common.no": _pair("No", "لا"),

    # Detail labels
    "detail.fires": _pair("When it fires", "وقت الإطلاق"),
    "detail.measured_against": _pair("Measured against", "يُقاس مقابل"),
    "detail.reason": _pair("Reason recorded", "السبب المسجل"),
    "detail.problem_time": _pair("Problem time", "وقت المشكلة"),
    "detail.actor_response": _pair("Actor response", "رد فعل الجهة"),
    "detail.recipient": _pair("Recipient", "المستلم"),
    "detail.deal": _pair("Deal", "الصفقة"),

        # Map page
    "page.map": _pair("Map", "الخريطة"),
    "map.caption": _pair(
        "Positions are city centers with a small offset, not home or store addresses. "
        "All data is synthetic.",
        "المواقع هي مراكز المدن مع إزاحة صغيرة، وليست عناوين المنازل أو المتاجر. "
        "كل البيانات تركيبية.",
    ),
    "map.show": _pair("Show", "عرض"),
    "map.color_by": _pair("Color by", "التلوين حسب"),
    "map.show_lines": _pair("Show shipment lines", "إظهار خطوط الشحن"),
    "map.store_unscored": _pair(
        "Store risk scores are not built yet, so all stores show as unscored.",
        "لم يتم بناء درجات مخاطر المتاجر بعد، لذا تظهر كل المتاجر كغير مقيّمة.",
    ),
    "map.placeholder": _pair(
        "These scores are placeholders. They are not model output and carry "
        "no information about real risk.",
        "هذه الدرجات تجريبية. ليست ناتجة عن النموذج ولا تحمل أي معلومات عن مخاطر حقيقية.",
    ),
    "map.legend_customers": _pair("Customers", "العملاء"),
    "map.legend_stores": _pair("Stores", "المتاجر"),
    "map.color_fraud": _pair("Fraud band", "فئة الاحتيال"),
    "map.color_default": _pair("Default band", "فئة التخلف عن السداد"),
    "map.hover_city": _pair("Fraud band: {fraud}<br>Default band: {default}", "فئة الاحتيال: {fraud}<br>فئة التخلف عن السداد: {default}"),
    "map.hover_unscored": _pair("unscored", "غير مقيّم"),
    "map.flow_hover": _pair(
        "{origin} to {destination}: {n} shipments, first-attempt success {rate}",
        "{origin} إلى {destination}: {n} شحنة، نجاح المحاولة الأولى {rate}",
    ),
    "map.same_city_title": _pair("Same-city shipments", "الشحنات داخل المدينة نفسها"),
    "map.same_city_caption": _pair(
        "Shipments whose origin and destination are the same city. These are not drawn as lines.",
        "الشحنات التي يكون فيها الأصل والوجهة في المدينة نفسها. لا تُرسم كخطوط.",
    ),
    "map.same_city_none": _pair("No same-city shipments.", "لا توجد شحنات داخل المدينة نفسها."),
    "map.col_city": _pair("City", "المدينة"),
    "map.col_shipments": _pair("Shipments", "الشحنات"),
    "map.col_delivered": _pair("Delivered", "تم التسليم"),

        # Database guide page
    "page.database": _pair("Database guide", "دليل قاعدة البيانات"),
    "db.subtitle": _pair(
        "A plain-language map of what data we store, how the tables connect, "
        "and what the numbers show. This page is read-only.",
        "خريطة بلغة مبسطة لما نخزنه من بيانات، وكيف ترتبط الجداول ببعضها، وما تعنيه الأرقام. "
        "هذه الصفحة للعرض فقط.",
    ),
    "db.synthetic_info": _pair(
        "All data in this prototype is synthetic (generated for testing). "
        "Fields marked 'Synthetic only' are answer-key fields from the generator. "
        "They are labeled here but never shown with values.",
        "كل البيانات في هذا النموذج الأولي تركيبية (مولّدة للاختبار). "
        "الحقول المعلَّمة 'بيانات تركيبية فقط' هي حقول مفتاح الإجابات من المولّد. "
        "تظهر هنا بالتسمية فقط ولا تظهر قيمها أبداً.",
    ),
    "db.load_error": _pair(
        "Could not load the database overview from the API: {error}",
        "تعذّر تحميل نظرة عامة على قاعدة البيانات من الواجهة البرمجية: {error}",
    ),
    "db.reading": _pair("Reading the database structure...", "جارٍ قراءة بنية قاعدة البيانات..."),
    "db.structure_read": _pair(
        "Structure read at {time} (UTC). Refreshes every 10 minutes.",
        "تمت قراءة البنية في {time} (UTC). يتم التحديث كل 10 دقائق.",
    ),
    "db.metric_tables": _pair("Tables", "الجداول"),
    "db.metric_rows": _pair("Total rows", "إجمالي الصفوف"),
    "db.metric_links": _pair("Links between tables", "الروابط بين الجداول"),
    "db.metric_synthetic": _pair("Synthetic-only fields", "حقول تركيبية فقط"),
    "db.connections_header": _pair("How the tables connect", "كيف ترتبط الجداول"),
    "db.connections_caption": _pair(
        "Each arrow points from the table that holds the link to the table it refers to. "
        "Solid arrows are enforced by the database. Dashed arrows are conventions only: "
        "the database does not check them.",
        "كل سهم يشير من الجدول الذي يحمل الرابط إلى الجدول الذي يشير إليه. "
        "الأسهم المتصلة تفرضها قاعدة البيانات. الأسهم المتقطعة اتفاقيات فقط، "
        "فقاعدة البيانات لا تتحقق منها.",
    ),
    "db.graph_rows": _pair("{count} rows", "{count} صف"),
    "db.tables_header": _pair("The tables", "الجداول"),
    "db.tables_intro": _pair("Open a table to see what each column means.", "افتح جدولاً لمعرفة معنى كل عمود."),
    "db.table_expander": _pair("{title}  ·  {count} rows", "{title}  ·  {count} صف"),
    "db.col_column": _pair("Column", "العمود"),
    "db.col_meaning": _pair("What it means", "المعنى"),
    "db.col_type": _pair("Data type", "نوع البيانات"),
    "db.col_key": _pair("Key role", "دور المفتاح"),
    "db.col_synthetic": _pair("Synthetic only", "تركيبي فقط"),
    "db.synthetic_yes": _pair("Yes (generator only, hidden)", "نعم (للمولّد فقط، مخفي)"),
    "db.key_numbers_header": _pair("Key numbers", "الأرقام الرئيسية"),
    "db.no_headline": _pair("No headline numbers available.", "لا توجد أرقام رئيسية متاحة."),
    "db.patterns_header": _pair("Patterns in the data", "الأنماط في البيانات"),
    "db.patterns_intro": _pair(
        "Counts by category. These describe what is stored, not whether any "
        "customer or store is risky.",
        "أعداد حسب الفئة. تصف ما هو مخزّن، ولا تدل على ما إذا كان أي عميل أو متجر عالي المخاطر.",
    ),
    "db.no_records": _pair(
        "No records yet for this statistic. The table is empty, so there is nothing to count.",
        "لا توجد سجلات بعد لهذا المؤشر. الجدول فارغ، لذا لا يوجد ما يُحسب.",
    ),
    "db.unexpected_columns": _pair(
        "Unexpected columns from the API: {columns}",
        "أعمدة غير متوقعة من الواجهة البرمجية: {columns}",
    ),
    "db.recs_header": _pair("What we recommend next", "ما نوصي به لاحقاً"),
    "db.rec_1": _pair(
        "**Keep the synthetic-only fields out of real data.** Remove `default_label`, "
        "`synthetic_profile`, and `is_fraud` before any real customer data is loaded.",
        "**أبقِ الحقول التركيبية فقط خارج البيانات الحقيقية.** احذف `default_label` و"
        "`synthetic_profile` و`is_fraud` قبل تحميل أي بيانات حقيقية للعملاء.",
    ),
    "db.rec_2": _pair(
        "**Add a devices table** if device reuse is a real fraud signal. Today, shared "
        "phone numbers stand in for it.",
        "**أضف جدول أجهزة** إذا كان إعادة استخدام الجهاز إشارة احتيال حقيقية. حالياً، "
        "تُستخدم أرقام الهواتف المشتركة بدلاً منه.",
    ),
    "db.rec_3": _pair(
        "**Make the audit log add-only at the database level**, so past records cannot be changed or deleted.",
        "**اجعل سجل التدقيق للإضافة فقط على مستوى قاعدة البيانات**، بحيث لا يمكن تغيير السجلات السابقة أو حذفها.",
    ),
    "db.rec_4": _pair(
        "**Log rejected admin attempts** (403, 404, 409) so the audit trail is complete.",
        "**سجّل محاولات المسؤول المرفوضة** (403، 404، 409) حتى يكون سجل التدقيق كاملاً.",
    ),
    "db.rec_5": _pair(
        "**Decide on the unused predictions table.** Either remove it or document why it exists.",
        "**قرر بشأن جدول التنبؤات غير المستخدم.** إما أن تحذفه أو توثّق سبب وجوده.",
    ),
    "db.rec_6": _pair(
        "**Show when scores were last computed** on this page once the scoring job runs on a schedule.",
        "**اعرض وقت آخر حساب للدرجات** في هذه الصفحة بعد أن تعمل مهمة التقييم وفق جدول زمني.",
    ),
    "db.rec_7": _pair(
        "**Assign one owner** who updates the descriptions here whenever the database changes.",
        "**عيّن مسؤولاً واحداً** يحدّث الأوصاف هنا كلما تغيّرت قاعدة البيانات.",
    ),
    "db.glossary_header": _pair("Words used in this guide", "المصطلحات المستخدمة في هذا الدليل"),
    "db.col_term": _pair("Term", "المصطلح"),
    "db.gloss_customer_term": _pair("Customer", "العميل"),
    "db.gloss_customer_meaning": _pair("A person who buys on credit through the platform.", "شخص يشتري بالتقسيط عبر المنصة."),
    "db.gloss_store_term": _pair("Store", "المتجر"),
    "db.gloss_store_meaning": _pair("A shop or service provider that sells through the platform.", "متجر أو مزوّد خدمة يبيع عبر المنصة."),
    "db.gloss_deal_term": _pair("Deal", "الصفقة"),
    "db.gloss_deal_meaning": _pair("One purchase agreement between a customer and a store.", "اتفاقية شراء واحدة بين عميل ومتجر."),
    "db.gloss_transaction_term": _pair("Transaction", "المعاملة"),
    "db.gloss_transaction_meaning": _pair("A payment attempt for a deal.", "محاولة دفع لصفقة."),
    "db.gloss_payment_event_term": _pair("Payment event", "حدث الدفع"),
    "db.gloss_payment_event_meaning": _pair(
        "What happened to a payment, such as on time, late, or missed.",
        "ما حدث للدفعة، مثل الدفع في الموعد أو المتأخر أو الفائت.",
    ),
    "db.gloss_risk_score_term": _pair("Risk score", "درجة المخاطر"),
    "db.gloss_risk_score_meaning": _pair(
        "A number from 0 to 100 showing how risky a customer or store looks.",
        "رقم من 0 إلى 100 يوضح مدى خطورة العميل أو المتجر.",
    ),
    "db.gloss_fraud_term": _pair("Fraud risk", "مخاطر الاحتيال"),
    "db.gloss_fraud_meaning": _pair(
        "Risk that the customer intends to cheat from the start.",
        "خطر أن يكون العميل ينوي الغش منذ البداية.",
    ),
    "db.gloss_default_term": _pair("Default risk", "مخاطر التخلف عن السداد"),
    "db.gloss_default_meaning": _pair(
        "Risk that the customer wants to pay but cannot.",
        "خطر أن يرغب العميل في السداد لكنه لا يستطيع.",
    ),
    "db.gloss_band_term": _pair("Band", "الفئة"),
    "db.gloss_band_meaning": _pair(
        "A risk group: Low, Medium, or High.",
        "مجموعة مخاطر: منخفض أو متوسط أو مرتفع.",
    ),
    "db.gloss_percentile_term": _pair("Percentile", "النسبة المئوية"),
    "db.gloss_percentile_meaning": _pair(
        "Where a customer ranks among all customers. 99 means higher risk than 99% of customers.",
        "موقع العميل بين جميع العملاء. الرقم 99 يعني خطراً أعلى من 99% من العملاء.",
    ),
    "db.gloss_synthetic_term": _pair("Synthetic data", "البيانات التركيبية"),
    "db.gloss_synthetic_meaning": _pair(
        "Made-up data generated for testing. It does not describe real people.",
        "بيانات مصطنعة تُولَّد للاختبار. لا تصف أشخاصاً حقيقيين.",
    ),

    # Internal validation page
    "page.validation": _pair("Internal: validation", "داخلي: التحقق"),
    "validation.eyebrow": _pair("Internal only", "للاستخدام الداخلي فقط"),
    "validation.subtitle": _pair(
        "Generator scenarios compared with the warnings the detector issued. Internal use only.",
        "سيناريوهات المولّد مقارنةً بالإنذارات التي أصدرها المحرك. للاستخدام الداخلي فقط.",
    ),
    "validation.notice": _pair(
        "<strong>Internal. Synthetic data only.</strong> This page shows the generator's "
        "scenario labels, which are the answer key. Do not present it as evidence of model performance.",
        "<strong>داخلي. بيانات تركيبية فقط.</strong> تعرض هذه الصفحة تسميات سيناريوهات المولّد، "
        "وهي مفتاح الإجابات. لا تقدّمها كدليل على أداء النموذج.",
    ),
    "validation.unmapped": _pair(
        "These scenario names are not in the expected-warning map: {names}. "
        "Check the names in validation_queries.py against the database.",
        "أسماء السيناريوهات التالية غير موجودة في خريطة الإنذارات المتوقعة: {names}. "
        "تحقق من الأسماء في validation_queries.py مقابل قاعدة البيانات.",
    ),
    "validation.scenarios_header": _pair(
        "Scenarios and expected warnings", "السيناريوهات والإنذارات المتوقعة"
    ),
    "validation.none_rule": _pair(
        "None (no rule expected)", "لا يوجد (لا توجد قاعدة متوقعة)"
    ),
    "validation.unmapped_value": _pair("Unmapped", "غير مربوط"),
    "validation.none_value": _pair("None", "لا شيء"),
    "validation.hit_caption": _pair(
        "Expected hit rate: the share of this scenario's deals that received the expected warning "
        "type at any time. Timing is not checked here. Recall of problems that never received a "
        "warning is computed by scripts.phase2_report.",
        "نسبة الإصابة المتوقعة: نسبة صفقات هذا السيناريو التي تلقت نوع الإنذار المتوقع في أي وقت. "
        "لا يتم التحقق من التوقيت هنا. يُحسب استدعاء المشكلات التي لم تتلقَ أي إنذار بواسطة "
        "scripts.phase2_report.",
    ),
    "validation.fp_caption": _pair(
        "Any-warning rate on the happy-path row is the false-positive rate: deals with no problem "
        "that still received a warning.",
        "نسبة أي إنذار في صف المسار السليم هي معدل الإنذارات الخاطئة: صفقات بلا مشكلة "
        "تلقت مع ذلك إنذاراً.",
    ),
    "validation.by_scenario_header": _pair(
        "Deals receiving each warning type, by scenario",
        "الصفقات التي تلقت كل نوع إنذار، حسب السيناريو",
    ),
    "validation.pivot_caption": _pair(
        "Each cell counts distinct deals. A deal can receive more than one warning type, "
        "so the row totals can exceed the scenario's deal count.",
        "كل خلية تحسب صفقات مختلفة. قد تتلقى الصفقة أكثر من نوع إنذار، لذلك قد تتجاوز "
        "مجاميع الصفوف عدد صفقات السيناريو.",
    ),
    "validation.no_warnings": _pair("No warnings found.", "لم يتم العثور على إنذارات."),
    "validation.not_shown_header": _pair(
        "What this page does not show", "ما لا تعرضه هذه الصفحة"
    ),
    "validation.not_shown": _pair(
        "- Actor response. It is not measured for any warning.\n"
        "- Recall of unwarned problems. That is in `scripts.phase2_report`.\n"
        "- Whether the expected-warning map is correct. It is design intent and needs product sign-off.",
        "- رد فعل الجهة. لا يُقاس لأي إنذار.\n"
        "- استدعاء المشكلات غير المسبوقة بإنذار. يوجد في `scripts.phase2_report`.\n"
        "- صحة خريطة الإنذارات المتوقعة. هي نية تصميم وتحتاج إلى موافقة المنتج.",
    ),
    "col.scenario": _pair("Scenario", "السيناريو"),
    "col.mapped": _pair("Mapped", "مربوط"),
    "col.deals": _pair("Deals", "الصفقات"),
    "col.share": _pair("Share", "النسبة"),
    "col.expected_warning": _pair("Expected warning", "الإنذار المتوقع"),
    "col.expected_hit_rate": _pair("Expected hit rate", "نسبة الإصابة المتوقعة"),
    "col.any_warning_rate": _pair("Any-warning rate", "نسبة أي إنذار"),

}