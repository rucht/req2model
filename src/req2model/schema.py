"""Structure of the model output: a component with typed attributes."""

from pydantic import BaseModel, Field


class Attribute(BaseModel):
    name: str = Field(min_length=1)
    type: str = Field(min_length=1)


class Component(BaseModel):
    name: str = Field(min_length=1)
    attributes: list[Attribute]
