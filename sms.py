# language: Python 3.11, file: sms.py, target: Termux/Linux
from config import SMS_PROVIDER

def send_otp(target: str, code: str, purpose: str) -> bool:
    if SMS_PROVIDER == "console":
        print(f"\n[OTP] {purpose} -> {target} : {code}\n")
        return True
    print(f"[sms] provider={SMS_PROVIDER} not implemented, code={code}")
    return False
