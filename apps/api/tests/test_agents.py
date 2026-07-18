import sys
import json
from pathlib import Path
from uuid import uuid4, UUID
import pytest
from unittest.mock import AsyncMock, MagicMock

# Add apps/api to python path
sys.path.append(str(Path(__file__).parent.parent))

from app.ai.types import AIMessage, AICompletion, AIUsage, AIProviderError
from app.ai.openai_provider import OpenAIProvider
from app.ai.provider import NullAIProvider
from app.ai.service import build_ai_provider
from app.agents.memory import MemoryAgent
from app.agents.planner import PlannerAgent
from app.agents.workspace import WorkspaceAgent as ActionAgent
from app.schemas.agent import AgentInput, AgentRole, AgentIdentity
from app.schemas.memory import MemoryCreateRequest, MemoryUpdateRequest
from app.schemas.orchestration import OrchestrationRequest
from app.services.memory import build_memory_service
from app.orchestration.orchestrator import build_orchestrator, OrchestrationPipeline, Orchestrator
from app.core.config import settings

# Mock Response object for OpenAI responses.create
class MockUsage:
    def __init__(self, input_tokens=10, output_tokens=20, total_tokens=30):
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.total_tokens = total_tokens

class MockContentBlock:
    def __init__(self, text):
        self.type = "output_text"
        self.text = text

class MockOutputItem:
    def __init__(self, text):
        self.type = "message"
        self.content = [MockContentBlock(text)]

class MockResponse:
    def __init__(self, text, model="gpt-5", usage=None):
        self.id = "resp_123"
        self.output = [MockOutputItem(text)]
        self.model = model
        self.usage = usage or MockUsage()
        self.object = "response"

    @property
    def output_text(self):
        return "".join([c.text for o in self.output for c in o.content if c.type == "output_text"])

@pytest.mark.asyncio
async def test_openai_provider_success():
    provider = OpenAIProvider(api_key="test-key")

    # Mock responses.create
    mock_response = MockResponse("test response content")
    provider._client.responses.create = AsyncMock(return_value=mock_response)

    messages = [AIMessage(role="user", content="hello")]
    completion = await provider.complete(model="gpt-5", messages=messages, temperature=0.5)

    assert completion.content == "test response content"
    assert completion.model == "gpt-5"
    assert completion.usage is not None
    assert completion.usage.input_tokens == 10
    assert completion.usage.output_tokens == 20
    assert completion.usage.total_tokens == 30
    assert completion.latency_ms >= 0

@pytest.mark.asyncio
async def test_openai_provider_error():
    provider = OpenAIProvider(api_key="test-key")
    provider._client.responses.create = AsyncMock(side_effect=Exception("API Error"))

    with pytest.raises(AIProviderError):
        await provider.complete(model="gpt-5", messages=[AIMessage(role="user", content="hello")])

def test_openai_provider_empty_key():
    with pytest.raises(AIProviderError):
        OpenAIProvider(api_key=" ")

@pytest.mark.asyncio
async def test_null_provider():
    provider = NullAIProvider(reason="unavailable")
    with pytest.raises(AIProviderError):
        await provider.complete(model="gpt-5", messages=[])

def test_build_ai_provider():
    settings.ai_provider = "openai"
    settings.openai_api_key = "test-key"
    provider = build_ai_provider(settings)
    assert isinstance(provider, OpenAIProvider)

    settings.openai_api_key = ""
    provider = build_ai_provider(settings)
    assert isinstance(provider, NullAIProvider)

@pytest.mark.asyncio
async def test_planner_agent_success():
    provider = OpenAIProvider(api_key="test-key")
    planner_payload = {
        "summary": "Plan created successfully.",
        "plan": ["step 1", "step 2"],
        "status": "completed",
        "answer": "Here is the response."
    }
    mock_response = MockResponse(json.dumps(planner_payload))
    provider._client.responses.create = AsyncMock(return_value=mock_response)

    agent = PlannerAgent(ai_provider=provider)
    agent_input = AgentInput(
        execution_id=uuid4(),
        request_id=uuid4(),
        agent=agent.identity,
        payload={"request": {"message": "hello"}, "upstream": {}}
    )

    output = await agent.execute(agent_input)
    assert output.status == "completed"
    assert output.payload["summary"] == "Plan created successfully."
    assert output.payload["plan"] == ["step 1", "step 2"]
    assert output.payload["answer"] == "Here is the response."

@pytest.mark.asyncio
async def test_planner_agent_fallback():
    # Null provider leads to fallback
    agent = PlannerAgent(ai_provider=None)
    agent_input = AgentInput(
        execution_id=uuid4(),
        request_id=uuid4(),
        agent=agent.identity,
        payload={"request": {"message": "hello"}, "upstream": {}}
    )
    output = await agent.execute(agent_input)
    assert output.status == "fallback"
    assert "plan" in output.payload
    assert output.payload["answer"] == settings.ai_fallback_answer

