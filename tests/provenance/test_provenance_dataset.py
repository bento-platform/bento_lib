import pytest
from pydantic import ValidationError

from bento_lib.discovery import DiscoveryConfig
from bento_lib.i18n import FR
from bento_lib.ontologies.models import OntologyClass
from bento_lib.provenance.dataset import (
    Contact,
    DatasetModel,
    DatasetModelBase,
    FundingSource,
    License,
    LongDescription,
    Organization,
    Person,
    Phone,
    ProjectScopedDatasetModel,
    Publication,
    PublicationVenue,
)


def test_dataset_model_full(dataset_full):
    """Test full DatasetModel validates and key nested types are correct."""
    ds = dataset_full

    assert ds.identifier == "dataset-json-full-001"
    assert ds.title == "Full Test Dataset from JSON"

    # Nested types resolved correctly
    assert isinstance(ds.long_description, LongDescription)
    assert isinstance(ds.keywords[2], OntologyClass)
    assert isinstance(ds.interest_holders[0], Person)
    assert isinstance(ds.interest_holders[0].affiliations[1], Organization)
    assert isinstance(ds.interest_holders[0].affiliations[1].contact.phone, Phone)
    assert str(ds.interest_holders[0].affiliations[1].contact.website) == "https://research.org/"
    assert isinstance(ds.spatial_coverage, str)
    assert isinstance(ds.license, License)
    assert isinstance(ds.publications[0].publication_venue, PublicationVenue)
    assert isinstance(ds.discovery, DiscoveryConfig)

    # Collection lengths as a smoke test for list parsing
    assert len(ds.keywords) == 4
    assert len(ds.interest_holders) == 2
    assert len(ds.funding_sources) == 2
    assert len(ds.counts) == 2
    assert len(ds.links) == 4
    assert len(ds.logos) == 2
    assert len(ds.participant_criteria) == 2


def test_dataset_model_minimal(dataset_minimal):
    """Test minimal DatasetModel with only required/few optional fields."""
    ds = dataset_minimal

    assert ds.identifier == "dataset-json-001"
    assert ds.title == "Test Dataset from JSON"
    assert ds.keywords is None
    assert ds.counts is None
    assert ds.participant_criteria is None
    assert ds.release_date is None
    assert ds.last_modified is None
    assert ds.domain is None
    assert isinstance(ds.interest_holders[0], Person)
    assert ds.study_status == "Ongoing"


def test_dataset_model_translation(dataset_full):
    ds = dataset_full
    ds.language = FR

    assert ds.identifier == "dataset-json-full-001"
    assert ds.interest_holders[1].roles[0] == "Co-Investigator"
    assert ds.publications[0].publication_type == "Journal Article"
    assert ds.publications[0].publication_venue.venue_type == "Journal"

    # when serialized, serialized based on language
    ds_fr = ds.model_dump()

    assert ds_fr["identifier"] == "dataset-json-full-001"
    assert ds_fr["interest_holders"][1]["roles"][0] == "Co-chercheur"
    assert ds_fr["publications"][0]["publication_type"] == "Article de revue"
    assert ds_fr["publications"][0]["publication_venue"]["venue_type"] == "Revue"


def test_dataset_model_from_base(dataset_full):
    ds_dict = dataset_full.model_dump()
    del ds_dict["identifier"]
    dmb = DatasetModelBase.model_validate(ds_dict)
    ds = DatasetModel.from_base(dmb, "Dataset-001")

    assert ds.identifier == "Dataset-001"

    assert isinstance(ds, DatasetModel)

    assert isinstance(ds.long_description, LongDescription)
    assert isinstance(ds.keywords[2], OntologyClass)
    assert isinstance(ds.interest_holders[0], Person)
    assert isinstance(ds.interest_holders[0].affiliations[1], Organization)
    assert isinstance(ds.interest_holders[0].affiliations[1].contact.phone, Phone)
    assert isinstance(ds.spatial_coverage, str)
    assert isinstance(ds.license, License)
    assert isinstance(ds.publications[0].publication_venue, PublicationVenue)


