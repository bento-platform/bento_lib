import re
from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, Discriminator, Field, RootModel, Tag, field_validator, model_validator

from bento_lib.ontologies.models import OntologyClass

from ..types import DiscoveryEntity
from ._internal import NoAdditionalProperties

__all__ = [
    "BaseFieldDefinition",
    # string
    "StringFieldConfig",
    "StringFieldDefinition",
    # number
    "BaseNumberFieldConfig",
    "ManualBinsNumberFieldConfig",
    "AutoBinsNumberFieldConfig",
    "NumberFieldDefinition",
    # date
    "DateFieldConfig",
    "DateFieldDefinition",
    # ontology-class
    "OntologyClassConfig",
    "OntologyClassFieldDefinition",
    # sum type:
    "FieldDefinition",
]

DISCOVERY_ENTITIES: tuple[str, ...] = get_args(DiscoveryEntity.__value__)  # __value__ accesses inner Literal[...] type
DISCOVERY_MAPPING_START_PATTERN: re.Pattern = re.compile(rf"^(({'|'.join(DISCOVERY_ENTITIES)})/)[a-zA-Z_]")
DISCOVERY_MAPPING_FIELD_PART_PATTERN: re.Pattern = re.compile("^[a-zA-Z_][a-zA-Z0-9_]*$")

DataTypeField = Field(
    ...,
    title="Data type",
    description="Data type of the field (string, number, or date).",
)


def _validate_mapping(value: str) -> str:
    """
    Given a mapping string (supposed to be of the form entity/path/to/field), validate the entity name and path form.
    This doesn't actually validate the field exists in the model yet.
    TODO: additional field validation could be done in the future via a callback function.
    :param value: The mapping string to validate.
    :return: Validated mapping string.
    """

    # valid prefix is already guaranteed to be present by Pydantic pattern check
    prefix = DISCOVERY_MAPPING_START_PATTERN.match(value)[1]

    field_path = value.removeprefix(prefix).split("/")
    for p_idx, path_part in enumerate(field_path, 1):
        if not DISCOVERY_MAPPING_FIELD_PART_PATTERN.match(path_part):
            raise ValueError(f"invalid path part at index {p_idx}")

    return value


class BaseFieldDefinition(BaseModel, NoAdditionalProperties):
    mapping: str = Field(
        ...,
        title="Mapping",
        description=(
            "Slash-delimited field mapping, i.e., a path to a field in a discovery-enabled Bento clinical/phenotypic/"
            "experimental data model."
        ),
        pattern=DISCOVERY_MAPPING_START_PATTERN,
    )
    # TODO: make optional and pull from Bento schema if not set:
    title: str = Field(..., title="Title", description="Field title")
    # TODO: make optional and pull from Bento schema if not set:
    description: str = Field(..., title="Description", description="Field description")
    datatype: Literal["string", "number", "date", "ontology-class"] = DataTypeField

    # Tags: an arbitrary set of strings used to group fields for the purposes of censorship.
    tags: frozenset[str] = Field(default=frozenset())

    # Somewhat of a display control; doesn't provide any "bool" level because we don't generally have boolean charts.
    # Controls whether the field will be available for charts/search in a given scope context; useful for specific types
    # of data (e.g., geolocation data) which may be too sensitive to show publically even in a censored manner.
    #  - e.g., if this is set to "data", this search filter/chart would only show up if the user has the Bento
    #    query:data permission.
    #  - if this is set to "counts" (the default value), and the user has only these permissions, then:
    #     - in a project-scoped context, this chart would always show up.
    #     - with only project-level counts permissions in a dataset-scoped context, this search filter/chart *would not*
    #       show up.
    minimum_permissions: Literal["counts", "data"] = Field(
        default="counts",
        title="Minimum permissions",
        description="Minimum permissions needed to make the field available in charts / filtering.",
    )

    # --- The below fields are currently valid, but need to be reworked for new search ---------------------------------
    mapping_for_search_filter: str | None = Field(
        default=None,
        title="Mapping for search filter",
        description="Mapping for search filter - overrides mapping in the context of querying",
        pattern=DISCOVERY_MAPPING_START_PATTERN,
    )
    group_by: str | None = None
    group_by_value: str | None = None
    value_mapping: str | None = None

    # Validators -------------------------------------------------------------------------------------------------------

    @field_validator("mapping", mode="after")
    @classmethod
    def valid_mapping(cls, value: str) -> str:
        return _validate_mapping(value)

    @field_validator("mapping_for_search_filter", mode="after")
    @classmethod
    def valid_mapping_for_search_filter(cls, value: str | None) -> str | None:
        return _validate_mapping(value) if value is not None else None

    @field_validator("tags", mode="after")
    @classmethod
    def valid_tags(cls, value: frozenset[str]) -> frozenset[str]:
        if "" in value:
            raise ValueError("field tags cannot contain blank string")
        return value

    # Methods ----------------------------------------------------------------------------------------------------------

    def get_entity_and_field_path(self) -> tuple[DiscoveryEntity, tuple[str, ...]]:
        """
        Get the discovery entity name and field path for the field being accessed, parsed from the mapping.
        :return: a tuple of (DiscoveryEntity [entity type name], field access path tuple)
        """
        # mapping_for_search_filter can override mapping, although we should be able to do this logic in Katsu
        #  automatically for the given object. TODO: deprecate mapping_for_search_filter
        mapping = self.mapping_for_search_filter or self.mapping
        model_name: DiscoveryEntity
        model_name, *field_path = mapping.split("/")
        return model_name, tuple(field_path)

    def get_entity(self) -> DiscoveryEntity:
        """
        Get the discovery entity name containing the field being accessed, parsed from the mapping.
        :return: a DiscoveryEntity (entity type name)
        """
        return self.get_entity_and_field_path()[0]


