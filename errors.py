import traceback
from dotenv import load_dotenv
import psycopg , os

load_dotenv()
DB_URL=os.getenv("DB_URL")

def log_error(service):
    text = traceback.format_exc()
    try:
        with psycopg.connect(DB_URL) as conn:
            err=conn.execute("SELECT id from errors where service =%s and error=%s and created_at > now() - interval '10 minutes'", (service , text,)).fetchone()
            if err is None:
                conn.execute("INSERT INTO errors (service , error) VALUES (%s , %s)" , (service , text,))
                conn.commit()
    except psycopg.Error as e: 
        print(e)