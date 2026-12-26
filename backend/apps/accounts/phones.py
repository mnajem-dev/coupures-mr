"""Format unique des numéros de téléphone : +222XXXXXXXX (même règle que mobile/src/forms.ts)."""

import re

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize_phone(raw):
    """Renvoie le numéro au format international, ou None s'il est invalide."""
    # Les marques de direction accompagnent souvent un numéro copié depuis un texte arabe.
    phone = re.sub(r"[\s().\-\u200e\u200f\u2066-\u2069]", "", raw.translate(ARABIC_DIGITS))
    phone = re.sub(r"^00", "+", phone)
    if re.fullmatch(r"[0-9]{8}", phone):
        return f"+222{phone}"
    return phone if re.fullmatch(r"\+[0-9]{8,15}", phone) else None
