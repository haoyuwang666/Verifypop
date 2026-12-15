"""Find verification codes and sign-in links in an email.

The rules are deliberately strict: an email only counts when it clearly *delivers*
a code or a sign-in/verify link. Login alerts ("new sign-in", "成功登录"), promo
codes, order numbers, addresses, dates and phone numbers are ignored.

Pure Python, no Windows dependencies, so it can be unit tested anywhere.
"""
from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass, field
from email.header import decode_header, make_header
from email.message import Message
from email.utils import parseaddr

# ---- phrases that mean "this email gives you a code"
CODE_EMAIL = re.compile(
    r"(?i)\b(verification|security|login|log-in|sign[- ]?in|confirmation|access|authentication|"
    r"one[- ]time|2fa|two[- ]factor|single[- ]use|account)\s+(pass)?code\b"
    r"|\bone[- ]time\s+(password|passcode|pin)\b|\botp\b|\bpasscode\b"
    r"|\byour\s+(\w+\s+)?code\b|\b(the|this|following)\s+code\b|\bcode\s+(is|below)\b"
    r"|\benter\s+(the\s+|this\s+)?code\b|\buse\s+(the\s+|this\s+)?code\b"
    r"|验证码|校验码|动态码|确认码|安全码|动态密码|一次性密码|以下代码|下面的代码|输入代码|此代码"
)

# ---- words that may sit right before (or after) the code itself
CODE_LABEL = re.compile(
    r"(?i)(\b(pass)?code\b|\botp\b|\bpin\b|验证码|校验码|动态码|确认码|安全码|动态密码|代码)"
)
CODE_AFTER = re.compile(r"(?i)^\s*(-\s*)?(is\s+your\b|is\s+the\b|是您的|为您的|是你的|（?验证码|\s*-\s*您的)")

# ---- phrases that mean "this email gives you a link to click"
LINK_EMAIL = re.compile(
    r"(?i)\b(verify|confirm|activate|validate)\s+(your\s+)?(email|e-mail|account|address|identity|sign[- ]?in|login|device)\b"
    r"|\bmagic\s+link\b|\b(sign[- ]?in|log[- ]?in|login|verification|confirmation|activation)\s+link\b"
    r"|\bclick\s+(the\s+)?(button|link|below|here)\b.{0,40}\b(sign|log)\s?in\b"
    r"|\bclick\s+(the\s+)?(button|link|below|here)\b.{0,40}\b(verify|confirm|activate)\b"
    r"|验证(您的|你的)?(邮箱|电子邮件|账号|帐号|账户)|确认(您的|你的)?(邮箱|电子邮件|账号|帐号|账户)|激活(您的|你的)?(账号|帐号|账户)|点击.{0,20}(登录|验证|确认|激活)"
)

# ---- subjects of emails that only *report* activity; never pop these up unless they clearly deliver a code
NOTIFICATION_SUBJECT = re.compile(
    r"(?i)\bnew\s+(sign[- ]?in|login|log[- ]?in|device)\b|\bsuccessful(ly)?\s+(sign|log)|"
    r"\bsecurity\s+(alert|notice|notification)\b|\b(sign[- ]?in|login)\s+(alert|activity|notification|attempt)\b|"
    r"\bwas\s+this\s+you\b|\bpassword\s+(was\s+|has\s+been\s+)?(changed|updated|reset)\b|"
    r"成功登录|登录成功|新的登录|登录提醒|登录通知|异地登录|安全提醒|安全提示|密码已(修改|更改|重置)"
)

VERIFY_SUBJECT = re.compile(
    r"(?i)verif|security code|login code|sign[- ]?in code|one[- ]time|passcode|\botp\b|2fa|authenticat|"
    r"验证码|校验码|动态码|确认码|安全码")

PROMO = re.compile(r"(?i)\b(promo|coupon|discount|voucher|gift)\s*code\b|%\s*off\b|\boff\s+your\b|优惠码|折扣码|优惠券|兑换码")

# Candidate codes: 4-8 digits, "123 456" / "123-456", or 5-8 upper-case alnum containing a digit.
CODE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9#$€£¥.,:/])"
    r"(\d{3}[ -]\d{3}|\d{4,8}|(?=[A-Z0-9]*\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{5,8})"
    r"(?![A-Za-z0-9%$€£¥]|[.,:]\d|/)"
)

