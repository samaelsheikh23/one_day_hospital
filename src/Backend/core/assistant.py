"""Database-backed ChatGPT-style bilingual (Arabic / English) hospital assistant service."""

import datetime as dt
import json
import os
import re
import urllib.error
import urllib.request

from django.utils import timezone

from accounts.models import DoctorProfile, User
from appointments.models import Appointment
from core.services import all_settings
from core.utils import day_bounds, local_today
from schedules.services import generate_slots
from specialties.models import Specialty

AR_WEEKDAYS = {
    0: 'الإثنين', 1: 'الثلاثاء', 2: 'الأربعاء', 3: 'الخميس',
    4: 'الجمعة', 5: 'السبت', 6: 'الأحد',
}
EN_WEEKDAYS = {
    0: 'Mon', 1: 'Tue', 2: 'Wed', 3: 'Thu', 4: 'Fri', 5: 'Sat', 6: 'Sun',
}
EN_WEEKDAYS_FULL = {
    0: 'Monday', 1: 'Tuesday', 2: 'Wednesday', 3: 'Thursday',
    4: 'Friday', 5: 'Saturday', 6: 'Sunday',
}

AR_SPECIALTY_NAMES = {
    'dentistry': 'طب الأسنان',
    'internal medicine': 'الباطنة',
    'orthopedics': 'العظام',
    'pediatrics': 'طب الأطفال',
    'gynecology & obstetrics': 'النساء والتوليد',
    'general surgery': 'الجراحة العامة',
}

AR_SPECIALTY_ALIASES = {
    'dentistry': ['اسنان', 'أسنان', 'الاسنان', 'الأسنان', 'دنت', 'سنان', 'ضرس'],
    'internal medicine': ['باطنة', 'باطنه', 'الباطنة', 'الباطنه', 'داخلي'],
    'orthopedics': ['عظام', 'العظام', 'عضم', 'مفاصل', 'كسور'],
    'pediatrics': ['اطفال', 'أطفال', 'الاطفال', 'الأطفال', 'طفل'],
    'gynecology & obstetrics': ['نساء', 'نسا', 'نسائية', 'توليد', 'ولادة', 'حمل'],
    'general surgery': ['جراحة', 'جراحه', 'الجراحة', 'عمليات'],
}

AR_DOCTOR_ALIASES = {
    'laila': ['ليلى', 'ليلي'],
    'karim': ['كريم'],
    'sara': ['سارة', 'ساره'],
    'ahmed': ['أحمد', 'احمد'],
    'omar': ['عمر'],
    'youssef': ['يوسف'],
    'mona': ['منى', 'مني'],
    'nour': ['نور'],
}

FRANCO_ARABIC_HINTS = (
    'ezay', 'ezayak', 'azay', 'azayak', 'bkam', 'bekam', '3ayez', '3ayza',
    'a7gez', '7agz', 'maw3ed', 'mow3ed', 'takhasos', 'shokran', 'salamo',
    'el7', 'kashf', 'doktor',
)

SYMPTOM_RULES = [
    {
        'specialty': 'dentistry',
        'en': [
            'tooth', 'teeth', 'toothache', 'gum', 'gums', 'molar', 'cavity',
            'braces', 'dental', 'filling', 'root canal', 'jaw pain',
        ],
        'ar': [
            'ضرس', 'ضرسي', 'سنة', 'سنه', 'اسنان', 'أسنان', 'سناني', 'لثة',
            'لثه', 'تسوس', 'حشو', 'عصب', 'تقويم', 'خلع', 'فك',
        ],
        'advice_ar': 'لآلام الأسنان أو اللثة، تجنب الأكل الساخن أو البارد جداً والمضمضة بماء دافئ وملح مفيدة مؤقتاً حتى الكشف.',
        'advice_en': 'For tooth or gum pain, avoid very hot/cold foods and rinse gently with warm salt water until your dental exam.',
    },
    {
        'specialty': 'orthopedics',
        'en': [
            'bone', 'bones', 'joint', 'joints', 'knee', 'back pain', 'spine',
            'shoulder', 'ankle', 'fracture', 'sprain', 'muscle', 'arthritis',
            'neck pain', 'leg pain', 'wrist', 'hip',
        ],
        'ar': [
            'عظام', 'عضم', 'عضمي', 'مفصل', 'مفاصل', 'ركبة', 'ركبتي', 'ظهر',
            'ضهر', 'ضهري', 'كتف', 'رقبة', 'كسر', 'شرخ', 'التواء', 'عضلات',
            'خشونة', 'غضروف', 'رجل', 'رجلي', 'كاحل',
        ],
        'advice_ar': 'لآلام العظام أو المفاصل، يُنصح بالراحة وتجنب المجهود أو حمل أوزان، واستخدام كمادات باردة عند التورم.',
        'advice_en': 'For bone or joint discomfort, rest the affected area, avoid heavy lifting, and apply a cold compress if swollen.',
    },
    {
        'specialty': 'pediatrics',
        'en': [
            'child', 'children', 'kid', 'kids', 'baby', 'infant', 'toddler',
            'pediatric', 'newborn', 'my son', 'my daughter', 'vaccination',
        ],
        'ar': [
            'طفل', 'طفلي', 'طفلة', 'ابني', 'بنتي', 'رضيع', 'مولود', 'أطفال',
            'اطفال', 'تطعيم', 'عيال', 'البيبي',
        ],
        'advice_ar': 'للاطمئنان على صحة طفلك، حافظ على السوائل والراحة وراقب درجة الحرارة بدقة لحين عرض الطفل على طبيب الأطفال.',
        'advice_en': 'Keep your child hydrated and rested, monitor temperature closely, and have a pediatrician evaluate them promptly.',
    },
    {
        'specialty': 'gynecology & obstetrics',
        'en': [
            'pregnant', 'pregnancy', 'maternity', 'gynecology', 'obstetrics',
            'period', 'menstrual', 'prenatal', 'ultrasound', 'ovary', 'pcos',
        ],
        'ar': [
            'حمل', 'حامل', 'ولادة', 'ولاده', 'توليد', 'نساء', 'نسا', 'دورة',
            'الدورة', 'بيريود', 'سونار', 'متابعة حمل', 'تكيس', 'رحم',
        ],
        'advice_ar': 'لمتابعة الحمل أو صحة المرأة، يُفضل المتابعة المنتظمة مع أخصائي النساء والتوليد وإحضار أي تحاليل أو سونار سابق.',
        'advice_en': 'For pregnancy or women\'s health care, bring any prior lab tests or ultrasound scans to your OB/GYN consultation.',
    },
    {
        'specialty': 'general surgery',
        'en': [
            'surgery', 'surgical', 'hernia', 'appendix', 'gallbladder', 'wound',
            'stitches', 'lump', 'cyst', 'hemorrhoid', 'abscess',
        ],
        'ar': [
            'جراحة', 'جراحه', 'عملية', 'عمليات', 'فتق', 'زائدة', 'زايدة',
            'مرارة', 'جرح', 'غرز', 'خياطة', 'ورم', 'كيس دهني', 'بواسير', 'خراج',
        ],
        'advice_ar': 'للاستشارات الجراحية أو الجروح، يُرجى الحفاظ على نظافة المنطقة المصابة وتجنب أي مسكنات دون استشارة الطبيب إذا كان هناك ألم شديد بالبطن.',
        'advice_en': 'For surgical evaluations, keep any wound clean and avoid masking acute abdominal pain before your doctor evaluates you.',
    },
    {
        'specialty': 'internal medicine',
        'en': [
            'stomach', 'fever', 'headache', 'blood pressure', 'hypertension',
            'diabetes', 'sugar', 'cough', 'cold', 'flu', 'chest', 'dizziness',
            'nausea', 'fatigue', 'thyroid', 'liver', 'kidney', 'abdominal',
            'heartburn', 'diarrhea', 'constipation', 'allergy', 'asthma',
            'sore throat', 'pain', 'sick', 'tired',
        ],
        'ar': [
            'صداع', 'مغص', 'بطن', 'بطني', 'معدة', 'معدتي', 'ضغط', 'الضغط',
            'سكر', 'السكر', 'سخونية', 'سخونة', 'حرارة', 'برد', 'انفلونزا',
            'كحة', 'كحه', 'دوخة', 'دوخه', 'غثيان', 'ترجيع', 'قيء', 'تعب',
            'تعبان', 'ارهاق', 'باطنة', 'غدة', 'كبد', 'كلى', 'قولون', 'حموضة',
            'حساسية', 'زور', 'مريض', 'وجع', 'الم', 'ألم',
        ],
        'advice_ar': 'اشرب سوائل دافئة كافية واحصل على راحة، وإذا كان هناك ألم شديد بالصدر أو ضيق تنفس أو حرارة مرتفعة جداً توجه للطوارئ فوراً.',
        'advice_en': 'Stay well-hydrated and rest. If you experience severe chest pain, breathing difficulty, or very high fever, seek emergency care right away.',
    },
]

