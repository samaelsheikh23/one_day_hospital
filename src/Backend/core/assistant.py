"""Conversational bilingual AI assistant grounded in live hospital data.

Supports both Arabic and English seamlessly:
- Automatically replies in Arabic whenever the user writes Arabic, and in
  English whenever the user writes English (falling back to the UI language for
  language-neutral inputs like dates or numbers).
- Tracks multi-turn context from recent ChatMessage history so follow-up
  questions ("what's their fee?", "مواعيده بكرة؟") resolve naturally.
- Optionally delegates to OpenAI or Gemini if OPENAI_API_KEY / GEMINI_API_KEY is
  set in the environment, with the built-in intelligent clinical & scheduling
  engine as an always-available fallback.
"""

import datetime as dt
import json
import os
import re
import urllib.error
import urllib.request

from django.utils import timezone

from accounts.models import DoctorProfile
from appointments.models import Appointment
from schedules.services import generate_slots
from specialties.models import Specialty

MAX_BOOKING_DAYS_AHEAD = 30

# Arabic weekday names (Python weekday: Mon=0 .. Sun=6)
AR_WEEKDAYS = {
    0: 'الإثنين',
    1: 'الثلاثاء',
    2: 'الأربعاء',
    3: 'الخميس',
    4: 'الجمعة',
    5: 'السبت',
    6: 'الأحد',
}

EN_WEEKDAYS = {
    0: 'Monday',
    1: 'Tuesday',
    2: 'Wednesday',
    3: 'Thursday',
    4: 'Friday',
    5: 'Saturday',
    6: 'Sunday',
}

AR_SPECIALTY_NAMES = {
    'Dentistry': 'الأسنان',
    'Internal Medicine': 'الباطنة',
    'Orthopedics': 'العظام',
    'Pediatrics': 'الأطفال',
    'Gynecology & Obstetrics': 'النساء والتوليد',
    'General Surgery': 'الجراحة العامة',
    'Cardiology': 'القلب والأوعية الدموية',
    'Dermatology': 'الجلدية',
    'Ophthalmology': 'العيون',
    'ENT': 'الأنف والأذن والحنجرة',
}

AR_DOCTOR_NAMES = {
    'Laila Adel': 'ليلى عادل',
    'Sara Mahmoud': 'سارة محمود',
    'Ahmed Hassan': 'أحمد حسن',
    'Youssef Ali': 'يوسف علي',
    'Mona El-Sayed': 'منى السيد',
    'Mona ElSayed': 'منى السيد',
    'Nour Ibrahim': 'نور إبراهيم',
    'Mariam Hassan': 'مريم حسن',
    'Nour Ahmed': 'نور أحمد',
    'Omar Tarek': 'عمر طارق',
    'Karim Nabil': 'كريم نبيل',
    'Hana Mostafa': 'هنا مصطفى',
    'Ziad Mansour': 'زياد منصور',
    'Salma Hany': 'سلمى هاني',
    'Hassan Farid': 'حسن فريد',
}

AR_STATUS_NAMES = {
    'pending': 'قيد الانتظار',
    'confirmed': 'مؤكد',
    'completed': 'مكتمل',
    'cancelled': 'ملغي',
    'no_show': 'لم يحضر',
}

AR_SPECIALTY_ALIASES = {
    'Dentistry': [
        'اسنان', 'أسنان', 'سنان', 'ضرس', 'ضروس', 'لثة', 'تسوس', 'تقويم', 'حشو', 'خلع',
        'عصب', 'جير', 'تبييض', 'فم', 'وجع اسنان', 'الم اسنان',
        'dental', 'dentist', 'tooth', 'teeth', 'gum', 'molar', 'cavity', 'braces',
    ],
    'Internal Medicine': [
        'باطنة', 'باطنه', 'معدة', 'بطن', 'مغص', 'اسهال', 'إسهال', 'امساك', 'إمساك',
        'قولون', 'سخونية', 'حمى', 'برد', 'انفلونزا', 'إنفلونزا', 'كحة', 'ضغط', 'سكر',
        'صداع', 'دوخة', 'تعب', 'ارهاق', 'إرهاق', 'كبد', 'كلى', 'غثيان', 'قيء', 'ترجيع',
        'internal', 'medicine', 'stomach', 'abdominal', 'fever', 'cough', 'cold', 'flu',
        'diabetes', 'blood pressure', 'hypertension', 'headache', 'dizzy', 'fatigue', 'colon',
    ],
    'Orthopedics': [
        'عظام', 'عضم', 'عظم', 'مفاصل', 'مفصل', 'ركبة', 'ظهر', 'ضهر', 'فقرات', 'عمود فقري',
        'كسر', 'شرخ', 'التواء', 'كتف', 'رقبة', 'كاحل', 'روماتيزم', 'خشونة', 'عضلات', 'غضروف',
        'ortho', 'orthopedic', 'bone', 'bones', 'joint', 'joints', 'knee', 'back pain',
        'spine', 'fracture', 'sprain', 'shoulder', 'neck', 'muscle',
    ],
    'Pediatrics': [
        'اطفال', 'أطفال', 'طفل', 'طفلة', 'عيال', 'ابني', 'بنتي', 'رضيع', 'رضاعة',
        'تطعيم', 'تطعيمات', 'نمو', 'بيبي', 'مولود',
        'pediatric', 'pediatrics', 'child', 'children', 'baby', 'infant', 'kid', 'kids',
        'son', 'daughter', 'vaccine', 'vaccination',
    ],
    'Gynecology & Obstetrics': [
        'نساء', 'نسا', 'توليد', 'ولادة', 'حمل', 'حامل', 'دورة', 'طمث', 'متابعة حمل',
        'سونار', 'رحم', 'مبايض', 'سيدة', 'امراض نساء', 'أمراض نساء',
        'gynecology', 'obstetrics', 'obgyn', 'ob/gyn', 'pregnant', 'pregnancy', 'maternity',
        'period', 'prenatal', 'women health', 'delivery',
    ],
    'General Surgery': [
        'جراحة', 'جراحه', 'عملية', 'عمليات', 'فتق', 'زايدة', 'زائدة', 'مرارة', 'غرز',
        'خياطة', 'جرح', 'خراج', 'بواسير', 'غدة', 'استئصال',
        'surgery', 'surgical', 'operation', 'hernia', 'appendix', 'gallbladder', 'stitches',
        'wound', 'abscess', 'lump',
    ],
    'Cardiology': ['قلب', 'شرايين', 'خفقان', 'خبطة', 'صدر', 'cardio', 'cardiology', 'heart'],
    'Dermatology': ['جلدية', 'جلد', 'بشرة', 'حساسية', 'حبوب', 'طفح', 'اكزيما', 'شعر', 'derma', 'skin', 'rash'],
    'Ophthalmology': ['عيون', 'عين', 'نظر', 'بصر', 'رمد', 'eye', 'eyes', 'vision', 'ophthalmology'],
}

