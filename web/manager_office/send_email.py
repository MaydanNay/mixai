import smtplib
from email.mime.text import MIMEText

def send_recovery_email(recipient_email: str, recovery_link: str):
    # Настройка параметров SMTP сервера (замените на реальные данные)
    smtp_server = "smtp.gmail.com"       # SMTP сервер, например smtp.gmail.com
    smtp_port = 587                        # Обычно порт 587 для TLS
    smtp_username = "themixreality.com@gmail.com"        # Ваш логин SMTP сервера
    smtp_password = "Maydan2000223"        # Ваш пароль SMTP сервера
    sender_email = "themixreality.com@gmail.com"     # Адрес отправителя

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