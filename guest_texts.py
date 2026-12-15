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
    "handoff": {
        "en": "Thanks for your message. Your host will reply to you personally soon.",
        "el": "Ευχαριστούμε για το μήνυμά σας. Ο οικοδεσπότης θα σας απαντήσει προσωπικά σύντομα.",
        "tr": "Mesajınız için teşekkürler. Ev sahibiniz size kısa süre içinde kişisel olarak yanıt verecek.",
        "nb": "Takk for meldingen. Verten din svarer deg personlig snart.",
        "no": "Takk for meldingen. Verten din svarer deg personlig snart.",
        "sv": "Tack för ditt meddelande. Din värd svarar dig personligen snart.",
    },
}

def text_for(code , reason):
    if code:
        finish=code[:2].lower()
        if finish in TEXTS[reason]: 
            return TEXTS[reason][finish]
    return TEXTS[reason]["en"]
    
def choose_language(msg , reason):
    lang=msg["message"]["from"].get("language_code")
    return text_for(lang , reason)