AR_DOCTOR_ALIASES = {
    'laila': ['ليلى', 'ليلي', 'عادل', 'لaila'],
    'sara': ['سارة', 'ساره', 'محمود'],
    'ahmed': ['أحمد', 'احمد', 'حسن'],
    'youssef': ['يوسف', 'علي'],
    'mona': ['منى', 'مني', 'السيد'],
    'nour': ['نور', 'إبراهيم', 'ابراهيم'],
}

# Female / male display hints for existing roster
FEMALE_DOCTOR_KEYS = ('laila', 'sara', 'mona', 'mariam', 'hana', 'salma', 'yara')


def _normalize_ar(text):
    """Normalize common Arabic character variations for robust matching."""
    t = (text or '').lower()
    t = re.sub(r'[\u064B-\u0652]', '', t)  # strip diacritics
    t = t.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا')
    t = t.replace('ى', 'ي').replace('ة', 'ه')
    return t


def _is_arabic(text, preferred_lang='en'):
    """Choose response language from message script first, else UI language."""
    ar_chars = len(re.findall(r'[\u0600-\u06FF]', text or ''))
    en_chars = len(re.findall(r'[A-Za-z]', text or ''))
    if ar_chars > 0 and ar_chars >= en_chars:
        return True
    if en_chars > 0 and ar_chars == 0:
        return False
    if ar_chars > 0:
        return True
    return str(preferred_lang).lower().startswith('ar')


def _tr_specialty(name, ar):
    if not ar:
        return name
    return AR_SPECIALTY_NAMES.get(name, name)


def _tr_doctor_name(display_name, ar, with_title=True):
    clean = re.sub(r'^(Dr\.|د\.)\s*', '', (display_name or '').strip(), flags=re.IGNORECASE)
    if ar:
        ar_name = AR_DOCTOR_NAMES.get(clean)
        if not ar_name:
            # Try partial token translation
            parts = []
            for p in clean.split():
                parts.append(AR_DOCTOR_NAMES.get(p, p))
            ar_name = ' '.join(parts)
        return f'د. {ar_name}' if with_title else ar_name
    return f'Dr. {clean}' if with_title else clean


def _tr_clinic(clinic, ar):
    c = (clinic or '').strip()
    if not c:
        return 'عيادة رئيسية' if ar else 'Main Clinic'
    if ar:
        return re.sub(r'^Clinic\s+', 'عيادة ', c, flags=re.IGNORECASE)
    return c


def _tr_status(status_val, ar):
    key = (status_val or '').lower()
    if ar:
        return AR_STATUS_NAMES.get(key, key)
    return key.replace('_', ' ').title()


def _fmt_fee(fee, ar):
    amt = int(fee or 0)
    return f'{amt} ج.م' if ar else f'{amt} EGP'


def _fmt_time(t_obj, ar):
    """Format a datetime or time object cleanly in Arabic (ص/م) or English (AM/PM)."""
    if isinstance(t_obj, dt.datetime):
        t_obj = timezone.localtime(t_obj)
    s = t_obj.strftime('%I:%M %p').lstrip('0')
    if ar:
        return s.replace('AM', 'ص').replace('PM', 'م')
    return s


def _fmt_date(d_obj, ar):
    if ar:
        return f'{AR_WEEKDAYS[d_obj.weekday()]} {d_obj.isoformat()}'
    return f'{EN_WEEKDAYS[d_obj.weekday()]}, {d_obj.isoformat()}'


def _parse_target_date(text, today):
    norm = _normalize_ar(text)
    if 'بعد بكرة' in norm or 'بعد غد' in norm or 'day after tomorrow' in norm:
        return today + dt.timedelta(days=2)
    if any(w in norm for w in ['tomorrow', 'بكرة', 'بكره', 'غدا']):
        return today + dt.timedelta(days=1)
    if any(w in norm for w in ['today', 'النهاردة', 'النهارده', 'اليوم']):
        return today

    weekday_map = {
        'saturday': 5, 'السبت': 5, 'سبت': 5,
        'sunday': 6, 'الاحد': 6, 'احد': 6, 'الحد': 6,
        'monday': 0, 'الاثنين': 0, 'اتنين': 0,
        'tuesday': 1, 'الثلاثاء': 1, 'تلات': 1,
        'wednesday': 2, 'الاربعاء': 2, 'اربع': 2,
        'thursday': 3, 'الخميس': 3, 'خميس': 3,
        'friday': 4, 'الجمعة': 4, 'جمعه': 4,
    }
    for word, wd in weekday_map.items():
        if word in norm:
            delta = (wd - today.weekday()) % 7
            return today + dt.timedelta(days=delta)

    m = re.search(r'\b(20\d{2}-\d{2}-\d{2})\b', text or '')
    if m:
        try:
            return dt.date.fromisoformat(m.group(1))
        except ValueError:
            pass
    return today


def _available_slots_for_date(doc, target_date):
    slots = generate_slots(doc, target_date)
    return [s for s in slots if s['status'] == 'available']


def _find_matching_doctor(norm_text, doctors):
    for doc in doctors:
        full = _normalize_ar(doc.user.display_name)
        first = full.split()[0] if full else ''
        ar_name = _normalize_ar(AR_DOCTOR_NAMES.get(doc.user.display_name, ''))
        if full and full in norm_text:
            return doc
        if first and len(first) >= 3 and re.search(rf'\b{re.escape(first)}\b', norm_text):
            return doc
        if ar_name and ar_name in norm_text:
            return doc
        for alias in AR_DOCTOR_ALIASES.get(first, []):
            norm_alias = _normalize_ar(alias)
            if norm_alias and norm_alias in norm_text:
                return doc
    return None