def test_project_scoped_dataset_model_from_base(dataset_minimal):
    """from_base and from_dataset_model both create a valid ProjectScopedDatasetModel."""
    from uuid import UUID

    project_id = UUID("12345678-1234-5678-1234-567812345678")

    ds_dict = dataset_minimal.model_dump()
    del ds_dict["identifier"]
    base = DatasetModelBase.model_validate(ds_dict)
    ds = ProjectScopedDatasetModel.from_base(base, "dataset-002", project_id)
    assert ds.identifier == "dataset-002"
    assert ds.project == project_id
    assert isinstance(ds, ProjectScopedDatasetModel)

    ds2 = ProjectScopedDatasetModel.from_dataset_model(dataset_minimal, project_id)
    assert ds2.identifier == dataset_minimal.identifier
    assert ds2.project == project_id
    assert isinstance(ds2, ProjectScopedDatasetModel)


def test_contact_at_least_one_field():
    """Contact requires at least one field; email is now optional."""
    # valid: each field alone is sufficient
    assert Contact(website="https://example.com").website is not None
    assert Contact(email=["user@example.com"]).email == ["user@example.com"]
    assert Contact(address="123 Main St").address == "123 Main St"
    assert Contact(phone=Phone(country_code=1, number=5550000)).phone is not None

    # valid: email omitted entirely
    assert Contact(website="https://example.com", address="123 Main St").email is None

    # invalid: all fields omitted
    with pytest.raises(ValidationError, match="at least one field"):
        Contact()


def test_duplicate_count_entities(dataset_full):
    """Count entities cannot be duplicated"""
    ds_dict = dataset_full.model_dump()

    ds_dict["counts"].append(ds_dict["counts"][0])

    with pytest.raises(Exception, match="count entities must be unique"):
        DatasetModelBase.model_validate(ds_dict)


def test_dataset_model_keyword_resource_validation(dataset_full):
    """OntologyClass keywords must have a matching resource by namespace_prefix."""
    ds_dict = dataset_full.model_dump()
    del ds_dict["identifier"]

    # Remove the HP resource — HP: CURIEs in keywords should now fail
    ds_dict["resources"] = None
    with pytest.raises(Exception, match="no matching resource"):
        DatasetModelBase.model_validate(ds_dict)

    # keywords=None should always pass regardless of resources
    ds_dict["keywords"] = None
    DatasetModelBase.model_validate(ds_dict)  # no error


def test_dataset_model_taxa_resource_validation(dataset_full):
    """OntologyClass taxa entries must have a matching resource by namespace_prefix."""
    ds_dict = dataset_full.model_dump()
    del ds_dict["identifier"]

    # Add an OntologyClass taxa entry and remove resources — should fail
    # Clear keywords first so the keyword check doesn't fire before the taxa check
    ds_dict["keywords"] = None
    ds_dict["taxa"] = [{"id": "NCBITaxon:9606", "label": "Homo sapiens"}]
    ds_dict["resources"] = None
    with pytest.raises(Exception, match="no matching resource"):
        DatasetModelBase.model_validate(ds_dict)

    # taxa=None should always pass regardless of resources (clear keywords too to isolate)
    ds_dict["taxa"] = None
    ds_dict["keywords"] = None
    DatasetModelBase.model_validate(ds_dict)  # no error

    # OntologyClass taxa with a matching resource — should pass (covers if missing: False branch)
    ds_dict["taxa"] = [{"id": "NCBITaxon:9606", "label": "Homo sapiens"}]
    ds_dict["resources"] = [
        {
            "id": "ncbitaxon",
            "version": "2024-01-01",
            "namespace_prefix": "NCBITaxon",
            "iri_prefix": "http://purl.obolibrary.org/obo/NCBITaxon_",
            "url": "http://purl.obolibrary.org/obo/ncbitaxon.owl",
            "name": "NCBI Taxonomy",
        }
    ]
    DatasetModelBase.model_validate(ds_dict)  # no error


def test_person_roles_optional():
    """Person can be created without roles."""
    p = Person(type="person", name="Jane Doe")
    assert p.roles == []