URL_PATTERN = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)

LINK_LABEL_GOOD = re.compile(
    r"(?i)\b(verify|verification|confirm|activate|validate|sign[- ]?in|log[- ]?in|login|"
    r"continue|complete|magic)\b|验证|确认|登录|激活"
)
LINK_URL_TOKENS = ("verify", "verification", "confirm", "confirmation", "activate", "activation",
                   "validate", "login", "signin", "magic", "magiclink", "passwordless", "otp")
LINK_BAD = re.compile(
    r"(?i)unsubscribe|privacy|terms|preferences|\bhelp\b|support|security|settings|password|"
    r"facebook\.com|twitter\.com|instagram\.com|linkedin\.com|youtube\.com|mailto:|"
    r"\.(png|jpe?g|gif|svg)\b|\blogo\b|apps\.apple\.com|play\.google\.com|/legal|manage|feedback|"
    r"didn'?t|did not|not you|wasn'?t you|report|取消订阅|隐私|帮助|支持|密码|设置|不是您"
)


@dataclass
class Finding:
    sender: str = ""
    subject: str = ""
    code: str | None = None
    link: str | None = None
    link_label: str | None = None
    is_verification: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def useful(self) -> bool:
        return self.is_verification and bool(self.code or self.link)


# ---------------------------------------------------------------- helpers

def decode_str(value) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(str(value))))
    except Exception:
        return str(value)


