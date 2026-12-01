"""The pipeline: requirement -> prompt -> LLM -> validated Component."""

from req2model.extract import parse_component
from req2model.llm import LLMClient
from req2model.prompt import build_prompt
from req2model.schema import Component


def generate_component(requirement: str, llm: LLMClient) -> Component:
    prompt = build_prompt(requirement)
    raw = llm.complete(prompt)
    return parse_component(raw)
