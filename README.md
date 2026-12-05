# Off The Broker 🥸
CLI tool that automates opt-out requests to data brokers via email

A fixed version of the original from [RavenTheBird789](https://github.com/RavenTheBird789/Off-The-Broker).

![Alt text](images/1000001640.jpg)

Requirements:
1. Ensure the latest version of python in installed in your terminal (python 3.9+)
2. Create an app password for your Google account that'll be used as the value for one of your .env variables

Installation & setup

```bash
git clone https://github.com/RavenTheBird789/Off-The-Broker
cd Off-The-Broker
python3 -m venv env
source env/bin/activate # Windows: env\Scripts\activate
pip install -r requirements.txt
```

To run

```bash
python3 broker.py
```

Optional shortcut

```bash
alias broker="python3 broker.py"
```

![Alt Text](images/1000001090.jpg)

Notes:
* It is highly recommended to use a burner email/Google account for the sender email input field that'll be stored in the .env text file as the value for the SENDER_EMAIL variable
* Although many data brokers may process your opt-out request from an email alone, many others may send you a follow up email requiring confirmation before removing your data from their site
* It is recommended to use this tool regularly because it's not uncommon for data brokers to add your information back to their databases after a while depending on what information is collected about you from several sources
* KeyboardInturrupt (Ctrl + C) can be used to terminate the program easily within the terminal session
* The tool sends at most 150 emails in any rolling 24-hour window to prevent your email from being flagged as spam. Run it again after that and it picks up where it left off
* Every field except your name, sender email and app password is optional. Anything you leave blank is left out of the emails, so only fill in what you're comfortable sending to every broker on the list
* Before sending, the tool shows you the exact email and asks you to confirm
* Once every broker has been emailed, use "Start a new round" from the menu to email them all again (this keeps your saved info)
* Your info is saved in .env, readable only by your user account. Your app password is stored there in plain text, which is another reason to use a burner account