WEEKDAY_NAMES = {
    'monday': 0, 'mon': 0, 'الإثنين': 0, 'الاثنين': 0, 'اتنين': 0,
    'tuesday': 1, 'tue': 1, 'الثلاثاء': 1, 'التلات': 1, 'ثلاثاء': 1,
    'wednesday': 2, 'wed': 2, 'الأربعاء': 2, 'الاربعاء': 2, 'اربع': 2,
    'thursday': 3, 'thu': 3, 'الخميس': 3, 'خميس': 3,
    'friday': 4, 'fri': 4, 'الجمعة': 4, 'الجمعه': 4, 'جمعة': 4, 'جمعه': 4,
    'saturday': 5, 'sat': 5, 'السبت': 5, 'سبت': 5,
    'sunday': 6, 'sun': 6, 'الأحد': 6, 'الاحد': 6, 'حد': 6,
}


def _is_arabic(text, preferred_lang=None):
    """Detect the reply language from the user's message first, falling back to UI lang."""
    raw = text or ''
    ar_chars = len(re.findall(r'[\u0600-\u06FF]', raw))
    en_chars = len(re.findall(r'[A-Za-z]', raw))
    if ar_chars > 0 and ar_chars >= en_chars:
        return True
    if ar_chars > 0 and en_chars > 0:
        return True
    lower = raw.lower()
    if any(re.search(rf'\b{re.escape(tok)}\b', lower) for tok in FRANCO_ARABIC_HINTS):
        return True
    if en_chars > 0:
        return False
    return preferred_lang == 'ar'


def _sp_label(sp, ar):
    if not sp:
        return ''
    if ar:
        ar_name = AR_SPECIALTY_NAMES.get(sp.name.lower())
        return f'{ar_name} ({sp.name})' if ar_name else sp.name
    return sp.name


def _active_doctors():
    return list(
        DoctorProfile.objects.filter(
            approval_status=DoctorProfile.Approval.APPROVED,
            user__status=User.Status.ACTIVE,
            user__deleted_at__isnull=True,
            specialty__is_active=True,
        )
        .select_related('user', 'specialty')
        .prefetch_related('schedules')
        .order_by('user__first_name', 'user__last_name')
    )


def _match_specialty(text_lower, specialties):
    for sp in specialties:
        name_l = sp.name.lower()
        if name_l in text_lower:
            return sp
        for alias in AR_SPECIALTY_ALIASES.get(name_l, []):
            if alias in text_lower:
                return sp
        for word in name_l.split():
            if len(word) >= 4 and word in text_lower:
                return sp
    return None


def _match_doctors(text_lower, doctors):
    matched = []
    for doc in doctors:
        full_l = doc.user.display_name.lower()
        first_l = (doc.user.first_name or '').lower()
        last_l = (doc.user.last_name or '').lower()
        hit = (
            (full_l and full_l in text_lower)
            or (len(first_l) >= 3 and first_l in text_lower)
            or (len(last_l) >= 3 and last_l in text_lower)
        )
        if not hit:
            for alias in AR_DOCTOR_ALIASES.get(first_l, []):
                if alias in text_lower:
                    hit = True
                    break
        if hit:
            matched.append(doc)
    return matched


