"""Generate a candidate brief. Only the CEO can dispatch an approved version."""

from pydantic import Field, field_validator

from launchmind.llm_utils import Response, generate


class Persona(Response):
    name: str
    role: str
    pain_point: str


class Feature(Response):
    name: str
    description: str
    priority: int = Field(ge=1, le=5)


class ProductSpec(Response):
    product_name: str = Field(max_length=80, pattern=r"^[^\r\n]+$")
    value_proposition: str
    personas: list[Persona] = Field(min_length=2, max_length=2)
    features: list[Feature] = Field(min_length=5, max_length=5)
    user_stories: list[str] = Field(min_length=3)

    @field_validator("features")
    @classmethod
    def distinct_features(cls, features):
        if len({feature.name.casefold() for feature in features}) != len(features):
            raise ValueError("Feature names must be distinct")
        return features


def run(task_message):
    return generate(
        ProductSpec,
        "Write a specific product brief for this idea. Use the supplied name if present. "
        "Give five features ranked 1 to 5. Address any review issues in the previous draft.",
        **task_message["payload"],
    )