def _find_matching_specialty(norm_text, specialties):
    for spec in specialties:
        en_low = _normalize_ar(spec.name)
        ar_spec = _normalize_ar(AR_SPECIALTY_NAMES.get(spec.name, ''))
        if en_low in norm_text or (ar_spec and ar_spec in norm_text):
            return spec
        for alias in AR_SPECIALTY_ALIASES.get(spec.name, []):
            if _normalize_ar(alias) in norm_text:
                return spec
    return None


def _find_symptom_specialty_name(norm_text):
    """Detect the relevant clinical specialty name from symptoms even if unseeded."""
    for spec_name, aliases in AR_SPECIALTY_ALIASES.items():
        if any(_normalize_ar(a) in norm_text for a in aliases):
            return spec_name
    return None


def _extract_history_context(history, doctors, specialties, today):
    """Look backward in recent chat history to resolve pronouns/follow-ups."""
    ctx_doc = None
    ctx_spec = None
    ctx_date = None
    if not history:
        return ctx_doc, ctx_spec, ctx_date
    for msg in reversed(history):
        content = getattr(msg, 'message', '') if not isinstance(msg, dict) else msg.get('message', '')
        norm = _normalize_ar(content)
        if not ctx_doc:
            ctx_doc = _find_matching_doctor(norm, doctors)
        if not ctx_spec:
            ctx_spec = _find_matching_specialty(norm, specialties)
        if not ctx_date:
            d = _parse_target_date(content, today)
            if d != today or any(k in norm for k in ['today', 'النهاردة', 'النهارده', 'اليوم']):
                ctx_date = d
        if ctx_doc and ctx_spec:
            break
    return ctx_doc, ctx_spec, ctx_date


def _try_llm_reply(message, *, ar, user, doctors, specialties, history, today):
    """Optional external LLM response (OpenAI / Gemini) when API key is configured."""
    openai_key = os.environ.get('OPENAI_API_KEY', '').strip()
    gemini_key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not openai_key and not gemini_key:
        return None

    lang_rule = (
        'Respond strictly in natural, friendly, clear Arabic (Egyptian/Modern Standard Arabic). '
        'Translate all specialty names, doctor names, clinics, and statuses into Arabic without mixing English words.'
        if ar else
        'Respond strictly in natural, friendly, clear English.'
    )

    doc_lines = []
    for d in doctors:
        slots_today = len(_available_slots_for_date(d, today))
        doc_lines.append(
            f"- {_tr_doctor_name(d.user.display_name, ar)} | {_tr_specialty(d.specialty.name, ar)} | "
            f"{_tr_clinic(d.clinic, ar)} | {_fmt_fee(d.consultation_fee, ar)} | "
            f"{d.years_of_experience} yrs exp | {slots_today} slots today"
        )
    system_prompt = (
        f"You are the smart ChatGPT-style AI assistant for One Day Hospital (مستشفى اليوم الواحد). "
        f"{lang_rule}\n"
        f"Hospital facts (ONLY use these real database facts, never invent doctors or prices):\n"
        f"- Today: {_fmt_date(today, ar)}\n"
        f"- Clinic building hours: 08:00 AM - 10:00 PM; doctor consultation hours: 09:00 AM - 02:00 PM (Saturday to Thursday; Friday is closed).\n"
        f"- Address: Damanhour University Hospital, Damanhour, Beheira, Egypt\n"
        f"- Support / Contact Us email: samaelsheikh2006@gmail.com\n"
        f"- Registration rules: Gmail only with NO dots before @gmail.com, 14-digit National ID, 11-digit Egyptian phone (010/011/012/015), strong password >= 8 chars with uppercase, lowercase, digit, and symbol like \\.\n"
        f"- Doctors:\n" + "\n".join(doc_lines)
    )

    msgs = [{'role': 'system', 'content': system_prompt}]
    for h in (history or [])[-6:]:
        sender = getattr(h, 'sender', '') if not isinstance(h, dict) else h.get('sender', '')
        content = getattr(h, 'message', '') if not isinstance(h, dict) else h.get('message', '')
        if content:
            msgs.append({'role': 'assistant' if sender == 'bot' else 'user', 'content': content})
    msgs.append({'role': 'user', 'content': message})

    try:
        if openai_key:
            req = urllib.request.Request(
                'https://api.openai.com/v1/chat/completions',
                data=json.dumps({
                    'model': os.environ.get('OPENAI_MODEL', 'gpt-4o-mini'),
                    'messages': msgs,
                    'temperature': 0.5,
                    'max_tokens': 500,
                }).encode('utf-8'),
                headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {openai_key}',
                },
                method='POST',
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return data['choices'][0]['message']['content'].strip()
        if gemini_key:
            model = os.environ.get('GEMINI_MODEL', 'gemini-2.0-flash')
            contents = [
                {'role': 'model' if m['role'] == 'assistant' else 'user', 'parts': [{'text': m['content']}]}
                for m in msgs[1:]
            ]
            req = urllib.request.Request(
                f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}',
                data=json.dumps({
                    'system_instruction': {'parts': [{'text': system_prompt}]},
                    'contents': contents,
                }).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                return data['candidates'][0]['content']['parts'][0]['text'].strip()
    except Exception:
        return None
    return None


def _default_suggestions(ar, user=None):
    if ar:
        items = [
            'ما هي التخصصات والأطباء المتاحين؟',
            'أرخص سعر كشف أو أكثر دكتور خبرة؟',
            'عندي ألم في الأسنان، أحجز مع مين؟',
            'كيف أسجل حساب وأحجز موعد؟',
        ]
        if user and getattr(user, 'is_authenticated', False):
            items.insert(0, 'مواعيدي القادمة')
        return items
    items = [
        'Which doctors and specialties are available?',
        'Who has the lowest fee or most experience?',
        'I have a toothache — who should I see?',
        'How do I register and book a visit?',
    ]
    if user and getattr(user, 'is_authenticated', False):
        items.insert(0, 'My upcoming appointments')
    return items


