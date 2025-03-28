import smtplib
from email.mime.text import MIMEText

def send_recovery_email(recipient_email: str, recovery_link: str):
    smtp_server = "smtp.gmail.com"
    smtp_port = 587
    smtp_username = "themixreality.com@gmail.com"
    smtp_password = "Maydan2000223"
    sender_email = "themixreality.com@gmail.com"

    subject = "Восстановление пароля"
    body = (
        f"Для восстановления пароля перейдите по ссылке:\n{recovery_link}\n\n"
        "Если вы не запрашивали восстановление, проигнорируйте это письмо."
    )

    # Создаем MIME сообщение
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = recipient_email

    try:
        # Подключаемся к SMTP серверу и отправляем письмо
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()  # Включаем TLS для безопасности
            server.login(smtp_username, smtp_password)
            server.sendmail(sender_email, [recipient_email], msg.as_string())
        print("Email sent successfully.")
    except Exception as e:
        print(f"Ошибка при отправке email: {e}")