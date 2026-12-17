import psycopg , os
from dotenv import load_dotenv
from translation import chain

load_dotenv()
DB_URL=os.getenv("DB_URL")

def gethistory(sender_ref , message_id):
    with psycopg.connect(DB_URL) as conn:
        rows=conn.execute("select body , reply_text from messages where sender_ref=%s and status != 'merged' and channel='telegram' and created_at < (select created_at from messages where id=%s) and created_at > now() - interval '1 day' order by created_at desc limit 10;", (sender_ref,message_id)).fetchall()
    return rows[::-1]

def history_format(rows:list):
    history=[]
    for row in rows:
        if row[1]:
            hstry=f"Guest: {row[0]} \nHost: {row[1]}"
        else:
            hstry=f"Guest: {row[0]}"
        history.append(hstry)
    historyready="\n".join(history)
    return historyready

def rewrite_question(history , question):
    hstry=history_format(history)
    system="""You prepare a guest's message for a search in the notes of a holiday rental.

- If the question only makes sense with the history, rewrite it so it makes sense on its own.
- If it already makes sense on its own, return it exactly as it is, even if the history is about something else.
- If it is not a question or a request (thanks, greetings), return it exactly as it is.
- Write in the language of the new message, not the language of the history.
- Never answer the question and never add anything the guest did not ask.
- Output only one version of the message, nothing else.

Example:
history: Guest: Έχει πάρκινγκ; / Host: Ναι, μπροστά στο σπίτι
question: και πόσο κάνει;
output: Πόσο κάνει το πάρκινγκ;"""
    human=f"You get the previous conversation {hstry} and the guest's new message {question}."
    response=chain.invoke([("system" , system ) , ("human" , human)])
    return response





if __name__ == "__main__":
    print(gethistory(os.getenv("TELEGRAM_HOST_CHAT_ID") , "b8f8b76a-e5d1-401c-937d-5b4bf29cd162"))
    parking = [("Έχει πάρκινγκ;", "Ναι, υπάρχει πάρκινγκ μπροστά στο σπίτι.")]
    for q in [
       "και πόσο κάνει;",
        "Τι ώρα είναι το check-out;",
        "Ωραία, ευχαριστώ!",
        "and how much is it?",
    ]:
        print(q, "->", rewrite_question(parking, q))