def _match_symptom_rule(text_lower):
    for rule in SYMPTOM_RULES:
        for kw in rule['ar'] + rule['en']:
            if re.search(r'[A-Za-z]', kw):
                if re.search(rf'\b{re.escape(kw)}\b', text_lower):
                    return rule
            elif kw in text_lower:
                return rule
    return None


def _resolve_target_date(text_lower, today):
    """Resolve 'today', 'tomorrow', 'day after tomorrow', ISO date, or weekday name."""
    iso_m = re.search(r'\b(\d{4}-\d{2}-\d{2})\b', text_lower)
    if iso_m:
        try:
            parsed = dt.date.fromisoformat(iso_m.group(1))
            return parsed, True
        except ValueError:
            pass
    if any(k in text_lower for k in ('day after tomorrow', 'بعد بكرة', 'بعد بكره', 'بعد غد')):
        return today + dt.timedelta(days=2), True
    if any(k in text_lower for k in ('tomorrow', 'بكرة', 'بكره', 'غدا', 'غداً')):
        return today + dt.timedelta(days=1), True
    if any(k in text_lower for k in ('today', 'النهارده', 'النهاردة', 'اليوم')):
        return today, True
    for name, wd in WEEKDAY_NAMES.items():
        if (re.search(rf'\b{re.escape(name)}\b', text_lower)
                if re.search(r'[A-Za-z]', name) else name in text_lower):
            delta = (wd - today.weekday()) % 7
            return today + dt.timedelta(days=delta), True
    return today, False


def _default_suggestions(ar, user):
    if ar:
        items = [
            'إيه التخصصات المتاحة؟',
            'أسعار الكشف والأطباء',
            'المواعيد المتاحة بكرة',
            'إزاي أحجز موعد؟',
        ]
        if user and user.is_authenticated:
            items.insert(0, 'مواعيدي القادمة')
        return items
    items = [
        'Available specialties',
        'Doctors & consultation fees',
        'Available slots tomorrow',
        'How do I book?',
    ]
    if user and user.is_authenticated:
        items.insert(0, 'My upcoming appointments')
    return items


def _doctor_working_days_label(doc, ar):
    days = sorted({s.weekday for s in doc.schedules.all() if s.is_active})
    if not days:
        return 'حسب الجدول' if ar else 'By schedule'
    names = AR_WEEKDAYS if ar else EN_WEEKDAYS
    return '، '.join(names[d] for d in days) if ar else ', '.join(names[d] for d in days)


def _available_slots_for_date(doc, target_date):
    slots = generate_slots(doc, target_date)
    return [s for s in slots if s['status'] == 'available']


def _fmt_slot_times(avail, ar, limit=6):
    times = []
    for s in avail[:limit]:
        t = s.get('time') or s.get('label') or ''
        if not t and s.get('start_at'):
            try:
                dt_obj = dt.datetime.fromisoformat(str(s['start_at']).replace('Z', '+00:00'))
                t = timezone.localtime(dt_obj).strftime('%I:%M %p')
            except ValueError:
                t = str(s['start_at'])
        if ar:
            t = t.replace('AM', 'ص').replace('PM', 'م')
        times.append(t)
    more = len(avail) - len(times)
    suffix = (f' (+{more} مواعيد أخرى)' if ar else f' (+{more} more)') if more > 0 else ''
    return (', '.join(times) + suffix) if times else ''


def _context_from_history(history, doctors, specialties):
    """Look back across recent turns so follow-ups like 'how much?' or 'tomorrow?' keep topic."""
    if not history:
        return None, None
    for msg in reversed(history):
        txt_l = (msg.get('message') or '').lower()
        docs = _match_doctors(txt_l, doctors)
        if docs:
            return docs[0], docs[0].specialty
        sp = _match_specialty(txt_l, specialties)
        if sp:
            return None, sp
    return None, None


def _build_llm_context(specialties, doctors, target_date, user, sys_cfg):
    currency = sys_cfg.get('currency', 'EGP')
    hospital_name = sys_cfg.get('display_name', 'One Day Hospital')
    lines = [
        f"Hospital: {hospital_name} (Damanhour University Hospital, Damanhour, Beheira, Egypt)",
        "Working Hours: Saturday-Thursday, 09:00 AM - 02:00 PM (Friday closed)",
        f"Booking window: up to {sys_cfg.get('booking_window_days', 30)} days ahead",
        "Booking flow: Choose specialty & doctor -> book slot (Pending) -> pay offline (Cash or Card) at Reception -> Confirmed.",
        f"Today's date: {local_today().isoformat()} | Checked slot date: {target_date.isoformat()}",
        "Specialties: " + ", ".join(s.name for s in specialties),
        "Doctors:",
    ]
    for doc in doctors:
        avail = _available_slots_for_date(doc, target_date)
        days = _doctor_working_days_label(doc, False)
        lines.append(
            f"- Dr. {doc.user.display_name} | Specialty: {doc.specialty.name} | "
            f"Fee: {doc.consultation_fee} {currency} | Clinic: {doc.clinic or 'Main Clinic'} | "
            f"Days: {days} | Open slots on {target_date}: {len(avail)}"
        )
    if user and user.is_authenticated and user.role == User.Role.PATIENT:
        now = timezone.now()
        appts = list(
            Appointment.objects.filter(
                patient_id=user.pk, status__in=Appointment.ACTIVE_STATUSES, start_at__gte=now
            ).select_related('doctor__user', 'doctor__specialty').order_by('start_at')[:5]
        )
        if appts:
            lines.append("Current patient's upcoming appointments:")
            for a in appts:
                lines.append(
                    f"- {a.code} with Dr. {a.doctor.user.display_name} ({a.doctor.specialty.name}) "
                    f"at {timezone.localtime(a.start_at).strftime('%Y-%m-%d %I:%M %p')} [{a.status}]"
                )
    return "\n".join(lines)