def _doctor_detail_reply(doc, target_date, ar):
    doc_ar_or_en = _tr_doctor_name(doc.user.display_name, ar)
    spec_label = _tr_specialty(doc.specialty.name, ar)
    clinic_label = _tr_clinic(doc.clinic, ar)
    fee_label = _fmt_fee(doc.consultation_fee, ar)

    if target_date.weekday() == 4:
        next_sat = target_date + dt.timedelta(days=1)
        sat_slots = _available_slots_for_date(doc, next_sat)
        if ar:
            slot_hint = (
                f'أول موعد متاح يوم {_fmt_date(next_sat, True)} الساعة {_fmt_time(sat_slots[0]["start_at"], True)}.'
                if sat_slots else
                f'يمكنك اختيار موعد بدءاً من يوم {_fmt_date(next_sat, True)}.'
            )
            return (
                f'بيانات {doc_ar_or_en} — تخصص {spec_label}:\n'
                f'• العيادة: {clinic_label}\n'
                f'• سعر الكشف: {fee_label}\n'
                f'• الخبرة: {doc.years_of_experience} سنة\n'
                f'• يوم الجمعة إجازة أسبوعية، {slot_hint}'
            )
        slot_hint = (
            f'First available slot on {_fmt_date(next_sat, False)} is {_fmt_time(sat_slots[0]["start_at"], False)}.'
            if sat_slots else
            f'Consultations resume on {_fmt_date(next_sat, False)}.'
        )
        return (
            f'{doc_ar_or_en} — {spec_label}:\n'
            f'• Clinic: {clinic_label}\n'
            f'• Consultation Fee: {fee_label}\n'
            f'• Experience: {doc.years_of_experience} years\n'
            f'• Friday is a weekend off day. {slot_hint}'
        )

    avail = _available_slots_for_date(doc, target_date)
    if ar:
        if avail:
            times = '، '.join(_fmt_time(s['start_at'], True) for s in avail[:4])
            avail_line = f'المواعيد المتاحة يوم {_fmt_date(target_date, True)} ({len(avail)} موعد): {times}'
        else:
            avail_line = f'لا توجد مواعيد شاغرة يوم {_fmt_date(target_date, True)} — يمكنك اختيار يوم آخر من السبت إلى الخميس.'
        return (
            f'إليك تفاصيل {doc_ar_or_en} ({spec_label}):\n'
            f'• العيادة: {clinic_label}\n'
            f'• سعر الكشف: {fee_label}\n'
            f'• سنوات الخبرة: {doc.years_of_experience} سنة\n'
            f'• {avail_line}'
        )

    if avail:
        times = ', '.join(_fmt_time(s['start_at'], False) for s in avail[:4])
        avail_line = f'{len(avail)} open slots on {_fmt_date(target_date, False)}: {times}'
    else:
        avail_line = f'No open slots left on {_fmt_date(target_date, False)}; try another day Saturday–Thursday.'
    return (
        f'Here are the details for {doc_ar_or_en} ({spec_label}):\n'
        f'• Clinic: {clinic_label}\n'
        f'• Consultation Fee: {fee_label}\n'
        f'• Experience: {doc.years_of_experience} years\n'
        f'• {avail_line}'
    )


