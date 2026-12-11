"""Database-backed bilingual (Arabic / English) hospital assistant service."""

import datetime as dt
import re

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


def _is_arabic(text, preferred_lang=None):
    if re.search(r'[\u0600-\u06FF]', text or ''):
        return True
    if preferred_lang == 'ar' and not re.search(r'[A-Za-z]', text or ''):
        return True
    return preferred_lang == 'ar' and (text or '').strip() == ''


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


def generate_assistant_reply(message, *, user=None, lang='en'):
    """Inspect live DB state and produce a helpful reply + quick actions."""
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
    wants_tomorrow = any(k in text_l for k in ('tomorrow', 'بكرة', 'بكره', 'غدا', 'غداً'))
    target_date = today + dt.timedelta(days=1) if wants_tomorrow else today
    if target_date.weekday() == 4 and not any(k in text_l for k in ('friday', 'الجمعة', 'الجمعه')):
        # Friday is normally off; still check, and if empty we can mention Saturday.
        pass

    actions = []
    suggestions = _default_suggestions(ar, user)

    # 1. Greetings / Help
    if not text or re.fullmatch(
        r'(hi|hello|hey|help|menu|start|اهلا|أهلا|مرحبا|السلام عليكم|ازيك|مساعدة|مساعده)[!؟?.\s]*',
        text_l,
    ):
        if ar:
            reply = (
                f'أهلاً بك في مساعد **{hospital_name}** 👋\n'
                f'أقدر أساعدك في:\n'
                f'• معرفة التخصصات ({len(specialties)}) والأطباء ({len(doctors)}) وأسعار الكشف\n'
                f'• فحص المواعيد المتاحة اليوم أو غداً\n'
                f'• خطوات الحجز، الإلغاء، الدفع بالاستقبال، وتسجيل الدخول بالـ OTP\n'
                + ('• متابعة مواعيدك المسجلة' if user and user.is_authenticated else '')
            )
        else:
            reply = (
                f'Welcome to the **{hospital_name}** Assistant 👋\n'
                f'I can help you with:\n'
                f'• Browsing our {len(specialties)} specialties and {len(doctors)} doctors with fees\n'
                f'• Checking open appointment slots for today or tomorrow\n'
                f'• Booking, rescheduling, cancellation, and reception payment info\n'
                + ('• Viewing your upcoming appointments' if user and user.is_authenticated else '')
            )
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 2. User's own appointments
    if any(k in text_l for k in ('my appointment', 'my booking', 'upcoming', 'مواعيدي', 'حجوزاتي', 'حجزي')):
        if not user or not user.is_authenticated:
            reply = (
                'سجّل الدخول الأول (بالإيميل أو برقم الموبايل + OTP) عشان أقدر أعرضلك مواعيدك الحالية.'
                if ar else
                'Please sign in first (with email or Phone + OTP) so I can look up your appointments.'
            )
            actions.append({
                'label': 'تسجيل الدخول' if ar else 'Sign In',
                'type': 'route',
                'route': 'login',
            })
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
                    'معندكش مواعيد قادمة حالياً. تحب تحجز موعد جديد؟'
                    if ar else
                    'You have no upcoming appointments right now. Would you like to book one?'
                )
                actions.append({
                    'label': 'استعراض الأطباء' if ar else 'Browse Doctors',
                    'type': 'portal_tab',
                    'tab': 'doctors',
                })
                return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
            lines = []
            for a in appts:
                dt_str = timezone.localtime(a.start_at).strftime('%Y-%m-%d %I:%M %p')
                lines.append(
                    f'• {a.code} — د. {a.doctor.user.display_name} ({a.doctor.specialty.name}) | {dt_str} [{a.status}]'
                    if ar else
                    f'• {a.code} — Dr. {a.doctor.user.display_name} ({a.doctor.specialty.name}) | {dt_str} [{a.status}]'
                )
            reply = (
                'مواعيدك القادمة:\n' + '\n'.join(lines)
                if ar else
                'Your upcoming appointments:\n' + '\n'.join(lines)
            )
            actions.append({
                'label': 'عرض مواعيدي' if ar else 'My Appointments',
                'type': 'portal_tab',
                'tab': 'appointments',
            })
            return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

        # Staff / Doctor summary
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

    # 3. Specific Doctor matched
    matched_docs = _match_doctors(text_l, doctors)
    if matched_docs:
        lines = []
        for doc in matched_docs[:4]:
            avail = _available_slots_for_date(doc, target_date)
            days_lbl = _doctor_working_days_label(doc, ar)
            if ar:
                slot_note = f'{len(avail)} موعد متاح بتاريخ {target_date}' if avail else f'لا توجد مواعيد متاحة بتاريخ {target_date}'
                lines.append(
                    f'• **د. {doc.user.display_name}** ({doc.specialty.name})\n'
                    f'  الكشف: {doc.consultation_fee} {currency} | العيادة: {doc.clinic or "العيادة الرئيسية"} | الأيام: {days_lbl}\n'
                    f'  ({slot_note})'
                )
                actions.append({'label': f'حجز مع د. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
            else:
                slot_note = f'{len(avail)} open slots on {target_date}' if avail else f'No open slots on {target_date}'
                lines.append(
                    f'• **Dr. {doc.user.display_name}** ({doc.specialty.name})\n'
                    f'  Fee: {doc.consultation_fee} {currency} | Clinic: {doc.clinic or "Main Clinic"} | Days: {days_lbl}\n'
                    f'  ({slot_note})'
                )
                actions.append({'label': f'Book Dr. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
        reply = '\n'.join(lines)
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 4. Specific Specialty matched
    matched_sp = _match_specialty(text_l, specialties)
    if matched_sp:
        sp_docs = [d for d in doctors if d.specialty_id == matched_sp.pk]
        if not sp_docs:
            reply = (
                f'قسم {matched_sp.name} متاح، لكن لا يوجد أطباء متاحين حالياً.'
                if ar else
                f'{matched_sp.name} is active, but there are currently no available doctors.'
            )
            return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
        lines = []
        for doc in sp_docs[:5]:
            avail = _available_slots_for_date(doc, target_date)
            if ar:
                lines.append(
                    f'• د. {doc.user.display_name} — {doc.consultation_fee} {currency} ({doc.clinic or "عيادة"}) | {len(avail)} موعد متاح يوم {target_date}'
                )
                actions.append({'label': f'د. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
            else:
                lines.append(
                    f'• Dr. {doc.user.display_name} — {doc.consultation_fee} {currency} ({doc.clinic or "Clinic"}) | {len(avail)} open slots on {target_date}'
                )
                actions.append({'label': f'Dr. {doc.user.display_name}', 'type': 'doctor', 'doctor_id': str(doc.pk)})
        actions.append({
            'label': f'عرض قسم {matched_sp.name}' if ar else f'Filter {matched_sp.name}',
            'type': 'specialty',
            'specialty': matched_sp.name,
        })
        header = (
            f'أطباء قسم **{matched_sp.name}**:' if ar else f'Doctors in **{matched_sp.name}**:'
        )
        return {'reply': f'{header}\n' + '\n'.join(lines), 'actions': actions, 'suggestions': suggestions}

    # 5. Booking / Cancel / Reschedule / Payment / How-to-book (must precede generic "appointment" / "slot" overview)
    if any(k in text_l for k in ('how to book', 'how do i book', 'cancel', 'reschedul', 'pay', 'cash', 'card', 'receipt',
                                 'إزاي أحجز', 'ازاي احجز', 'إزاي احجز', 'ازاي أحجز', 'طريقة الحجز', 'خطوات الحجز',
                                 'حجز', 'احجز', 'أحجز', 'الغاء', 'إلغاء', 'الغي', 'ألغي',
                                 'تاجيل', 'تأجيل', 'تعديل', 'دفع', 'كاش', 'فيزا')):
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
            actions.append({
                'label': 'سجّل للحجز' if ar else 'Sign In to Book',
                'type': 'route',
                'route': 'login',
            })
        elif user.role == User.Role.PATIENT:
            actions.append({
                'label': 'استعراض الأطباء' if ar else 'Browse Doctors',
                'type': 'portal_tab',
                'tab': 'doctors',
            })
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 6. Specialties list
    if any(k in text_l for k in ('specialt', 'department', 'تخصص', 'قسم', 'اقسام', 'أقسام', 'عيادات')):
        counts = {}
        for d in doctors:
            counts[d.specialty_id] = counts.get(d.specialty_id, 0) + 1
        lines = [
            (f'• {sp.name} ({counts.get(sp.pk, 0)} طبيب)' if ar else f'• {sp.name} ({counts.get(sp.pk, 0)} doctors)')
            for sp in specialties
        ]
        reply = (
            f'التخصصات الطبية المتوفرة في {hospital_name}:\n' + '\n'.join(lines)
            if ar else
            f'Available medical specialties at {hospital_name}:\n' + '\n'.join(lines)
        )
        for sp in specialties[:3]:
            actions.append({'label': sp.name, 'type': 'specialty', 'specialty': sp.name})
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 7. Doctors / Fees / Slots overview
    if any(k in text_l for k in ('doctor', 'fee', 'price', 'cost', 'slot', 'available', 'today', 'tomorrow',
                                 'دكتور', 'دكاترة', 'أطباء', 'اطباء', 'سعر', 'اسعار', 'أسعار', 'كشف', 'رسوم',
                                 'تكلفة', 'بكام', 'كام', 'موعد', 'مواعيد', 'متاح', 'النهارده', 'بكرة', 'بكره', 'غدا')):
        check_date = target_date
        # If Friday and user didn't specifically ask for Friday, peek at Saturday too so they see open slots
        note_day = ''
        if check_date.weekday() == 4:
            check_date = check_date + dt.timedelta(days=1)
            note_day = (
                f' (الجمعة إجازة، دي المواعيد ليوم السبت {check_date})'
                if ar else
                f' (Friday is off; showing Saturday {check_date})'
            )
        lines = []
        for doc in doctors[:6]:
            avail = _available_slots_for_date(doc, check_date)
            if ar:
                lines.append(
                    f'• د. {doc.user.display_name} ({doc.specialty.name}) — {doc.consultation_fee} {currency} | {len(avail)} موعد متاح'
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
            f'الأطباء والمواعيد المتاحة بتاريخ {check_date}{note_day}:'
            if ar else
            f'Doctors & open slots for {check_date}{note_day}:'
        )
        return {'reply': f'{header}\n' + '\n'.join(lines), 'actions': actions, 'suggestions': suggestions}

    # 8. Hospital location / hours / contact
    if any(k in text_l for k in ('address', 'location', 'where', 'working hour', 'open', 'contact', 'support',
                                 'عنوان', 'مكان', 'فين', 'تواصل', 'ساعات', 'مواعيد العمل', 'شغالين', 'مفتوح')):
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

    # 8. Login / OTP / Register / National ID
    if any(k in text_l for k in ('login', 'otp', 'phone', 'register', 'signup', 'national',
                                 'دخول', 'تسجيل', 'موبايل', 'تليفون', 'هاتف', 'كود', 'قومي', 'حساب')):
        reply = (
            'تقدر تسجّل الدخول بطريقتين:\n'
            '• الإيميل وكلمة المرور\n'
            '• رقم التليفون + كود تحقق OTP من 6 أرقام\n'
            'والمستخدمين الجدد يقدروا يسجلوا حساب مريض ويستكملوا الرقم القومي (14 رقم) وبياناتهم الطبية في خطوة Complete Profile.'
            if ar else
            'You can sign in using two methods:\n'
            '• Email & Password\n'
            '• Phone Number + 6-digit OTP verification\n'
            'New patients can register and complete their 14-digit National ID & medical basics in Complete Profile.'
        )
        actions.append({'label': 'صفحة الدخول' if ar else 'Go to Login', 'type': 'route', 'route': 'login'})
        actions.append({'label': 'إنشاء حساب' if ar else 'Create Account', 'type': 'route', 'route': 'register'})
        return {'reply': reply, 'actions': actions, 'suggestions': suggestions}

    # 9. Fallback helpful reply
    reply = (
        f'أنا مساعد **{hospital_name}** الذكي. اسألني عن التخصصات، أسعار الكشف، مواعيد دكتور معين، خطوات الحجز، أو مواعيدك!'
        if ar else
        f'I am the **{hospital_name}** Assistant. Ask me about specialties, doctor fees, available slots, booking steps, or your appointments!'
    )
    return {'reply': reply, 'actions': actions, 'suggestions': suggestions}
