import smtplib
from email.message import EmailMessage
from pandas import read_csv as pd_read_csv
from string import Template
from datetime import datetime
from zoneinfo import ZoneInfo

EMAIL_ADDRESS = 'Servigistics-apps-test@ptc.com'

# --- Converting timezones from EST ---
def EST_to_timezone(date, time, timezone):
    date_str = str(date + " " + time)
    naive_dt = datetime.strptime(date_str, "%d-%b-%Y %I:%M %p")

    EST_time = naive_dt.replace(tzinfo=ZoneInfo("America/New_York"))

    Changed_time = EST_time.astimezone(ZoneInfo(timezone))
    return Changed_time.strftime("%d-%b-%Y at %I:%M %p")


# --- Defining Email function ---
def send_email(Subject, Address, Recipient, Name, Environment, Date, Time):
    msg = EmailMessage()
    msg['Subject'] = Subject
    msg['From'] = Address
    msg['To'] = Recipient

    msg.set_content('This is a plain text email')

    if Environment == "Prod" or Environment == "PROD" or Environment == "prod":
        with open('email-body-prod.html', 'r') as html:
            template = Template(html.read())
    else:
        with open('email-body.html', 'r') as html:
                    template = Template(html.read())

    html_body = template.safe_substitute(
        client_name = Name,
        environment = Environment,
        EST_time = Date + " at " + Time,
        UTC_time = EST_to_timezone(Date, Time, "UTC"),
        IST_time = EST_to_timezone(Date, Time, "Asia/Kolkata")
    )
    msg.add_alternative(html_body, subtype='html')

    #with smtplib.SMTP('ptcpo', 25) as smtp:
        #smtp.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
    #    smtp.send_message(msg)

    with smtplib.SMTP('localhost', 1025) as smtp:
        smtp.send_message(msg)

# --- Load recipients from CSV ---
RECIPIENTS_FILE = 'recipients.csv'
 
df = pd_read_csv(RECIPIENTS_FILE)



for name_cell, env_cell, date_cell, time_cell, email_cell in zip(df['Company'], df['Environment'], df['Date'], df['Time'], df['Email'].dropna()):
    recipients = []
    SUBJECT = f"[System Maintenance] :: {str(date_cell).strip()} at {str(time_cell).strip()} EST || {str(name_cell).strip()} | Servigistics | {str(env_cell).strip()}"
    # A cell may hold several addresses separated by ; or ,
    for address in str(email_cell).replace(',', ';').split(';'):
        address = address.strip()
        if address and address not in recipients:   # skip blanks and duplicates
            recipients.append(address)
    
    if not recipients:
        raise SystemExit(f'No email addresses found in {RECIPIENTS_FILE}')

    EMAIL_RECIPIENT = ', '.join(recipients)
    send_email(SUBJECT, EMAIL_ADDRESS, EMAIL_RECIPIENT, name_cell, env_cell, date_cell, time_cell)      #send email per cell (1 cell should be all emailID of 1 customer)
 

    print(f'Sending to: {EMAIL_RECIPIENT}')

