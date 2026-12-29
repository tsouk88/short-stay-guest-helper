import psycopg ,requests
from dotenv import load_dotenv
from guest_texts import choose_language , text_for
from errors import log_error
import os , time 

load_dotenv()
token=os.getenv("TELEGRAM_GUEST_BOT_TOKEN")
TELEGRAM = f"https://api.telegram.org/bot{token}"
API=os.getenv("API_URL" , "http://127.0.0.1:8000") + "/message"

def telegram(method , payload):
    return requests.post(f"{TELEGRAM}/{method}" , json=payload , timeout=10)

def is_name(text):
    return len(text) <= 60 and "?" not in text and ";" not in text

def save_name(conn , message):
    asked=message.get("reply_to_message")
    if not asked:
        return None
    name=message["text"]
    if not is_name(name):
        return None
    chat_id=message["chat"]["id"]
    question_id=asked["message_id"]
    row=conn.execute("UPDATE menu_photos SET restaurant=%s WHERE chat_id=%s AND question_id=%s AND restaurant IS NULL RETURNING language" , (name , chat_id , question_id)).fetchone()
    conn.commit()
    if row is None:
        return None
    return row[0]

offset=None

while True:
    try:
        with psycopg.connect(os.getenv("DB_URL")) as conn:
            while True:
                rows=conn.execute("SELECT id , sender_ref , guest_language from messages WHERE channel='telegram' and handoff_note_delivered_at is NULL and handoff_at IS NOT NULL ORDER BY created_at").fetchall()
                conn.commit()
                for row in rows:
                    msg_id , sender_ref , guest_language = row
                    try:
                        reply=telegram("sendMessage" , {"chat_id": sender_ref, "text": text_for(guest_language, "handoff")} ).json()
                        if reply["ok"]:
                            conn.execute(" UPDATE messages SET handoff_note_delivered_at = now() WHERE id = %s" , (msg_id,))
                            conn.commit()
                        else:
                            print(reply["description"])
                    except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__name__)       
                rows=conn.execute("SELECT id , sender_ref , reply_text from messages WHERE status='sent' and channel='telegram' and delivered_at is NULL and reply_text IS NOT NULL ORDER BY created_at").fetchall()
                conn.commit()
                for row in rows:
                    msg_id , sender_ref , reply_text = row
                    try:
                        reply=telegram("sendMessage" , {"chat_id": sender_ref, "text": reply_text} ).json()
                        if reply["ok"]:
                            conn.execute(" UPDATE messages SET delivered_at = now() WHERE id = %s" , (msg_id,))
                            conn.commit()
                        else:
                            print(reply["description"])
                    except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__name__)       
                try :
                    info=telegram("getUpdates" , {"offset" : offset , "timeout": 5}).json()
                    if not info["ok"]:
                        print(info["description"])
                        info={"result": []}
                        time.sleep(5)
                    for m in info["result"]:
                        if "message" in m:
                            text=m["message"].get("text")
                            guest_chat=m["message"]["chat"]["id"]
                            if text and text.startswith("/start"):
                                c=text.split()
                                if len(c)>1:
                                    house= c[1]
                                    row=conn.execute("SELECT 1 FROM chunks WHERE property_id=%s" , (house ,)).fetchone()
                                    conn.commit()
                                    if row :
                                        conn.execute("INSERT INTO telegram_chats (chat_id, property_id) VALUES (%s, %s) ON CONFLICT (chat_id) DO UPDATE SET property_id = EXCLUDED.property_id, started_at = now()", (guest_chat , house,))
                                        conn.commit()
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "welcome")})
                                    else:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "scan_qr")})
                                else:
                                    reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "scan_qr")})
                            elif text and (name_lang := save_name(conn , m["message"])):
                                reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": text_for(name_lang , "name_saved") + " " + text , "reply_markup": {"remove_keyboard": True}})
                            elif text:
                                row = conn.execute("SELECT property_id FROM telegram_chats WHERE chat_id = %s" , (guest_chat,)).fetchone()
                                conn.commit()
                                if not row:
                                    reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "scan_qr")})  
                                else:
                                    house=row[0]
                                    apicall=requests.post(API , json= {"id": f"{guest_chat}:{m["message"]["message_id"]}" , "name": f"{guest_chat}" , "property_id": house , "message": text , "channel": "telegram"} , timeout=10)
                                    code=apicall.status_code
                                    print(code)
                                    if code == 429:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "rate_limit")})
                                    elif code == 422:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "too_long")})
                                    elif code== 400:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "unclear")})
                                    elif code != 200:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "error")})     
                            elif "photo" in m["message"]:
                                    row = conn.execute("SELECT property_id FROM telegram_chats WHERE chat_id = %s" , (guest_chat,)).fetchone()  
                                    conn.commit()
                                    if not row:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "scan_qr")})
                                    else:
                                        house=row[0]
                                        fileid= m["message"]["photo"][-1]["file_id"]
                                        lang_row = conn.execute("SELECT guest_language FROM messages WHERE channel='telegram' AND sender_ref=%s AND guest_language IS NOT NULL ORDER BY created_at DESC LIMIT 1" , (str(guest_chat),)).fetchone()
                                        conn.commit()
                                        if lang_row:
                                            lang=lang_row[0]
                                        else:
                                            lang= m["message"]["from"].get("language_code") or "en"
                                        mine , total = conn.execute("SELECT count(*) FILTER (WHERE chat_id=%s) , count(*) FROM menu_photos WHERE created_at > now() - interval '1 day'" , (guest_chat,)).fetchone()
                                        if total<20 and mine<8:
                                            recent=conn.execute("SELECT 1 FROM menu_photos WHERE chat_id=%s AND created_at > now() - interval '20 seconds' LIMIT 1" , (guest_chat,)).fetchone()
                                            conn.execute("INSERT into menu_photos (chat_id , message_id , property_id , file_id , language) VALUES (%s , %s , %s , %s , %s) ON CONFLICT (chat_id, message_id) DO NOTHING" , (guest_chat, m["message"]["message_id"] , house , fileid , lang))
                                            conn.commit()
                                            if not recent:
                                                reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": text_for(lang , "reading_menu") , "reply_markup": {"force_reply": True}}).json()
                                                if reply["ok"]:
                                                    conn.execute("UPDATE menu_photos SET question_id=%s WHERE chat_id=%s and message_id=%s" , (reply["result"]["message_id"] ,guest_chat ,m["message"]["message_id"], ))
                                                    conn.commit()
                                        else:
                                            reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": text_for(lang , "photo_limit")})  
                        offset = m["update_id"] + 1
                except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__name__)         
                        time.sleep(5)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)
    except Exception:
        log_error("guest_bot")
        raise