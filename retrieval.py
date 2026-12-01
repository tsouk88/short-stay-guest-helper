from langchain_google_genai import GoogleGenerativeAIEmbeddings
import os
import psycopg
from dotenv import load_dotenv

DB_URL="postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb"
load_dotenv()

embedder = GoogleGenerativeAIEmbeddings(
    model="gemini-embedding-2",
    output_dimensionality=768,
    google_api_key=os.getenv("GEMINI_API_KEY"))

def retrieve(property_id:str , question:str) -> list:
    query_vector= embedder.embed_query(question)
    with psycopg.connect(DB_URL) as conn:
        rows=conn.execute(
        "SELECT section, body, embedding <=> %s::vector AS distance "
        "FROM chunks "
        "WHERE property_id = %s "
        "ORDER BY distance "
        "LIMIT 3",(str(query_vector) , property_id),
        ).fetchall()
    retrievals=[]
    for row in rows:
        retrievals.append(row[1])
    return retrievals




if __name__ == "__main__":
    print(retrieve("house-2", "exei plintirio rouxwn?"))