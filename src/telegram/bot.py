"""Private-chat entry point for the August massage course. Requires Python 3."""
import json
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

NAME = "Август"
COURSE = "https://tony-august.github.io/telegram/"
OPEN_LESSON = "https://tony-august.github.io/open-lesson/?from=telegram"
LESSON_LABEL = "Открытый урок с видео"

def lesson_button():
    return [{"text": LESSON_LABEL, "web_app": {"url": OPEN_LESSON}},
            {"text": "Видео в чате", "callback_data": "open_lesson_video"}]

GREETING = "Привет! Я Таня. На моём курсе массажа я покажу, как поставить руки и куда вести ладонь. Начнём с поглаживания спины?"


class TelegramError(Exception):
    def __init__(self, status, delay=3, unchanged=False):
        self.unchanged = unchanged
        super().__init__(f"Telegram API: {status}")
        self.status = status
        self.delay = delay


def api(token, method, **params):
    req = Request(f"https://api.telegram.org/bot{token}/{method}",
                  data=json.dumps(params).encode(), headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=40) as response:
            payload = json.load(response)
    except HTTPError as exc:
        with exc:
            try:
                error = json.load(exc)
                delay = int(error.get("parameters", {}).get("retry_after", 3))
            except (ValueError, TypeError):
                delay = 3
                error = {}
        raise TelegramError(exc.code, delay, "message is not modified" in error.get("description","")) from None
    except (OSError, URLError):
        raise TelegramError(503) from None
    if not payload.get("ok"):
        raise TelegramError(payload.get("error_code", 500))
    return payload["result"]


def reply(message):
    chat = message.get("chat", {})
    if chat.get("type") != "private" or not isinstance(message.get("text"), str):
        return None
    command = message["text"].split(maxsplit=1)
    start = command and command[0].split("@", 1)[0].lower() == "/start"
    return {"chat_id": chat["id"], "text": GREETING if start else "Открыть уроки Тани можно по кнопке ниже.",
            "reply_markup": {"inline_keyboard": [lesson_button(), [{"text": "Открыть курс", "web_app": {"url": COURSE}}]]}}


ZONES = {"back":"Спина","legs":"Ноги","neck":"Шея","chest":"Грудь","belly":"Живот","arms":"Руки","face":"Лицо"}

def zone_widget(chat_id):
    buttons = "".join(f"<button onclick=\"choose('{key}')\">{name}</button>" for key,name in ZONES.items())
    html = ('<style>button{margin:3px;padding:8px}p{margin:4px}</style>'
            '<h3>Какую зону разберём?</h3>' + buttons + '<p id="status"></p>'
            '<script>function choose(k){const s=document.getElementById("status");'
            'TelegramWidget.request("zone:"+k).then(a=>s.textContent=a.result,'
            '()=>s.textContent="Попробуйте ещё раз или откройте курс по кнопке ниже.");}</script>')
    return {"chat_id":chat_id,"html":html,"allow_queries":True,"caption":GREETING,
            "show_caption_above_media":True,"reply_markup":course_button()}

def course_button(zone=None):
    text = "Открыть курс" if not zone else "К упражнениям · " + ZONES[zone]
    url = COURSE if not zone else COURSE + "?zone=" + zone
    return {"inline_keyboard":[[{"text":text,"web_app":{"url":url}}], lesson_button()]}

def send_lesson_video(token, chat_id):
    api(token, "sendVideo", chat_id=chat_id,
        video=OPEN_LESSON.split("?")[0] + "demonstration.mp4",
        supports_streaming=True,
        caption=("Поглаживание 1. Продольное поглаживание одной ладонью\n\n"
                 "Проведи ладонь снизу вверх по первой массажной линии до надплечья. "
                 "Вернись кончиками пальцев. Пройди так линии со второй по четвёртую "
                 "и повтори на другой стороне. Сохраняй лёгкий контакт над костными выступами."),
        reply_markup={"inline_keyboard": [[{"text": "Разобрать и отработать приём",
                                           "web_app": {"url": OPEN_LESSON}}]]})


