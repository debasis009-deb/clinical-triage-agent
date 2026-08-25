"""Phase 0 smoke test: Motus ReActAgent -> Ollama local qwen2.5:7b."""
import asyncio
import time

from motus.agent import ReActAgent
from motus.models import OpenAIChatClient, ChatMessage


async def main():
    client = OpenAIChatClient(
        api_key="ollama",  # Ollama ignores key, but OpenAI SDK requires non-empty
        base_url="http://localhost:11434/v1",
    )
    agent = ReActAgent(
        client=client,
        model_name="qwen2.5:7b-instruct-q4_K_M",
        system_prompt="You are a concise medical assistant. Answer in one sentence.",
    )
    t0 = time.time()
    response, messages = await agent.run_turn(
        ChatMessage.user_message(content="What is the first step in triaging a patient with chest pain?"),
        [],
    )
    dt = time.time() - t0
    print(f"SMOKE_OK latency={dt:.1f}s")
    print(f"RESPONSE: {response.content[:300]}")


if __name__ == "__main__":
    asyncio.run(main())
