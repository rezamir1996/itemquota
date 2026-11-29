# Evidence

Everything below was read back from Studio and from the chain, not copied from a screenshot.

    contract     0x9f8550de2E29E099AE10F7F755d4C89DB71A9163
    explorer     https://explorer-studio.genlayer.com/address/0x9f8550de2E29E099AE10F7F755d4C89DB71A9163
    owner        0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
    site_label   expenses

## Transactions, in the order they happened

| # | what | tx hash | outcome |
| --- | --- | --- | --- |
| 1 | deploy, `expenses` | `0xdc4f5075b391f069d88a6de5b7efc522e570374e0cfe0257f0f0ab274d5ebeba` | FINALIZED, contract `0x9f8550de2E29E099AE10F7F755d4C89DB71A9163` |
| 2 | `check c1`, two buckets with caps | `0x168280ecdc45923f4bd7ff6b215c4484e1b20c57432ca8e58408409d568306e8` | FINALIZED, `WITHIN` |
| 3 | `check c2`, one bucket, tighter cap | `0x0bdc79c241f8419e425e950cb4a018973ebd9466949a8c2617da4ec70c9751d0` | FINALIZED, `OVER` |

Three transactions is the whole lifecycle: no setup call, because the buckets and their caps
arrive with the check.

## State read back from 0x9f8550de2E29E099AE10F7F755d4C89DB71A9163

    config()      'expenses|2 cases'
    site_name()   'expenses'
    case_count()  2

| view | `c1` | `c2` |
| --- | --- | --- |
| `verdict_of` | `WITHIN` | `OVER` |
| `is_within` | `True` | `False` |
| `caps_of` | `meal=2\|travel=3` | `attach=2` |
| `totals_of` | `meal=2\|travel=3` | `attach=4` |
| `over_of` | `` | `attach` |
| `at_cap_of` | `meal,travel` | `` |
| `shared_of` | `` | `` |
| `counts_of` | `2,2` | `1,1` |

    items_of("c1", "travel")  -> s2:2+s3:1
    items_of("c1", "meal")    -> s4:1+s5:1
    items_of("c2", "attach")  -> s2:1+s3:1+s4:1+s5:1

`is_within("never-registered")` returns `False`, `verdict_of` returns `""`, `count_of`
returns `0` and `items_of` returns `""`, so a consumer that asks about a case the contract
does not hold gets a refusal, not a pass.

## The two documents

`c1`, an expense claim, asked for two buckets:

    Expense claim for the Berlin trip. Taxi 40 and train 15 on the Monday.
    Hotel 120 for the two nights. Meal 22 on the first day. Meal 18 on the last day.

    travel  3 items on sentences s2 and s3, cap 3  ->  exactly at the limit
    meal    2 items on sentences s4 and s5, cap 2  ->  exactly at the limit

`WITHIN`, and `at_cap_of` names both, because a third meal would have made it `OVER`. The
second sentence is why the contract counts items and not sentences: "Taxi 40 and train 15"
is one sentence and two travel items.

`c2`, a grant submission, asked for one bucket with a cap of 2:

    Grant submission for the river project. The submission includes the budget appendix.
    The submission includes the timeline appendix. The submission includes the letters of
    support. The cover note is attached separately.

The reading found four attachments, on sentences s2, s3, s4 and s5, against a cap of two:
`OVER` with `over_of` naming `attach`. The reading counted the separately attached cover note
as an attachment as well; whether a reader agrees with that is exactly the judgement the
contract makes visible instead of leaving it in someone's head.

## The audit path for one total

    unit_count_of("c1")  -> 5
    unit_text("c1", 2)   -> "taxi 40 and train 15 on the monday"
    unit_text("c1", 3)   -> "hotel 120 for the two nights"
    unit_text("c1", 4)   -> "meal 22 on the first day"
    unit_text("c1", 5)   -> "meal 18 on the last day"

Every total can be walked back to the sentences behind it: `travel = 3` is `s2:2` plus
`s3:1`, and both sentences are readable on chain.

## Source integrity

The code in transaction 1 was decoded from the deploy payload: 23561 bytes with `\r\n` line
endings, equal to `contracts/item_quota.py` on `main` (22964 bytes) after normalising line
endings and dropping the final newline that Studio removes. It contains `def is_within`, so
the fail-closed consumer surface is what is actually running.

Gates before that deploy: 48 direct-mode tests passed, `genvm-lint check` clean, 18 methods
(17 view, 1 write), `genvm-lint typecheck` clean, ASCII only, 0 non-ASCII bytes in contract
and tests.