def generate_assistant_reply(message, *, user=None, lang='en', history=None):
    """Inspect live DB state + history and produce a natural bilingual reply."""
    text = (message or '').strip()
    ar = _is_arabic(text, lang)
    norm = _normalize_ar(text)
    today = timezone.localdate()

    specialties = list(Specialty.objects.order_by('sort_order', 'name'))
    doctors = list(
        DoctorProfile.objects
        .filter(approval_status='approved', user__is_active=True)
        .select_related('user', 'specialty')
        .order_by('specialty__sort_order', 'consultation_fee')
    )

    # Optional external LLM when an API key is explicitly provided
    llm_text = _try_llm_reply(
        text, ar=ar, user=user, doctors=doctors,
        specialties=specialties, history=history, today=today,
    )
    if llm_text:
        return {
            'reply': llm_text,
            'actions': [
                {'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'},
                {'label': 'احجز موعداً' if ar else 'Book Appointment', 'action': 'book'},
            ],
            'suggestions': _default_suggestions(ar),
        }

    # Parse date from current message, or inherit from recent conversation history
    explicit_date = _parse_target_date(text, today)
    ctx_doc, ctx_spec, ctx_date = _extract_history_context(history, doctors, specialties, today)
    date_mentioned = any(
        w in norm for w in [
            'today', 'tomorrow', 'day after tomorrow', 'saturday', 'sunday', 'monday',
            'tuesday', 'wednesday', 'thursday', 'friday',
            'النهاردة', 'النهارده', 'اليوم', 'بكرة', 'بكره', 'غدا', 'بعد بكرة',
            'السبت', 'الاحد', 'الاثنين', 'الثلاثاء', 'الاربعاء', 'الخميس', 'الجمعة',
        ]
    ) or bool(re.search(r'\b20\d{2}-\d{2}-\d{2}\b', text))
    target_date = explicit_date if date_mentioned else (ctx_date or today)

    # Detect symptom / specialty / doctor intent in current message
    matched_doc = _find_matching_doctor(norm, doctors)
    matched_spec = _find_matching_specialty(norm, specialties)

    symptom_keywords = [
        'الم', 'وجع', 'تعبان', 'عندي', 'بحس', 'اسنان', 'ضرس', 'لثة', 'بطن', 'معدة', 'مغص',
        'سخونية', 'حمى', 'برد', 'كحة', 'ضغط', 'سكر', 'صداع', 'دوخة', 'عظام', 'ظهر', 'ركبة',
        'كسر', 'مفصل', 'طفل', 'ابني', 'بنتي', 'رضيع', 'حمل', 'حامل', 'ولادة', 'دورة', 'جراحة', 'عملية',
        'فتق', 'زايدة', 'اعراض', 'تخصص مناسب', 'اكشف',
        'pain', 'ache', 'hurt', 'toothache', 'fever', 'cough', 'stomach', 'headache', 'dizzy',
        'fracture', 'back pain', 'knee', 'pregnant', 'pregnancy', 'child', 'baby', 'symptom',
        'which specialty', 'who should i see', 'recommend a doctor',
    ]
    asks_symptom = any(_normalize_ar(k) in norm for k in symptom_keywords)

    asks_hospital_topic = any(_normalize_ar(k) in norm for k in [
        'hospital', 'working hour', 'open', 'close', 'location', 'address', 'contact',
        'support', 'help', 'email', 'register', 'password', 'my appointment', 'my booking',
        'cheapest', 'lowest', 'least expensive', 'most expensive', 'most experienced',
        'female doctor', 'male doctor', 'compare', 'all specialt', 'all doctor', 'all fees',
        'مستشفى', 'ساعات العمل', 'عنوان', 'فين المستشفى', 'تواصل', 'دعم', 'تسجيل', 'باسورد',
        'مواعيدي', 'التخصصات', 'كل الاطباء', 'ارخص', 'اقل سعر', 'اغلى', 'اكثر خبرة', 'دكتورة', 'طبيبة',
    ])

    is_followup = (
        not matched_doc and not matched_spec and not asks_hospital_topic and any(
            _normalize_ar(k) in norm for k in [
                'سعر', 'كام', 'مواعيد', 'متاح', 'فاضي', 'فين', 'عيادة', 'خبرة', 'احجز معاه', 'معاها',
                'بكرة', 'غدا', 'اليوم', 'النهاردة',
                'fee', 'price', 'cost', 'schedule', 'available', 'slots', 'when', 'where', 'clinic',
                'experience', 'book him', 'book her', 'what about', 'how much',
            ]
        )
    )
    if is_followup:
        if ctx_doc:
            matched_doc = ctx_doc
        elif ctx_spec:
            matched_spec = ctx_spec

    # 1) User's own appointments / bookings
    if any(_normalize_ar(k) in norm for k in [
        'my appointment', 'my booking', 'my visit', 'next visit', 'appointment status',
        'مواعيدي', 'حجوزاتي', 'حجزي', 'كشفي', 'حالة الحجز', 'ميعادي',
    ]):
        if user is None:
            return {
                'reply': (
                    'لعرض مواعيدك وحالة الحجز والدفع الخاصة بك، سجّل الدخول أولاً بحسابك.'
                    if ar else
                    'Please sign in first so I can check your personal appointments and payment status.'
                ),
                'actions': [{'label': 'تسجيل الدخول' if ar else 'Sign In', 'action': 'open_login'}],
                'suggestions': _default_suggestions(ar),
            }
        if user.role == 'patient':
            appts = list(
                Appointment.objects.filter(patient__user=user, start_at__gte=timezone.now())
                .exclude(status='cancelled')
                .select_related('doctor__user', 'doctor__specialty')
                .order_by('start_at')[:5]
            )
            if not appts:
                return {
                    'reply': (
                        f'أهلاً {_tr_doctor_name(user.display_name, True, with_title=False)}! '
                        f'لا توجد لديك مواعيد قادمة حالياً. يمكنك حجز موعد في أقل من دقيقة باختيار التخصص والطبيب المناسب.'
                        if ar else
                        f'Hello {user.display_name}! You have no upcoming appointments right now. You can book a visit in under a minute.'
                    ),
                    'actions': [
                        {'label': 'احجز الآن' if ar else 'Book Now', 'action': 'book'},
                        {'label': 'استعراض الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'},
                    ],
                    'suggestions': _default_suggestions(ar),
                }
            lines = []
            for a in appts:
                doc_lbl = _tr_doctor_name(a.doctor.user.display_name, ar)
                spec_lbl = _tr_specialty(a.doctor.specialty.name, ar)
                st_lbl = _tr_status(a.status, ar)
                local_dt = timezone.localtime(a.start_at)
                lines.append(
                    f'• {local_dt.date().isoformat()} — {_fmt_time(local_dt, ar)} | '
                    f'{doc_lbl} ({spec_lbl}) | {st_lbl}'
                )
            return {
                'reply': (
                    'مواعيدك القادمة:\n' + '\n'.join(lines)
                    if ar else
                    'Your upcoming appointments:\n' + '\n'.join(lines)
                ),
                'actions': [{'label': 'لوحة المريض' if ar else 'My Dashboard', 'action': 'open_dashboard'}],
                'suggestions': _default_suggestions(ar),
            }
        return {
            'reply': (
                'يمكنك متابعة الجدول اليومي والمواعيد مباشرة من لوحة التحكم الخاصة بك.'
                if ar else
                'You can view and manage today’s schedule and appointments directly from your portal dashboard.'
            ),
            'actions': [{'label': 'فتح لوحة التحكم' if ar else 'Open Dashboard', 'action': 'open_dashboard'}],
            'suggestions': _default_suggestions(ar),
        }

    # 2) Comparison / ranking queries: cheapest, most expensive, most experienced, female/male
    if any(_normalize_ar(k) in norm for k in [
        'ارخص', 'اقل سعر', 'الاسعار', 'سعر الكشف', 'اغلى', 'خبرة', 'اكثر خبرة', 'افضل',
        'دكتورة', 'ست', 'سيدة', 'طبيبة',
        'cheapest', 'lowest', 'least expensive', 'all fees', 'prices', 'most experienced', 'experience',
        'female doctor', 'male doctor', 'compare',
    ]) and not matched_doc:
        if any(_normalize_ar(k) in norm for k in ['دكتورة', 'ست', 'سيدة', 'طبيبة', 'female']):
            fem = [
                d for d in doctors
                if d.user.display_name.split()[0].lower() in FEMALE_DOCTOR_KEYS
            ]
            lines = [
                f'• {_tr_doctor_name(d.user.display_name, ar)} — {_tr_specialty(d.specialty.name, ar)} '
                f'({_fmt_fee(d.consultation_fee, ar)}، {_tr_clinic(d.clinic, ar)})'
                for d in fem
            ]
            return {
                'reply': (
                    'الطبيبات المتاحات في المستشفى حالياً:\n' + '\n'.join(lines)
                    if ar else
                    'Available female doctors at One Day Hospital:\n' + '\n'.join(lines)
                ),
                'actions': [{'label': 'احجز موعداً' if ar else 'Book Appointment', 'action': 'book'}],
                'suggestions': _default_suggestions(ar),
            }

        if any(_normalize_ar(k) in norm for k in ['خبرة', 'اكثر خبرة', 'most experienced', 'experience']):
            ranked = sorted(doctors, key=lambda d: (-d.years_of_experience, d.consultation_fee))
            lines = [
                f'• {_tr_doctor_name(d.user.display_name, ar)} ({_tr_specialty(d.specialty.name, ar)}) — '
                + (f'{d.years_of_experience} سنة خبرة، كشف {_fmt_fee(d.consultation_fee, True)}'
                   if ar else f'{d.years_of_experience} yrs experience, {_fmt_fee(d.consultation_fee, False)}')
                for d in ranked[:4]
            ]
            return {
                'reply': (
                    'الأطباء الأعلى خبرة لدينا:\n' + '\n'.join(lines)
                    if ar else
                    'Our most experienced doctors:\n' + '\n'.join(lines)
                ),
                'actions': [{'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'}],
                'suggestions': _default_suggestions(ar),
            }

        ranked_fee = sorted(doctors, key=lambda d: (d.consultation_fee, -d.years_of_experience))
        lines = [
            f'• {_tr_doctor_name(d.user.display_name, ar)} ({_tr_specialty(d.specialty.name, ar)}): '
            f'{_fmt_fee(d.consultation_fee, ar)} — {_tr_clinic(d.clinic, ar)}'
            for d in ranked_fee
        ]
        cheapest = ranked_fee[0] if ranked_fee else None
        intro = (
            f'أقل سعر كشف حالياً هو {_fmt_fee(cheapest.consultation_fee, True)} مع '
            f'{_tr_doctor_name(cheapest.user.display_name, True)} ({_tr_specialty(cheapest.specialty.name, True)}).'
            if (ar and cheapest) else
            f'The lowest consultation fee is {_fmt_fee(cheapest.consultation_fee, False)} with '
            f'{_tr_doctor_name(cheapest.user.display_name, False)} ({_tr_specialty(cheapest.specialty.name, False)}).'
            if cheapest else ''
        )
        return {
            'reply': (
                f'{intro}\n\nقائمة أسعار الكشف لجميع التخصصات:\n' + '\n'.join(lines)
                if ar else
                f'{intro}\n\nConsultation fees across all specialties:\n' + '\n'.join(lines)
            ),
            'actions': [{'label': 'احجز الآن' if ar else 'Book Now', 'action': 'book'}],
            'suggestions': _default_suggestions(ar),
        }

    # 3) Direct doctor question or follow-up on a doctor
    if matched_doc:
        reply = _doctor_detail_reply(matched_doc, target_date, ar)
        return {
            'reply': reply,
            'actions': [
                {'label': 'احجز مع هذا الطبيب' if ar else 'Book This Doctor', 'action': 'book', 'doctor_id': matched_doc.pk},
                {'label': 'كل الأطباء' if ar else 'All Doctors', 'action': 'open_doctors'},
            ],
            'suggestions': (
                ['ما هي طريقة الدفع وتأكيد الحجز؟', 'هل هناك أطباء آخرون؟']
                if ar else
                ['How do I pay & confirm?', 'Show all other doctors']
            ),
        }

    # 4) Symptom triage OR specialty question
    if matched_spec:
        spec_docs = [d for d in doctors if d.specialty_id == matched_spec.pk]
        spec_lbl = _tr_specialty(matched_spec.name, ar)
        if spec_docs:
            doc = spec_docs[0]
            avail = [] if target_date.weekday() == 4 else _available_slots_for_date(doc, target_date)
            doc_lbl = _tr_doctor_name(doc.user.display_name, ar)
            fee_lbl = _fmt_fee(doc.consultation_fee, ar)
            clinic_lbl = _tr_clinic(doc.clinic, ar)
            if ar:
                prefix = (
                    f'بناءً على الأعراض أو طلبك، التخصص الأنسب لك هو **{spec_lbl}**.\n'
                    if asks_symptom else
                    f'تفاصيل قسم **{spec_lbl}** في مستشفى اليوم الواحد:\n'
                )
                slot_text = (
                    f'المواعيد المتاحة ({_fmt_date(target_date, True)}): ' + '، '.join(_fmt_time(s['start_at'], True) for s in avail[:3])
                    if avail else
                    ('الجمعة إجازة، أقرب مواعيد متاحة من السبت للخميس (9 صباحاً – 2 ظهراً).'
                     if target_date.weekday() == 4 else
                     f'لا توجد مواعيد متاحة يوم {_fmt_date(target_date, True)}، يمكنك اختيار يوم آخر من السبت إلى الخميس.')
                )
                emergency_note = (
                    '\n\nملاحظة: إذا كنت تشعر بألم حاد أو أعراض طارئة، يُرجى التوجه لقسم الطوارئ فوراً.'
                    if asks_symptom else ''
                )
                return {
                    'reply': (
                        f'{prefix}'
                        f'• الطبيب المختص: {doc_lbl}\n'
                        f'• العيادة: {clinic_lbl}\n'
                        f'• سعر الكشف: {fee_lbl} | الخبرة: {doc.years_of_experience} سنة\n'
                        f'• {slot_text}{emergency_note}'
                    ),
                    'actions': [
                        {'label': f'احجز في قسم {spec_lbl}', 'action': 'book', 'doctor_id': doc.pk},
                    ],
                    'suggestions': ['كم سعر الكشف؟', 'مواعيد بكرة إيه؟', 'شروط التسجيل في الموقع'],
                }

            prefix = (
                f'Based on what you described, the best specialty for you is **{spec_lbl}**.\n'
                if asks_symptom else
                f'Here is our **{spec_lbl}** department overview:\n'
            )
            slot_text = (
                f'Available slots on {_fmt_date(target_date, False)}: ' + ', '.join(_fmt_time(s['start_at'], False) for s in avail[:3])
                if avail else
                ('Friday is a weekend off day; consultations run Saturday–Thursday (9 AM – 2 PM).'
                 if target_date.weekday() == 4 else
                 f'No open slots left on {_fmt_date(target_date, False)}; try another day Saturday–Thursday.')
            )
            emergency_note = (
                '\n\nNote: If symptoms feel severe or urgent, please go straight to emergency care.'
                if asks_symptom else ''
            )
            return {
                'reply': (
                    f'{prefix}'
                    f'• Doctor: {doc_lbl}\n'
                    f'• Clinic: {clinic_lbl}\n'
                    f'• Fee: {fee_lbl} | Experience: {doc.years_of_experience} years\n'
                    f'• {slot_text}{emergency_note}'
                ),
                'actions': [
                    {'label': f'Book {spec_lbl}', 'action': 'book', 'doctor_id': doc.pk},
                ],
                'suggestions': ["What are tomorrow's slots?", 'How do I book?', 'Show all specialties'],
            }

    # 4b) Clinical symptom detected for a specialty not currently listed in DB
    symptom_spec_name = _find_symptom_specialty_name(norm)
    if symptom_spec_name and not matched_spec:
        spec_lbl = _tr_specialty(symptom_spec_name, ar)
        avail_specs = '، '.join(_tr_specialty(s.name, True) for s in specialties) if ar else ', '.join(s.name for s in specialties)
        return {
            'reply': (
                f'بناءً على الأعراض التي وصفتها، التخصص الطبي الأنسب لحالتك هو **{spec_lbl}**.\n'
                f'التخصصات المفعلة حالياً في المستشفى هي: {avail_specs}. '
                f'إذا كانت الأعراض حادة أو طارئة يُنصح بالتوجه لقسم الطوارئ فوراً، أو يمكنك التواصل مع الدعم عبر samaelsheikh2006@gmail.com.'
                if ar else
                f'Based on your symptoms, the right medical specialty is **{spec_lbl}**.\n'
                f'Currently active specialties at the hospital are: {avail_specs}. '
                f'If symptoms feel urgent, please go to Emergency Care right away, or contact support at samaelsheikh2006@gmail.com.'
            ),
            'actions': [{'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'}],
            'suggestions': _default_suggestions(ar, user),
        }

    # 5) All specialties & doctors overview
    if any(_normalize_ar(k) in norm for k in [
        'تخصص', 'التخصصات', 'اقسام', 'الأقسام', 'دكاترة', 'الأطباء', 'الاطباء', 'مين عندكم',
        'specialty', 'specialties', 'department', 'doctors', 'who works', 'available doctors',
    ]):
        lines = [
            f'• {_tr_specialty(d.specialty.name, ar)}: {_tr_doctor_name(d.user.display_name, ar)} '
            f'({_fmt_fee(d.consultation_fee, ar)} — {_tr_clinic(d.clinic, ar)})'
            for d in doctors
        ]
        return {
            'reply': (
                'التخصصات والأطباء المتاحون في مستشفى اليوم الواحد:\n' + '\n'.join(lines) +
                '\n\nمواعيد الكشف يومياً من السبت للخميس (9:00 ص – 2:00 م)، والجمعة إجازة.'
                if ar else
                'Available specialties and doctors at One Day Hospital:\n' + '\n'.join(lines) +
                '\n\nConsultation hours: Saturday–Thursday, 9:00 AM – 2:00 PM (Friday off).'
            ),
            'actions': [
                {'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'},
                {'label': 'احجز الآن' if ar else 'Book Now', 'action': 'book'},
            ],
            'suggestions': _default_suggestions(ar),
        }

    # 6) Registration, Password & Validation rules
    if any(_normalize_ar(k) in norm for k in [
        'تسجيل', 'حساب', 'باسورد', 'كلمة سر', 'كلمة المرور', 'رقم قومي', 'تليفون', 'موبايل',
        'ايميل', 'جيميل', 'شروط', 'رمز التحقق', 'اوتي بي', 'otp', 'complete profile', 'ملف',
        'register', 'sign up', 'signup', 'login', 'password', 'gmail', 'national id', 'phone',
        'validation', 'constraint', 'verify',
    ]):
        return {
            'reply': (
                'شروط إنشاء الحساب وتسجيل الدخول في الموقع:\n'
                '• البريد الإلكتروني: حساب @gmail.com فقط وبدون أي نقطة (.) قبل @gmail.com (مثال: name@gmail.com)، ولا يتكرر.\n'
                '• الرقم القومي: 14 رقماً بالضبط ولا يتكرر لحساب آخر.\n'
                '• رقم الهاتف: 11 رقماً مصرياً يبدأ بـ 010 أو 011 أو 012 أو 015 ولا يتكرر.\n'
                '• كلمة المرور: 8 أحرف على الأقل وتحتوي على حرف كبير (A-Z) وحرف صغير (a-z) ورقم (0-9) وعلامة مميزة مثل \\.\n'
                '• بعد التسجيل يتم إرسال رمز تحقق لبريدك الإلكتروني لتفعيل الحساب.'
                if ar else
                'Account registration & validation rules on One Day Hospital:\n'
                '• Email: @gmail.com only with NO dots before @gmail.com (e.g. name@gmail.com), and must be unique.\n'
                '• National ID: exactly 14 digits and unique across accounts.\n'
                '• Phone Number: 11 Egyptian digits starting with 010, 011, 012, or 015, and must be unique.\n'
                '• Password: at least 8 characters with uppercase (A-Z), lowercase (a-z), digit (0-9), and a symbol like \\.\n'
                '• After registering, verify your email with the 6-digit code sent to your Gmail.'
            ),
            'actions': [
                {'label': 'إنشاء حساب' if ar else 'Register', 'action': 'open_register'},
                {'label': 'تسجيل الدخول' if ar else 'Sign In', 'action': 'open_login'},
            ],
            'suggestions': _default_suggestions(ar),
        }

    # 7) How to book, payment, cancel
    if any(_normalize_ar(k) in norm for k in [
        'حجز', 'احجز', 'دفع', 'ادفع', 'انستاباي', 'انستا باي', 'فودافون كاش', 'الغي', 'الغاء',
        'تعديل', 'مواعيد بكرة', 'بكرة',
        'book', 'booking', 'reserve', 'pay', 'payment', 'instapay', 'vodafone', 'cash', 'cancel', 'reschedule',
    ]):
        return {
            'reply': (
                'خطوات حجز موعد في مستشفى اليوم الواحد:\n'
                '1. اختر التخصص والطبيب المناسب من صفحة «احجز موعداً».\n'
                '2. حدد التاريخ (من السبت للخميس، حتى 30 يوماً قادماً) والوقت المناسب.\n'
                '3. اختر طريقة الدفع: نقداً في الاستقبال، أو أونلاين عبر InstaPay / Vodafone Cash / البطاقة لتأكيد الحجز.\n'
                '4. يمكنك تعديل الموعد أو إلغاؤه مجاناً من لوحة المريض قبل الموعد بساعتين على الأقل.'
                if ar else
                'How booking & payment work at One Day Hospital:\n'
                '1. Pick your specialty and doctor from "Book Appointment".\n'
                '2. Select any available Saturday–Thursday date (up to 30 days ahead) and time slot.\n'
                '3. Choose Pay Cash at Reception or Pay Online via InstaPay / Vodafone Cash / Card to confirm.\n'
                '4. You can reschedule or cancel free of charge from your Patient Dashboard at least 2 hours before the visit.'
            ),
            'actions': [
                {'label': 'احجز موعداً الآن' if ar else 'Book Appointment', 'action': 'book'},
                {'label': 'لوحة التحكم' if ar else 'My Dashboard', 'action': 'open_dashboard'},
            ],
            'suggestions': _default_suggestions(ar),
        }

    # 8) Hospital hours, location, IT Support & Contact Us
    if any(_normalize_ar(k) in norm for k in [
        'ساعات', 'مواعيد العمل', 'بتفتحوا', 'امتى', 'الجمعة', 'عنوان', 'فين المستشفى', 'موقع',
        'تواصل', 'دعم', 'مشكلة', 'شكوى', 'مساعدة', 'ايميل الدعم', 'طوارئ',
        'hour', 'open', 'close', 'friday', 'location', 'address', 'contact', 'support', 'help',
        'issue', 'emergency', 'email support',
    ]):
        return {
            'reply': (
                'بيانات التواصل وساعات العمل — مستشفى اليوم الواحد:\n'
                '• ساعات عمل المستشفى: 8:00 ص – 10:00 م.\n'
                '• مواعيد العيادات والكشف: السبت إلى الخميس من 9:00 ص – 2:00 م (الجمعة إجازة).\n'
                '• العنوان: مستشفى دمنهور الجامعي، دمنهور، البحيرة، مصر.\n'
                '• الدعم الفني والتواصل (IT Support / Help): samaelsheikh2006@gmail.com أو عبر زر «تواصل معنا» أسفل الصفحة (تصل الرسالة مباشرة لبريد الدعم).'
                if ar else
                'One Day Hospital Hours & Support:\n'
                '• Hospital Building Hours: 8:00 AM – 10:00 PM.\n'
                '• Doctor Consultation Slots: Saturday–Thursday, 9:00 AM – 2:00 PM (Friday off).\n'
                '• Address: One Day Hospital, Damanhour University Hospital, Damanhour, Beheira, Egypt.\n'
                '• IT Support / Help & Contact Us: samaelsheikh2006@gmail.com — or submit the Contact Us form and your message goes directly to our support email.'
            ),
            'actions': [
                {'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'},
                {'label': 'احجز الآن' if ar else 'Book Now', 'action': 'book'},
            ],
            'suggestions': _default_suggestions(ar),
        }

    # 9) Greetings, thanks, and identity/capabilities ("ChatGPT style")
    if any(_normalize_ar(k) in norm for k in [
        'سلام', 'اهلا', 'أهلا', 'مرحبا', 'ازيك', 'إزيك', 'صباح', 'مساء', 'عامل ايه', 'مين انت',
        'انت مين', 'بتعمل ايه', 'مساعدة', 'ساعدني',
        'hi', 'hello', 'hey', 'good morning', 'good evening', 'how are you', 'who are you',
        'what can you do', 'thank', 'thanks', 'شكرا', 'متشكر', 'تسلم',
    ]):
        if any(_normalize_ar(k) in norm for k in ['thank', 'thanks', 'شكرا', 'متشكر', 'تسلم']):
            return {
                'reply': (
                    'العفو، تحت أمرك دائماً! لو عندك أي استفسار عن الأعراض، الأطباء، الأسعار، أو حجز المواعيد أنا هنا لمساعدتك في أي وقت.'
                    if ar else
                    "You're very welcome! Let me know anytime if you need help choosing a doctor, checking live slots, or managing a booking."
                ),
                'actions': [{'label': 'احجز موعداً' if ar else 'Book Appointment', 'action': 'book'}],
                'suggestions': _default_suggestions(ar),
            }
        name_greeting = ''
        if user and getattr(user, 'display_name', ''):
            nm = _tr_doctor_name(user.display_name, ar, with_title=False)
            name_greeting = f' يا {nm}' if ar else f', {nm}'
        return {
            'reply': (
                f'أهلاً بك{name_greeting}! أنا المساعد الذكي لمستشفى اليوم الواحد.\n'
                f'يمكنك التحدث معي بشكل طبيعي تماماً وسأساعدك فوراً في:\n'
                f'• ترشيح التخصص والطبيب المناسب بناءً على الأعراض التي تشعر بها\n'
                f'• معرفة أسعار الكشف، العيادات، الخبرة، والمواعيد المتاحة لحظياً\n'
                f'• متابعة مواعيدك وشرح خطوات الحجز والتسجيل والدعم الفني'
                if ar else
                f'Hello{name_greeting}! I am the smart AI Assistant for One Day Hospital.\n'
                f'You can chat with me naturally and I will help you right away with:\n'
                f'• Recommending the right specialty & doctor based on your symptoms\n'
                f'• Checking consultation fees, clinics, experience, and live available slots\n'
                f'• Reviewing your appointments, booking steps, account rules, and support'
            ),
            'actions': [
                {'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'},
                {'label': 'احجز موعداً' if ar else 'Book Appointment', 'action': 'book'},
            ],
            'suggestions': _default_suggestions(ar),
        }

    # 10) Thoughtful general fallback strictly in the user's language
    return {
        'reply': (
            f'أهلاً بك! فهمت رسالتك، وأنا هنا خصيصاً لمساعدتك في كل ما يتعلق بمستشفى اليوم الواحد ({len(specialties)} تخصصات و{len(doctors)} أطباء).\n'
            f'جرّب أن تكتب لي مثلاً:\n'
            f'• الأعراض التي تشعر بها (مثل: «عندي صداع ودوخة» أو «وجع في الركبة»)\n'
            f'• السؤال عن دكتور معين أو أرخص كشف أو المواعيد المتاحة بكرة\n'
            f'• خطوات الحجز، شروط التسجيل، أو التواصل مع الدعم الفني'
            if ar else
            f'I read your message! I specialize in everything related to One Day Hospital ({len(specialties)} specialties and {len(doctors)} doctors).\n'
            f'Try asking me things like:\n'
            f'• Your symptoms (e.g., "I have knee pain" or "My child has a fever")\n'
            f'• A specific doctor, lowest fee, most experienced specialist, or tomorrow’s slots\n'
            f'• Booking steps, account registration rules, or IT support'
        ),
        'actions': [
            {'label': 'تصفح الأطباء' if ar else 'Browse Doctors', 'action': 'open_doctors'},
            {'label': 'احجز موعداً' if ar else 'Book Appointment', 'action': 'book'},
        ],
        'suggestions': _default_suggestions(ar),
    }
