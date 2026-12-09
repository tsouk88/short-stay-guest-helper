import psycopg ,requests
from dotenv import load_dotenv
import os , time

load_dotenv()
token=os.getenv("TELEGRAM_HOST_BOT_TOKEN")
chat_id=os.getenv("TELEGRAM_HOST_CHAT_ID")
API="http://127.0.0.1:8000/decision"


offset=None
while True:
    try:
        with psycopg.connect(os.getenv("DB_URL")) as conn:
            while True:
                rows=conn.execute("SELECT id , property_id ,COALESCE(body_el , body) , COALESCE(draft_el,draft) FROM messages WHERE status='awaiting_approval' AND notified_at is NULL ORDER BY created_at").fetchall()
                conn.commit()
                for row in rows:
                    message_id , property_id , body ,draft = row
                    keyboard = { "inline_keyboard": [
                                    [ {"text": "✅ Έγκριση", "callback_data": f"approve:{message_id}"}, {"text": "❌ Απόρριψη", "callback_data": f"reject:{message_id}"} ]
                                        ]
                                    }
                    text=f"🏠{property_id}\n❓ Guest: {body}\n✍️ Απάντηση: {draft}"
                    try:
                        data= requests.post(f"https://api.telegram.org/bot{token}/sendMessage" , json={"chat_id": chat_id , "text": text , "reply_markup": keyboard } , timeout=10)
                        check=data.json()
                        if check["ok"]:
                            conn.execute("UPDATE messages SET notified_at = now() WHERE id=%s" , (message_id,),)
                            conn.commit()
                        else:
                            print(check["description"])
                    except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__mro__)
                try:
                    info=requests.get(f"https://api.telegram.org/bot{token}/getUpdates" , params= {"offset" : offset} , timeout=10 ).json()
                    for m in info["result"]:
                        if "callback_query" in m:
                            if str(m["callback_query"]["from"]["id"]) == chat_id:
                                dec , msgid = m["callback_query"]["data"].split(":")
                                try:
                                    sent=requests.post(API, json={"id" : msgid , "decision": dec , "edited_body" : None} , timeout=10)
                                    if sent.status_code == 200:
                                        reply=requests.post(f"https://api.telegram.org/bot{token}/answerCallbackQuery" , json= {"callback_query_id":  m["callback_query"]["id"], "text" : "Καταχωρήθηκε"} , timeout=10)
                                        clear=requests.post(f"https://api.telegram.org/bot{token}/editMessageText" , json= {"chat_id": chat_id , "message_id": m["callback_query"]["message"]["message_id"], "text" : f"{m["callback_query"]["message"]["text"]}\nΚαταχωρήθηκε\n{dec}"} , timeout=10)
                                    elif sent.status_code == 409:
                                        reply=requests.post(f"https://api.telegram.org/bot{token}/answerCallbackQuery" , json= {"callback_query_id":  m["callback_query"]["id"], "text" : "Έχει ήδη καταχωρηθεί"} , timeout=10)
                                        clear=requests.post(f"https://api.telegram.org/bot{token}/editMessageText" , json= {"chat_id": chat_id , "message_id": m["callback_query"]["message"]["message_id"], "text" : f"{m["callback_query"]["message"]["text"]}\n Έχει ήδη καταχωρηθεί "} , timeout=10)
                                    else:
                                        print(sent.status_code)
                                except  requests.ConnectionError as e:
                                    reply=requests.post(f"https://api.telegram.org/bot{token}/answerCallbackQuery" , json= {"callback_query_id":  m["callback_query"]["id"] , "text" : "Δεν πέρασε δοκίμασε ξανα"} , timeout=10)
                        offset = m["update_id"] + 1
                except requests.RequestException as e:
                    hide=str(e).replace(token, "***")
                    print(hide, type(e).__name__)
                time.sleep(5)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)