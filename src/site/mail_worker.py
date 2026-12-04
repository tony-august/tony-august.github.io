"""Private mail relay for the course. Credentials stay in the macOS login keychain."""
import getpass
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import secrets
import smtplib
import ssl
import subprocess
import sys
import time
from email.message import EmailMessage
from urllib.request import Request, urlopen

API = "https://asdeokgvdyliarwnhkvr.supabase.co/functions/v1/august-course-access/"
EMAIL = "xxx_ona@list.ru"
LABEL = "app.solodovnick.august.mail"
SEC = "/usr/bin/security"

def key(service):
    ret = subprocess.run([SEC,"find-generic-password","-a",EMAIL,"-s",LABEL+service,"-w"],capture_output=True)
    if ret.returncode == 44: return ""
    if ret.returncode: raise RuntimeError("Разблокируйте Связку ключей для кабинета.")
    return ret.stdout.decode().rstrip("\r\n")

def save(service, value):
    if not re.fullmatch(r"[a-zA-Z0-9._+=/@%:-]{8,256}",value):
        raise ValueError("Проверьте пароль приложения.")
    cmd=f'add-generic-password -a {EMAIL} -s {LABEL+service} -U -w "{value}"\n'
    result=subprocess.run([SEC,"-i"],input=cmd.encode(),capture_output=True)
    if result.returncode or key(service)!=value: raise RuntimeError("Связка ключей не сохранила настройку.")

def worker_key():
    value=key(".worker")
    if not value:
        value=secrets.token_urlsafe(48)
        save(".worker",value)
    return value

def post(action, body, timeout=30):
    req=Request(API+action,data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+key(".worker")},method="POST")
    with urlopen(req,timeout=timeout) as response:
        return json.load(response)

def smtp(password):
    conn=smtplib.SMTP_SSL("smtp.mail.ru",465,context=ssl.create_default_context(),timeout=15)
    try: conn.login(EMAIL,password)
    except BaseException:
        conn.close()
        raise
    return conn

def run():
    while True:
        try:
            password=key(".smtp")
            if not password: return
            job=post("mail-claim",{})
            if job.get("id"):
                msg=EmailMessage();msg["From"]=EMAIL;msg["To"]=job["email"];msg["Subject"]=job["subject"];msg.set_content(job["body"])
                try:
                    with smtp(password) as conn: conn.send_message(msg)
                except (smtplib.SMTPException,OSError):
                    post("mail-ack",{"id":job["id"],"lease":job["lease"],"success":False})
                    raise
                post("mail-ack",{"id":job["id"],"lease":job["lease"],"success":True})
                continue
        except Exception:
            time.sleep(20)
        time.sleep(8)

def configure():
    print("Ящик курса: "+EMAIL+"\nВведите пароль для внешнего приложения из настроек Mail.",flush=True)
    password=getpass.getpass("Пароль приложения (ввод скрыт): ").strip()
    with smtp(password): pass
    save(".smtp",password)
    if not key(".worker"): raise RuntimeError("Сначала подключите почтовый обработчик к проекту курса.")
    domain=f"gui/{os.getuid()}"
    path=Path.home()/"Library/LaunchAgents"/(LABEL+".plist")
    config={"Label":LABEL,"ProgramArguments":[sys.executable,str(Path(__file__).resolve())],"RunAtLoad":True,"KeepAlive":{"SuccessfulExit":False},"ThrottleInterval":30}
    path.parent.mkdir(exist_ok=True)
    tmp=path.with_suffix(".tmp");tmp.write_bytes(plistlib.dumps(config));tmp.replace(path)
    if subprocess.run(["launchctl","print",domain+"/"+LABEL],capture_output=True).returncode==0:
        subprocess.run(["launchctl","bootout",domain+"/"+LABEL],check=True)
    subprocess.run(["launchctl","bootstrap",domain,str(path)],check=True)
    print("Mail подтвердил вход. Отправка приглашений и кодов подключена.")

if __name__=="__main__":
    try:
        if sys.argv[1:]==["--fingerprint"]: print(hashlib.sha256(worker_key().encode()).hexdigest())
        elif sys.argv[1:]==["--configure"]: configure()
        elif not sys.argv[1:]: run()
        else: raise SystemExit(2)
    except (smtplib.SMTPAuthenticationError,ValueError):
        sys.exit("Mail не принял пароль приложения. Проверьте ящик и пароль.")
    except (smtplib.SMTPException,OSError):
        sys.exit("Не удалось подключиться к SMTP Mail. Проверьте подключение и повторите.")
