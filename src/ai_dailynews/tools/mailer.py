import smtplib
from email.message import EmailMessage
from agents import function_tool
from ai_dailynews.config import EMAIL_ADDRESS, EMAIL_SMTP_SERVER, EMAIL_APP_PASSWORD, USE_EMAIL


def send_email(subject, text_body, html_body):
    msg = EmailMessage()
    msg["subject"] = subject
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = EMAIL_ADDRESS
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP(EMAIL_SMTP_SERVER, port=587) as server:
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
        server.send_message(msg)


@function_tool
def send_email_tool(subject: str, text_body: str, html_body: str) -> str:
    """
    Send out an email with the given subject and body to the reader.

    Args:
        subject: The subject of the email
        text_body: The body of the email as plain text
        html_body: The HTML body of the email
    """
    if USE_EMAIL:
        send_email(subject, text_body, html_body)
        return f"Email successfully sent"
    return f"Something went wrong with the email tool"
