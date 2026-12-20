import re
from typing import Optional

def convert_farsi_digits(text):
    return text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))

def normalize_phone_number(phone: str) -> Optional[str]:
    phone = convert_farsi_digits(phone)
    phone = re.sub(r'[\s\-\.\(\)\+]', '', phone)

    if phone.startswith('00'):
        phone = phone[2:]

    if phone.startswith('0'):
        phone = '98' + phone[1:]

    elif phone.startswith('9') and not phone.startswith('98'):
        phone = '98' + phone

    pattern = re.compile(r"^(\d{7,15})$")
    match = pattern.match(phone)

    if match:
        return match.group(1)
    return None