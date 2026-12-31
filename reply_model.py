from langchain.chat_models import init_chat_model
from dotenv import load_dotenv
import os

load_dotenv()
MODEL = os.getenv("REPLY_MODEL", "google_genai:gemini-3.6-flash")

def make_llm():
    if MODEL.startswith("openrouter"):
        return  init_chat_model(
                model=MODEL,
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    max_retries=1,
                    timeout=60000,
                    max_tokens=4000,
                    openrouter_provider={"data_collection": "deny", "require_parameters": True}
                )
    else:
        return init_chat_model(
                model=MODEL,
                api_key=os.getenv("GEMINI_API_KEY"),
                max_retries=2,
                timeout=20
            )
    