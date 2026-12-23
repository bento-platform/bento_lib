from pydantic import BaseModel, Field

__all__ = ["CensorshipRule"]


class CensorshipAllowItem(BaseModel):
    tags: frozenset[str] = Field(
        ..., description="A set of tags required for this rule to apply. Tags are ANDed together."
    )
    count: int = Field(
        ge=1,
        description=(
            "The maximum number of fields matching these tags allowed in order for this rule to apply to the query."
        ),
    )


class CensorshipRule(BaseModel):
    allow: list[CensorshipAllowItem] = Field(
        title="Allow",
        description=(
            "List of rules with tag patterns and counts describing what constraints to apply to sets of discovery "
            "fields."
        ),
    )
    count_rounding: int | None = Field(default=None, ge=0)
    count_threshold: int | None = Field(default=None, ge=0)
    max_query_parameters: int | None = Field(default=None, ge=0)
