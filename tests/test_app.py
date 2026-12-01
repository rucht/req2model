from req2model.app import generate_component


class RecordingLLM:
    """Test double: returns a fixed answer and remembers the prompt it got."""

    def __init__(self, answer: str) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answer


def test_pipeline_sends_prompt_and_parses_answer(battery_requirement: str) -> None:
    llm = RecordingLLM(
        '{"name": "BatteryPack", "attributes": [{"name": "mass", "type": "MassValue"}]}'
    )
    component = generate_component(battery_requirement, llm)
    assert component.name == "BatteryPack"
    assert len(llm.prompts) == 1
    assert battery_requirement in llm.prompts[0]
