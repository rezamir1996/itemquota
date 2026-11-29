# ItemQuota

The limit is on items, not on pages. One question, asked about one document and a short
list of buckets, each bucket carrying its own limit:

        how many items of each kind does this document actually report, and is any kind
        over its limit?

    document  ->  contract numbers the sentences
              ->  model names the sentences of each kind, and how many items each holds
              ->  code adds them up and compares each total to the cap
              ->  WITHIN | OVER | NOTHING | UNUSABLE

## Why that matters

A cap written into a policy is enforced today by the person reading the claim, or not at all.
"At most three meals per trip." "No more than two attachments per submission." "Only two
line items of this kind per order." The counting is exactly where a self-interested reader
and an honest one disagree, and the count is never written down anywhere a contract can read
it. This contract writes it down, adds it up in code, and names what went over.

The buckets and the caps are call arguments, not stored configuration, so one deployment
polices a travel policy, a submission checklist and an order form without a setup
transaction: 3 transactions is the whole lifecycle of the live contract below.

## Live on Studio

    contract       0x9f8550de2E29E099AE10F7F755d4C89DB71A9163
    explorer       https://explorer-studio.genlayer.com/address/0x9f8550de2E29E099AE10F7F755d4C89DB71A9163
    deploy tx      0xdc4f5075b391f069d88a6de5b7efc522e570374e0cfe0257f0f0ab274d5ebeba
    owner          0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
    site_label     expenses

Two cases were checked, one inside the caps and one over:

| case | buckets and caps | verdict | totals | over | at cap | counts | is_within |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `c1` | `meal:meal receipt=2, travel:travel expense=3` | `WITHIN` | `meal=2\|travel=3` | `` | `meal,travel` | `2,2` | `true` |
| `c2` | `attach:attachment=2` | `OVER` | `attach=4` | `attach` | `` | `1,1` | `false` |

`is_within` also returns `false` for a case id that was never registered, and for a document
that reported nothing at all.

## What the reading looks like

`c1` is an expense claim whose second sentence reports two items, not one:

    Expense claim for the Berlin trip. Taxi 40 and train 15 on the Monday.
    Hotel 120 for the two nights. Meal 22 on the first day. Meal 18 on the last day.

    items_of("c1", "travel")  ->  s2:2+s3:1
    items_of("c1", "meal")    ->  s4:1+s5:1
    count_of("c1", "travel")  ->  3
    cap_of("c1", "travel")    ->  3
    at_cap_of("c1")           ->  meal,travel

Counting sentences would have said "two travel sentences"; counting items says three. The
model reports how many items a sentence holds, the contract adds the numbers up, and the
comparison to the cap happens in code.

## What is deterministic and what is not

The model answers one narrow question: *which numbered sentences report items of this kind,
and how many items does each of them report?* It never sees the words WITHIN, OVER or
NOTHING, never sees the caps, and never decides whether anything is over a limit. Everything
after that is contract code:

1. `_units` splits the document into numbered sentences, and a document the contract cannot
   number in full is refused rather than trimmed;
2. duplicate (bucket, sentence) pairs are folded, so naming one sentence twice cannot double
   a count;
3. the per-sentence counts are added into a per-bucket total;
4. each total is compared to that bucket's cap, and every bucket over it is named, sorted;
5. every bucket exactly at its cap is named too, because "exactly at the limit" is the state
   a reader most often gets wrong later;
6. any sentence claimed by more than one bucket is named in `shared_of`, so a document that
   is counted twice cannot hide it.

The compared value between validators is the string the contract printed itself,
`meal=s4:1+s5:1|travel=s2:2+s3:1`, sorted and canonical, never free text. A trailing period
or a reworded sentence cannot split a vote, because no sentence text is ever compared.

The honest limit: the per-sentence item count is a reading, not arithmetic the contract can
re-derive from the sentence. What is arithmetic in code is the total and the comparison. The
verdict, every total, every list and the boolean are computed after the agreed reading.

## The four verdicts

    WITHIN     at least one asked bucket has items, and no bucket is over its cap
    OVER       at least one bucket is over its cap; those buckets are named
    NOTHING    no asked bucket has a single item; the document reported nothing to count
    UNUSABLE   the reading could not be turned into sentence numbers at all

`NOTHING` is the designed neutral branch. A claim that lists no item of any asked kind has not
been checked, so it must not read as compliant: `is_within` is false and `counts_of` says
`0,n`. A reviewer can see at a glance whether a case passed because it was inside the limits
or because there was nothing there.

## Usage

    check(case_id, caps, text)

    caps  "meal:meal receipt=2,travel:travel expense=3,attach:attachment=1"
    text  "Expense claim for the Berlin trip. Taxi 40 and train 15 on the Monday. ..."

Views, all read-only: `config`, `site_name`, `case_count`, `verdict_of`, `is_within`,
`totals_of`, `caps_of`, `count_of`, `cap_of`, `over_of`, `at_cap_of`, `shared_of`,
`items_of`, `counts_of`, `unit_count_of`, `unit_text`, `text_of`.

`consumers read one boolean`: `is_within(case_id)`. A payout or reimbursement contract that
releases money on an expense claim reads that before it pays.

## Refusals

    BAD_SITE_LABEL     3-64 characters at deploy
    BAD_CASE_ID        letters, digits, dash, underscore, dot, 1-32 characters
    CASE_EXISTS        a case id is checked once and never overwritten
    BAD_TEXT           under 20 or over 4000 characters
    NO_UNITS           the text holds no words to split
    TOO_MANY_UNITS     more than 60 sentences
    NO_CAPS            the bucket list is empty
    TOO_MANY_CAPS      more than 6 buckets
    CAP_DUP            the same code twice in one call
    BAD_CAP            a cap that is not a whole number from 1 to 99
    BAD_CODE           a code that is not 2-16 letters, digits, dash, underscore or dot
    BAD_LABEL          a label that is not 3-60 characters, or is missing for a bare code

An item count the model reports must be a whole number from 1 to 9, and a sentence number
must exist in the document; anything else is a broken reading and the case is `UNUSABLE`
rather than quietly counted.

## Tests

48 direct-mode tests, no network: the GenVM runs in memory, the model is mocked.

    python3 -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python scripts/prepare_test_sdk.py
    .venv/bin/pytest tests/direct -q

## Licence

MIT. One contract per week, category 52.
