import psycopg ,requests
from dotenv import load_dotenv
import os , time

load_dotenv()
token=os.getenv("TELEGRAM_HOST_BOT_TOKEN")
chat_id=os.getenv("TELEGRAM_HOST_CHAT_ID")

while True:
    try:
        with psycopg.connect(os.getenv("DB_URL")) as conn:
            while True:
                rows=conn.execute("SELECT id , property_id ,COALESCE(body_el , body) , COALESCE(draft_el,draft) FROM messages WHERE status='awaiting_approval' AND notified_at is NULL ORDER BY created_at").fetchall()
                conn.commit()
                for row in rows:
                    message_id , property_id , body ,draft = row
                    text=f"{property_id}\n{body}\n{draft}"
                    try:
                        data= requests.post(f"https://api.telegram.org/bot{token}/sendMessage" , json={"chat_id": chat_id , "text": text } , timeout=10)
                        check=data.json()
                        if check["ok"]:
                            conn.execute("UPDATE messages SET notified_at = now() WHERE id=%s" , (message_id,),)
                            conn.commit()
                        else:
                            print(check["description"])
                    except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__mro__)
                time.sleep(5)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)