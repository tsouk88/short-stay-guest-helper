import psycopg ,requests
from dotenv import load_dotenv
import os , time

load_dotenv()
token=os.getenv("TELEGRAM_GUEST_BOT_TOKEN")
TELEGRAM = f"https://api.telegram.org/bot{token}"
API="http://127.0.0.1:8000/message"

def telegram(method , payload):
    return requests.post(f"{TELEGRAM}/{method}" , json=payload , timeout=10)

TEXTS = {
    "welcome": {
        "en": "Welcome! Ask me anything about your stay.",
        "el": "Καλώς ήρθατε! Ρωτήστε με ό,τι θέλετε για τη διαμονή σας.",
        "tr": "Hoş geldiniz! Konaklamanızla ilgili her şeyi sorabilirsiniz.",
        "nb": "Velkommen! Spør meg om alt du lurer på angående oppholdet ditt.",
        "no": "Velkommen! Spør meg om alt du lurer på angående oppholdet ditt.",
        "sv": "Välkommen! Fråga mig vad du vill om din vistelse.",
    },
    "scan_qr": {
        "en": "Please scan the QR code in the house.",
        "el": "Παρακαλώ σκανάρετε τον κωδικό QR που υπάρχει στο σπίτι.",
        "tr": "Lütfen evdeki QR kodunu tarayın.",
        "nb": "Vennligst skann QR-koden i huset.",
        "no": "Vennligst skann QR-koden i huset.",
        "sv": "Vänligen skanna QR-koden i huset.",
    },
    "rate_limit": {
        "en": "We're receiving a lot of messages right now. Please try again in a little while.",
        "el": "Λαμβάνουμε πολλά μηνύματα αυτή τη στιγμή. Παρακαλώ δοκιμάστε ξανά σε λίγο.",
        "tr": "Şu anda çok fazla mesaj alıyoruz. Lütfen biraz sonra tekrar deneyin.",
        "nb": "Vi mottar mange meldinger akkurat nå. Prøv igjen om litt.",
        "no": "Vi mottar mange meldinger akkurat nå. Prøv igjen om litt.",
        "sv": "Vi tar emot många meddelanden just nu. Försök igen om en stund.",
    },
    "too_long": {
        "en": "Your message is too long. Please keep it under 1500 characters.",
        "el": "Το μήνυμά σας είναι πολύ μεγάλο. Παρακαλώ γράψτε έως 1500 χαρακτήρες.",
        "tr": "Mesajınız çok uzun. Lütfen 1500 karakterin altında tutun.",
        "nb": "Meldingen din er for lang. Hold den under 1500 tegn.",
        "no": "Meldingen din er for lang. Hold den under 1500 tegn.",
        "sv": "Ditt meddelande är för långt. Håll det under 1500 tecken.",
    },
    "unclear": {
        "en": "Sorry, I couldn't understand your message. Please write your question.",
        "el": "Συγγνώμη, δεν κατάλαβα το μήνυμά σας. Παρακαλώ γράψτε την ερώτησή σας.",
        "tr": "Üzgünüm, mesajınızı anlayamadım. Lütfen sorunuzu yazın.",
        "nb": "Beklager, jeg forsto ikke meldingen din. Vennligst skriv spørsmålet ditt.",
        "no": "Beklager, jeg forsto ikke meldingen din. Vennligst skriv spørsmålet ditt.",
        "sv": "Förlåt, jag förstod inte ditt meddelande. Vänligen skriv din fråga.",
    },
    "error": {
        "en": "Something went wrong. Please try again later.",
        "el": "Κάτι πήγε στραβά. Παρακαλώ δοκιμάστε ξανά αργότερα.",
        "tr": "Bir sorun oluştu. Lütfen daha sonra tekrar deneyin.",
        "nb": "Noe gikk galt. Prøv igjen senere.",
        "no": "Noe gikk galt. Prøv igjen senere.",
        "sv": "Något gick fel. Försök igen senare.",
    },
}

def choose_language(msg , reason):
    lang=msg["message"]["from"].get("language_code")
    if lang:
        finish=lang[:2]
        if finish in TEXTS[reason]: 
            return TEXTS[reason][finish]
    return TEXTS[reason]["en"]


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
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "welcome")})
                                    else:
                                        reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "scan_qr")})
                                else:
                                    reply=telegram("sendMessage" , {"chat_id": guest_chat, "text": choose_language(m , "scan_qr")})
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
                        offset = m["update_id"] + 1
                except requests.RequestException as e:
                        hide=str(e).replace(token, "***")
                        print(hide, type(e).__name__)         
                time.sleep(5)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)