import psycopg , os , requests , time
from psycopg.types.json import Jsonb
from menu_photo import read_menu
from menus import save_dishes
from guest_texts import text_for
from dotenv import load_dotenv

load_dotenv()
DB_URL = os.getenv("DB_URL")
token=os.getenv("TELEGRAM_GUEST_BOT_TOKEN")
TELEGRAM = f"https://api.telegram.org/bot{token}"
host_token=os.getenv("TELEGRAM_HOST_BOT_TOKEN")
host_chat=os.getenv("TELEGRAM_HOST_CHAT_ID")
HOST = f"https://api.telegram.org/bot{host_token}"

def telegram(method , payload):
    return requests.post(f"{TELEGRAM}/{method}" , json=payload , timeout=30)

def claim_group(conn):
    conn.execute("UPDATE menu_photos SET status = 'failed' where file_id IS NOT NULL AND status != 'failed' AND claimed_at < now() - interval '10 minutes' AND attempts >=2")
    row=conn.execute("SELECT chat_id FROM menu_photos p WHERE status='received' AND NOT EXISTS (SELECT 1 FROM menu_photos n WHERE n.chat_id = p.chat_id AND n.status='received' AND n.created_at > now() - interval '20 seconds') OR (file_id IS NOT NULL AND status != 'failed' AND claimed_at < now() - interval '10 minutes') ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED").fetchone()
    if row is None:
        conn.commit()
        return None
    else:
        rows=conn.execute("""
            UPDATE menu_photos
            SET status = CASE WHEN status='received' THEN 'running' ELSE status END ,
                claimed_at = now() ,
                attempts = attempts+1
            WHERE chat_id=%s
              AND (status='received'
                   OR (file_id IS NOT NULL AND status != 'failed' AND claimed_at < now() - interval '10 minutes'))
            RETURNING chat_id , message_id , property_id , file_id , language , status
            """ , (row[0],)).fetchall()
        conn.commit()
    return sorted(rows)

def claim_approval(conn):
    row= conn.execute("""UPDATE menu_approvals
                        SET claimed_at = now() , attempts = attempts+1
                        WHERE id = (SELECT id FROM menu_approvals
                        WHERE status='approved' AND (claimed_at IS NULL OR claimed_at < now() - interval '10 minutes')
                        ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED)
                        RETURNING id , restaurant , area , type , dishes , attempts""").fetchone()
    conn.commit()
    return row



def download(file_id):
    post=telegram("getFile" , {"file_id": file_id}).json()
    if post["ok"]:
        path=post["result"]["file_path"]
        file=requests.get(f"https://api.telegram.org/file/bot{token}/{path}" , timeout=30)
        if file.status_code != 200:
            raise RuntimeError(f"{file.status_code}")
    else:
        raise RuntimeError(post["description"])
    return file.content

def read_photo(conn , photo):
    chat_id , message_id , house , file_id , language , status= photo
    if status != 'running':
        return 
    result=read_menu(download(file_id) , language)
    if result is None or not result.is_menu:
        conn.execute("UPDATE menu_photos SET status='not_menu' WHERE chat_id=%s AND message_id=%s", (chat_id,message_id,))
        conn.commit()
    else:
        conn.execute("UPDATE menu_photos SET status='read' , dishes=%s , fully_read=%s WHERE chat_id=%s AND message_id=%s", (Jsonb([d.model_dump() for d in result.dishes]),result.fully_read, chat_id,message_id,))
        conn.commit()

def menu_text(dishes):
    lines=[]
    for d in dishes:
        line=d["name"]
        if d["translated"] != d["name"]:
            line += f" - {d['translated']}"
        if d["price"] is not None:
            line += f" - {d['price']:.2f} {d['currency']}"
        lines.append(line)
    return "\n".join(lines)

def guest_text(photos , language , all_read) :
    all_dishes=[]
    found_menu=False
    for status , dishes in photos:
        if status == "read":
            found_menu=True
            all_dishes += dishes
    if all_dishes:
        if not all_read:
            return text_for(language , "partly_read") + "\n\n" + menu_text(all_dishes) + "\n\n" + text_for(language , "menu_note")
        else:
            return menu_text(all_dishes) + "\n\n" + text_for(language , "menu_note")
    if found_menu:
        return text_for(language , "unreadable")
    return text_for(language , "not_menu")

def split_text(text):
    parts=[]
    part=""
    for line in text.split("\n"):
        if len(part) + len(line) + 1 > 4000:
            parts.append(part)
            part=""
        part += line + "\n"
    parts.append(part)
    return parts

def send_guest(conn , chat_id , message_ids , text):
    for part in split_text(text):
        reply=telegram("sendMessage" , {"chat_id": chat_id, "text": part}).json()
        if not reply["ok"]:
            raise RuntimeError(reply["description"])
    conn.execute("UPDATE menu_photos SET guest_sent_at=now() WHERE chat_id=%s AND message_id=ANY(%s)" , (chat_id , message_ids,))
    conn.commit()

def save_approval(conn , chat_id , message_ids , dishes):
    first_message_id=message_ids[0]
    row=conn.execute("""
        INSERT INTO menu_approvals (chat_id , first_message_id , message_ids , dishes)
        VALUES (%s , %s , %s , %s)
        ON CONFLICT (chat_id , first_message_id) DO UPDATE SET dishes = EXCLUDED.dishes
        RETURNING id
        """ , (chat_id , first_message_id , message_ids , Jsonb(dishes))).fetchone()
    conn.commit()
    return row[0]