@pytest.mark.asyncio
async def test_memory_agent_retrieve_success():
    provider = OpenAIProvider(api_key="test-key")
    memory_retrieve_payload = {
        "query": "user search",
        "kinds": ["user_profile"],
        "limit": 3,
        "minimum_confidence": 0.5,
        "summary": "Decided to retrieve user profile.",
        "status": "completed"
    }
    mock_response = MockResponse(json.dumps(memory_retrieve_payload))
    provider._client.responses.create = AsyncMock(return_value=mock_response)

    memory_service = build_memory_service()
    # Let's seed a record to match
    memory_service.create_memory(MemoryCreateRequest(
        kind="user_profile",
        title="user interest",
        content="user likes coding",
        confidence=0.8
    ))

    agent = MemoryAgent(memory_service=memory_service, ai_provider=provider)
    agent_input = AgentInput(
        execution_id=uuid4(),
        request_id=uuid4(),
        agent=agent.identity,
        payload={"request": {"message": "hello"}, "upstream": {}}
    )

    output = await agent.execute(agent_input)
    assert output.status == "completed"
    assert output.payload["action"] == "retrieve"
    assert output.payload["summary"] == "Decided to retrieve user profile."
    assert len(output.payload["result"]["matches"]) > 0

@pytest.mark.asyncio
async def test_memory_agent_extract_success():
    provider = OpenAIProvider(api_key="test-key")
    extracted_memories = {
        "memories": [
            {
                "kind": "user_profile",
                "title": "favorite language",
                "content": "user likes python",
                "importance": "high",
                "confidence": 0.9,
                "tags": ["python"]
            }
        ],
        "status": "completed"
    }
    mock_response = MockResponse(json.dumps(extracted_memories))
    provider._client.responses.create = AsyncMock(return_value=mock_response)

    memory_service = build_memory_service()
    agent = MemoryAgent(memory_service=memory_service, ai_provider=provider)
    agent_input = AgentInput(
        execution_id=uuid4(),
        request_id=uuid4(),
        agent=agent.identity,
        payload={"action": "extract", "request": {"message": "I love python."}}
    )

    output = await agent.execute(agent_input)
    assert output.status == "completed"
    assert output.payload["action"] == "extract"
    assert len(output.payload["memories"]) == 1
    assert output.payload["memories"][0]["title"] == "favorite language"
    assert output.payload["memories"][0]["content"] == "user likes python"

@pytest.mark.asyncio
async def test_memory_agent_write_and_update():
    memory_service = build_memory_service()
    agent = MemoryAgent(memory_service=memory_service)

    # Write test
    agent_input_write = AgentInput(
        execution_id=uuid4(),
        request_id=uuid4(),
        agent=agent.identity,
        payload={
            "action": "write",
            "memory": {
                "kind": "preference",
                "title": "theme",
                "content": "dark mode preferred",
                "confidence": 0.9
            }
        }
    )
    output_write = await agent.execute(agent_input_write)
    assert output_write.status == "placeholder"
    assert output_write.payload["action"] == "write"
    record_id = output_write.payload["record"]["id"]

    # Update test
    agent_input_update = AgentInput(
        execution_id=uuid4(),
        request_id=uuid4(),
        agent=agent.identity,
        payload={
            "action": "update",
            "memory_id": str(record_id),
            "memory": {
                "content": "light mode preferred"
            }
        }
    )
    output_update = await agent.execute(agent_input_update)
    assert output_update.payload["action"] == "update"
    assert output_update.payload["record"]["content"] == "light mode preferred"

@pytest.mark.asyncio
async def test_orchestrator_run_success():
    provider = OpenAIProvider(api_key="test-key")

    # Mock Memory Retrieve API
    memory_retrieve_payload = {
        "query": "user request",
        "kinds": ["preference"],
        "limit": 5,
        "minimum_confidence": 0.5,
        "summary": "Retrieved user preferences.",
        "status": "completed"
    }
    mock_mem_response = MockResponse(json.dumps(memory_retrieve_payload))

    # Mock Planner API
    planner_payload = {
        "summary": "Created an execution plan.",
        "plan": ["retrieve preferences", "format response"],
        "status": "completed",
        "answer": "Response answer text."
    }
    mock_plan_response = MockResponse(json.dumps(planner_payload))

    # We alternate responses for memory and planner
    provider._client.responses.create = AsyncMock(side_effect=[mock_mem_response, mock_plan_response])

    orchestrator = build_orchestrator(ai_provider=provider)
    request = OrchestrationRequest(
        request_id=uuid4(),
        input={"message": "Show me dark mode info"}
    )

    result = await orchestrator.run(request)
    assert result.status == "completed"
    assert len(result.steps) == 3
    assert result.steps[0].name == "memory"
    assert result.steps[1].name == "planner"
    assert result.steps[2].name == "action"
    assert result.summary["message"] == "Show me dark mode info"
    assert result.summary["action"]["summary"] == "Planned response for: Show me dark mode info. Planner summary: Created an execution plan.. Memory summary: Retrieved user preferences.."
