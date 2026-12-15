import os
import sys
from email.message import EmailMessage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from verifypop.extractor import analyze, analyze_message  # noqa: E402


def a(subject, plain="", html="", sender="X"):
    return analyze(sender, subject, plain, html)


def test_code_in_subject():
    f = a("123456 is your Instagram code", "Someone tried to log in. Use 123456 to confirm.")
    assert f.code == "123456"


def test_code_own_line():
    body = "Hi Alex,\n\nYour verification code is:\n\n839201\n\nIt expires in 10 minutes.\n\n© 2026 Acme, 1600 Main St"
    assert a("Verify your email", body).code == "839201"


def test_google_style():
    assert a("Google verification code", "G-482913 is your Google verification code.").code == "482913"


def test_alnum_code():
    assert a("Your login code", "Enter this code to sign in: K7Q2MZ").code == "K7Q2MZ"


def test_chinese():
    f = a("【某某】登录验证码", "您的验证码为：572046，5分钟内有效，请勿泄露。")
    assert f.code == "572046"
    assert a("", "验证码384756，您正在登录").code == "384756"


def test_split_code():
    assert a("Your Steam code", "Your one-time code is 123 456").code == "123 456"


def test_ignores_year_phone_time():
    body = "Thanks for your order #88231 on 2026-12-15 at 10:45. Call +1 800 5551234 for help."
    f = a("Your order shipped", body)
    assert not f.useful


def test_not_verification():
    assert not a("Weekly newsletter", "Here are 5 tips. Read more at https://x.com/blog").is_verification


def test_magic_link_html():
    html = """<html><body><p>Click the button to sign in to Notion.</p>
    <a href="https://www.notion.so/loginwithemail?token=abc123&amp;x=1">Sign in to Notion</a>
    <a href="https://www.notion.so/unsubscribe?u=1">Unsubscribe</a>
    <a href="https://www.notion.so/privacy">Privacy</a></body></html>"""
    f = a("Your Notion sign-in link", "", html)
    assert f.link == "https://www.notion.so/loginwithemail?token=abc123&x=1"
    assert f.link_label == "Sign in to Notion"
    assert f.code is None


def test_tracking_link_with_button_label():
    html = '<a href="https://click.mail.example.com/ls/click?upn=XYZ">Verify email address</a>' \
           '<a href="https://click.mail.example.com/ls/click?upn=ABC">Help Center</a>'
    f = a("Please verify your email", "", html)
    assert f.link.endswith("upn=XYZ")


def test_plain_text_link():
    body = "Confirm your account by visiting https://app.example.com/confirm?t=9f8e7d.\nIgnore if not you."
    f = a("Confirm your account", body)
    assert f.link == "https://app.example.com/confirm?t=9f8e7d"


def test_full_mime_message():
    m = EmailMessage()
    m["From"] = "=?utf-8?b?R2l0SHVi?= <noreply@github.com>"
    m["Subject"] = "[GitHub] Please verify your device"
    m.set_content("Verification code: 4921057\n\nIf you did not attempt to sign in, change your password.")
    m.add_alternative("<p>Verification code: <b>4921057</b></p>", subtype="html")
    f = analyze_message(m)
    assert f.sender == "GitHub"
    assert f.code == "4921057"


def test_link_and_code_together():
    html = '<p>Your code is <b>551203</b></p><a href="https://acme.com/verify?c=551203">Verify now</a>' \
           '<a href="https://acme.com/help">Help</a>'
    f = a("Acme verification", "", html)
    assert f.code == "551203" and f.link == "https://acme.com/verify?c=551203"


# ---- Real-world look-alikes (anonymised copies of real emails) ------------------------------

TWITCH_FOOTER = ('<small>© 2026 Twitch 保留所有权利。<br><span dir=ltr>350 Bush Street, 2nd Floor, '
                 'San Francisco, CA, 94104 - USA</span></small>')
