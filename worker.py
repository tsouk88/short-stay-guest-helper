from graph import graph
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command 
from crash import crash_point
from errors import log_error
import psycopg , os
from dotenv import load_dotenv
import time

load_dotenv()
DB_URL = os.getenv("DB_URL")


def claim_one(conn):
    conn.execute("UPDATE messages SET status = 'failed' where status IN ('running' , 'sending')  AND claimed_at < now() - interval '2 minutes' AND attempts >=3")
    row = conn.execute("""SELECT id , decision , edited_body , host_mode , status , channel , sender_ref FROM messages m WHERE status='received' AND (m.channel <> 'telegram' OR NOT EXISTS (SELECT 1 FROM messages n
    WHERE n.channel = m.channel AND n.sender_ref = m.sender_ref AND n.status = 'received' AND n.created_at > now() - interval '20 seconds')) AND claimed_at is NULL OR status IN ('running' , 'sending') 
    AND claimed_at <  now() - interval '2 minutes' OR status='approved' ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
    if row is None:
        conn.commit()
        return None
    message_id=row[0]
    if row[4] == 'received' and row[5] == 'telegram':
        msgs=conn.execute("SELECT id , body FROM messages WHERE channel='telegram' AND sender_ref=%s AND status='received' ORDER BY created_at FOR UPDATE",(row[6],) ).fetchall()
        others = []
        for m in msgs:
            if m[0] != message_id:
                others.append(m[0])
        if len(msgs) > 1:
            body="\n".join([m[1] for m in msgs])
            conn.execute("UPDATE messages SET body = %s where id=%s" , (body , message_id))
            conn.execute("UPDATE messages SET status = 'merged' where id=ANY(%s)" , (others,))
    conn.execute("UPDATE messages SET status = 'running', possible_duplicate= possible_duplicate OR (status='sending') , claimed_at = now() , attempts = attempts + 1 WHERE id =%s" , (message_id,),)
    conn.commit()
    return row[:4]


     
while True:
    try:
        with PostgresSaver.from_conn_string(DB_URL) as checkpointer:
            with psycopg.connect(DB_URL) as conn:
                checkpointer.setup()
                agent = graph.compile(checkpointer=checkpointer)
                while True:
                    job=claim_one(conn)
                    if job is None:
                        print("No work")
                        time.sleep(2)
                    else:
                        message_id , decision , edited_body , host_mode = job
                        config={"configurable": {"thread_id": str(message_id)}}
                        try:
                            if decision is None:                        
                                result = agent.invoke({"message_id": str(message_id) , "host_mode": host_mode } , config )
                                conn.execute("UPDATE messages SET status='awaiting_approval' , off_topic=%s ,draft=%s , checklist=%s, guest_language=%s , body_el=%s , draft_el=%s WHERE id=%s" , (result["off_topic"],result["draft"],result["checklist"],result["guest_language"],result["body_el"],result["draft_el"],message_id),)
                                conn.commit()
                            else:
                                result=agent.invoke(Command(resume={"decision": decision , "body" : edited_body}) , config)
                                whereami=agent.get_state(config)
                                if not whereami.next:
                                    conn.execute("UPDATE messages SET status='sent' WHERE id=%s" , (message_id,),)
                                    conn.commit()
                                    crash_point("after_sent")
                                else:
                                    conn.execute("UPDATE messages SET status='awaiting_approval' , off_topic=%s ,draft=%s , checklist=%s ,guest_language=%s , body_el=%s , draft_el=%s , notified_at = NULL WHERE id=%s" , (result.get("off_topic", False), result["draft"],result.get("checklist" , []),result["guest_language"],result["body_el"],result["draft_el"],message_id),)
                                    conn.commit()
                        except Exception as e:
                            conn.rollback()
                            conn.execute("UPDATE messages SET last_error = %s WHERE id = %s" , (str(e) , message_id,))
                            conn.commit()
                            print(type(e).__name__, type(e).__mro__)
    except psycopg.OperationalError as e:
        print(e)
        time.sleep(10)
    except Exception:
        log_error("worker")
        raise


        
    