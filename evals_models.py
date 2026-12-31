"""The evals with another model behind the guest reply.

Same cases, same prompts and same judge as the normal evals. Only the model that answers
changes: the draft, the menu search, the question rewrite and the translations.
Each case runs once.

    python evals_models.py                                    both models, food cases
    python evals_models.py food 8 19                          both models, food cases 8 and 19
    python evals_models.py mistralai/mistral-5-flash rag      one model, the house notes
    python evals_models.py mistralai/mistral-5-flash rag memory translation

Every reply is written to evals_<model>_<suite>.md, also the ones that pass: the judge
looks at the meaning, so a misspelled word can pass.
Needs OPENROUTER_API_KEY in .env, the database, and for food the menu server.
"""
import json
import os
import sys
import time

import requests

import evals_food
import evals_memory
import evals_rag
import evals_translation
import graph
import history
import translation
from menus import get_tools

MODELS = ["mistralai/mistral-5-flash", "openai/gpt-6-luna"]


class OpenRouterModel:
    """What the project asks from a model: a structured reply, a tool call or plain text."""

    def __init__(self, model):
        self.model = model
        self.cost = 0
        self.seconds = 0
        self.outputs = []

    def with_structured_output(self, schema, method=None):
        return StructuredCall(self, schema)

    def bind_tools(self, tools):
        return ToolCall(self, tools)

    def invoke(self, messages):
        # Stands in for translation.chain, which returns plain text.
        return self.text(messages, {})

    def text(self, messages, extra):
        choice = self.post(messages, extra)
        content = choice["message"].get("content")
        if not content:
            raise RuntimeError(f"empty reply, finish_reason={choice.get('finish_reason')}")
        self.outputs.append(content)
        return content

    def post(self, messages, extra):
        roles = {"system": "system", "human": "user"}
        start = time.time()
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            json={
                "model": self.model,
                "max_tokens": 4000,
                "messages": [{"role": roles[role], "content": text} for role, text in messages],
                "provider": {"require_parameters": True, "data_collection": "deny"},
                **extra,
            },
            timeout=90,
        )
        self.seconds += time.time() - start
        data = response.json()
        if "choices" not in data:
            raise RuntimeError(f"{response.status_code} {data.get('error')}")
        self.cost += data.get("usage", {}).get("cost") or 0
        return data["choices"][0]


class StructuredCall:
    def __init__(self, llm, schema):
        self.llm = llm
        self.schema = schema

    def invoke(self, messages):
        schema = self.schema.model_json_schema()
        schema["additionalProperties"] = False
        content = self.llm.text(messages, {
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "draft", "strict": True, "schema": schema},
            }
        })
        return self.schema.model_validate_json(content)


class ToolResponse:
    def __init__(self, tool_calls):
        self.tool_calls = tool_calls


class ToolCall:
    def __init__(self, llm, tools):
        self.llm = llm
        self.tools = [{"type": "function", "function": tool} for tool in tools]

    def invoke(self, messages):
        choice = self.llm.post(messages, {"tools": self.tools})
        calls = []
        for call in choice["message"].get("tool_calls") or []:
            function = call["function"]
            calls.append({"name": function["name"], "args": json.loads(function["arguments"] or "{}")})
        return ToolResponse(calls)


def food_case(case):
    draft, problems, verdict = evals_food.run_case(case)
    return draft, problems, verdict


def rag_case(case):
    result = evals_rag.run_case(case["property_id"], case["message"])
    draft = result["draft"]
    problems = evals_rag.check_case(case, draft)
    verdict = evals_rag.judge(case["message"], result["chunks"], draft, case["expected"])
    return draft, problems, verdict


def memory_case(case):
    rewritten, draft, problems, verdict = evals_memory.run_case(case)
    return f"(searched for: {rewritten})\n\n{draft}", problems, verdict


def translation_case(case):
    # Only code checks here, no judge.
    return None, case["check"](*case["args"]), None


def translation_cases():
    cases = []
    number = 1
    for name, question, draft, lang in evals_translation.OWNER_CASES:
        cases.append({"name": f"{number} {name}", "message": f"{question} / {draft}",
                      "check": evals_translation.check_owner, "args": (question, draft, lang)})
        number += 1
    for name, lang, host_text in evals_translation.EDIT_CASES:
        cases.append({"name": f"{number} {name}", "message": host_text,
                      "check": evals_translation.check_edit, "args": (lang, host_text)})
        number += 1
    return cases


SUITES = {
    "food": (evals_food.CASES, food_case),
    "rag": (evals_rag.CASES, rag_case),
    "memory": (evals_memory.CASES, memory_case),
    "translation": (translation_cases(), translation_case),
}


def run_suite(model, suite, numbers):
    all_cases, run_case = SUITES[suite]
    cases = [c for c in all_cases if not numbers or c["name"].split()[0] in numbers]
    path = f"evals_{model.split('/')[1]}_{suite}.md"
    llm = OpenRouterModel(model)
    # The judge has its own model in evals_rag.py and stays on Gemini.
    graph.llm = llm
    translation.llm = llm
    translation.chain = llm
    history.chain = llm
    passed = 0
    print(f"\n{model} - {suite}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {model} - {suite}\n")
        for case in cases:
            llm.outputs = []
            llm.seconds = 0
            try:
                reply, problems, verdict = run_case(case)
                ok = not problems and (verdict is None or verdict.decision)
                note = "" if ok else f"Problems: {problems}"
                if verdict and not ok:
                    note += f" | Judge: {verdict.reason}"
            except Exception as e:
                reply = None
                ok = False
                note = f"Error: {str(e)[:300]}"
            # Translations, and replies whose judge failed: show what the model wrote.
            reply = reply or "\n\n".join(llm.outputs)
            passed += ok
            mark = "PASS" if ok else "FAIL"
            print(f"  {mark} {case['name']} ({llm.seconds:.1f} s)")
            if note:
                print(f"    {note}")
            f.write(f"\n## {mark} {case['name']}\n\n> {case['message']}\n\n{reply}\n")
            if note:
                f.write(f"\n{note}\n")
            f.flush()
        total = f"{passed}/{len(cases)}, OpenRouter ${llm.cost:.4f}"
        f.write(f"\nTotal: {total}\n")
    print(f"  Total: {total} -> {path}")


def main():
    if not os.getenv("OPENROUTER_API_KEY"):
        raise SystemExit("OPENROUTER_API_KEY is missing from .env")
    models = []
    suites = []
    numbers = []
    for arg in sys.argv[1:]:
        if "/" in arg:
            models.append(arg)
        elif arg in SUITES:
            suites.append(arg)
        elif arg.isdigit():
            numbers.append(arg)
        else:
            raise SystemExit(f"Unknown: {arg}. Suites: {', '.join(SUITES)}")
    suites = suites or ["food"]
    if "food" in suites:
        # find_food hides a dead menu server, so check it here.
        get_tools()
    for model in models or MODELS:
        for suite in suites:
            run_suite(model, suite, numbers)


if __name__ == "__main__":
    main()