def dispatch(token, update):
    callback = update.get("callback_query", {})
    if callback.get("data") == "open_lesson_video":
        chat = callback.get("message", {}).get("chat", {})
        api(token, "answerCallbackQuery", callback_query_id=callback["id"])
        if chat.get("type") == "private" and chat.get("id") == callback.get("from", {}).get("id"):
            send_lesson_video(token, chat["id"])
        return
    query = update.get("widget_query")
    if query:
        chat = query.get("chat") or {}
        zone = query.get("data","").removeprefix("zone:") if query.get("data","").startswith("zone:") else ""
        if (chat.get("type")!="private" or chat.get("id")!=query.get("from",{}).get("id")
                or not query.get("message_id") or zone not in ZONES):
            api(token,"answerWidgetQuery",widget_query_id=query["id"],data="Откройте виджет в личном чате.")
            return
        try:
            api(token,"editMessageReplyMarkup",chat_id=chat["id"],message_id=query["message_id"],reply_markup=course_button(zone))
        except TelegramError as exc:
            if not exc.unchanged: raise
        api(token,"answerWidgetQuery",widget_query_id=query["id"],data="Выбрано: "+ZONES[zone]+". Нажмите кнопку под карточкой.")
        return
    message=update.get("message",{})
    answer=reply(message)
    if not answer: return
    if message["text"].split(maxsplit=1)[0].split("@")[0].lower() == "/lesson":
        send_lesson_video(token, answer["chat_id"])
        return
    if answer["text"]==GREETING or message.get("text","").split("@")[0].strip()=="/zones":
        try:
            api(token,"sendWidget",**zone_widget(answer["chat_id"]))
            return
        except TelegramError as exc:
            if exc.status not in (400,404): raise
        answer["reply_markup"]={"inline_keyboard":[lesson_button()] + [course_button(key)["inline_keyboard"][0] for key in ZONES]}
    api(token,"sendMessage",**answer)


def main():
    token = os.environ.get("AUGUST_TELEGRAM_BOT_TOKEN")
    handle = os.environ.get("AUGUST_TELEGRAM_BOT_USERNAME", "").lstrip("@")
    if not token or not handle:
        sys.exit("Укажите AUGUST_TELEGRAM_BOT_TOKEN и AUGUST_TELEGRAM_BOT_USERNAME для бота курса.")
    if not re.fullmatch(r"[0-9]+:[\w-]+", token, re.ASCII):
        sys.exit("Проверьте формат токена бота курса.")
    if api(token, "getMe")["username"].casefold() != handle.casefold():
        sys.exit("Токен принадлежит другому @username. Проверьте настройки бота курса.")
    if api(token, "getWebhookInfo").get("url"):
        sys.exit("У этого бота активен webhook. Подключите обработчик к существующему сервису.")
    menu = {"type": "web_app", "text": "Курс", "web_app": {"url": COURSE}}
    if api(token, "getChatMenuButton") != menu:
        api(token, "setChatMenuButton", menu_button=menu)
    for lang in ("", "ru"):
        if api(token, "getMyName", language_code=lang)["name"] != NAME:
            api(token, "setMyName", name=NAME, language_code=lang)
    print(f"{NAME} запущен (@{handle}).", flush=True)
    offset = 0
    while True:
        try:
            updates = api(token, "getUpdates", offset=offset, timeout=25, allowed_updates=["message","widget_query","callback_query"])
            for update in updates:
                try:
                    dispatch(token,update)
                except TelegramError as exc:
                    if exc.status not in (400,403): raise
                offset = update["update_id"] + 1
        except TelegramError as exc:
            if exc.status != 429 and exc.status < 500:
                raise
            time.sleep(max(1, exc.delay))


if __name__ == "__main__":
    try:
        main()
    except TelegramError as error:
        sys.exit(str(error))