TWITCH_SOCIAL = ('<a href=https://twitter.com/twitch/><img src=https://s.jtvnw.net/email-twitter-logo.png></a>'
                 '<a href=https://www.facebook.com/twitch/><img src=https://s.jtvnw.net/email-facebook-logo.png></a>')
TWITCH_TRACK = "https://www.twitch.tv/r/e/eyJsb2NhdGlvbiI6InNlY3VyaXR5X2xpbmsiLCJlbWFpbF9pZCI6IjdjNjBh/859037050/36bc5b60e2f2"


def test_twitch_new_login_notification_is_ignored():
    html = (
        '<a href="' + TWITCH_TRACK + '/logo"><img src=https://static-cdn.jtvnw.net/email_twitch_logo alt=Twitch></a>'
        '<div><b>您的 Twitch 账号——成功登录</b></div>'
        '<div>亲爱的 user123，</div>'
        '<div>此电子邮件是为了通知您 <b>user123</b> 这个账户有新的登录操作，时间为 2026年12月14日 PST 下午11:14:00'
        '（2026年12月15日 UTC 上午7:14:00），来自：</div>'
        '<ul><li><b>位置：</b> Durham, North Carolina, United States</li><li><b>设备：</b> Windows</li>'
        '<li><b>浏览器：</b> Chrome</li><li><b>IP 地址：</b> 203.0.113.5</li></ul>'
        '<div>如果是您本人操作的此次登录，那么就没有问题！我们只是想确认是您本人所为。</div>'
        '<div>如果此次登录并非您的操作，请立即<a href="' + TWITCH_TRACK + '/settings/security?x=1">更改您的 Twitch 密码</a>以保障账户安全。</div>'
        '<div>如果还未启用，我们<b>强烈建议</b>您启用双重验证。我们同样建议您设置通过 Authy 应用程序接收安全代码。</div>'
        '<div><b>添加双重验证</b><ul><li>前往 <a href="' + TWITCH_TRACK + '/settings/security">https://www.twitch.tv/settings/security</a></li>'
        '<li>点击“设置双重验证”</li><li>输入手机号码</li><li>您将收到一则包含安全代码的手机信息</li></ul></div>'
        '<div>更多详细信息，请查看<a href="' + TWITCH_TRACK + '/legacyPath?x=help">此支持页面</a>。</div>'
        '<div>谢谢，<br>Twitch 支持团队</div>' + TWITCH_SOCIAL + TWITCH_FOOTER
    )
    f = a("您的 Twitch 账号——成功登录", "", html, sender="Twitch")
    assert not f.useful, (f.code, f.link)


def test_twitch_login_code_is_caught():
    html = (
        '<div class=preview-text style=display:none>233799 - 您的 Twitch 登录验证码</div>'
        '<a href="' + TWITCH_TRACK + '/logo"><img src=https://static-cdn.jtvnw.net/email_twitch_logo alt=Twitch></a>'
        '<div>user123，您好</div><div>有人正在尝试使用新设备登录 Twitch。</div>'
        '<ul><li><b>位置：</b> Durham, North Carolina, United States</li><li><b>IP 地址：</b> 203.0.113.5</li></ul>'
        '<div>请输入以下代码完成登录：</div><div class=header-message-code>233799</div>'
        '<div>请注意此代码将于 2026年12月15日 UTC 上午7:14:00 失效。</div>'
        '<div>如果此次登录并非您的操作，请立即<a href="' + TWITCH_TRACK + '/settings/security">更改您的 Twitch 密码</a>以保障账户安全。</div>'
        '<div><b>如果代码无法正常工作</b>，请申请新的验证码。</div>' + TWITCH_SOCIAL + TWITCH_FOOTER
    )
    f = a("您的 Twitch 登录验证码", "", html, sender="Twitch")
    assert f.code == "233799"
    assert f.link is None