class StringFieldConfig(BaseModel, NoAdditionalProperties):
    enum: list[str] | None = Field(
        ...,
        title="Enum",
        description=(
            "Possible values for this string field which can be used for filtering. If null, these will be "
            "auto-populated from data service(s), excluding values which have counts below or at the threshold set in "
            "the discovery rules."
        ),
    )
    labels: dict[str, str] | None = Field(
        default=None,
        title="Labels",
        description="Human-readable labels for enum values. Structure is {<enum value>: <label>}.",
    )


class StringFieldDefinition(BaseFieldDefinition, NoAdditionalProperties):
    """
    Defines a string field for discovery purposes, including configuration for chart/filter values (`config.enum`).
    """

    datatype: Literal["string"] = DataTypeField
    config: StringFieldConfig = Field(..., title="Config", description="Additional configuration for the string field.")


class BaseNumberFieldConfig(BaseModel, NoAdditionalProperties):
    units: str | None = Field(
        default=None,
        title="Units",
        description=(
            "Units for the number field, e.g., mL, cm, or kg/m^2. Units are optional, as some fields may be numerical "
            "but unitless, e.g., a ratio."
        ),
    )


class ManualBinsNumberFieldConfig(BaseNumberFieldConfig, NoAdditionalProperties):
    """
    Number field configuration with custom chart/search histogram bins.
    It expects a list of bin boundaries `bins`, and optionally `minimum` and `maximum`.

    There are three broad cases for a lower or upper boundary of the bin range, depending on the value of the
    lowest/highest bin and minimum/maximum. For instance, the following cases apply to the lower boundary:

        If minimum is None, the minimum is unbounded:
            so given {"bins": [2, 4, 6, ...]}, the generated bins are:
                <2   [2, 4)   [4, 6)   ...
        If minimum is set to a value below the lowest bin, this extra bin includes only values in [minimum, lowest bin):
            so given {"minimum": 1, "bins": [2, 4, 6, ...]}, the generated bins are:
                <2*  [2, 4)   [4, 6)   ...
                *but only includes values in [1, 2)
        If minimum is equal to the lowest bin, there will not be this extra bin:
            so given {"minimum": 2, "bins": [2, 4, 6, ...]}, the generated bins are:
                [2, 4)   [4, 6)   ...

    This same general logic is mirrored for the maximum and largest bin.
    """

    bins: list[int | float] = Field(
        ...,
        min_length=2,
        title="Bins",
        description=(
            "List of bins for the number field, for filtering and histogram rendering. Bins must be be sorted "
            "smallest-to-largest and must be increasing, i.e., two bins cannot have the same value."
        ),
    )
    minimum: int | None = Field(None, title="Minimum", description="Minimum value to include in binned data")
    maximum: int | None = Field(None, title="Maximum", description="Maximum value to include in binned data")

    @model_validator(mode="after")
    def check_bin_config(self) -> Self:
        if self.maximum is not None and self.minimum is not None and self.maximum < self.minimum:
            raise ValueError("maximum cannot be less than minimum")

        if self.minimum is not None and self.minimum > self.bins[0]:
            raise ValueError("minimum cannot be greater than first bin")

        if self.maximum is not None and self.maximum < self.bins[-1]:
            raise ValueError("maximum cannot be less than last bin")

        for c in range(1, len(self.bins)):
            if self.bins[c - 1] >= self.bins[c]:
                raise ValueError("bins must be in increasing order")

        return self