def test_person_with_roles():
    """Person accepts Author and Corresponding Author roles."""
    p = Person(type="person", name="Jane Doe", roles=["Author"])
    assert p.roles == ["Author"]

    p2 = Person(type="person", name="Jane Doe", roles=["Corresponding Author"])
    assert p2.roles == ["Corresponding Author"]


def test_interest_holder_person_requires_roles(dataset_minimal):
    """DatasetModelBase rejects Person interest_holders with no roles."""
    ds_dict = dataset_minimal.model_dump()
    del ds_dict["identifier"]
    ds_dict["interest_holders"] = [{"type": "person", "name": "No Role Person", "roles": []}]

    with pytest.raises(ValidationError, match="at least one role"):
        DatasetModelBase.model_validate(ds_dict)


def test_interest_holder_organization_no_role_enforcement(dataset_minimal):
    """Organization interest holders are not subject to the person-roles validator; None interest_holders also pass."""
    ds_dict = dataset_minimal.model_dump()
    del ds_dict["identifier"]
    ds_dict["interest_holders"] = [{"type": "organization", "name": "Some Org", "roles": ["Institution"]}]
    DatasetModelBase.model_validate(ds_dict)  # no error

    ds_dict["interest_holders"] = None
    DatasetModelBase.model_validate(ds_dict)  # no error — skips the roles check entirely


def test_legacy_stakeholders_alias(dataset_minimal):
    """The legacy 'stakeholders' key is accepted as an alias for 'interest_holders'."""
    ds_dict = dataset_minimal.model_dump()
    del ds_dict["identifier"]
    ds_dict.pop("interest_holders", None)
    ds_dict["stakeholders"] = [{"type": "person", "name": "Legacy Person", "roles": ["Partner"]}]

    ds = DatasetModelBase.model_validate(ds_dict)
    assert ds.interest_holders is not None
    assert len(ds.interest_holders) == 1
    assert ds.interest_holders[0].name == "Legacy Person"

    # The legacy alias is still subject to the roles validator
    ds_dict["stakeholders"] = [{"type": "person", "name": "No Role Person", "roles": []}]
    with pytest.raises(ValidationError, match="at least one role"):
        DatasetModelBase.model_validate(ds_dict)


def test_publication_author_without_roles():
    """Publication authors may be Person instances with no roles."""
    pub = Publication(
        title="A Study",
        url="https://example.com/pub",
        publication_type="Journal Article",
        authors=[{"type": "person", "name": "Jane Doe", "roles": []}],
    )
    assert isinstance(pub.authors[0], Person)
    assert pub.authors[0].roles == []


def test_publication_duplicates(dataset_full):
    """Dataset publications cannot have duplicate URLs (ensures a natural key for front-ends)."""
    ds_dict = dataset_full.model_dump()
    ds_dict["publications"].append(ds_dict["publications"][0])

    with pytest.raises(ValidationError, match="publication URLs must be unique"):
        DatasetModelBase.model_validate(ds_dict)


def test_funding_source_funder_empty_string_invalid():
    """FundingSource rejects an empty string funder."""
    with pytest.raises(ValidationError):
        FundingSource(funder="")


def test_funding_source_funder_person_without_roles():
    """FundingSource accepts a Person funder with no roles."""
    fs = FundingSource(funder={"type": "person", "name": "Jane Doe", "roles": []})
    assert isinstance(fs.funder, Person)
    assert fs.funder.roles == []


def test_funding_source_all_null_invalid():
    """FundingSource rejects a completely empty initialization."""
    with pytest.raises(ValidationError):
        FundingSource(funder=None, grant_numbers=None)


def test_study_status_context_case_insensitive(dataset_minimal):
    data = dataset_minimal.model_dump()
    data.update(study_status="ONGOING", study_context="research")
    ds = DatasetModel(**data)
    assert ds.study_status == "Ongoing"
    assert ds.study_context == "Research"

    data.update(study_status="EN COURS", study_context="RECHERCHE")
    ds = DatasetModel(**data)
    assert ds.study_status == "Ongoing"
    assert ds.study_context == "Research"
