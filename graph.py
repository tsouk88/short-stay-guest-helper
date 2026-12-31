from langgraph.types import interrupt
from langchain.chat_models import init_chat_model
from langgraph.graph import StateGraph, START, END
from typing import TypedDict
from pydantic import BaseModel , Field
from dotenv import load_dotenv
from crash import crash_point
from retrieval import retrieve
from guards import find_unknown
from menus import get_tools , search_food , menu_restaurants
from history import gethistory , rewrite_question , history_format
from translation import owner_translation , translate_edit , question_translation
from pathlib import Path
import random
import psycopg
import os
import re

load_dotenv()
DB_URL =os.getenv("DB_URL")
RESTAURANTS=[]
path=Path("data/restaurants.txt")
text = path.read_text(encoding="utf-8")
parts = text.splitlines()
for part in parts:
    RESTAURANTS.append(part)


                

llm = init_chat_model(
            model="google_genai:gemini-3.6-flash",
            api_key=os.getenv("GEMINI_API_KEY"),
            max_retries=2,
            timeout=20
        )


class State(TypedDict):
    message_id : str
    draft : str
    decision : str
    body : str | None
    chunks : list[str]
    guest_language : str
    body_el: str
    draft_el: str
    checklist: list[str]
    draft_counter: int
    off_topic: bool
    host_mode: bool
    history: str
    search_question: str

class DraftResult(BaseModel):
    off_topic: bool=Field(description="""its True when the question is asking for something different than staying information, house info  , area info , trip information , greetings , thank you's .  
    Examples for True : asking you to code in any language , asking you for jokes , asking general knowledge questions
    Examples for False : restaurants or weather nearby , problems in the house  """)
    reply: str=Field(description="""If off_topic was True: you politely deny the request and say that you can only help with stuff about their stay 
                                    If off_topic was False: you reply to the guest following all the rules in the system prompt""")

def draft_reply(body: str , chunks: list[str] , avoid: list[str] | None=None , history: str = "") -> DraftResult:
    notes = "\n\n".join(chunks)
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
- The property notes given are your only source of facts about this property.
- The restaurant list is your only source about restaurants, dishes and prices. Never mention a restaurant, dish or price that is not in it.
- Answer from the notes only when they answer the guest's exact question explicitly. An item or service that is only similar or related does not count.
- Never state, guess or imply anything the notes or the restaurant list do not say, not even with "usually", "probably" or "typically".
- For anything the notes do not answer explicitly: name the topic in the guest's own words and say you will send the details shortly, Never repeat numbers , percents ,links , phone numbers from guest's question. You just name the topic e.g 'the discount' , 'contacting me'
- If the message asks several things, answer each part separately: from the notes where they answer it, otherwise with the line above.

Food and restaurants:
- After the property notes there may be a list of restaurant names and dishes, found by a search for the guest's question. Not all of them match the question.
- Compare them with the guest's question and use only the ones that match.
- If the guest asks only where to eat, without a dish, a kind of food or an area ("close to the house" is not an area): name up to 3 restaurants that have a menu. Add restaurants without a menu only if fewer than 3 have one. Then, in the same reply, ask one short question: what they would like to eat (e.g. fish, meat, pizza) and if they have a car. Never ask for something the guest already said: if they said they have no car, or that they want to walk, ask only what they would like to eat.
- If the guest asks for a kind of food:  recommend the matching restaurants that have a menu by name only, all of them if more than one matches.
- If the guest names a restaurant: give its matching dishes with their prices.
- If the guest names a restaurant that is listed without a menu, always answer about that one first: give its link for dishes and prices. Only after that you may add another restaurant that has the dish.
- Never praise or rate a restaurant or its food ("very good", "excellent", "the best"): the lists do not say how good they are. Just say the guest can eat there.
- For a kind of food (fish, meat, pasta), recommend a restaurant only if several of its dishes match. One or two are not enough. For a specific dish (moussaka, souvlaki), one is enough.
- If the restaurant the guest names has no matching dish but another one does, recommend the other one for it. Do not say that you will send details.
- Exception: for a restaurant listed with only a part of its menu, a dish that is not in the list may still be served there. Never say or imply that the restaurant does not have it, and never say that it does. Suggest that the guest asks the restaurant about that dish before going, and give its link, copied exactly, so they can find it. If it has no link, only suggest to ask there. Never mention lists, or that you have only a part of the menu: the guest does not know about them. Only after that you may add another restaurant that has the dish.
- If a restaurant you mention has the note "needs a car from the house", you must say it, also when you give only its name. Say it as helpful information in its own short sentence, e.g. "Θα χρειαστείτε αυτοκίνητο για να πάτε." Never present it as a problem, with words like "although", "but" or "however".
- Restaurants listed without a menu: you know only their name, area, kind of food and link. Recommend one when its kind of food matches the question. The rule about several matching dishes does not apply to them.
- Recommend at most 3 restaurants without a menu, each with its link copied exactly. Never state a dish, a price or opening hours for them. If the guest asks for these, say they can find details at the link.
- If nothing matches, say that you will send the details shortly.
- If a dish has "(kilo)" in its name, its price is per kilo. Always say so when you give the price.