def _try_llm_reply(text, ar, history, specialties, doctors, target_date, user, sys_cfg):
    """Use OpenAI or Gemini API if configured in environment; otherwise return None."""
    openai_key = os.environ.get('OPENAI_API_KEY', '').strip()
    gemini_key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not openai_key and not gemini_key:
        return None

    lang_rule = (
        "CRITICAL LANGUAGE RULE: The user wrote in Arabic. You MUST respond completely in clear, natural, warm Arabic (Egyptian/MSA friendly). Keep doctor names recognizable (e.g. د. Ahmed Hassan)."
        if ar else
        "CRITICAL LANGUAGE RULE: The user wrote in English. You MUST respond completely in clear, natural, warm English."
    )
    system_prompt = (
        "You are the smart ChatGPT-style AI Assistant for One Day Hospital (Damanhour University Hospital). "
        "Be helpful, concise, accurate, empathetic, and conversational. Format lists cleanly with bullet points and **bold** text. "
        "Never invent doctors, fees, or slots outside the live hospital data below. "
        "For medical symptoms, give brief safe general guidance, suggest visiting the appropriate specialty below, and advise emergency care for severe red-flag symptoms.\n"
        f"{lang_rule}\n\nLIVE HOSPITAL DATABASE:\n{_build_llm_context(specialties, doctors, target_date, user, sys_cfg)}"
    )

    try:
        if openai_key:
            msgs = [{'role': 'system', 'content': system_prompt}]
            for h in (history or [])[-8:]:
                msgs.append({
                    'role': 'user' if h.get('sender') == 'user' else 'assistant',
                    'content': h.get('message', ''),
                })
            msgs.append({'role': 'user', 'content': text})
            payload = json.dumps({
                'model': os.environ.get('OPENAI_MODEL', 'gpt-4o-mini'),
                'messages': msgs,
                'temperature': 0.5,
                'max_tokens': 500,
            }).encode('utf-8')
            req = urllib.request.Request(
                'https://api.openai.com/v1/chat/completions',
                data=payload,
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {openai_key}',
                },
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                reply = data['choices'][0]['message']['content'].strip()
                if reply:
                    return reply

        if gemini_key:
            model = os.environ.get('GEMINI_MODEL', 'gemini-2.0-flash')
            contents = []
            for h in (history or [])[-8:]:
                contents.append({
                    'role': 'user' if h.get('sender') == 'user' else 'model',
                    'parts': [{'text': h.get('message', '')}],
                })
            contents.append({'role': 'user', 'parts': [{'text': text}]})
            payload = json.dumps({
                'system_instruction': {'parts': [{'text': system_prompt}]},
                'contents': contents,
                'generationConfig': {'temperature': 0.5, 'maxOutputTokens': 500},
            }).encode('utf-8')
            url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}'
            req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                parts = data.get('candidates', [{}])[0].get('content', {}).get('parts', [])
                reply = ''.join(p.get('text', '') for p in parts).strip()
                if reply:
                    return reply
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError):
        return None
    return None


def _actions_for_text(text_l, doctors, specialties, ar, user):
    actions = []
    for doc in _match_doctors(text_l, doctors)[:3]:
        actions.append({
            'label': (f'حجز مع د. {doc.user.display_name}' if ar else f'Book Dr. {doc.user.display_name}'),
            'type': 'doctor',
            'doctor_id': str(doc.pk),
        })
    sp = _match_specialty(text_l, specialties)
    if sp:
        actions.append({
            'label': (f'عرض قسم {sp.name}' if ar else f'Filter {sp.name}'),
            'type': 'specialty',
            'specialty': sp.name,
        })
    return actions


