#!/usr/bin/env python3
# Off The Broker main file
# CLI tool that automates opt-out requests to data brokers via email

import getpass
import os
import smtplib
import ssl
import sys
import time
from email.message import EmailMessage
from textwrap import dedent

from dotenv import dotenv_values, set_key

VERSION = "v1.2.0"

ENV_FILE = ".env"
BROKER_EMAILS_FILE = "data_brokers.txt"
BROKER_NAMES_FILE = "brokers_names.txt"
EMAILED_FILE = "emailed_brokers.txt"  # brokers emailed in the current round
SEND_LOG_FILE = "send_log.txt"        # timestamps of recent sends, for the 24-hour limit

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

DAILY_LIMIT = 150          # max emails in any rolling 24-hour window
LIMIT_WINDOW = 24 * 60 * 60
SEND_DELAY = 3             # seconds between emails, to avoid spam flags

# (key in .env, prompt, required, hidden while typing)
FIELDS = [
    ("MY_FIRST_NAME", "Your first name", True, False),
    ("MY_LAST_NAME", "Your last name", True, False),
    ("MY_EMAIL", "Your email address (the one brokers may have on file)", False, False),
    ("PHONE_NUM", "Your phone number", False, False),
    ("CITY", "Your city of residence (current or prior)", False, False),
    ("PROV", "Your state/province", False, False),
    ("POST_CODE", "Your postal/zip code", False, False),
    ("COUNTRY", "Your country", False, False),
    ("SENDER_EMAIL", "The Gmail address you'll send the requests from", True, False),
    ("PASSWORD", "Your Gmail app password (hidden as you type)", True, True),
]


# ---------- Terminal helpers ----------

def blue(text: str) -> str:
    return f"\033[34m{text}\033[0m"

def red(text: str) -> str:
    return f"\033[31m{text}\033[0m"

def green(text: str) -> str:
    return f"\033[32m{text}\033[0m"

def bold(text: str) -> str:
    return f"\033[1m{text}\033[0m"

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def dots(message: str):
    for n in range(1, 4):
        clear()
        print(blue(message + "." * n))
        time.sleep(0.5)
    clear()

def pause(seconds: float = 2):
    time.sleep(seconds)

def yes_no(question: str) -> bool:
    while True:
        answer = input(blue(f"{question} (y/n): ")).strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print(red("Invalid Input"))

def banner():
    art = ["       _____   ",
           "     _|_____|_ ",
           "      | . . |  ",
           "       \\___/  ",
           "       /\\_/\\ "]
    for line in art:
        print(blue(line))
    dash = "-"
    print(blue(dash * 20))
    print(blue(bold("   Off The Broker")))
    print(blue(dash * 20))
    print(red("By: RavenTheBird789"))
    print(blue(dash * 20))
    print(blue(dash * 4 + "|") + f"  {VERSION}  " + blue("|" + dash * 4))
    print(blue(dash * 20))


# ---------- Files ----------

