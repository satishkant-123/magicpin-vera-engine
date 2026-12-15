from __future__ import annotations

import copy
from bot import compose
from tests.conftest import load_category, load_customer, load_merchant, load_trigger


def _reverse_dict_keys(obj):
    if isinstance(obj, dict):
        return {k: _reverse_dict_keys(obj[k]) for k in reversed(list(obj.keys()))}
    if isinstance(obj, list):
        return [_reverse_dict_keys(x) for x in obj]
    return obj


def test_compose_determinism_and_no_input_mutation():
    cat = load_category("dentists")
    merch = load_merchant("m_001_drmeera_dentist_delhi")
    trg = load_trigger("trg_003_recall_due_priya")
    cust = load_customer("c_001_priya_for_m001")

    cat_orig = copy.deepcopy(cat)
    merch_orig = copy.deepcopy(merch)
    trg_orig = copy.deepcopy(trg)
    cust_orig = copy.deepcopy(cust)

    out1 = compose(cat, merch, trg, cust)
    out2 = compose(cat, merch, trg, cust)
    assert out1 == out2

    # Inputs untouched
    assert cat == cat_orig
    assert merch == merch_orig
    assert trg == trg_orig
    assert cust == cust_orig

    # Reordered dictionary keys produce identical output
    out_rev = compose(
        _reverse_dict_keys(cat),
        _reverse_dict_keys(merch),
        _reverse_dict_keys(trg),
        _reverse_dict_keys(cust),
    )
    assert out_rev == out1