def send_host(conn , chat_id , photos , text, dishes):
    for message_id , file_id in photos:
        reply=requests.post(f"{HOST}/sendPhoto" , data={"chat_id": host_chat} , files={"photo": ("menu.jpg" , download(file_id))} , timeout=60).json()
        if not reply["ok"]:
            raise RuntimeError(reply["description"])
    message_ids=[p[0] for p in photos]
    approval_id=save_approval(conn , chat_id , message_ids , dishes)
    keyboard = { "inline_keyboard": [
                    [ {"text": "✅ Στα μενού", "callback_data": f"menu:yes:{approval_id}"}, {"text": "❌ Όχι", "callback_data": f"menu:no:{approval_id}"} ]
                        ]
                }
    parts=split_text(text)
    for part in parts[:-1]:
        sent=requests.post(f"{HOST}/sendMessage" ,  json={"chat_id": host_chat, "text": part} , timeout=30).json()
        if not sent["ok"]:
            raise RuntimeError(sent["description"])
    sent=requests.post(f"{HOST}/sendMessage" ,  json={"chat_id": host_chat, "text": parts[-1] ,"reply_markup": keyboard} , timeout=30).json()
    if not sent["ok"]:
        raise RuntimeError(sent["description"])
    conn.execute("UPDATE menu_photos SET host_sent_at=now() WHERE chat_id=%s AND message_id=ANY(%s)" , (chat_id , message_ids,))
    conn.commit() 

def handle_group(conn , group):
    chat_id , _ , house , _ , language , _ = group[0]
    message_ids=[photo[1] for photo in group]
    for photo in group:
        read_photo(conn , photo)
    rows=conn.execute("SELECT message_id , file_id , status , dishes , guest_sent_at , host_sent_at , restaurant , fully_read FROM menu_photos WHERE chat_id=%s AND message_id=ANY(%s) ORDER BY message_id" , (chat_id , message_ids)).fetchall()
    conn.commit()
    for_guest=[]
    for_host=[]
    host_dishes=[]
    place="Χωρίς Όνομα"
    all_read=True
    for message_id , file_id , status , dishes , guest_sent_at , host_sent_at , restaurant , fully_read in rows:
        if restaurant:
            place=restaurant
        if fully_read is False:
            all_read=False
        if not guest_sent_at:
            for_guest.append((status , dishes))
        if dishes and not host_sent_at:
            for_host.append((message_id , file_id))
            host_dishes += dishes
    if for_guest:
        send_guest(conn , chat_id , message_ids , guest_text(for_guest , language, all_read))
    if for_host:
        note=f"📷 {house}: ο επισκέπτης έστειλε κατάλογο.\nΕστιατόριο: {place}\nΤα πιάτα τα διάβασε LLM και μπορεί να έχουν λάθη.\n\n"
        if not all_read:
            note+="⚠️ Δεν διαβάστηκε όλη η φωτογραφία, μπορεί να λείπουν πιάτα ή τιμές.\n\n"
        send_host(conn , chat_id , for_host , note + menu_text(host_dishes) , host_dishes)
    conn.execute("UPDATE menu_photos SET file_id=NULL WHERE chat_id=%s AND message_id=ANY(%s)" , (chat_id , message_ids))
    conn.commit()

def handle_approval(conn , approval):
    approval_id , restaurant , area , type , dishes , attempts = approval
    result = save_dishes(restaurant , area , type ,dishes)
    conn.execute("UPDATE menu_approvals SET status='saved' WHERE id=%s" , (approval_id,))
    conn.commit()
    text=f"✅ Μπήκαν {result['added']} πιάτα στο {restaurant}."
    if result["updated"]:
        text+=f"\nΕνημερώθηκαν {result['updated']} τιμές."
    requests.post(f"{HOST}/sendMessage" , json={"chat_id": host_chat , "text": text} , timeout=30)

if __name__ == "__main__":
    with psycopg.connect(DB_URL) as conn:
        while True:
            group=claim_group(conn)
            if group is None:
                approval=claim_approval(conn)
                if approval is None:
                    time.sleep(2)
                else:
                    try:
                        handle_approval(conn , approval)
                    except Exception as e:
                        conn.rollback()
                        row=conn.execute("""UPDATE menu_approvals
                            SET last_error=%s , status = CASE WHEN attempts >= 2 THEN 'failed' ELSE status END
                            WHERE id=%s AND status='approved'
                            RETURNING status
                            """ , (str(e).replace(host_token , "***") , approval[0],)).fetchone()
                        conn.commit()
                        if row and row[0]=='failed':
                            try:
                                requests.post(f"{HOST}/sendMessage" , json={"chat_id": host_chat , "text": f"❌ Τα πιάτα για το {approval[1]} δεν μπήκαν στα μενού."} , timeout=30)
                            except requests.RequestException:
                                print("δεν στάλθηκε το μήνυμα λάθους")
            else:
                try:
                    handle_group(conn , group)
                except Exception as e:
                    conn.rollback()
                    chat_id= group[0][0]
                    message_ids=[photo[1] for photo in group]
                    hide=str(e).replace(token, "***")
                    conn.execute("UPDATE menu_photos SET last_error = %s , status = CASE WHEN attempts >= 2 THEN 'failed' ELSE status END WHERE chat_id = %s AND message_id=ANY(%s)" , (hide.replace(host_token , "***") , chat_id, message_ids))
                    status , guest_sent_at=conn.execute("SELECT status , guest_sent_at from menu_photos where chat_id = %s AND message_id=ANY(%s)" , (chat_id , message_ids)).fetchone()
                    conn.commit()
                    if status=='failed' and not guest_sent_at:
                        try:
                            telegram("sendMessage" , {"chat_id": chat_id , "text": text_for(group[0][4] , "error")})
                        except requests.RequestException:
                            print("δεν στάλθηκε το μήνυμα λάθους")
                    print(type(e).__name__, type(e).__mro__)
