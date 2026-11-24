"""Person vs. Company Type Guard.

Enforces corporate domain ontology constraints before linking candidate facts:
- A PERSON cannot be the object of SUBSIDIARY_OF.
- A COMPANY cannot be PROMOTER_OF a PERSON.
"""

from app.models.entities import EntityType


def validate_relation_entity_types(
    subject_type: EntityType | str | None,
    relation_type: str | None,
    object_type: EntityType | str | None,
) -> tuple[bool, str | None]:
    """Validates domain compatibility between subject, relation, and object types.

    Returns:
        (is_valid, conflict_reason)
    """
    if not relation_type:
        return True, None

    subj_str = (
        subject_type.value if isinstance(subject_type, EntityType) else str(subject_type or "")
    )
    obj_str = object_type.value if isinstance(object_type, EntityType) else str(object_type or "")

    # Rule 1: A PERSON cannot be the object of SUBSIDIARY_OF
    if relation_type == "SUBSIDIARY_OF" and obj_str == EntityType.PERSON:
        return False, "TYPE_GUARD_CONFLICT: PERSON cannot be the object of SUBSIDIARY_OF"

    # Also: A PERSON cannot be a subsidiary of anything
    if relation_type == "SUBSIDIARY_OF" and subj_str == EntityType.PERSON:
        return False, "TYPE_GUARD_CONFLICT: PERSON cannot be the subject of SUBSIDIARY_OF"

    # Rule 2: A COMPANY cannot be PROMOTER_OF a PERSON
    if (
        relation_type == "PROMOTER_OF"
        and subj_str == EntityType.COMPANY
        and obj_str == EntityType.PERSON
    ):
        return False, "TYPE_GUARD_CONFLICT: COMPANY cannot be PROMOTER_OF a PERSON"

    return True, None
