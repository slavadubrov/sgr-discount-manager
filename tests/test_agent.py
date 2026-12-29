"""The whole agent against a local server that answers like vLLM."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from scripts import setup_data
from sgr import agent
from sgr.models.schemas import PricingLogic, RouterSchema
from sgr.store import HybridFeatureStore
from sgr.utils.llm_client import LLMClient, NoModelServer


class FakeVLLM(HTTPServer):
    """Returns prepared answers in order and keeps the requests."""

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.models: object = {"data": [{"id": "Qwen/Qwen3.5-4B"}]}
        self.answers: list[tuple[str, str]] = []
        self.requests: list[dict] = []
        self.url = f"http://127.0.0.1:{self.server_port}/v1"


class Handler(BaseHTTPRequestHandler):
    server: FakeVLLM

    def log_message(self, *args) -> None:
        pass

    def reply(self, data: object) -> None:
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        self.reply(self.server.models)

    def do_POST(self) -> None:
        request = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.server.requests.append(request)
        content, reason = self.server.answers.pop(0)
        choice = {
            "index": 0,
            "finish_reason": reason,
            "message": {"role": "assistant", "content": content},
        }
        self.reply(
            {
                "id": "1",
                "object": "chat.completion",
                "created": 0,
                "model": request["model"],
                "choices": [choice],
            }
        )


@pytest.fixture
def server(tmp_path, monkeypatch):
    """A fake server, and the demo data in a temporary folder."""
    hot, cold = tmp_path / "online.db", tmp_path / "offline.duckdb"
    monkeypatch.setattr(setup_data, "DATA_DIR", tmp_path)
    monkeypatch.setattr(setup_data, "ONLINE_STORE_PATH", hot)
    monkeypatch.setattr(setup_data, "OFFLINE_STORE_PATH", cold)
    setup_data.create_demo_data()

    fake = FakeVLLM()
    monkeypatch.setattr(agent, "LLMClient", lambda: LLMClient(fake.url))
    monkeypatch.setattr(agent, "HybridFeatureStore", lambda: HybridFeatureStore(cold, hot))
    thread = threading.Thread(target=fake.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    yield fake
    fake.shutdown()
    thread.join()
    fake.server_close()


def route(user_id="user_102") -> tuple[str, str]:
    action = {"rationale": "discount", "tool_name": "fetch_user_features", "user_id": user_id}
    return json.dumps({"action": action}), "stop"


def offer(percent, math="Cart $200 * 0.20 Margin = $40") -> tuple[str, str]:
    fields = {"churn_analysis": "High", "financial_analysis": "Fine", "margin_math": math}
    return json.dumps({**fields, "max_discount_percent": percent}), "stop"


def ask(server, *answers, user="user_102") -> str:
    server.answers = list(answers)
    return agent.pricing_agent("I want a discount or I'm leaving!", user)


def test_approves_a_proposal_inside_the_policy(server, capsys):
    reply = ask(server, route(), offer(15))

    assert reply == "Illustrative approved discount: 15.00%. No coupon has been issued."
    assert "LTV: $1500.0 | Margin: 20.0%" in capsys.readouterr().out
    pricing_request = server.requests[1]
    assert pricing_request["structured_outputs"]["json"] == PricingLogic.model_json_schema()
    assert pricing_request["max_completion_tokens"] == 1024
    assert (
        "- cart_value: $200.0\n- profit_margin: 20.0%" in pricing_request["messages"][-1]["content"]
    )


def test_shows_the_number_that_it_rejects(server, capsys):
    reply = ask(server, route(), offer(25))

    assert reply == "No discount approved: the proposal failed the pricing policy."
    assert "Proposed Discount: 25.0%" in capsys.readouterr().out


def test_wrong_math_in_the_text_changes_nothing(server):
    assert "15.00%" in ask(server, route(), offer(15, "Cart $200 * 0.20 Margin = $400"))


def test_uses_the_user_id_of_the_caller(server):
    ask(server, route("user_109"), offer(15))

    assert "- cart_value: $200.0\n" in server.requests[1]["messages"][-1]["content"]


def test_answers_a_general_question_with_one_call(server):
    answer = json.dumps({"action": {"tool_name": "respond", "content": "We open at 9."}}), "stop"

    assert ask(server, answer) == "We open at 9."
    assert len(server.requests) == 1


def test_stops_for_an_unknown_user_and_a_cut_off_answer(server):
    assert ask(server, route(), user="user_999") == "Error: User profile not found."
    with pytest.raises(ValueError, match="not successful"):
        ask(server, route(), ('{"churn_analysis": "Hi', "length"))


def test_reports_another_program_on_the_port(server):
    server.models = "hello"
    with pytest.raises(NoModelServer):
        LLMClient(server.url)


def test_the_model_cannot_leave_out_the_tool_name():
    definitions = RouterSchema.model_json_schema()["$defs"]
    assert "tool_name" in definitions["FeatureLookup"]["required"]
    assert "tool_name" in definitions["GeneralResponse"]["required"]
