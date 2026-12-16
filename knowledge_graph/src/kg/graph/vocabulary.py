"""The fixed words of the graph, defined once: node labels, link types, fact statuses and the
entity kinds the code treats specially. Everything else (roles, rule names, attributes) is data that comes from
the sources. Import these names; do not type the strings again."""

from enum import StrEnum


class Node(StrEnum):
    ENTITY = "Entity"
    FACT = "Fact"
    SOURCE = "Source"
    KIND_DECISION = "KindDecision"


class Rel(StrEnum):
    ABOUT = "ABOUT"
    APPLIES_AT = "APPLIES_AT"
    APPLIES_TO = "APPLIES_TO"
    BASED_ON = "BASED_ON"
    DEPENDS_ON = "DEPENDS_ON"
    STATED_IN = "STATED_IN"
    REPLACES = "REPLACES"
    EXCEPTION_TO = "EXCEPTION_TO"
    CONFLICTS_WITH = "CONFLICTS_WITH"
    DEVIATES_FROM = "DEVIATES_FROM"
    PART_OF = "PART_OF"
    OWNED_BY = "OWNED_BY"
    HAS_ROLE = "HAS_ROLE"
    MEMBER_OF = "MEMBER_OF"
    INSTANCE_OF = "INSTANCE_OF"  # a specific case of a general thing (an exception of "location exception")
    VISIBLE_TO = "VISIBLE_TO"


class FactStatus(StrEnum):
    VALID = "valid"
    SUPERSEDED = "superseded"
    DISPUTED = "disputed"
    PROPOSED = "proposed"
    ENDED = "ended"


class Kind(StrEnum):
    """Entity kinds known to the code. Others exist only after approval."""

    PERSON = "person"
    ROLE = "role"
    GROUP = "group"
    LOCATION = "location"
    PROCESS = "process"
    STEP = "step"
    DECISION_NOTE = "decision_note"
    CHANGE_REQUEST = "change_request"
    RULE_CLASS = "rule_class"
    CONDITION = "condition"
    THING = "thing"