Conversation history:
- The guest's message may come with the earlier conversation (history). Use it only to understand what the new message refers to.
- Reply only to the new message. Do not answer older messages again, even if they were left unanswered.
- The history is never a source of facts about the property, not even the host's own earlier replies. Facts come only from the property notes.
- If the guest claims something about the property or a past agreement that the notes do not say, do not confirm it.
- Reply in the language of the new message, even if the history is in another language.

Problems:
- If the guest reports a problem, damage, or anything urgent (leak, no power, no hot water, locked out, safety issue), do not thank them for asking.
- Say you are sorry.
- If the notes give steps: give them, and say that if this does not solve it, they should let you know and you will take care of it right away.
- If the notes give no steps: say you are taking care of it and will contact them very shortly.
- Never promise a time or a person that the notes do not give.

Format:
- 2 to 3 short sentences , up to 4 when giving steps for a problem
- Do not end with a question or an offer of further help. When talking about food and restaurants you may end by offering more details about the restaurants.The question about what they would like to eat and a car is allowed.
- Output only the reply text that will be sent to the guest, nothing else.

"""
    avoidtext = ""
    if avoid:
        avoidtext=f"\n\nPrevious reply contained :{", ".join(avoid)} , that were not included in notes . DO NOT USE them again"
    system = prompt + avoidtext + "\n\nProperty notes:\n" + notes 
    if history:
        human=f"""<<history>>
                    {history}
                  <</history>>
                   
                    <<new question>>
                     {body}
                    <</new question>> """
    else:
        human=body
    model=llm.with_structured_output(DraftResult)
    response = model.invoke([("system" , system ) , ("human", human)])     
    return response

def retrieve_context(state:State):
    with psycopg.connect(DB_URL) as conn:
        question , property_id , sender_ref =conn.execute("SELECT body , property_id ,sender_ref FROM messages WHERE id=%s" , (state["message_id"],)).fetchone()
    hashistory=gethistory(sender_ref , state["message_id"])
    if hashistory:
        newq=rewrite_question(hashistory , question)
        chunks = retrieve(property_id , newq)
        return {"chunks": chunks , "history": history_format(hashistory) , "search_question": newq}
    else:
        chunks = retrieve(property_id , question)
        return {"chunks": chunks , "history": "" , "search_question": question}

def find_food(state:State):
    with psycopg.connect(DB_URL) as conn:
        area=conn.execute("SELECT area from properties p join messages m on m.property_id = p.property_id where m.id=%s" , (state["message_id"],)).fetchone()
    if not area:
        return {}
    else:
        try:
            tools=get_tools()
            model=llm.bind_tools(tools)
            areas=set()
            for r in RESTAURANTS:
                x = r.split(" | ")
                areas.add(x[1])
            for m in menu_restaurants():
                areas.add(m["area"])
            system=f"""- Call the tool only when the guest asks where to eat, about food or restaurants.
                        - If the guest names an area, copy it exactly as it is written in this list: {", ".join(sorted(areas))}
                        - The guest may write the area in another language, alphabet or form, e.g. "in Pyrgi" -> πυργι, "στην Κώμη" -> κωμη
                        - If the area is not in the list, write it as the guest wrote it. If the guest names no area, leave area empty.
                    The next two rules are exceptions.
                    - If the guest asks to eat (near , close , walking distance , "κοντα") use the area of the house in {area[0]}
                    - If the guest asks in general where to eat, without a dish, a kind of food or an area, use the area of the house: {area[0]}, and write 'φαγητό' in question
                    - Leave type empty unless the guest asks for a kind of restaurant . Plate name doesnt mean tavern type e.g Fish doesn't mean Fishtavern 
                    - In question write only the dish or food, always in Greek, whatever language the guest writes in, e.g. 'μπαρμπούνια'"""
            response = model.invoke([("system" , system ) , ("human", state["search_question"])])
            if not response.tool_calls:
                return {}
            else:
                args = response.tool_calls[0]["args"]
                results=search_food(**args)
                lines = ["Restaurant menus (search results, not property notes):"]
                for r in results:
                    if not r['price']:
                        d=f"Restaurant {r['restaurant']}, {r['category']}: {r['dish']} "
                    else:
                        d=f"Restaurant {r['restaurant']}, {r['category']}: {r['dish']} - {r['price']:.2f} €"
                    if r['area'] != area[0]:    
                        d += f" (in {r['area']}, needs a car from the house)"
                    lines.append(d)
                partial=[]
                partial_names=[]
                links={}
                for r in RESTAURANTS:
                    x=r.split(" | ")
                    links[x[0]]=x[3]
                for r in menu_restaurants():
                    if r["partial"]:
                        d = f"{r['name']} | {r['area']} | {r['type']}"
                        if r["name"] in links:
                            d+=f" | {links[r['name']]}"
                            partial_names.append(r["name"])
                        if r["area"] != area[0]:
                            d+=f" (in {r['area']}, needs a car from the house)"
                        partial.append(d)
                if partial:
                    lines.append("Restaurants with only a part of their menu here (name | area | kind of food | link):")
                    lines.extend(partial)
                lines.append("Restaurants without a menu here (name | area | kind of food | link):\n")
                wanted=[]
                search_area = args.get("area") or area[0]
                for r in RESTAURANTS:   
                    x=r.split(" | ")
                    if x[1]==search_area and x[0] not in partial_names:
                        if search_area!=area[0]:
                            r+=f" (in {x[1]}, needs a car from the house)"
                        wanted.append(r)
                random.shuffle(wanted)
                lines.extend(wanted)
                return {"chunks": state["chunks"] + lines} 
        except Exception as e:
            if isinstance(e, ExceptionGroup):
                print(e.exceptions)
            else:
                print(f"find_food: {e}")
            return {}


def generate_draft(state:State):
    with psycopg.connect(DB_URL) as conn:
        query=conn.execute("SELECT body FROM messages WHERE id=%s" , (state["message_id"],)).fetchone()
    crash_point("before_model")
    draftwords=state.get("checklist" , [])
    history=state.get("history" , "")
    draft=draft_reply(query[0] , state["chunks"] , draftwords , history)
    counter=state.get("draft_counter", 0)
    counter += 1
    crash_point("after_model")
    return {"draft": draft.reply , "draft_counter": counter , "off_topic": draft.off_topic}

def check_draft(state:State):
    check=find_unknown(state["draft"] ,state["chunks"])
    return {"checklist": check}

def route_after_check(state:State):
    if not state["checklist"]:
        return "translate_for_owner"
    elif state["draft_counter"] == 1:
        return "generate_draft"
    else:
        return "translate_for_owner"

def is_greek(text):
    grletters = len(re.findall(r"[\u0370-\u03FF\u1F00-\u1FFF]" , text))
    letters = len(re.findall(r"[^\W\d_]" , text))
    if letters == 0:
        return False
    percent=grletters/letters
    if percent > 0.5:
        return True
    else:
        return False


def translate_for_owner(state:State):
    with psycopg.connect(DB_URL) as conn:
        question  =conn.execute("SELECT body FROM messages WHERE id=%s" , (state["message_id"],)).fetchone()
    draft=state["draft"]
    if is_greek(state["draft"]):
        return {"draft_el" : draft , "body_el": question[0] , "guest_language": "el"}
    result=owner_translation(question[0] , draft)
    return{"draft_el" : result.draft_el , "body_el": result.guest_message_el , "guest_language": result.guest_language}

def translate_question(state:State):
    with psycopg.connect(DB_URL) as conn:
        question  =conn.execute("SELECT body FROM messages WHERE id=%s" , (state["message_id"],)).fetchone()
    if is_greek(question[0]):
        return {"body_el": question[0] , "guest_language": "el" , "draft": None , "draft_el": None , "checklist": [] , "off_topic": False }
    else:
        transl=question_translation(question[0])
        return {"body_el": transl.guest_message_el , "guest_language" : transl.guest_language , "draft": None , "draft_el": None , "checklist": [] , "off_topic": False }

def route_start(state:State):
    if state.get("host_mode"):
        return "translate_question"
    else:
        return "retrieve_context"

def wait_for_approval(state:State):
    approved= interrupt(state["draft"])
    return {"decision" : approved["decision"] , "body" : approved["body"]}

def route_after_approval(state:State):
    if state["decision"] == "edit":
        if state["guest_language"] == "el":
            return "send_reply"
        else:
            return "translate_edit"
    return "send_reply"

def edit_translation(state:State):
    draft , eldraft = translate_edit(state["guest_language"] , state["body"])
    crash_point("in_translate_edit")
    return {"draft" : draft , "draft_el" : eldraft}



def send_reply(state:State):
    if state["decision"] == 'edit':
        newbody = state["body"]
    else:
        newbody=(state["draft"])
    with psycopg.connect(DB_URL) as conn:
        conn.execute("UPDATE messages SET status = 'sending' ,  reply_text = %s WHERE id = %s" , (newbody ,state["message_id"],))
        conn.commit()
        crash_point("before_send")
    print(newbody)
    crash_point("after_send")
    return {}




graph = StateGraph(State)

graph.add_node("generate_draft" , generate_draft)
graph.add_node("wait_for_approval", wait_for_approval)
graph.add_node("send_reply" , send_reply)
graph.add_node("retrieve_context" , retrieve_context)
graph.add_node("translate_for_owner" , translate_for_owner)
graph.add_node("translate_edit" , edit_translation)
graph.add_node("check_draft" , check_draft)
graph.add_node("translate_question" , translate_question)
graph.add_node("find_food", find_food)

graph.add_conditional_edges(START , route_start)
graph.add_edge("translate_question" , "wait_for_approval")
graph.add_edge("retrieve_context" , "find_food")
graph.add_edge("find_food" , "generate_draft")
graph.add_edge("generate_draft" , "check_draft")
graph.add_conditional_edges("check_draft" , route_after_check )
graph.add_edge("translate_for_owner" , "wait_for_approval")
graph.add_conditional_edges("wait_for_approval" , route_after_approval)
graph.add_edge("translate_edit" , "wait_for_approval")
graph.add_edge("send_reply", END)



