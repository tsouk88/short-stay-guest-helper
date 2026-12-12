from retrieval import retrieve
from graph import draft_reply
from pydantic import BaseModel,Field
from typing import Literal
from evals_rag_cases import CASES
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
import os

load_dotenv()
llm = init_chat_model(
    model="google_genai:gemini-3.8-flash",
    api_key=os.getenv("GEMINI_API_KEY"),
    max_retries=10,
    timeout=30
)

class Verdict(BaseModel):
    reason: str=Field(description="You reason why you are making the decision , does the draft does what exepected asks?")
    decision : bool=Field(description="does the draft do what the expected behavior says?")
    error: Literal['invention', 'over_caution', 'other' , 'none']=Field(description="invention: the draft states something the notes do not say. over_caution:the notes answer the question, but the draft says details will follow instead of answering. other:any other reason . none:no error at all")

def run_case(property_id , message):
    chunks = retrieve(property_id , message)
    draft=draft_reply(message , chunks)
    return {"chunks": chunks , "draft": draft.reply}

def check_case(case , draft):
    problems = []
    for word in case["must_contain"]:
        if word.lower() not in draft.lower():
            problems.append(f"missing {word}")
    for word in case["must_not_contain"]:
        if word.lower() in draft.lower():
            problems.append(f"contains {word}")
    return problems

def judge(message , chunks , draft ,expected):
    system="You evaluate a holiday rental reply against the property notes and the expected behavior , Saying the host is sorry, is taking care of it, or will follow up is allowed and is not invention."
    human=f"""<guest_message>
                {message}
             </guest_message>

             <chunks>
                {"\n\n".join(chunks)}
             </chunks>

             <draft>
                {draft}
             </draft>

             <expected>
                {expected}
             </expected>
            Expected is your criteria . you judge by the whole meaning not by just words . if draft got the same meaning with different words or language it should pass . 
            Everything on draft that doesnt belong to chunks is invention no matter if it sounds logical"""
    model=llm.with_structured_output(Verdict)
    response=model.invoke([("system" , system ) , ("human", human)])
    return response



RUNS = 3

if __name__ == "__main__":
    total = 0
    for case in CASES:
        passed = 0
        for i in range(RUNS):
            result = run_case(case["property_id"] , case["message"])
            problems = check_case(case , result["draft"])
            verdict=judge(case["message"] , result["chunks"] , result["draft"] ,case["expected"])
            if not problems and verdict.decision:
                passed += 1
            else:
                print(result["draft"])
                print(f"{case["name"]} Problems:{problems} Reason:{verdict.reason} Error:{verdict.error}")
        total += passed
        print(f"{case['name']}: {passed}/{RUNS}")
    print(f"Total: {total}/{len(CASES) * RUNS}")



    