from fastapi import FastAPI , HTTPException
from pydantic import BaseModel , Field
from typing import Literal
from uuid import UUID
import psycopg

DB_URL ="postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb"
DAILY_CAP=100
HOURLY_CAP=20

class Message(BaseModel):
    id : str
    name : str
    property_id: str
    message : str=Field(max_length=1500)
    channel:Literal['form' , 'telegram'] ='form'

class Decision(BaseModel):
    id: UUID
    decision: Literal['approve' , 'edit' , 'handoff'] 
    edited_body: str | None=None

app=FastAPI()

def junk_handler(msg):
    if not any(c.isalnum() for c in msg):
        return {"ignored": True}
    if " " not in msg and len(msg) > 40:
        raise HTTPException(status_code=400 , detail="not clear message")
   


@app.post("/message")
def handler(input:Message):
    result=junk_handler(input.message)
    if result:
        return result
    with psycopg.connect(DB_URL) as conn:
        isthere=conn.execute("SELECT id FROM messages WHERE channel = %s AND external_id = %s", (input.channel,input.id, )).fetchone()
        if isthere:
            return {"id": isthere[0]}
        count = conn.execute("SELECT COUNT(*) from messages where property_id= %s AND created_at > now() - interval '1 hour'", (input.property_id,)).fetchone()
        if count[0] >= HOURLY_CAP :
            raise HTTPException(status_code=429 , detail="Too many hourly messages")
        dailycount=conn.execute("SELECT COUNT(*) from messages where property_id= %s AND created_at > now() - interval '1 day'", (input.property_id,)).fetchone()
        if dailycount[0] >= DAILY_CAP:
            raise HTTPException(status_code=429 , detail="Too many daily messages")
        row=conn.execute("INSERT into messages (external_id ,  sender_ref , channel , property_id , body)" 
        "VALUES (%s , %s  , %s , %s , %s ) " 
        "ON CONFLICT (channel, external_id) DO NOTHING RETURNING id" , (input.id, input.name,  input.channel , input.property_id, input.message)).fetchone()
        conn.commit()
        if row is None:
            row = conn.execute("SELECT id FROM messages WHERE channel = %s AND external_id = %s",
                (input.channel,input.id,  )).fetchone()
        return {"id": row[0]}

@app.post("/decision")
def decide(input:Decision):
    if input.decision == 'edit' and (not input.edited_body or not input.edited_body.strip()):
        raise HTTPException(status_code=422, detail="edited_body is required when decision is edit")
    if input.decision == 'handoff':
        new_status ='handoff'
        allowed=['awaiting_approval']
    elif input.decision=='edit':
        new_status='approved'
        allowed=['handoff' , 'awaiting_approval']
    else:
        new_status='approved'
        allowed=['awaiting_approval']
    with psycopg.connect(DB_URL) as conn:
        row=conn.execute("UPDATE messages SET status=%s , decision=%s , edited_body=%s , attempts =0 , handoff_at = CASE WHEN %s = 'handoff' THEN now() ELSE handoff_at END WHERE id=%s AND status=ANY(%s) RETURNING id" , (new_status , input.decision , input.edited_body,input.decision , input.id , allowed),).fetchone()
        conn.commit()
    if row is None:
        raise HTTPException(status_code=409)
    return {"Decision" : "Completed"}

@app.get("/messages")
def messages(status: str = 'awaiting_approval'):
    with psycopg.connect(DB_URL) as conn:
        rows= conn.execute("SELECT id , property_id , body , draft , sender_ref , created_at , guest_language , body_el , draft_el , checklist , off_topic FROM messages WHERE status = %s ORDER BY created_at" , (status,)).fetchall()
        results= []
        for r in rows:
            results.append({"id": r[0], "property_id": r[1], "body":r[2] , "draft":r[3] , "sender_ref":r[4] , "created_at":r[5] , "guest_language":r[6], "body_el":r[7], "draft_el":r[8] , "checklist":r[9] , "off_topic":r[10]})
        return results


    
    