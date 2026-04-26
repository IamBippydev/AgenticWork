from daytona import Daytona
from langchain_daytona import DaytonaSandbox
from langchain.tools import tool
from slack_sdk.errors import SlackApiError
from slack_sdk import WebClient
from dotenv import load_dotenv
import os
import csv
import io
from langchain_core.utils.uuid import uuid7
import google.generativeai as genai
from langgraph.checkpoint.memory import InMemorySaver
from deepagents import create_deep_agent
sandbox = Daytona().create()
backend = DaytonaSandbox(sandbox=sandbox)

def main():
    load_dotenv()
    slack_token = os.getenv("SLACK_BOT_TOKEN")
    slack_client = WebClient(token=slack_token)
    try:
        response = slack_client.auth_test()
        if response["ok"]:
            print("Connected successfully")
        response =slack_client.conversations_info(channel=os.getenv("SlackchannelId"))
        if response["ok"]:
            print("Connected to channel")
    except SlackApiError as e:
        print(f"Connection failed: {e.response['error']}")
        return
    data = [
    ["Date", "Product", "Units Sold", "Revenue"],
    ["2025-08-01", "Widget A", 10, 250],
    ["2025-08-02", "Widget B", 5, 125],
    ["2025-08-03", "Widget A", 7, 175],
    ["2025-08-04", "Widget C", 3, 90],
    ["2025-08-05", "Widget B", 8, 200],
    ]
    text_buf = io.StringIO()
    writer = csv.writer(text_buf)
    writer.writerows(data)
    csv_bytes = text_buf.getvalue().encode("utf-8")
    text_buf.close()
    backend.upload_files([("/home/daytona/data/sales_data.csv", csv_bytes)])
    create_agent(backend)


def create_agent(backend):
    checkpointer = InMemorySaver()
    agent = create_deep_agent(
        model="openai:o4-mini",
        tools=[slack_send_message],
        backend=backend,
        checkpointer=checkpointer,
    )

    thread_id = str(uuid7())
    config={"configurable": {"thread_id": thread_id}}
    input_message = {
    "role": "user",
    "content": (
        "Analyze ./home/daytona/data/sales_data.csv in the current dir and generate a beautiful plot. "
        "When finished, send your analysis and the plot to Slack using the tool."
    ),
}
    for step in agent.stream(
        {"messages": [input_message]},
        config,
        stream_mode="updates",
    ):
        for _, update in step.items():
            if update and (messages := update.get("messages")) and isinstance(messages, list):
                for message in messages:
                    message.pretty_print()



@tool(parse_docstring=False)
def slack_send_message(text: str, file_path: str | None = None) -> str:
    """
    Send message to Slack, optionally including an attachment.
    Args:
        text: Text content of the message.
        file_path: Optional file path of attachment in the filesystem.
    Returns:
        Confirmation string.
    """
    slack_token = os.getenv("SLACK_BOT_TOKEN")
    slack_client = WebClient(token=slack_token)
    if not file_path:
        slack_client.chat_postMessage(channel=os.getenv("SlackchannelId"), text=text)
    else:
        fp = backend.download_files([file_path])
        slack_client.files_upload_v2(
            channel=os.getenv("SlackchannelId"),  # specify your own channel here
            content=fp[0].content,
            initial_comment=text,
        )

    return "Message sent."


if __name__ == "__main__":    
    main()