def generate_assistant_reply(message, *, user=None, lang='en', history=None):
    """Inspect live DB state + conversation history and produce a ChatGPT-like bilingual reply."""
    text = (message or '').strip()
    ar = _is_arabic(text, lang)
    text_l = text.lower()
    sys_cfg = all_settings()
    currency = sys_cfg.get('currency', 'EGP')
    hospital_name = sys_cfg.get('display_name', 'One Day Hospital')
    booking_days = sys_cfg.get('booking_window_days', 30)

    specialties = list(Specialty.objects.filter(is_active=True).order_by('sort_order', 'name'))
    doctors = _active_doctors()
    today = local_today()
    target_date, explicit_date = _resolve_target_date(text_l, today)

    actions = []
    suggestions = _default_suggestions(ar, user)

    # Optional LLM path (when OPENAI_API_KEY or GEMINI_API_KEY is configured)
    llm_reply = _try_llm_reply(text, ar, history, specialties, doctors, target_date, user, sys_cfg)
    if llm_reply:
        actions = _actions_for_text(text_l + ' ' + llm_reply.lower(), doctors, specialties, ar, user)
        return {'reply': llm_reply, 'actions': actions, 'suggestions': suggestions}

    # 1. Greetings & Small Talk
    if not text or re.fullmatch(
        r'(hi|hello|hey|good morning|good evening|how are you|whats up|what\'s up|help|menu|start|'
        r'اهلا|أهلا|مرحبا|السلام عليكم|وعليكم السلام|ازيك|ازيكم|عامل ايه|عاملة ايه|'
        r'صباح الخير|مساء الخير|هاي|هلو|مساعدة|مساعده|اخبارك|أخبارك)[!؟?.\s]*',
        text_l,
    ):
        if ar:
            reply = (
                f'أهلاً بك! أنا بخير وسعيد بمساعدتك في **{hospital_name}** 👋\n'
                f'تقدر تكلمني عربي أو إنجليزي زي ChatGPT وهرد عليك بنفس لغتك. أقدر أساعدك في:\n'
                f'• ترشيح التخصص المناسب لو وصفت لي الأعراض اللي بتشتكي منها\n'
                f'• عرض التخصصات ({len(specialties)}) والأطباء ({len(doctors)}) وأسعار الكشف\n'
                f'• فحص المواعيد والأوقات المتاحة اليوم أو بكرة أو أي يوم تحدده\n'
                f'• خطوات الحجز، الإلغاء، الدفع في الاستقبال، وتسجيل الدخول بالـ OTP\n'
                + ('• متابعة مواعيدك المسجلة\n' if user and user.is_authenticated else '')
                + '\nتحب تسأل عن إيه دلوقتي؟'
            )
        else:
            reply = (
                f'Hello! Great to chat with you at **{hospital_name}** 👋\n'
                f'You can talk to me naturally in English or Arabic. Here is what I can help you with:\n'
                f'• Recommending the right specialty if you describe your symptoms\n'
                f'• Browsing our {len(specialties)} specialties and {len(doctors)} doctors with fees\n'
                f'• Checking live open time slots for today, tomorrow, or any day you pick\n'
                f'• Step-by-step help with booking, rescheduling, reception payments, and OTP login\n'
                + ('• Checking your upcoming appointments\n' if user and user.is_authenticated else '')
                + '\nWhat can I help you with today?'
            )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 2. Gratitude / Closing
    if re.fullmatch(
        r'(thanks|thank you|thx|ty|ok|okay|great|cool|bye|goodbye|see you|'
        r'شكرا|شكراً|الف شكر|ألف شكر|متشكر|تسلم|جزاك الله خيرا|تمام|ماشي|حاضر|باي|مع السلامة)[!؟?.\s]*',
        text_l,
    ):
        reply = (
            'العفو! في خدمتك في أي وقت. لو احتجت تحجز معاد أو تسأل عن أي طبيب أنا موجود هنا دائماً. أتمنى لك دوام الصحة والعافية! 💙'
            if ar else
            'You are very welcome! I am always here if you need to check doctor schedules, book a visit, or ask anything else. Wishing you good health! 💙'
        )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 3. Assistant identity / capabilities
    if any(k in text_l for k in (
        'who are you', 'what can you do', 'are you ai', 'chatgpt', 'your name',
        'انت مين', 'مين انت', 'بتعمل ايه', 'تقدر تعمل ايه', 'تقدر تساعدني', 'اسمك ايه',
    )):
        reply = (
            f'أنا المساعد الذكي لـ **{hospital_name}** (مستشفى دمنهور الجامعي) 🤖💙\n'
            f'متصل مباشرة بقاعدة بيانات المستشفى الحية عشان أقدر:\n'
            f'• أفهم سؤالك بالعربي أو الإنجليزي وأرد عليك بنفس اللغة.\n'
            f'• أرشحلك التخصص والطبيب المناسب حسب الأعراض.\n'
            f'• أعرضلك المواعيد الفاضية بالساعة وأسعار الكشف الدقيقة.\n'
            f'• أساعدك في الحجز أو متابعة مواعيدك الحالية.'
            if ar else
            f'I am the **One Day Hospital** AI Assistant (Damanhour University Hospital) 🤖💙\n'
            f'I am connected live to the hospital database so I can:\n'
            f'• Understand and reply in both English and Arabic.\n'
            f'• Match symptoms to the right medical specialty.\n'
            f'• Show live doctor schedules, exact open time slots, and consultation fees.\n'
            f'• Help you book or track your upcoming appointments.'
        )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 4. User's own appointments
    if any(k in text_l for k in ('my appointment', 'my booking', 'upcoming', 'مواعيدي', 'حجوزاتي', 'حجزي')):
        if not user or not user.is_authenticated:
            reply = (
                'سجّل الدخول الأول (بالإيميل أو برقم الموبايل + OTP) عشان أقدر أعرضلك مواعيدك الحالية.'
                if ar else
                'Please sign in first (with email or Phone + OTP) so I can look up your appointments.'
            )
            actions.append({'label': 'تسجيل الدخول' if ar else 'Sign In', 'type': 'route', 'route': 'login'})
            return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

        now = timezone.now()
        if user.role == User.Role.PATIENT:
            appts = list(
                Appointment.objects.filter(
                    patient_id=user.pk,
                    status__in=Appointment.ACTIVE_STATUSES,
                    start_at__gte=now,
                ).select_related('doctor__user', 'doctor__specialty').order_by('start_at')[:5]
            )
            if not appts:
                reply = (
                    'معندكش مواعيد قادمة حالياً. تحب أساعدك تختار دكتور وتحجز موعد جديد؟'
                    if ar else
                    'You have no upcoming appointments right now. Would you like me to help you pick a doctor and book one?'
                )
                actions.append({'label': 'استعراض الأطباء' if ar else 'Browse Doctors', 'type': 'portal_tab', 'tab': 'doctors'})
                return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
            lines = []
            for a in appts:
                dt_str = timezone.localtime(a.start_at).strftime('%Y-%m-%d %I:%M %p')
                if ar:
                    dt_str = dt_str.replace('AM', 'ص').replace('PM', 'م')
                lines.append(
                    f'• {a.code} — د. {a.doctor.user.display_name} ({_sp_label(a.doctor.specialty, True)}) | {dt_str} [{a.status}]'
                    if ar else
                    f'• {a.code} — Dr. {a.doctor.user.display_name} ({a.doctor.specialty.name}) | {dt_str} [{a.status}]'
                )
            reply = (
                'مواعيدك القادمة:\n' + '\n'.join(lines)
                if ar else
                'Your upcoming appointments:\n' + '\n'.join(lines)
            )
            actions.append({'label': 'عرض مواعيدي' if ar else 'My Appointments', 'type': 'portal_tab', 'tab': 'appointments'})
            return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

        t_start, t_end = day_bounds(today)
        qs = Appointment.objects.filter(start_at__gte=t_start, start_at__lt=t_end)
        if user.role == User.Role.DOCTOR:
            qs = qs.filter(doctor_id=user.pk)
        cnt = qs.exclude(status=Appointment.Status.CANCELLED).count()
        reply = (
            f'عندك اليوم {cnt} موعد نشط في النظام.'
            if ar else
            f'There are {cnt} active appointments scheduled for today.'
        )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # Check if Friday was chosen without explicit Friday mention; peek at Saturday too
    check_date = target_date
    friday_note = ''
    if check_date.weekday() == 4 and not any(k in text_l for k in ('friday', 'fri', 'الجمعة', 'الجمعه', 'جمعة', 'جمعه')):
        check_date = check_date + dt.timedelta(days=1)
        friday_note = (
            f' (الجمعة إجازة، دي مواعيد السبت {check_date})'
            if ar else
            f' (Friday is closed; showing Saturday {check_date})'
        )

    # 5. Booking / Cancel / Reschedule / Payment / How-to-book (explicit instructions take precedence over history context)
    is_booking_howto = any(k in text_l for k in (
        'how to book', 'how do i book', 'booking step', 'cancel', 'reschedul', 'pay', 'cash', 'card', 'receipt',
        'إزاي أحجز', 'ازاي احجز', 'إزاي احجز', 'ازاي أحجز', 'طريقة الحجز', 'خطوات الحجز',
        'الغاء', 'إلغاء', 'الغي', 'ألغي', 'تاجيل', 'تأجيل', 'تعديل', 'دفع', 'كاش', 'فيزا', 'ايصال', 'إيصال',
    ))
    explicit_docs = _match_doctors(text_l, doctors)
    explicit_sp = _match_specialty(text_l, specialties)
    if is_booking_howto and not explicit_docs and not explicit_sp:
        reply = (
            f'طريقة الحجز والدفع في **{hospital_name}**:\n'
            f'1. اختر التخصص والطبيب والموعد المتاح (حتى {booking_days} يوم قادماً).\n'
            f'2. يتم الحجز بحالة Pending، ثم الدفع أوفلاين (كاش أو كارت) عند مكتب الاستقبال لتأكيد الحجز.\n'
            f'3. يمكنك تعديل الموعد أو إلغاؤه من بوابة المريض قبل الموعد.'
            if ar else
            f'How booking & payment work at **{hospital_name}**:\n'
            f'1. Pick a specialty, doctor, and open time slot (up to {booking_days} days ahead).\n'
            f'2. Your booking starts as Pending; pay offline (cash or card) at Reception to confirm check-in.\n'
            f'3. You can reschedule or cancel upcoming bookings anytime from the Patient Portal.'
        )
        if not (user and user.is_authenticated):
            actions.append({'label': 'سجّل للحجز' if ar else 'Sign In to Book', 'type': 'route', 'route': 'login'})
        elif user.role == User.Role.PATIENT:
            actions.append({'label': 'استعراض الأطباء' if ar else 'Browse Doctors', 'type': 'portal_tab', 'tab': 'doctors'})
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 6. Specific Doctor matched (or follow-up referencing previous doctor)
    matched_docs = explicit_docs
    hist_doc, hist_sp = _context_from_history(history, doctors, specialties)
    is_followup = (
        not is_booking_howto
        and not explicit_sp
        and any(k in text_l for k in (
            'how much', 'fee', 'price', 'cost', 'slot', 'time', 'available', 'when', 'clinic',
            'tomorrow', 'today', 'book', 'schedule',
            'بكام', 'كام', 'سعر', 'كشف', 'موعد', 'مواعيد', 'متاح', 'امتى', 'إمتى', 'فين',
            'عيادة', 'عيادته', 'بكرة', 'بكره', 'النهارده', 'احجز', 'أحجز', 'معاه', 'معاها',
        ))
    )
    if not matched_docs and is_followup and hist_doc:
        matched_docs = [hist_doc]

    if matched_docs:
        lines = []
        for doc in matched_docs[:4]:
            avail = _available_slots_for_date(doc, check_date)
            days_lbl = _doctor_working_days_label(doc, ar)
            times_preview = _fmt_slot_times(avail, ar)
            if ar:
                slot_note = (
                    f'{len(avail)} موعد متاح يوم {check_date}: {times_preview}'
                    if avail else f'لا توجد مواعيد متاحة يوم {check_date}'
                )
                lines.append(
                    f'• **د. {doc.user.display_name}** ({_sp_label(doc.specialty, True)})\n'
                    f'  الكشف: {doc.consultation_fee} {currency} | العيادة: {doc.clinic or "العيادة الرئيسية"} | الخبرة: {doc.years_of_experience} سنة\n'
                    f'  أيام العمل: {days_lbl}\n'
                    f'  المواعيد ({check_date}{friday_note}): {slot_note}'
                )
                actions.append({'label': f'حجز مع د. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
            else:
                slot_note = (
                    f'{len(avail)} open slots on {check_date}: {times_preview}'
                    if avail else f'No open slots on {check_date}'
                )
                lines.append(
                    f'• **Dr. {doc.user.display_name}** ({doc.specialty.name})\n'
                    f'  Fee: {doc.consultation_fee} {currency} | Clinic: {doc.clinic or "Main Clinic"} | Experience: {doc.years_of_experience} yrs\n'
                    f'  Working days: {days_lbl}\n'
                    f'  Availability ({check_date}{friday_note}): {slot_note}'
                )
                actions.append({'label': f'Book Dr. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
        reply = '\n'.join(lines)
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 7. Symptom-to-Specialty Triage
    symptom_rule = _match_symptom_rule(text_l)
    if symptom_rule:
        advice = symptom_rule['advice_ar'] if ar else symptom_rule['advice_en']
        sp_obj = next((s for s in specialties if s.name.lower() == symptom_rule['specialty']), None)
        if sp_obj:
            sp_docs = [d for d in doctors if d.specialty_id == sp_obj.pk]
            lines = []
            for doc in sp_docs[:4]:
                avail = _available_slots_for_date(doc, check_date)
                if ar:
                    lines.append(
                        f'• **د. {doc.user.display_name}** — الكشف {doc.consultation_fee} {currency} ({doc.clinic or "عيادة"}) | {len(avail)} موعد متاح يوم {check_date}'
                    )
                    actions.append({'label': f'حجز د. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
                else:
                    lines.append(
                        f'• **Dr. {doc.user.display_name}** — {doc.consultation_fee} {currency} ({doc.clinic or "Clinic"}) | {len(avail)} slots open on {check_date}'
                    )
                    actions.append({'label': f'Book Dr. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
            actions.append({
                'label': f'عرض قسم {_sp_label(sp_obj, ar)}' if ar else f'Filter {sp_obj.name}',
                'type': 'specialty',
                'specialty': sp_obj.name,
            })
            if ar:
                reply = (
                    f'سلامتك! بناءً على الأعراض التي وصفتها، التخصص الأنسب لك هو قسم **{_sp_label(sp_obj, True)}**.\n'
                    f'💡 {advice}\n\n'
                    f'الأطباء المتاحون في هذا القسم{friday_note}:\n' + '\n'.join(lines)
                )
            else:
                reply = (
                    f'I\'m sorry you\'re not feeling well! Based on your symptoms, the best department to visit is **{sp_obj.name}**.\n'
                    f'💡 {advice}\n\n'
                    f'Available doctors in {sp_obj.name}{friday_note}:\n' + '\n'.join(lines)
                )
            return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
        sp_fallback_name = AR_SPECIALTY_NAMES.get(symptom_rule['specialty'], symptom_rule['specialty']) if ar else symptom_rule['specialty'].title()
        reply = (
            f'سلامتك! بناءً على الأعراض، التخصص المناسب هو **{sp_fallback_name}**.\n💡 {advice}'
            if ar else
            f'I\'m sorry you\'re not feeling well! The recommended specialty is **{sp_fallback_name}**.\n💡 {advice}'
        )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 7. Specific Specialty matched (or follow-up referencing previous specialty)
    matched_sp = _match_specialty(text_l, specialties)
    if not matched_sp and is_followup and hist_sp and explicit_date:
        matched_sp = hist_sp

    if matched_sp:
        sp_docs = [d for d in doctors if d.specialty_id == matched_sp.pk]
        if not sp_docs:
            reply = (
                f'قسم {_sp_label(matched_sp, True)} متاح، لكن لا يوجد أطباء متاحين حالياً.'
                if ar else
                f'{matched_sp.name} is active, but there are currently no available doctors.'
            )
            return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
        lines = []
        for doc in sp_docs[:5]:
            avail = _available_slots_for_date(doc, check_date)
            times_preview = _fmt_slot_times(avail, ar, limit=4)
            if ar:
                extra = f' ({times_preview})' if times_preview else ''
                lines.append(
                    f'• **د. {doc.user.display_name}** — {doc.consultation_fee} {currency} ({doc.clinic or "عيادة"}) | {len(avail)} موعد متاح يوم {check_date}{extra}'
                )
                actions.append({'label': f'د. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
            else:
                extra = f' ({times_preview})' if times_preview else ''
                lines.append(
                    f'• **Dr. {doc.user.display_name}** — {doc.consultation_fee} {currency} ({doc.clinic or "Clinic"}) | {len(avail)} open slots on {check_date}{extra}'
                )
                actions.append({'label': f'Dr. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
        actions.append({
            'label': f'عرض قسم {matched_sp.name}' if ar else f'Filter {matched_sp.name}',
            'type': 'specialty',
            'specialty': matched_sp.name,
        })
        header = (
            f'أطباء قسم **{_sp_label(matched_sp, True)}**{friday_note}:'
            if ar else
            f'Doctors in **{matched_sp.name}**{friday_note}:'
        )
        return {'reply': f'{header}\n' + '\n'.join(lines), 'actions': actions, 'suggestions': suggestions}

    # 8. Cheapest / Most experienced doctor comparison
    if any(k in text_l for k in ('cheapest', 'lowest fee', 'most experienced', 'compare', 'ارخص', 'أرخص', 'اقل سعر', 'أقل سعر', 'اعلى خبرة', 'أعلى خبرة', 'اكبر خبرة')):
        by_fee = sorted(doctors, key=lambda d: d.consultation_fee)
        by_exp = sorted(doctors, key=lambda d: d.years_of_experience, reverse=True)
        cheap = by_fee[0] if by_fee else None
        exp_doc = by_exp[0] if by_exp else None
        lines = []
        if cheap:
            lines.append(
                f'• **أقل سعر كشف:** د. {cheap.user.display_name} ({_sp_label(cheap.specialty, True)}) — {cheap.consultation_fee} {currency}'
                if ar else
                f'• **Lowest Fee:** Dr. {cheap.user.display_name} ({cheap.specialty.name}) — {cheap.consultation_fee} {currency}'
            )
            actions.append({'label': f'د. {cheap.user.display_name}', 'type': 'doctor', 'doctor_id': str(cheap.pk)})
        if exp_doc and exp_doc != cheap:
            lines.append(
                f'• **الأكثر خبرة:** د. {exp_doc.user.display_name} ({_sp_label(exp_doc.specialty, True)}) — {exp_doc.years_of_experience} سنة خبرة ({exp_doc.consultation_fee} {currency})'
                if ar else
                f'• **Most Experienced:** Dr. {exp_doc.user.display_name} ({exp_doc.specialty.name}) — {exp_doc.years_of_experience} yrs ({exp_doc.consultation_fee} {currency})'
            )
            actions.append({'label': f'د. {exp_doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(exp_doc.pk)})
        reply = ('مقارنة سريعة لأطباء المستشفى:\n' if ar else 'Quick doctor comparison:\n') + '\n'.join(lines)
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 9. Booking / Cancel / Reschedule / Payment / How-to-book (with explicit doctor/specialty mentioned)
    if is_booking_howto or any(k in text_l for k in ('حجز', 'احجز', 'أحجز')):
        reply = (
            f'طريقة الحجز والدفع في **{hospital_name}**:\n'
            f'1. اختر التخصص والطبيب والموعد المتاح (حتى {booking_days} يوم قادماً).\n'
            f'2. يتم الحجز بحالة Pending، ثم الدفع أوفلاين (كاش أو كارت) عند مكتب الاستقبال لتأكيد الحجز.\n'
            f'3. يمكنك تعديل الموعد أو إلغاؤه من بوابة المريض قبل الموعد.'
            if ar else
            f'How booking & payment work at **{hospital_name}**:\n'
            f'1. Pick a specialty, doctor, and open time slot (up to {booking_days} days ahead).\n'
            f'2. Your booking starts as Pending; pay offline (cash or card) at Reception to confirm check-in.\n'
            f'3. You can reschedule or cancel upcoming bookings anytime from the Patient Portal.'
        )
        if not (user and user.is_authenticated):
            actions.append({'label': 'سجّل للحجز' if ar else 'Sign In to Book', 'type': 'route', 'route': 'login'})
        elif user.role == User.Role.PATIENT:
            actions.append({'label': 'استعراض الأطباء' if ar else 'Browse Doctors', 'type': 'portal_tab', 'tab': 'doctors'})
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 10. Specialties list
    if any(k in text_l for k in ('specialt', 'department', 'تخصص', 'قسم', 'اقسام', 'أقسام', 'عيادات')):
        counts = {}
        for d in doctors:
            counts[d.specialty_id] = counts.get(d.specialty_id, 0) + 1
        lines = [
            (f'• **{_sp_label(sp, True)}** ({counts.get(sp.pk, 0)} طبيب)' if ar else f'• **{sp.name}** ({counts.get(sp.pk, 0)} doctors)')
            for sp in specialties
        ]
        reply = (
            f'التخصصات الطبية المتوفرة في {hospital_name}:\n' + '\n'.join(lines) + '\n\nقولي اسم التخصص أو الأعراض وهعرضلك الأطباء فوراً!'
            if ar else
            f'Available medical specialties at {hospital_name}:\n' + '\n'.join(lines) + '\n\nAsk me about any specialty or describe your symptoms!'
        )
        for sp in specialties[:3]:
            actions.append({'label': sp.name, 'type': 'specialty', 'specialty': sp.name})
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 11. Doctors / Fees / Slots overview
    if explicit_date or any(k in text_l for k in (
        'doctor', 'fee', 'price', 'cost', 'slot', 'available', 'today', 'tomorrow',
        'دكتور', 'دكاترة', 'أطباء', 'اطباء', 'سعر', 'اسعار', 'أسعار', 'كشف', 'رسوم',
        'تكلفة', 'بكام', 'كام', 'موعد', 'مواعيد', 'متاح', 'النهارده', 'بكرة', 'بكره', 'غدا',
    )):
        lines = []
        for doc in doctors[:6]:
            avail = _available_slots_for_date(doc, check_date)
            if ar:
                lines.append(
                    f'• د. {doc.user.display_name} ({_sp_label(doc.specialty, True)}) — {doc.consultation_fee} {currency} | {len(avail)} موعد متاح'
                )
            else:
                lines.append(
                    f'• Dr. {doc.user.display_name} ({doc.specialty.name}) — {doc.consultation_fee} {currency} | {len(avail)} slots open'
                )
            if len(actions) < 3:
                actions.append({
                    'label': (f'د. {doc.user.display_name}' if ar else f'Dr. {doc.user.display_name}'),
                    'type': 'doctor',
                    'doctor_id': str(doc.pk),
                })
        header = (
            f'الأطباء والمواعيد المتاحة بتاريخ {check_date}{friday_note}:'
            if ar else
            f'Doctors & open slots for {check_date}{friday_note}:'
        )
        return {'reply': f'{header}\n' + '\n'.join(lines), 'actions': actions, 'suggestions': suggestions}

    # 12. Hospital location / hours / contact
    if any(k in text_l for k in (
        'address', 'location', 'where', 'working hour', 'open', 'contact', 'support',
        'عنوان', 'مكان', 'فين', 'تواصل', 'ساعات', 'مواعيد العمل', 'شغالين', 'مفتوح', 'إجازة', 'اجازة',
    )):
        reply = (
            f'**{hospital_name}** — مستشفى دمنهور الجامعي، دمنهور، البحيرة، مصر.\n'
            f'• مواعيد العمل: السبت إلى الخميس من 09:00 صباحاً حتى 02:00 ظهراً (الجمعة إجازة).\n'
            f'• الهاتف: +20 45 331 0000\n'
            f'• البريد: samaelsheikh2006@gmail.com'
            if ar else
            f'**{hospital_name}** — Damanhour University Hospital, Damanhour, Beheira, Egypt.\n'
            f'• Working hours: Saturday–Thursday, 09:00 AM – 02:00 PM (Closed Friday).\n'
            f'• Phone: +20 45 331 0000\n'
            f'• Email: samaelsheikh2006@gmail.com'
        )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 13. Login / OTP / Register / National ID / Medical records
    if any(k in text_l for k in (
        'login', 'otp', 'phone', 'register', 'signup', 'national', 'record', 'prescription', 'password',
        'دخول', 'تسجيل', 'موبايل', 'تليفون', 'هاتف', 'كود', 'قومي', 'حساب', 'روشتة', 'سجل', 'باسورد', 'كلمة المرور',
    )):
        reply = (
            'تقدر تسجّل الدخول بطريقتين:\n'
            '• الإيميل وكلمة المرور\n'
            '• رقم التليفون + كود تحقق OTP من 6 أرقام\n'
            'والمستخدمين الجدد يقدروا يسجلوا حساب مريض ويستكملوا الرقم القومي (14 رقم) وبياناتهم الطبية في خطوة Complete Profile، وكمان يتابعوا التقارير والروشتات من السجل الطبي.'
            if ar else
            'You can sign in using two methods:\n'
            '• Email & Password\n'
            '• Phone Number + 6-digit OTP verification\n'
            'New patients can register, complete their 14-digit National ID & medical basics in Complete Profile, and view visit diagnoses/prescriptions in Medical Records.'
        )
        actions.append({'label': 'صفحة الدخول' if ar else 'Go to Login', 'type': 'route', 'route': 'login'})
        actions.append({'label': 'إنشاء حساب' if ar else 'Create Account', 'type': 'route', 'route': 'register'})
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 14. Conversational fallback
    reply = (
        f'أهلاً بك! أنا مساعد **{hospital_name}** الذكي 🤖\n'
        f'لم أفهم طلبك بدقة، لكن أقدر أساعدك فوراً لو قولتلي:\n'
        f'• اسم التخصص أو الأعراض اللي بتحس بيها (مثلاً: "عندي صداع" أو "عايز دكتور أسنان")\n'
        f'• اسم الدكتور أو سؤالك عن أسعار الكشف والمواعيد (مثلاً: "مواعيد د. أحمد بكرة")\n'
        f'• طريقة الحجز أو الدفع أو مواعيد المستشفى.'
        if ar else
        f'I am the **{hospital_name}** AI Assistant 🤖\n'
        f'I want to make sure I help you accurately! Try asking me about:\n'
        f'• A specialty or symptoms you have (e.g., "I have a toothache" or "Orthopedics doctors")\n'
        f'• A doctor\'s fee or open time slots (e.g., "Dr. Ahmed slots tomorrow")\n'
        f'• Booking steps, offline payment, hospital hours, or your appointments.'
    )
    return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
