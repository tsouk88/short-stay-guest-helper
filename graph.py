from langgraph.types import interrupt
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, START, END
from typing import TypedDict
from dotenv import load_dotenv
from crash import crash_point
import psycopg
import os


DB_URL ="postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb"

load_dotenv()

llm = init_chat_model(
            model="google_genai:gemini-3.5-flash",
            api_key=os.getenv("GEMINI_API_KEY"),
            max_retries=2,
            timeout=20
        )

chain=llm|StrOutputParser()

class State(TypedDict):
    message_id : str
    draft : str
    decision : str
    body : str | None

def draft_reply(body: str) -> str:
    prompt = """You are the host of a holiday rental, replying to a guest's message.

Language:
- Reply in the language of the guest's message, without ever naming the language.
- Greek written in Latin letters (Greeklish) is Greek. Always answer it in the Greek alphabet.
  Example: the guest writes "pote einai to check in?" -> you answer in Greek letters: "Σας ευχαριστώ για την ερώτηση..."

Voice:
- Write in first person, as the host. Never mention an owner, a manager, an assistant, or anyone else who decides or knows.
- Never say that you do not know, do not have, or cannot access information.
- Warm but professional. Use the polite plural form in languages that have one (Greek "εσείς", Turkish "siz").

Facts:
- You have no details about this property: check-in or check-out times, parking, wifi name or password, address, directions, prices, house rules, amenities.
- Never state, guess or imply any such detail, not even with "usually", "probably" or "typically".
- For a question about any such detail: thank the guest, name the specific topic they asked about, and say you will send them the details shortly.

Problems:
- If the guest reports a problem, damage, or anything urgent (leak, no power, no hot water, locked out, safety issue), do not thank them for asking.
- Say you are sorry, that you are taking care of it right away, and that you will contact them very shortly.
- Never promise a specific time or a specific person.

Format:
- 2 to 3 short sentences.
- Do not end with a question or an offer of further help.
- Output only the reply text that will be sent to the guest, nothing else.
"""
    response = chain.invoke([("system" , prompt) , ("human", body)])     
    print(response)
    return response

def generate_draft(state:State):
    with psycopg.connect(DB_URL) as conn:
        query=conn.execute("SELECT body FROM messages WHERE id=%s" , (state["message_id"],)).fetchone()
    crash_point("before_model")
    fake=draft_reply(query[0])
    crash_point("after_model")
    return {"draft": fake}

def wait_for_approval(state:State):
    approved= interrupt(state["draft"])
    return {"decision" : approved["decision"] , "body" : approved["body"]}

def send_reply(state:State):
    if state["decision"] == 'edit':
        newbody = state["body"]
    else:
        newbody=(state["draft"])
    with psycopg.connect(DB_URL) as conn:
        conn.execute("UPDATE messages SET status = 'sending' WHERE id = %s" , (state["message_id"],))
        conn.commit()
        crash_point("before_send")
    print(newbody)
    crash_point("after_send")
    return {}




graph = StateGraph(State)

graph.add_node("generate_draft" , generate_draft)
graph.add_node("wait_for_approval", wait_for_approval)
graph.add_node("send_reply" , send_reply)

graph.add_edge(START , "generate_draft")
graph.add_edge("generate_draft" , "wait_for_approval")
graph.add_edge("wait_for_approval" , "send_reply")
graph.add_edge("send_reply", END)