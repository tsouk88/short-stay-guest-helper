import psycopg ,requests
from dotenv import load_dotenv
import os , time

load_dotenv()
token=os.getenv("TELEGRAM_GUEST_BOT_TOKEN")
TELEGRAM = f"https://api.telegram.org/bot{token}"
API="http://127.0.0.1:8000/message"

def telegram(method , payload):
    return requests.post(f"{TELEGRAM}/{method}" , json=payload , timeout=10)

offset=None

while True:
    try:
        with psycopg.connect(os.getenv("DB_URL")) as conn:
            while True:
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
                    info=telegram("getUpdates" , {"offset" : offset}).json()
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
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": "Welcome! Ask me anything about your stay."})
                                    else:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": "Please scan the QR code in the house"})
                                else:
                                    reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": "Please scan the QR code in the house"})
                            elif text:
                                row = conn.execute("SELECT property_id FROM telegram_chats WHERE chat_id = %s" , (guest_chat,)).fetchone()
                                conn.commit()
                                if not row:
                                    reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": "Please scan the QR code in the house"})  
                                else:
                                    house=row[0]
                                    apicall=requests.post(API , json= {"id": f"{guest_chat}:{m["message"]["message_id"]}" , "name": f"{guest_chat}" , "property_id": house , "message": text , "channel": "telegram"} , timeout=10)
                                    print(apicall.status_code)
                        offset = m["update_id"] + 1
                except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__name__)         
                time.sleep(5)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)