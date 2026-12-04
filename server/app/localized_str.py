from pydantic import BaseModel, Field

class LocalizedStr(BaseModel):
    value: str
    language: str | None
    alternate_values: dict[str, str] = Field(default_factory=dict)

    def resolve(self, language: str) -> str:
        return self.alternate_values.get(language, self.value)

    def __str__(self) -> str:
        return self.value