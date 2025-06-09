'''
Author: Mitas Ray
Date: 2025-04-15
Last Editor: Mitas Ray
Last Edit Date: 2025-06-09
Description: This module contains functions for sending emails, specifically for notifying when there is no new data.
'''
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


SENDER_EMAIL = 'notifications@ficc.ai'
EMAIL_RECIPIENTS = ['jesse@ficc.ai', 'gil@ficc.ai', 'mitas@ficc.ai']    # recipients for training logs, which should be a more technical subset of `EMAIL_RECIPIENTS`


def send_email(message: str, subject: str, sender_email: str = SENDER_EMAIL, recipients: list = EMAIL_RECIPIENTS) -> None:
    '''Send email with `message` to `recipients` from `sender_email`. Copied heavily from `ficc_python/automated_training/auxiliary_functions.py::send_email(...)`.'''
    smtp_server = 'smtp.gmail.com'
    port = 587

    print(f'Sending email to {recipients}')
    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From'] = SENDER_EMAIL
    
    html_text = f'''
    <html>
    <body>
    <p>{message}</p>
    </body>
    </html>
    '''
    body = MIMEText(html_text, 'html')
    msg.attach(body)

    with smtplib.SMTP(smtp_server, port) as server:
        try:
            server.starttls()
            sender_password = 'ztwbwrzdqsucetbg'
            server.login(sender_email, sender_password)
            for receiver in recipients:
                server.sendmail(sender_email, receiver, message.as_string())
        except Exception as e:
            print(e)
        finally:
            server.quit()


def send_no_new_data_email(subject: str, new_data_query: str) -> None:
    '''Send an email indicating that no new data was found.'''
    message = f'No new data found for the query: {new_data_query}'
    send_email(message, subject)