class AutoBinsNumberFieldConfig(BaseNumberFieldConfig, NoAdditionalProperties):
    """
    Configuration for a number field with automatically-generated bins.

    Behaviour is similar to manually configured bins. For instance, the following cases apply to the lower boundary:

        If minimum == taper_left, bins are generated from taper_left to taper_right:
            so given {"minimum": 5, "taper_left": 5, "bin_size": 10, ...}, the generated bins are:
                [5, 15)   [15, 25)   [25, 35)   ...
        If minimum < taper_left, an "everything below taper_left" bin is added for values within [minimum, taper_left):
            so given {"minimum": 0, "taper_left": 5, "bin_size": 10, ...}, the generated bins are:
                <5*  [5, 15)   [15, 25)   [25, 35)   ...
                *but only includes values in [0, 5)
        If minimum is None, the same "everything below taper_left" bin is added, but is unbounded from below.

    Note: limited to operations on integer values for simplicity.
    A word of caution: when implementing handling of floating point values, be aware of string format (might need to
    add precision to config?) computations of modulo.
    """

    bin_size: int = Field(..., title="Bin size", description="How wide to make the automatically-generated bins")
    taper_left: int = Field(
        ..., title="Taper left", description="Upper limit (exclusive) of smallest bin, unless minimum = taper_left."
    )
    taper_right: int = Field(
        ..., title="Taper right", description="Lower limit (inclusive) of largest bin, unless maximum = taper_right."
    )
    minimum: int | None = Field(None, title="Minimum", description="Minimum value to include in binned data")
    maximum: int | None = Field(None, title="Maximum", description="Maximum value to include in binned data")

    @model_validator(mode="after")
    def check_bin_config(self) -> Self:
        if self.maximum is not None and self.minimum is not None and self.maximum < self.minimum:
            raise ValueError("maximum cannot be less than minimum")

        if self.taper_right < self.taper_left:
            raise ValueError("taper_right cannot be less than taper_left")

        if self.minimum is not None and self.minimum > self.taper_left:
            raise ValueError("taper_left cannot be less than minimum")

        if self.maximum is not None and self.taper_right > self.maximum:
            raise ValueError("taper_right cannot be greater than maximum")

        if (self.taper_right - self.taper_left) % self.bin_size:
            raise ValueError("range between taper values is not a multiple of bin_size")

        return self


def _number_field_config_discriminator(v: dict | BaseModel) -> str:
    """
    Pydantic supports "discriminated unions" with a callable discriminator, where a function can tell Pydantic which
    member of a union type a dictionary input or instance is, based on the contents of the dict/instance. This is useful
    for type narrowing during validation.

    See also https://docs.pydantic.dev/latest/concepts/unions/#discriminated-unions-with-callable-discriminator
    :param v: Either dictionary data to be validated against a model, or an instance of a model.
    :return: "manual" if the passed value is a ManualBinsNumberFieldConfig (or input data for that model),
             "auto" otherwise (AutoBinsNumberFieldConfig).
    """
    return "manual" if (isinstance(v, dict) and "bins" in v) or hasattr(v, "bins") else "auto"


class NumberFieldDefinition(BaseFieldDefinition, NoAdditionalProperties):
    """
    Defines a number field for discovery purposes, including configuration for value binning to generate histograms.
    """

    datatype: Literal["number"] = DataTypeField

    # See https://docs.pydantic.dev/latest/concepts/unions/#discriminated-unions-with-callable-discriminator
    # We implement a Pydantic discriminated union, with a callable discriminator to determine which type the input data
    # or instance is - either a manual bin configuration or an automatic bin generator.
    config: Annotated[
        Annotated[ManualBinsNumberFieldConfig, Tag("manual")] | Annotated[AutoBinsNumberFieldConfig, Tag("auto")],
        Discriminator(_number_field_config_discriminator),
    ] = Field(..., title="Config", description="Additional configuration for the number field.")


class DateFieldConfig(BaseModel, NoAdditionalProperties):
    bin_by: Literal["year", "month"] = Field(
        ...,
        title="Bin by",
        description="Specifies how to bin the date field for filtering and chart rendering.",
    )


class DateFieldDefinition(BaseFieldDefinition, NoAdditionalProperties):
    """
    Defines a number field for discovery purposes, including date binning configuration.
    """

    datatype: Literal["date"] = DataTypeField
    config: DateFieldConfig = Field(..., title="Config", description="Additional configuration for the date field.")


class OntologyClassConfig(BaseModel, NoAdditionalProperties):
    enum: list[str | OntologyClass] | None = Field(
        ...,
        title="Enum",
        description=(
            "Possible IDs or ontology class objects for this ontology class field which can be used for filtering. "
            "If null, these will be auto-populated from data service(s), excluding values which have counts below or "
            "at the threshold set in the discovery rules."
        ),
    )


class OntologyClassFieldDefinition(BaseFieldDefinition, NoAdditionalProperties):
    """
    Defines an ontology class field (Phenopackets-style; see bento_lib.ontologies.models.OntologyClass). Roughly similar
    to a string, but for this specific object format. Search queries should be done via ontology class ID; the label is
    to be used for user interface rendering.
    """

    datatype: Literal["ontology-class"] = DataTypeField
    config: OntologyClassConfig = Field(
        ..., title="Config", description="Additional configuration for the ontology class field."
    )


class FieldDefinition(RootModel):
    """
    Field definition model - discriminated union of data/number/string fields, based on datatype property.
    """

    root: DateFieldDefinition | NumberFieldDefinition | StringFieldDefinition | OntologyClassFieldDefinition = Field(
        ..., discriminator="datatype"
    )

    def __getattr__(self, item):
        return getattr(self.root, item)

    def __setattr__(self, key, value):
        return setattr(self.root, key, value)