def read_lines(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def remove_file(path: str):
    if os.path.exists(path):
        os.remove(path)


# ---------- Your info (.env) ----------

def load_config():
    """Return the saved info, or None if it's missing or incomplete."""
    if not os.path.exists(ENV_FILE):
        return None
    values = dotenv_values(ENV_FILE)
    cfg = {key: (values.get(key) or "").strip() for key, *_ in FIELDS}
    if any(required and not cfg[key] for key, _, required, _ in FIELDS):
        return None
    return cfg

def save_config(cfg: dict):
    # Create the file readable only by you, then write each value quoted so
    # spaces, # and quotes in your answers can't break the file.
    fd = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.close(fd)
    try:
        os.chmod(ENV_FILE, 0o600)
    except OSError:
        pass
    for key, *_ in FIELDS:
        set_key(ENV_FILE, key, cfg.get(key, ""), quote_mode="always")

def ask(label: str, required: bool, secret: bool) -> str:
    suffix = "" if required else " (optional, press Enter to leave it out)"
    prompt = f"{label}{suffix}: "
    while True:
        value = (getpass.getpass(prompt) if secret else input(prompt)).strip()
        if value or not required:
            return value
        print(red("This one is required."))

def setup() -> dict:
    print(blue("Only fill in what you want sent to every broker on the list."))
    print(blue("Anything you leave out is left out of the email.\n"))
    cfg = {key: ask(label, required, secret) for key, label, required, secret in FIELDS}
    save_config(cfg)
    print(green("Your information has been saved."))
    pause()
    return cfg


# ---------- The email ----------

EMAIL_TEMPLATE = dedent("""\
    To whom it may concern at {broker},

    I am writing to request that you delete all personal information you hold about me and opt me out of any sale, sharing, or disclosure of my personal information to third parties. Please also stop collecting, processing, and publishing my data going forward.

    To help you locate my records, my identifying details are:

    {details}

    Depending on where I reside or resided, this request is made under applicable privacy laws, which may include:

      - The California Consumer Privacy Act, as amended by the California Privacy Rights Act (Cal. Civ. Code § 1798.105, right to delete; § 1798.120, right to opt out of sale or sharing)
      - The EU/UK General Data Protection Regulation (Article 17, right to erasure; Article 21, right to object)
      - Any other applicable state, provincial, or national privacy laws

    Please also delete any data you obtained about me from other sources, and notify any third parties to whom you have sold or disclosed my information so they can do the same.

    Please confirm in writing once this request has been completed. Under the CCPA you have 45 days to respond (Cal. Civ. Code § 1798.130(a)(2)), and under the GDPR one month (Article 12(3)). If you need additional information to verify my identity, reply to this email, but please do not request more than is strictly necessary.

    Thank you for your prompt attention to this matter.

    Sincerely,
    {full_name}
    {sender}
    """)

def build_email(broker: str, cfg: dict) -> str:
    full_name = f"{cfg['MY_FIRST_NAME']} {cfg['MY_LAST_NAME']}"
    region = " ".join(p for p in (cfg["PROV"], cfg["POST_CODE"]) if p)
    location = ", ".join(p for p in (cfg["CITY"], region, cfg["COUNTRY"]) if p)
    rows = [("Name", full_name), ("Email", cfg["MY_EMAIL"]),
            ("Phone", cfg["PHONE_NUM"]), ("Location", location)]
    details = "\n".join(f"{label}: {value}" for label, value in rows if value)
    return EMAIL_TEMPLATE.format(broker=broker, details=details,
                                 full_name=full_name, sender=cfg["SENDER_EMAIL"])


# ---------- 24-hour send limit ----------

def recent_sends() -> list:
    """Timestamps of sends in the last 24 hours (older ones are dropped from the log)."""
    now = time.time()
    stamps = []
    for line in read_lines(SEND_LOG_FILE):
        try:
            stamps.append(float(line))
        except ValueError:
            pass
    recent = [t for t in stamps if now - t < LIMIT_WINDOW]
    if len(recent) != len(stamps):
        with open(SEND_LOG_FILE, "w", encoding="utf-8") as f:
            f.writelines(f"{t}\n" for t in recent)
    return recent

def record_send():
    with open(SEND_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{time.time()}\n")

def next_slot_text(recent: list) -> str:
    return time.strftime("%a %b %d at %I:%M %p", time.localtime(min(recent) + LIMIT_WINDOW))


# ---------- Menu actions ----------

def load_brokers():
    names = read_lines(BROKER_NAMES_FILE)
    emails = read_lines(BROKER_EMAILS_FILE)
    if len(names) != len(emails):
        print(red(f"{BROKER_NAMES_FILE} and {BROKER_EMAILS_FILE} must have the same number of lines."))
        return None
    return list(zip(names, emails))

def status_line():
    brokers = load_brokers() or []
    done = set(read_lines(EMAILED_FILE))
    emailed = sum(1 for _, e in brokers if e in done)
    left_today = max(0, DAILY_LIMIT - len(recent_sends()))
    print(blue(f"This round: {emailed}/{len(brokers)} brokers emailed | "
               f"{left_today} sends left in the next 24 hours"))
    print(blue("-" * 20))

def opt_out(cfg: dict):
    brokers = load_brokers()
    if brokers is None:
        pause(3)
        return
    if not brokers:
        print(red(f"No brokers found in {BROKER_EMAILS_FILE}."))
        pause(3)
        return

    done = set(read_lines(EMAILED_FILE))
    pending = [(n, e) for n, e in brokers if e not in done]
    if not pending:
        print(blue("Every broker on your list has been emailed this round."))
        print(blue("Choose 'Start a new round' from the menu to email them all again."))
        pause(4)
        return

    recent = recent_sends()
    remaining = DAILY_LIMIT - len(recent)
    if remaining <= 0:
        print(blue(f"You've hit the limit of {DAILY_LIMIT} emails in 24 hours."))
        print(blue(f"You can send more after {next_slot_text(recent)}."))
        pause(4)
        return

    batch = pending[:remaining]
    print(blue("This is the email each broker will get:\n"))
    print(build_email(batch[0][0], cfg))
    print(blue(f"{len(pending)} brokers left this round. This run will email {len(batch)} of them."))
    if not yes_no("Send now?"):
        return

    sent_count = 0
    try:
        context = ssl.create_default_context()  # verifies Gmail's certificate
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=30) as server:
            server.starttls(context=context)
            server.login(cfg["SENDER_EMAIL"], cfg["PASSWORD"])
            for i, (name, email) in enumerate(batch, 1):
                msg = EmailMessage()
                msg["Subject"] = "Opt-out Request"
                msg["From"] = cfg["SENDER_EMAIL"]
                msg["To"] = email
                msg.set_content(build_email(name, cfg))
                try:
                    server.send_message(msg)
                except smtplib.SMTPServerDisconnected:
                    print(red("Connection lost. Run again to continue where you left off."))
                    break
                except smtplib.SMTPException as e:
                    print(red(f"{i}. Failed for {email}: {e}"))
                    continue
                record_send()
                with open(EMAILED_FILE, "a", encoding="utf-8") as f:
                    f.write(email + "\n")
                sent_count += 1
                print(green(f"{i}. Sent to {email}"))
                if i < len(batch):
                    time.sleep(SEND_DELAY)
    except KeyboardInterrupt:
        print(blue("\nStopped. Progress saved."))
    except smtplib.SMTPAuthenticationError:
        print(red("Login failed. Check your sender email and app password."))
    except ssl.SSLCertVerificationError as e:
        print(red(f"Couldn't verify the mail server's certificate, so nothing was sent: {e}"))
    except (smtplib.SMTPException, OSError) as e:
        print(red(f"Could not connect to the mail server: {e}"))

    left = len(pending) - sent_count
    print(blue(f"\nSent {sent_count} requests this run. {left} brokers left this round."))
    recent = recent_sends()
    if left and len(recent) >= DAILY_LIMIT:
        print(blue(f"24-hour limit reached. You can send more after {next_slot_text(recent)}."))
    input(blue("Press Enter to return to the menu."))

def new_round():
    print(blue("This clears the list of brokers you've already emailed,"))
    print(blue("so the next send starts over from the top. Your info is kept."))
    if yes_no("Start a new round?"):
        remove_file(EMAILED_FILE)
        print(green("New round started."))
        pause()

def delete_all() -> bool:
    if not yes_no("Are you sure you want to delete all your data?\nThis action cannot be reversed"):
        return False
    for path in (ENV_FILE, EMAILED_FILE, SEND_LOG_FILE):
        remove_file(path)
    clear()
    print(green("Your data has been deleted successfully."))
    return True


# ---------- Main ----------

def main():
    clear()
    cfg = load_config()
    if cfg is None:
        if os.path.exists(ENV_FILE):
            print(red("Your saved info is incomplete, so let's set it up again."))
        cfg = setup()

    while True:
        clear()
        banner()
        status_line()
        print(blue("1. Send opt-out requests to data brokers"))
        print(blue("2. Modify the data sent in your opt-out requests"))
        print(blue("3. Start a new round (email every broker again)"))
        print(blue("4. Delete all your data"))
        print(blue("5. Exit"))
        choice = input(blue("Please select an option from above (1-5): ")).strip()
        clear()
        if choice == "1":
            opt_out(cfg)
        elif choice == "2":
            cfg = setup()
        elif choice == "3":
            new_round()
        elif choice == "4":
            if delete_all():
                return
        elif choice == "5":
            dots("Exiting")
            return
        else:
            print(red("Invalid Input"))
            pause()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print(blue("\nExiting."))
        sys.exit(0)
