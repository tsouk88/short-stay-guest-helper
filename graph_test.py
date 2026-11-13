from graph import graph
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

with PostgresSaver.from_conn_string("postgresql://airbnb:airbnb@127.0.0.1:5432/airbnb") as checkpointer:
    checkpointer.setup()
    agent = graph.compile(checkpointer=checkpointer)
    config={"configurable": {"thread_id": "test-1"}}
    result=agent.invoke(Command(resume="approved"), config)
    print(result)