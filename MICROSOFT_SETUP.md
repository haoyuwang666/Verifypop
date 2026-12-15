# One-time setup for "Sign in with Microsoft"

Microsoft only lets apps sign users in if the app is registered with Microsoft.
**This is done once by whoever distributes VerifyPop.** After that, every user just clicks
*Sign in with Microsoft*, exactly like any other app. It is free.

## 1. Open the app registration page

Go to <https://entra.microsoft.com> > **Applications** > **App registrations** > **New registration**.

* With a work or school account, your organisation may not allow this. Use a personal account instead.
* With a personal Microsoft account (outlook.com / hotmail.com), Microsoft first asks you to
  create a free directory, e.g. by signing up at <https://azure.microsoft.com/free>. Nothing is charged for app registrations.

## 2. Register

| Field | Value |
|---|---|
| Name | `VerifyPop` |
| Supported account types | **Accounts in any organizational directory and personal Microsoft accounts** |
| Redirect URI | Platform **Public client/native (mobile & desktop)**, URI `http://localhost` |

Click **Register**.

## 3. Permissions

**API permissions** > **Add a permission** > **Microsoft Graph** > **Delegated permissions**, tick:

* `IMAP.AccessAsUser.All`
* `offline_access`, `openid`, `email`

Click **Add permissions**. (No admin consent is needed for personal accounts.)

## 4. Copy the ID

On the app's **Overview** page, copy **Application (client) ID**, then either

* paste it in VerifyPop: Settings > Accounts > Add account > Outlook / Microsoft account > *Client ID*, or
* to ship it to everyone, put it in `verifypop/msauth.py`: `CLIENT_ID = "your-id-here"`.

## Notes

* **School / work accounts** (e.g. Microsoft 365 at a university): the organisation can block
  third-party apps or turn off IMAP. If sign-in says *"Need admin approval"*, or VerifyPop says the
  mailbox refused IMAP access, the IT department has to allow the app.
* VerifyPop only asks for permission to read mail over IMAP. Tokens are stored encrypted
  (Windows DPAPI) in `%APPDATA%\VerifyPop\ms_tokens.bin`. Removing the account in Settings signs it out.
