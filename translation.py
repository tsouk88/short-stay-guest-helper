from pydantic import BaseModel, Field
from langchain.chat_models import init_chat_model
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv
import os

load_dotenv()
llm= init_chat_model(
            model="google_genai:gemini-3.5-flash",
            api_key=os.getenv("GEMINI_API_KEY"),
            max_retries=2,
            timeout=20
        )

chain = llm|StrOutputParser()

class GuestView(BaseModel):
    guest_language: str = Field( description="Return the language's code ISO 639-1 code , Greek written in Latin letters (Greeklish) is Greek: return el , few examples:  en , el , tr etc")
    guest_message_el: str =Field(description="Translate guest's message in Greek . if message is in greek or greeklish keep it as it is")

class OwnerView(GuestView):
    draft_el: str =Field(description="Translate the draft from whatever language into Greek same numbers , same time , addresses etc . do not add or remove anything . do not try to fix or make anything better")

def owner_translation(question , draft):
    system="You translate for a Greek host . Fill the fields"
    human= f"""<guest_message>
                {question}
                </guest_message>

                <draft>
                {draft}
                </draft>   """
    model=llm.with_structured_output(OwnerView)
    response=model.invoke([("system" , system ) , ("human", human)])
    return response 

def question_translation(question):
    system="You translate for a Greek host . Fill the fields"
    human= f"""<guest_message>
                    {question}
                    </guest_message>   """
    model=llm.with_structured_output(GuestView)
    response=model.invoke([("system" , system ) , ("human", human)])
    return response 

def translate_edit(guest_language: str , draft):
    system = f"You translate a greek draft into {guest_language} keep same numbers same hours do not add or remove anything do not try to fix or make anything better .. output only the translation"
    response=chain.invoke([("system" , system ) , ("human" , draft)])
    prompt= "You translate into Greek keeping everything the same time , numbers everything. do not add or remove anything do not try to fix or improve . Output only the translation"
    result=chain.invoke([("system" , prompt ) , ("human" , response)])
    return response , result


if __name__ == "__main__":
    edit_tr, back_el = translate_edit(
        "tr",
        "Μπορείτε να κάνετε check-in από τις 16:00, ο κωδικός θα σας σταλεί το πρωί.",
    )
    print("Στον guest:", edit_tr)
    print("Back-translation:", back_el)


