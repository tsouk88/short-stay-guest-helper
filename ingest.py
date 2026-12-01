from pathlib import Path
import psycopg
from retrieval import embedder

DB_URL="postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb"


for path in Path("data").glob("*.md"):
    property_id = path.stem
    text = path.read_text(encoding="utf-8")
    parts = text.split("\n## ")
    texts=[]
    chunks=[]
    for part in parts[1:]:
       section, body = part.split("\n", 1)
       chunks.append((section , body.strip()))
       texts.append(f"{section}\n{body.strip()}")
    vectors=embedder.embed_documents(texts)
    with psycopg.connect(DB_URL) as conn:
        conn.execute("DELETE FROM chunks WHERE property_id = %s", (property_id,))
        for (section, body), vector in zip(chunks, vectors):
           conn.execute(
               "INSERT INTO chunks (property_id, section, body, embedding) VALUES (%s, %s, %s, %s::vector)",
               (property_id, section, body, str(vector)),
           )
        conn.commit()
    print(property_id, len(chunks), "chunks written")




