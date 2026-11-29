"""Direct-mode tests for ItemQuota. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*THE BUCKETS \(closed list.*"

# s1 heading / s2 two travel items / s3 one travel item / s4 meal / s5 meal
CLAIM = (
    "Expense claim for the Berlin trip. Taxi 40 and train 15 on the Monday. "
    "Hotel 120 for the two nights. Meal 22 on the first day. Meal 18 on the last day."
)

CAPS = "meal:meal receipt=2,travel:travel expense=3"


def _run(direct_deploy, label="expenses"):
    return direct_deploy("contracts/item_quota.py", label)


def _i(code, sentence, count=None):
    if count is None:
        return '{"code": "' + code + '", "sentence": ' + str(sentence) + "}"
    return (
        '{"code": "'
        + code
        + '", "sentence": '
        + str(sentence)
        + ', "count": '
        + str(count)
        + "}"
    )


def _items(*rows):
    return '{"items": [' + ", ".join(rows) + "]}"


# ------------------------------------------------------------------ the counting
def test_a_trip_inside_both_limits_is_within(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(
        PROMPT, _items(_i("travel", 2, 2), _i("travel", 3, 1), _i("meal", 4), _i("meal", 5))
    )

    assert quota.check("t1", CAPS, CLAIM) == "WITHIN"
    assert quota.count_of("t1", "travel") == 3
    assert quota.count_of("t1", "meal") == 2
    assert quota.at_cap_of("t1") == "meal,travel"
    assert quota.over_of("t1") == ""
    assert quota.counts_of("t1") == "2,2"
    assert quota.is_within("t1") is True


def test_one_sentence_can_report_several_items(direct_vm, direct_deploy):
    """A taxi and a train in one sentence are two items, not one."""
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("travel", 2, 2)))

    assert quota.check("t2", "travel:travel expense=1", CLAIM) == "OVER"
    assert quota.count_of("t2", "travel") == 2
    assert quota.items_of("t2", "travel") == "s2:2"
    assert quota.over_of("t2") == "travel"
    assert quota.is_within("t2") is False


def test_one_item_too_many_is_over(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4), _i("meal", 5), _i("meal", 4)))

    assert quota.check("t3", "meal:meal receipt=1", CLAIM) == "OVER"
    assert quota.count_of("t3", "meal") == 2
    assert quota.totals_of("t3") == "meal=2"


def test_two_buckets_over_are_both_named(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(
        PROMPT, _items(_i("travel", 2, 2), _i("travel", 3), _i("meal", 4), _i("meal", 5))
    )

    assert quota.check("t4", "meal:meal receipt=1,travel:travel expense=2", CLAIM) == "OVER"
    assert quota.over_of("t4") == "meal,travel"
    assert quota.totals_of("t4") == "meal=2|travel=3"


def test_exactly_at_the_limit_is_within_and_named(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("travel", 3, 3)))

    assert quota.check("t5", "travel:travel expense=3", CLAIM) == "WITHIN"
    assert quota.at_cap_of("t5") == "travel"
    assert quota.count_of("t5", "travel") == 3


def test_the_same_sentence_named_twice_counts_once(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4, 2), _i("meal", 4, 2)))

    assert quota.check("t6", "meal:meal receipt=2", CLAIM) == "WITHIN"
    assert quota.count_of("t6", "meal") == 2
    assert quota.items_of("t6", "meal") == "s4:2"


def test_a_bucket_outside_the_list_is_ignored(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("lodging", 3, 4), _i("meal", 4)))

    assert quota.check("t7", "meal:meal receipt=2", CLAIM) == "WITHIN"
    assert quota.count_of("t7", "lodging") == 0
    assert quota.caps_of("t7") == "meal=2"


def test_a_missing_count_is_one_item(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4), _i("meal", 5)))

    assert quota.check("t8", "meal:meal receipt=2", CLAIM) == "WITHIN"
    assert quota.count_of("t8", "meal") == 2


def test_a_sentence_claimed_by_two_buckets_is_reported(direct_vm, direct_deploy):
    """Double counting is allowed only if it is visible."""
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 2), _i("travel", 2)))

    assert quota.check("t9", CAPS, CLAIM) == "WITHIN"
    assert quota.shared_of("t9") == "s2"
    assert quota.count_of("t9", "meal") == 1
    assert quota.count_of("t9", "travel") == 1


def test_one_empty_bucket_does_not_spoil_the_other(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))

    assert quota.check("t10", CAPS, CLAIM) == "WITHIN"
    assert quota.count_of("t10", "meal") == 1
    assert quota.count_of("t10", "travel") == 0
    assert quota.counts_of("t10") == "1,2"


# ------------------------------------------------------------------ the silence
def test_a_document_with_no_items_is_nothing_not_within(direct_vm, direct_deploy):
    """A claim that reports nothing has not been checked; it must not read as compliant."""
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items())

    assert quota.check("n1", CAPS, CLAIM) == "NOTHING"
    assert quota.totals_of("n1") == "meal=0|travel=0"
    assert quota.counts_of("n1") == "0,2"
    assert quota.over_of("n1") == ""
    assert quota.is_within("n1") is False


# ---------------------------------------------------------------- unusable reads
def test_prose_instead_of_items_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The claim looks fine to me, two meals and three trips.")

    assert quota.check("u1", CAPS, CLAIM) == "UNUSABLE"
    assert quota.is_within("u1") is False
    assert quota.counts_of("u1") == "0,2"
    assert quota.totals_of("u1") == "meal=0|travel=0"


def test_a_payload_without_items_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"counts": {"meal": 2}}')

    assert quota.check("u2", CAPS, CLAIM) == "UNUSABLE"


def test_a_row_that_is_not_an_object_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"items": ["meal"]}')

    assert quota.check("u3", CAPS, CLAIM) == "UNUSABLE"


def test_a_code_that_is_not_a_string_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"items": [{"code": 3, "sentence": 4}]}')

    assert quota.check("u4", CAPS, CLAIM) == "UNUSABLE"


def test_a_count_that_is_not_a_number_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"items": [{"code": "meal", "sentence": 4, "count": "2"}]}')

    assert quota.check("u5", CAPS, CLAIM) == "UNUSABLE"


def test_a_count_of_zero_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4, 0)))

    assert quota.check("u6", CAPS, CLAIM) == "UNUSABLE"


def test_an_absurd_count_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4, 40)))

    assert quota.check("u7", CAPS, CLAIM) == "UNUSABLE"


def test_a_sentence_outside_the_document_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 99)))

    assert quota.check("u8", CAPS, CLAIM) == "UNUSABLE"


def test_a_sentence_number_of_zero_is_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 0)))

    assert quota.check("u9", CAPS, CLAIM) == "UNUSABLE"


# -------------------------------------------------------------------- validator
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("travel", 2, 2), _i("meal", 4)))
    quota.check("v1", CAPS, CLAIM)

    assert direct_vm.run_validator() is True


def test_validator_rejects_a_sentence_the_leader_invented(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))
    quota.check("v2", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_result={"signal": "OK:meal=s4:1+5:1"}) is False


def test_validator_rejects_a_count_the_leader_inflated(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4, 1)))
    quota.check("v3", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_result={"signal": "OK:meal=s4:9"}) is False


def test_validator_rejects_a_bucket_outside_the_list(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))
    quota.check("v4", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_result={"signal": "OK:lodging=s3:1"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))
    quota.check("v5", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_broken_reading_reported_as_good(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "Two meals and one taxi, all within the policy.")
    quota.check("v6", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_result={"signal": "OK:meal=s4:1"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))
    quota.check("v7", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_result={"items": "meal=s4:1"}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))
    quota.check("v8", CAPS, CLAIM)

    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    assert quota.is_within("never-seen") is False
    assert quota.verdict_of("never-seen") == ""
    assert quota.count_of("never-seen", "meal") == 0
    assert quota.items_of("never-seen", "meal") == ""


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("meal", 4)))
    quota.check("x1", CAPS, CLAIM)
    with direct_vm.expect_revert("CASE_EXISTS"):
        quota.check("x1", CAPS, CLAIM)


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        quota.check("bad id", CAPS, CLAIM)


def test_a_short_document_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        quota.check("x2", CAPS, "too short")


def test_an_empty_bucket_list_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("NO_CAPS"):
        quota.check("x3", "", CLAIM)


def test_a_duplicate_bucket_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("CAP_DUP"):
        quota.check("x4", "meal=1,meal=2", CLAIM)


def test_a_cap_without_a_number_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CAP"):
        quota.check("x5", "meal", CLAIM)


def test_a_cap_of_zero_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CAP"):
        quota.check("x6", "meal=0", CLAIM)


def test_a_cap_above_the_ceiling_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CAP"):
        quota.check("x7", "meal=100", CLAIM)


def test_a_cap_that_is_not_digits_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CAP"):
        quota.check("x8", "meal=two", CLAIM)


def test_too_many_buckets_are_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    entries = []
    for index in range(7):
        entries.append("kind" + str(index) + "=2")
    with direct_vm.expect_revert("TOO_MANY_CAPS"):
        quota.check("x9", ",".join(entries), CLAIM)


def test_a_one_letter_bucket_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CODE"):
        quota.check("x10", "m=1", CLAIM)


def test_a_label_too_short_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_LABEL"):
        quota.check("x11", "meal:a=1", CLAIM)


def test_a_label_carrying_an_equals_sign_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_LABEL"):
        quota.check("x12", "meal:me=al=1", CLAIM)


def test_a_bare_code_is_its_own_label(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("travel", 2)))

    assert quota.check("x13", "travel=2", CLAIM) == "WITHIN"
    assert quota.caps_of("x13") == "travel=2"
    assert quota.count_of("x13", "travel") == 1


def test_a_document_with_too_many_sentences_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    pieces = []
    for index in range(61):
        pieces.append("Item " + str(index) + " was noted in the review.")
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        quota.check("x14", CAPS, " ".join(pieces))


def test_a_document_with_no_words_is_refused(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    with direct_vm.expect_revert("NO_UNITS"):
        quota.check("x15", CAPS, "." * 24)


# ----------------------------------------------------------------------- views
def test_the_views_describe_the_deployment(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    assert quota.site_name() == "expenses"
    assert quota.case_count() == 0
    assert quota.config() == "expenses|0 cases"


def test_the_sentences_are_readable_after_the_check(direct_vm, direct_deploy):
    quota = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _items(_i("travel", 2, 2), _i("meal", 4)))
    quota.check("y1", CAPS, CLAIM)

    assert quota.unit_count_of("y1") == 5
    assert quota.unit_text("y1", 2) == "taxi 40 and train 15 on the monday"
    assert quota.unit_text("y1", 5) == "meal 18 on the last day"
    assert quota.unit_text("y1", 6) == ""
    assert quota.case_count() == 1
    assert quota.config() == "expenses|1 cases"


def test_a_short_site_label_is_refused(direct_vm, direct_deploy):
    with pytest.raises(Exception, match="BAD_SITE_LABEL"):
        direct_deploy("contracts/item_quota.py", "ab")