def test_google_security_alert_is_ignored():
    body = ("A new sign-in on Windows\nuser@gmail.com\nWe noticed a new sign-in to your Google Account on a Windows device. "
            "If this was you, you don't need to do anything. If not, we'll help you secure your account.\n"
            "Check activity\nhttps://accounts.google.com/AccountChooser?Email=user@gmail.com&continue=https://myaccount.google.com/alert/nt/1797318877000\n"
            "© 2026 Google LLC, 1600 Amphitheatre Parkway, Mountain View, CA 94043, USA")
    assert not a("Security alert", body).useful


def test_english_new_login_with_zip_is_ignored():
    body = ("Hi there, we noticed a new login to your account from Chrome on Windows at 10:45 PM.\n"
            "If this wasn't you, reset your password: https://example.com/settings/password\n"
            "Example Inc., 500 Market St, San Francisco, CA 94105")
    assert not a("New login to Example", body).useful


def test_promo_code_is_ignored():
    body = "Holiday sale! Use code SAVE2026 at checkout for 20% off your next order. Shop now: https://shop.example.com/sale"
    assert not a("Your exclusive code inside", body).useful


def test_order_confirmation_is_ignored():
    body = ("Thanks for your order! Order #482913 has shipped.\nTrack your package: https://shop.example.com/track/482913\n"
            "Questions? Call 1-800-555-0199.")
    assert not a("Your order has shipped", body).useful


def test_newsletter_with_login_link_is_ignored():
    html = ('<p>This week: 5 new features.</p><a href="https://app.example.com/login">Log in</a>'
            '<a href="https://app.example.com/unsubscribe">Unsubscribe</a>')
    assert not a("What's new in December", "", html).useful


def test_microsoft_security_code():
    body = ("Microsoft account\nSecurity code\nPlease use the following security code for the Microsoft account us***@outlook.com.\n"
            "Security code: 4829\nIf you don't recognize the Microsoft account us***@outlook.com, you can click here to remove your email address.")
    assert a("Microsoft account security code", body).code == "4829"


def test_code_not_confused_by_expiry_time():
    body = "您的验证码是 618273，10分钟内有效。如非本人操作，请忽略。"
    assert a("【某平台】验证码", body).code == "618273"


def test_x_confirm_email_code_and_link():
    html = ('<h1>确认你的邮件地址</h1><a href="https://x.com/i/account/verify_email?token=abc">确认</a>'
            '<p>如有需要，你可以使用此代码作为备用：</p><p><strong>253607</strong></p><p>验证码两小时后过期。</p>'
            '<p>谢谢，<br>X</p><a href="https://help.x.com">帮助</a> | <a href="https://help.x.com/safety">电子邮件安全提示</a>'
            '<p>X Corp. 865 FM 1209, Building 2, Bastrop, TX 78602</p>')
    f = a("253607 是你的 X 验证码", "", html, sender="X")
    assert f.code == "253607"
    assert f.link == "https://x.com/i/account/verify_email?token=abc"


def test_hugging_face_new_login_is_ignored():
    body = ("Hi USER (@user), We noticed a new login to your HF account. Here are the details:\n"
            "Location: United States, Durham (Approximate location)\nTime: 15 Dec 2026 07:01 AM UTC\n"
            "If you logged in to your account, you can ignore this email. Otherwise, change your password: "
            "https://huggingface.co/settings/account")
    assert not a("New login to your Hugging Face account", body).useful


def test_paramount_new_device_is_ignored():
    body = ("Hi USER, The following device has signed into your Paramount+ account:\nDETAILS:\nDevice: Chrome on Mac OS X\n"
            "Last Sign In: 12/12/2026 9:56 PM EST\nIf this was not you, sign in and change your password: "
            "https://www.paramountplus.com/account/signin/")
    assert not a("New device signed into your Paramount+ account", body).useful


def test_scam_awareness_newsletter_is_ignored():
    body = ("Pause, verify, and stay secure. Learn how to spot and avoid scams impersonating Amazon. "
            "Never share your one-time password with anyone. Learn more: https://www.amazon.com/security")
    assert not a("How to spot and avoid scams impersonating Amazon", body).useful
