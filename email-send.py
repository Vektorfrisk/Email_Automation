import smtplib
import mimetypes
import logging
from email.utils import make_msgid
from email.message import EmailMessage
from pandas import read_csv as pd_read_csv
from string import Template
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

SENDER_ADDRESS = 'automated-servigistics-notification@ptc.com'
CC_ADDRESS = ''
SMTP_DEBUG_LOG = True

# --------- Logging configuration ------------
LOG_DIR = Path(__file__).resolve().parent / 'logs'
LOG_DIR.mkdir(exist_ok=True)
LOG_FILE = LOG_DIR / f"smtp-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log"

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.DEBUG,
    format='%(asctime)s %(levelname)s %(message)s',
    encoding='utf-8',
)
log = logging.getLogger('smtp')

class LoggingSMTP(smtplib.SMTP):
    def _print_debug(self, *args):
        log.debug(' '.join(str(a) for a in args))

# --- Converting timezones from EST ---
def EST_to_timezone(date, time, timezone):
    date_str = str(date + " " + time)
    naive_dt = datetime.strptime(date_str, "%d-%b-%y %I:%M %p")

    EST_time = naive_dt.replace(tzinfo=ZoneInfo("America/New_York"))

    Changed_time = EST_time.astimezone(ZoneInfo(timezone))
    return Changed_time.strftime("%d-%b-%Y at %I:%M %p")


# --- Defining Email function ---
def send_email(Subject, Address, Recipient, cc, Name, Environment, URL, Date, Time, Workflows):
    msg = EmailMessage()
    msg['Subject'] = Subject
    msg['From'] = Address
    msg['To'] = Recipient
    msg['cc'] = cc

    is_prod = str(Environment).strip().lower() == "prod"
    html_file = 'email-body-prod.html' if is_prod else 'email-body.html'
    text_file = 'email-body.txt'

    replace_values = dict(
        client_name = Name,
        environment = Environment,
        client_URL = URL,
        EST_time = Date + " at " + Time,
        UTC_time = EST_to_timezone(Date, Time, "UTC"),
        IST_time = EST_to_timezone(Date, Time, "Asia/Kolkata"),
        impacted_workflows = Workflows,
    )

    with open(text_file, 'r', encoding='utf-8') as file:
        text_body = Template(file.read()).safe_substitute(**replace_values)
    with open(html_file, 'r', encoding='utf-8') as file:
        html_body = Template(file.read()).safe_substitute(**replace_values)

    msg.set_content(text_body)                     
    msg.add_alternative(html_body, subtype='html')

    IMAGE_FILE = 'ptc_cs.png' 

    ctype, _ = mimetypes.guess_type(IMAGE_FILE)
    maintype, subtype = (ctype or 'image/png').split('/')

    with open(IMAGE_FILE, 'rb') as img:
        msg.get_payload()[1].add_related(
            img.read(),
            maintype=maintype,
            subtype=subtype,
            cid='<ptc_logo>'
        )

    try:
        with LoggingSMTP('localhost', 1025) as smtp:
            if SMTP_DEBUG_LOG:
                smtp.set_debuglevel(1)
            refused = smtp.send_message(msg)
            if refused:
                log.warning(f'{Name}: partially refused {refused}')
            elif smtp.debuglevel:    
                log.debug(f'{Name}: accepted for {Recipient}')
            else:
                log.info(f'{Name}: accepted for {Recipient}')               
    except smtplib.SMTPRecipientsRefused as e:
        log.error(f'{Name}: all recipients refused {e.recipients}')
    except smtplib.SMTPException as e:
        log.error(f'{Name}: SMTP error {e}')
    except OSError as e:
        log.error(f'{Name}: connection failed {e}')

# --- Load recipients from CSV ---
RECIPIENTS_FILE = 'recipients.csv'
 
df = pd_read_csv(RECIPIENTS_FILE).dropna(subset=['Email'])



for name_cell, env_cell, url_cell, date_cell, time_cell, workflow_cell, email_cell in zip(df['Company'], df['Environment'], df['URL'], df['Date'], df['Time'], df['Workflows'], df['Email']):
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
    send_email(SUBJECT, SENDER_ADDRESS, EMAIL_RECIPIENT, CC_ADDRESS, name_cell, env_cell, url_cell, date_cell, time_cell, workflow_cell)      #send email per cell (1 cell should be all emailID of 1 customer)
 

    print(f'Sending to: {EMAIL_RECIPIENT}')
print("Check logs for details")
