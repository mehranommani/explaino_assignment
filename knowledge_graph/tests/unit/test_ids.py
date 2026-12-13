from kg.graph.ids import entity_id, fact_id, normalise_value, scope_key, slug

SUBJ = entity_id("step", "Tour plan freeze")


def test_entity_id_is_readable_and_stable():
    assert SUBJ == "ent:step:tour-plan-freeze"
    assert entity_id("location", "Köhlbrandbrücke") == "ent:location:koehlbrandbruecke"
    assert slug("  Head of  Logistics ") == "head-of-logistics"


def test_time_notations_normalise_to_one_value():  # T-ING-19
    assert normalise_value("17:30", "time") == normalise_value("17.30", "time") == "17:30"
    assert normalise_value("9:05 Uhr", "time") == "09:05"
    assert normalise_value("15.00 – 16.45", "time_range") == normalise_value("15:00-16:45") == "15:00-16:45"


def test_decimal_numbers_are_not_read_as_times():
    assert normalise_value("3.50", "number") == "3.50"
    assert normalise_value("3.50") == "3.50"
    assert normalise_value("25:99", "time") == "25:99"


def test_same_inputs_same_fact_id_independent_of_spelling():  # T-ING-19
    scope = scope_key(None)
    a = fact_id(SUBJ, "freeze time", scope, "17:30", "rule", "time")
    assert a == fact_id(SUBJ, "  Freeze  Time", scope, "17.30", "rule", "time")
    assert a.startswith("fact:")


def test_scope_value_kind_or_subject_change_the_id():
    base = ("freeze time", scope_key(None), "17:30", "rule")
    ids = {
        fact_id(SUBJ, *base),
        fact_id(SUBJ, "freeze time", scope_key("ent:location:hamburg"), "17:30", "rule"),
        fact_id(SUBJ, "freeze time", scope_key(None, ["ent:order_type:port"]), "17:30", "rule"),
        fact_id(SUBJ, "freeze time", scope_key(None), "17:00", "rule"),
        fact_id(SUBJ, "freeze time", scope_key(None), "17:30", "practice"),
        fact_id("ent:step:other", *base),
    }
    assert len(ids) == 6


def test_scope_key_ignores_condition_order_and_duplicates():
    assert scope_key("L", ["b", "a", "a"]) == scope_key("L", ["a", "b"]) == "L|a|b"
    assert scope_key(None) == "company-wide"
