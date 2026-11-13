# One-off maintenance script, not part of the app.
# Rows that reached awaiting_approval before db/004 added the `draft` column
# have their draft only inside the LangGraph checkpoint. Copy it into the column.
# Safe to run more than once: it only touches rows whose draft is still NULL.
#
# Run from the project root:  python db/backfill_drafts.py

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver

DB_URL = "postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb"

with PostgresSaver.from_conn_string(DB_URL) as checkpointer, psycopg.connect(DB_URL) as conn:
    rows = conn.execute(
        "SELECT id FROM messages WHERE status = 'awaiting_approval' AND draft IS NULL"
    ).fetchall()

    filled, missing = 0, 0
    for (message_id,) in rows:
        # Latest checkpoint of this message's thread (thread_id = messages.id).
        saved = checkpointer.get_tuple({"configurable": {"thread_id": str(message_id)}})
        draft = saved.checkpoint["channel_values"].get("draft") if saved else None

        if draft is None:
            print(f"{message_id}: no draft in checkpoint, left as NULL")
            missing += 1
            continue

        conn.execute(
            "UPDATE messages SET draft = %s WHERE id = %s AND draft IS NULL",
            (draft, message_id),
        )
        filled += 1

    conn.commit()
    print(f"filled {filled}, missing {missing}, of {len(rows)} rows")