def html_to_text(raw: str) -> str:
    text = re.sub(r"(?is)<(script|style|head)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|tr|li|h\d|table|td)>", "\n", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html_lib.unescape(text)
    text = re.sub(r"[ \t ​‌‍﻿]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def html_links(raw: str) -> list[tuple[str, str]]:
    """Return (url, anchor text) pairs from an HTML body."""
    out = []
    for m in re.finditer(r"(?is)<a\b[^>]*?href\s*=\s*([\"'])(.*?)\1[^>]*>(.*?)</a>", raw):
        url = html_lib.unescape(m.group(2)).strip()
        label = html_to_text(m.group(3))
        if url.lower().startswith("http"):
            out.append((url, label))
    return out


def message_parts(msg: Message) -> tuple[str, str]:
    """Return (plain_text, html) bodies of an email.message.Message."""
    plain, html = [], []
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_maintype() == "multipart":
            continue
        if (part.get("Content-Disposition") or "").lower().startswith("attachment"):
            continue
        ctype = part.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True) or b""
        charset = part.get_content_charset() or "utf-8"
        try:
            text = payload.decode(charset, errors="replace")
        except LookupError:
            text = payload.decode("utf-8", errors="replace")
        (plain if ctype == "text/plain" else html).append(text)
    return "\n".join(plain), "\n".join(html)


# ---------------------------------------------------------------- classification

def classify(subject: str, body: str) -> tuple[bool, bool]:
    """Return (delivers_code, delivers_link)."""
    head = subject + "\n" + body[:6000]
    code_email = bool(CODE_EMAIL.search(head))
    link_email = bool(LINK_EMAIL.search(head))
    if NOTIFICATION_SUBJECT.search(subject) and not CODE_EMAIL.search(subject):
        # "New login to Twitch", "Security alert"... these report a sign-in, they don't help you do one.
        return False, False
    if PROMO.search(head) and not VERIFY_SUBJECT.search(subject):
        code_email = False                    # "Use code SAVE20 for 20% off" is a coupon, not a login code
    return code_email, link_email


def _is_junk_number(cand: str, before: str, after: str) -> bool:
    if cand.isdigit() and len(cand) == 4 and 1900 <= int(cand) <= 2100:
        return True                                    # a year
    if re.search(r"(?i)(\+|tel|phone|call|fax|电话|号码|suite|street|st\.|ave|order|invoice|订单|#|©|copyright)"
                 r"\s*[:#]?\s*$", before[-14:]):
        return True                                    # phone, address, order number
    if re.search(r"\b[A-Z]{2},?\s*$", before[-6:]) or re.search(r"(?i)\b(usa|united states)\b", after[:20]):
        return True                                    # US state + ZIP ("CA, 94104 - USA")
    if re.search(r"(?i)^\s*(am|pm|minutes?|mins?|hours?|seconds?|days?|分钟|小时|秒|天|年|月|日|号|%)", after):
        return True                                    # times, durations, dates
    return False


def _score_code(cand: str, text: str, start: int, end: int, in_subject: bool) -> int:
    """Score > 0 only when the number is labelled as a code right next to it."""
    before = text[max(0, start - 60):start]
    after = text[end:end + 30]
    if _is_junk_number(cand, before, after):
        return 0

    label_before = False
    m = None
    for m in CODE_LABEL.finditer(before):
        pass
    if m is not None:
        gap = before[m.end():]
        # Only punctuation, short filler words or a line break between the label and the number.
        if len(gap) <= 45 and not re.search(r"\d", gap) and gap.count("\n") <= 3:
            label_before = True
    label_after = bool(CODE_AFTER.search(after)) or bool(re.match(r"(?i)^\s*(is\s+your|is\s+the)\b.{0,30}\bcode\b", after))
    if not (label_before or label_after):
        return 0

    score = 10
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    if text[line_start: line_end if line_end != -1 else len(text)].strip() == cand:
        score += 3                                     # code on its own line, typical of OTP emails
    if in_subject:
        score += 2
    if len(re.sub(r"[ -]", "", cand)) == 6:
        score += 2
    return score


def find_code(subject: str, body: str) -> str | None:
    best, best_score = None, 0
    body_wo_urls = URL_PATTERN.sub(" ", body)
    for text, in_subject in ((subject, True), (body_wo_urls, False)):
        for m in CODE_PATTERN.finditer(text):
            cand = m.group(1)
            s = _score_code(cand, text, m.start(1), m.end(1), in_subject)
            if s > best_score:
                best, best_score = cand, s
    return best


def _url_has_good_token(url: str) -> bool:
    for tok in re.split(r"[^a-z0-9]+", url.lower()):
        if 0 < len(tok) <= 20 and any(tok == k or tok.startswith(k) for k in LINK_URL_TOKENS):
            return True
    return False


def find_link(plain: str, html: str) -> tuple[str | None, str | None]:
    # (url, anchor label, text just before the url)
    candidates: list[tuple[str, str, str]] = [(u, l, "") for u, l in html_links(html)] if html else []
    seen = {c[0] for c in candidates}
    plain = plain or ""
    for m in URL_PATTERN.finditer(plain):
        u = m.group(0).rstrip(".,;")
        if u not in seen:
            context = plain[max(0, m.start() - 80):m.start()]
            context = context.splitlines()[-1] if context.strip() else ""
            candidates.append((u, "", context))
            seen.add(u)

    best, best_label, best_score = None, None, 0
    for url, label, context in candidates:
        if LINK_BAD.search(label) or LINK_BAD.search(context) or LINK_BAD.search(url.split("?")[0]):
            continue
        score = 0
        if label and LINK_LABEL_GOOD.search(label):
            score += 6 + (2 if len(label) <= 40 else 0)   # button-style label ("Verify email")
        if context and LINK_LABEL_GOOD.search(context):
            score += 3
        if _url_has_good_token(url):
            score += 3
        if score > best_score:
            best, best_label, best_score = url, label, score
    if best_score >= 6:
        return best, (best_label or None)
    return None, None


# ---------------------------------------------------------------- entry points

def analyze(sender: str, subject: str, plain: str, html: str) -> Finding:
    body = plain.strip() or html_to_text(html)
    f = Finding(sender=sender, subject=subject)
    code_email, link_email = classify(subject, body)
    if code_email:
        f.code = find_code(subject, body)
    if code_email or link_email:
        f.link, f.link_label = find_link(plain, html)
        if f.link and not link_email and not f.code:
            f.link = f.link_label = None      # a stray link in a code email without a code isn't useful
    f.is_verification = bool(f.code or f.link)
    return f


def analyze_message(msg: Message) -> Finding:
    name, addr = parseaddr(decode_str(msg.get("From")))
    sender = name or addr
    subject = decode_str(msg.get("Subject"))
    plain, html = message_parts(msg)
    return analyze(sender, subject, plain, html)
