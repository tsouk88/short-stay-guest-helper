import psycopg ,requests
from dotenv import load_dotenv
from host_menu import menu_button , menu_name
from errors import log_error
import os , time

load_dotenv()
token=os.getenv("TELEGRAM_HOST_BOT_TOKEN")
chat_id=os.getenv("TELEGRAM_HOST_CHAT_ID")
API=os.getenv("API_URL" , "http://127.0.0.1:8000") + "/decision"
TELEGRAM = f"https://api.telegram.org/bot{token}"

def telegram(method , payload):
    return requests.post(f"{TELEGRAM}/{method}" , json=payload , timeout=10)

DECISION_LABELS = {"approve": "✅ Εγκρίθηκε", "handoff": "🙋 Το ανέλαβες. Κάνε reply εδώ όταν θέλεις να απαντήσεις."}

offset=None
while True:
    try:
        with psycopg.connect(os.getenv("DB_URL")) as conn:
            while True:
                checkerr=conn.execute("SELECT id , service , error from errors WHERE notified_at IS NULL ORDER BY created_at").fetchall()
                conn.commit()
                for err in checkerr:
                    id , service , error = err
                    lines=error.strip().splitlines()
                    tail="\n".join(lines[-5:])
                    try:
                        data= telegram("sendMessage", {"chat_id": chat_id , "text": f"⚠️{service} έπεσε :{tail}"}).json()
                        if data["ok"]:
                            conn.execute("UPDATE errors SET notified_at = now() WHERE id = %s" , (id,))
                            conn.commit()
                        else:
                            print(data["description"])
                    except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__mro__)
                rows=conn.execute("SELECT id , property_id ,host_mode ,decision , off_topic , checklist ,COALESCE(body_el , body) , COALESCE(draft_el,draft) FROM messages WHERE status='awaiting_approval' AND notified_at is NULL ORDER BY created_at").fetchall()
                conn.commit()
                for row in rows:
                    message_id , property_id , host_mode ,decision ,off_topic , checklist, body ,draft = row
                    keyboard = { "inline_keyboard": [
                                    [ {"text": "✅ Έγκριση", "callback_data": f"approve:{message_id}"}, {"text": "🙋 Θα απαντήσω εγώ", "callback_data": f"handoff:{message_id}"} ]
                                        ]
                                    }
                    if decision == "edit":
                        text=f"✏️Το κείμενό σου, μεταφρασμένο. Εγκρίνεις για αποστολή;\n🏠{property_id}\n❓Guest: {body}\n✍️ Απάντηση: {draft}"
                    elif host_mode:
                        text=f"🏠{property_id}\n❓Guest: {body}\n✍️ Κάνε reply εδώ για να απαντήσεις."
                        keyboard= {"inline_keyboard": []}
                    else:
                        text=f"🏠{property_id}\n❓ Guest: {body}\n✍️ Απάντηση: {draft}"
                        if off_topic:
                            text="🚫 Μοιάζει άσχετο με τη διαμονή\n" + text
                        if checklist:
                            text=f"⚠️ Δεν υπάρχει στις σημειώσεις:{", ".join(checklist)}\n" + text
                    try:
                        data= telegram("sendMessage", {"chat_id": chat_id , "text": text , "reply_markup": keyboard })
                        check=data.json()
                        if check["ok"]:
                            conn.execute("UPDATE messages SET notified_at = now() , telegram_msgid=%s WHERE id=%s" , (check["result"]["message_id"],message_id,))
                            conn.commit()
                        else:
                            print(check["description"])
                    except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__mro__)
                try:
                    info=telegram("getUpdates" , {"offset" : offset , "timeout": 5}).json()
                    if not info["ok"]:
                        print(info["description"])
                        info={"result": []}
                        time.sleep(5)
                    for m in info["result"]:
                        if "callback_query" in m and m["callback_query"]["data"].startswith("menu:"):
                            if str(m["callback_query"]["from"]["id"]) == chat_id:
                                text , keyboard =menu_button(conn , m["callback_query"]["data"] , m["callback_query"]["message"]["message_id"])
                                reply=telegram("answerCallbackQuery" , {"callback_query_id":  m["callback_query"]["id"], "text" : text})
                                payload={"chat_id": chat_id , "message_id": m["callback_query"]["message"]["message_id"], "text" : f"{m["callback_query"]["message"]["text"]}\n{text}"}
                                if keyboard:
                                    payload["reply_markup"]=keyboard
                                clear=telegram("editMessageText" , payload) 
                        elif "callback_query" in m:
                            if str(m["callback_query"]["from"]["id"]) == chat_id:
                                dec , msgid = m["callback_query"]["data"].split(":")
                                if dec == "resume":
                                    conn.execute("UPDATE telegram_chats SET host_until=NULL WHERE chat_id::text = (SELECT sender_ref FROM messages WHERE id = %s)" , (msgid,))
                                    conn.commit()
                                    reply=telegram("answerCallbackQuery" , {"callback_query_id":  m["callback_query"]["id"], "text" : "Συνεχίζει ο βοηθός"})
                                    clear=telegram("editMessageText" , {"chat_id": chat_id , "message_id": m["callback_query"]["message"]["message_id"], "text" : f"{m["callback_query"]["message"]["text"]}\n🤖 Συνεχίζει ο βοηθός"})                                
                                else:
                                    try:
                                        sent=requests.post(API, json={"id" : msgid , "decision": dec , "edited_body" : None} , timeout=10)
                                        if sent.status_code == 200:
                                            reply=telegram("answerCallbackQuery" , {"callback_query_id":  m["callback_query"]["id"], "text" : "Καταχωρήθηκε"})
                                            clear=telegram("editMessageText" , {"chat_id": chat_id , "message_id": m["callback_query"]["message"]["message_id"], "text" : f"{m["callback_query"]["message"]["text"]}\nΚαταχωρήθηκε\n{DECISION_LABELS[dec]}"})
                                        elif sent.status_code == 409:
                                            reply=telegram("answerCallbackQuery" , {"callback_query_id":  m["callback_query"]["id"], "text" : "Έχει ήδη καταχωρηθεί"})
                                            clear=telegram("editMessageText", {"chat_id": chat_id , "message_id": m["callback_query"]["message"]["message_id"], "text" : f"{m["callback_query"]["message"]["text"]}\n Έχει ήδη καταχωρηθεί "})
                                        else:
                                            print(sent.status_code)
                                    except  requests.ConnectionError as e:
                                        reply=telegram("answerCallbackQuery" , {"callback_query_id":  m["callback_query"]["id"] , "text" : "Δεν πέρασε δοκίμασε ξανα"} )
                        elif "message" in m:
                            if str(m["message"]["from"]["id"]) == chat_id:
                                if "reply_to_message" in m["message"]:
                                    hosttext=m["message"].get("text")
                                    if hosttext is None:
                                        telecall=telegram("sendMessage" ,{"chat_id": chat_id , "text": "Στείλε τη διόρθωση ως κείμενο." } )
                                    else:
                                        found=conn.execute("SELECT id , handoff_at , host_mode FROM messages WHERE telegram_msgid= %s" ,(m["message"]["reply_to_message"]["message_id"],) ).fetchone()
                                        conn.commit()
                                        if not found:
                                            text , keyboard = menu_name(conn , m["message"]["reply_to_message"]["message_id"] , hosttext)
                                            payload={"chat_id": chat_id , "text": text}
                                            if keyboard:
                                                payload["reply_markup"]=keyboard
                                            telecall=telegram("sendMessage" , payload)
                                        else:
                                            try:
                                                apicall=requests.post(API , json={"id": str(found[0]), "decision": "edit" , "edited_body": hosttext} ,timeout=10)
                                                if apicall.status_code == 200:
                                                    keyboard = {"inline_keyboard": []}
                                                    if found[1] or found[2]:
                                                        keyboard = { "inline_keyboard": [
                                                                        [ {"text": "🤖 Συνεχίζει ο βοηθός" , "callback_data": f"resume:{found[0]}"}]
                                                                            ]
                                                                            }
                                                    telecall=telegram("sendMessage" ,{"chat_id": chat_id , "text": f"{hosttext}\nΗ απάντηση:"  , "reply_markup": keyboard})
                                                    clear=telegram("editMessageText" ,{"chat_id": chat_id , "message_id": m["message"]["reply_to_message"]["message_id"] , "text": f"{m["message"]["reply_to_message"]["text"]}\n✏️ Διορθώθηκε"})
                                                elif apicall.status_code == 409:
                                                    telecall=telegram("sendMessage" ,{"chat_id": chat_id , "text": "Το μήνυμα έχει ήδη αποφασιστεί" })
                                                    clear=telegram("editMessageText" , {"chat_id": chat_id , "message_id": m["message"]["reply_to_message"]["message_id"] , "text": f"{m["message"]["reply_to_message"]["text"]}\nΈχει ήδη καταχωρηθεί"} )
                                                else:
                                                    telecall=telegram("sendMessage" ,{"chat_id": chat_id , "text": f"Κάτι πήγε λάθος: {apicall.status_code}" } )
                                            except requests.ConnectionError as e:
                                                    telecall=telegram("sendMessage", {"chat_id": chat_id , "text": "Δεν πέρασε δοκίμασε ξανα" } )
                                else:
                                    telecall=telegram("sendMessage" ,{"chat_id": chat_id , "text": "Για να διορθώσεις μια απάντηση, κάνε σύρσιμο δεξιά πάνω στην ειδοποίηση και γράψε εκεί." } )
                        offset = m["update_id"] + 1
                except requests.RequestException as e:
                    hide=str(e).replace(token, "***")
                    print(hide, type(e).__name__)
                    time.sleep(5)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)
    except Exception:
        log_error("host_bot")
        raise