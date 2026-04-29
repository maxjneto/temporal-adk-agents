"""Conversational agent example — multi-turn conversation via updates/queries.

Demonstrates the ConversationalAgent workflow:
  - Start the workflow (long-running)
  - Send messages via update (get tracking IDs back)
  - Poll for responses via query
  - End the conversation via signal

Usage:
    pip install -e .  # install the package first
    python examples/conversational.py
"""

import asyncio
import os

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.contrib.google_adk_agents import GoogleAdkPlugin

from temporal_adk.models import AgentConfig, ConversationInput
from temporal_adk.workflows import ConversationalAgent

load_dotenv()

WORKFLOW_ID = "conversation-demo-1"
TASK_QUEUE = os.environ.get("TEMPORAL_TASK_QUEUE", "adk-agent-queue")


async def start_conversation(client: Client) -> None:
    """Start a new conversational agent workflow."""
    config = AgentConfig(
        name="chat_agent",
        instruction="You are a friendly conversational assistant. Remember context from previous messages.",
    )

    handle = await client.start_workflow(
        ConversationalAgent.run,
        ConversationInput(agent_config=config),
        id=WORKFLOW_ID,
        task_queue=TASK_QUEUE,
    )
    print(f"Conversation started: {handle.id}")
    return handle


async def send_message(client: Client, message: str) -> str:
    """Send a message and poll for the response."""
    handle = client.get_workflow_handle(WORKFLOW_ID)

    # Send message via update — returns tracking ID
    tracking_id = await handle.execute_update(
        ConversationalAgent.send_message, message
    )
    print(f"Message sent (tracking: {tracking_id})")

    # Poll for response
    while True:
        response = await handle.query(
            ConversationalAgent.get_response, tracking_id
        )
        if response.status == "completed":
            return response.response
        elif response.status == "not_found":
            print("Message not found!")
            return ""
        # Still processing
        await asyncio.sleep(1)


async def get_history(client: Client) -> None:
    """Query conversation history."""
    handle = client.get_workflow_handle(WORKFLOW_ID)
    messages = await handle.query(ConversationalAgent.get_conversation_messages)
    print(f"\nConversation history ({len(messages)} messages):")
    for msg in messages:
        print(f"  [{msg.status}] {msg.message[:60]}... -> {msg.response[:60]}...")


async def end_conversation(client: Client) -> None:
    """Signal the workflow to end."""
    handle = client.get_workflow_handle(WORKFLOW_ID)
    await handle.signal(ConversationalAgent.end_conversation)
    print("Conversation ended.")


async def main() -> None:
    client = await Client.connect(
        os.environ.get("TEMPORAL_ADDRESS", "localhost:7233"),
        plugins=[GoogleAdkPlugin()],
    )

    # Start conversation
    await start_conversation(client)
    await asyncio.sleep(2)  # Wait for workflow to initialize

    # Send a few messages
    response1 = await send_message(client, "Hi! My name is Alex.")
    print(f"Agent: {response1}\n")

    response2 = await send_message(client, "What's my name?")
    print(f"Agent: {response2}\n")

    response3 = await send_message(client, "Tell me a fun fact about the letter that starts my name.")
    print(f"Agent: {response3}\n")

    # Show history
    await get_history(client)

    # End conversation
    await end_conversation(client)


if __name__ == "__main__":
    asyncio.run(main())
