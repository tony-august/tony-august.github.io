"""Install or run the August bot in the current macOS login session."""
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import bot

HANDLE = "Tony_August_bot"
LABEL = "app.solodovnick.august.telegram"
SECURITY = "/usr/bin/security"
LAUNCHCTL = "/bin/launchctl"


def credentials():
    result = subprocess.run(
        [SECURITY, "find-generic-password", "-s", LABEL, "-a", HANDLE, "-w"],
        capture_output=True, check=False,
    )
    if result.returncode or not result.stdout.strip():
        raise SystemExit("Токен недоступен в Связке ключей.")
    return result.stdout.strip().decode("ascii")


def install():
    print("Введите новый токен от @BotFather в приглашении Связки ключей. Ввод скрыт.", flush=True)
    subprocess.run([SECURITY, "add-generic-password", "-s", LABEL, "-a", HANDLE, "-U", "-w"], check=True)
    token = credentials()
    ident = bot.api(token, "getMe")
    if ident["username"].casefold() != HANDLE.casefold():
        raise SystemExit("Токен выдан другому боту. Откройте настройки снова.")
    if bot.api(token, "getWebhookInfo").get("url"):
        raise SystemExit("К боту уже подключён webhook. Сохранены его текущие настройки.")
    plist = Path.home() / "Library" / "LaunchAgents" / (LABEL + ".plist")
    config = {
        "Label": LABEL, "ProgramArguments": [sys.executable, str(Path(__file__).resolve())],
        "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False}, "ThrottleInterval": 30,
    }
    plist.parent.mkdir(exist_ok=True)
    temporary = plist.with_suffix(".plist.tmp")
    temporary.write_bytes(plistlib.dumps(config))
    temporary.replace(plist)
    domain = f"gui/{os.getuid()}"
    if subprocess.run([LAUNCHCTL, "print", domain + "/" + LABEL], capture_output=True).returncode == 0:
        subprocess.run([LAUNCHCTL, "bootout", domain + "/" + LABEL], check=True)
    subprocess.run([LAUNCHCTL, "bootstrap", domain, str(plist)], check=True)
    print("Служба подключена. Откройте https://t.me/Tony_August_bot и нажмите «Старт».")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--configure"]:
            install()
        else:
            os.environ["AUGUST_TELEGRAM_BOT_TOKEN"] = credentials()
            os.environ["AUGUST_TELEGRAM_BOT_USERNAME"] = HANDLE
            bot.main()
    except bot.TelegramError as error:
        sys.exit(str(error))
