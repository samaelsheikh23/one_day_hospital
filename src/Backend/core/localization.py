"""Arabic display names for the directory and the hospital assistant."""

import re

# Prefer the conventional spellings of Egyptian names over phonetic conversion.
_NAMES = {
    'abd elkader': 'عبد القادر',
    'abd el kader': 'عبد القادر',
    'abdelkader': 'عبد القادر',
    'abd elrahman': 'عبد الرحمن',
    'abdelrahman': 'عبد الرحمن',
    'abdallah': 'عبد الله',
    'el-sayed': 'السيد',
    'elsayed': 'السيد',
    'el sayed': 'السيد',
    'el-masry': 'المصري',
    'muhammed': 'محمد',
    'mohamed': 'محمد',
    'mohammed': 'محمد',
    'muhammad': 'محمد',
    'amr': 'عمرو',
    'abdo': 'عبده',
    'basmala': 'بسملة',
    'attia': 'عطية',
    'ahmed': 'أحمد',
    'ahmad': 'أحمد',
    'hassan': 'حسن',
    'mona': 'منى',
    'laila': 'ليلى',
    'adel': 'عادل',
    'karim': 'كريم',
    'nabil': 'نبيل',
    'sara': 'سارة',
    'mahmoud': 'محمود',
    'omar': 'عمر',
    'farouk': 'فاروق',
    'youssef': 'يوسف',
    'ali': 'علي',
    'nour': 'نور',
    'ibrahim': 'إبراهيم',
    'nadia': 'نادية',
    'hany': 'هاني',
    'soliman': 'سليمان',
    'tarek': 'طارق',
    'mansour': 'منصور',
    'salma': 'سلمى',
    'dina': 'دينا',
    'khalil': 'خليل',
    'sherif': 'شريف',
    'gamal': 'جمال',
    'walid': 'وليد',
    'samy': 'سامي',
    'sama': 'سما',
    'elsheikh': 'الشيخ',
    'mariam': 'مريم',
    'mostafa': 'مصطفى',
    'hossam': 'حسام',
    'hussein': 'حسين',
    'yasser': 'ياسر',
    'hana': 'هنا',
    'aya': 'آية',
    'fatma': 'فاطمة',
    'khaled': 'خالد',
    'malak': 'ملك',
    'eman': 'إيمان',
    'yasmine': 'ياسمين',
    'reem': 'ريم',
}
_NAME_PARTS = re.compile(r'\b(?:' + '|'.join(map(re.escape, sorted(_NAMES, key=len, reverse=True))) + r')\b')
_SOUNDS = {
    'sh': 'ش',
    'kh': 'خ',
    'gh': 'غ',
    'ph': 'ف',
    'th': 'ث',
    'ch': 'تش',
    'ee': 'ي',
    'oo': 'و',
    'ou': 'و',
    'aa': 'ا',
    'ai': 'اي',
}
_LETTERS = str.maketrans(
    dict(
        zip(
            'abcdefghijklmnopqrstuvwxyz',
            [
                'ا',
                'ب',
                'ك',
                'د',
                'ي',
                'ف',
                'ج',
                'ه',
                'ي',
                'ج',
                'ك',
                'ل',
                'م',
                'ن',
                'و',
                'ب',
                'ق',
                'ر',
                'س',
                'ت',
                'و',
                'ف',
                'و',
                'كس',
                'ي',
                'ز',
            ],
        )
    )
)


def arabic_display_name(name):
    """Transliterate for display only. Never change an account or a search identifier."""

    def phonetic(match):
        word = match.group()
        if word.startswith('el'):
            word = 'ال' + word[2:]
        word = re.sub(r'([a-z])\1', r'\1', word)
        for pair, sound in _SOUNDS.items():
            word = word.replace(pair, sound)
        return word.translate(_LETTERS)

    clean = name.strip().lower()
    known = _NAME_PARTS.sub(lambda m: _NAMES[m.group()], clean)
    return re.sub('[a-z]+', phonetic, known)


def arabic_doctor_name(name):
    return arabic_display_name(re.sub(r'^dr\.?\s+', '', name.strip(), flags=re.IGNORECASE))
