# 5. Evaluation

Owner: R4. This is the draft of the report's Evaluation chapter, written to
be merged into the final document by R6. It covers the two experiments the
plan requires (E1 index benefit, E2 concurrent rating) and the transaction
boundary that makes E2's correct variant possible.

> **Status:** the numbers below come from the **real imported dataset**
> (`scripts/import_data.py`, Book-Crossing) against the **R1 hand-in schema**
> (`db/schema.sql`, `INT` keys, `title VARCHAR(255)`), not from synthetic
> data. E1 is measured at both scales; the L numbers are the ones to quote,
> because that is where an index effect exists at all.
>
> Figure and table numbers are local to this chapter. R6 renumbers them
> continuously across the whole report.

---

## 5.1 Setup

| Item | Value |
|---|---|
| Database | MySQL 8.4.9, InnoDB, `utf8mb4_0900_ai_ci` |
| Server memory | `innodb_buffer_pool_size` = 128 MB (the default of this instance) |
| Schema | the nine tables in `db/schema.sql`, five indexes from `db/indexes.sql` |
| Client | Python 3.13, PyMySQL, parameterised SQL, one connection per writer |
| Data (S) | 5,000 books, 1,000 readers, 12,834 reviews, 50,000 shelf rows |
| Data (L) | 271,061 books, 92,107 readers, 383,852 reviews, 1,031,174 shelf rows |
| Timing | 3 warm-up runs discarded, 20 timed runs kept per variant |
| Reported statistic | mean latency in ms, with standard deviation and median in `scripts/out/e1_summary_<label>.csv` |

Build and measure, in this order:

```bash
# 1. database, exactly as the repository defines it
mysql -u root -p < db/00_reset.sql
mysql -u root -p < db/schema.sql
mysql -u root -p < db/indexes.sql
mysql -u root -p < db/views.sql
mysql -u root -p < db/data_insert.sql   # demo rows the constraint test asserts on
python scripts/test_constraints.py      # 7/7

# 2. data
python scripts/import_data.py --scale S      # demo / S rows of Table 2
python scripts/import_data.py --scale L      # E1 numbers of Table 1

# 3. experiments
python scripts/bench_index.py --runs 20 --label L
python scripts/bench_index.py --runs 20 --label S
python scripts/bench_concurrency.py --users 20 --rounds 3 --label S
```

Raw output goes to `scripts/out/`, which is not committed. Every file name
carries the scale, because the S and L runs would otherwise overwrite each
other.

**Noise rule.** The same configuration re-measured three times moved by up to
30 % on this machine (128 MB buffer pool, cold pages). Every difference
smaller than twice the larger standard deviation is therefore reported as
*no significant change*, not as a speed-up.

---

## 5.2 E1 - what the indexes actually buy

### Method

Each query runs twice on the same data with the same parameters: once with
the index E1 is measuring dropped, once with it in place. Parameters are not
hard-coded - the script picks the most common publish year, the book with the
most reviews, and the busiest reader/status pair, so the measured statement
always returns rows instead of short-circuiting on an empty result.

The three statements are the application's own access paths, i.e. what
`GET /api/books?year=`, `GET /api/books/{id}/reviews` and `GET /api/me/shelf`
execute. `db/queries.sql` holds the same queries in their demo form with
literal parameters; the benchmark binds parameters instead, because a literal
`WHERE title LIKE '%Python%'` cannot use an index at all (leading wildcard)
and would measure nothing about `idx_books_title`.

The script also records **whether the optimizer chose the index under test**
(`index_used` in the CSV). That column matters more than the timing: if both
variants run the same plan, any latency difference is noise and no index
claim can be made from it.

One measurement is not available in the form the plan originally described.
`reviews.book_id` carries a foreign key, and InnoDB refuses to leave a foreign
key without a supporting index (error 1553). `idx_reviews_book` is that
supporting index, so "reviews with no index on `book_id`" is not a state this
schema can reach. For Q4 the baseline is therefore the floor InnoDB forces: a
single-column index on `book_id`, which still has to sort by `created_at`.
That makes Q4 the sharper measurement, because it isolates the contribution of
the *second* index column.

`ANALYZE TABLE` runs before every variant. Without it, a table loaded by a
bulk import still has statistics saying "1 row", and the optimizer produces
plans that are meaningless to compare.

### Results

**Table 1. E1 at L - 271,061 books / 383,852 reviews** (`--runs 20 --label L`)

| Query | Variant | Mean (ms) | SD | Median (ms) | EXPLAIN type | Rows examined | Key used | Extra |
|---|---|---|---|---|---|---|---|---|
| Q1 | no index | 57.027 | 4.930 | 55.737 | `ALL` | 268,425 | — | `Using filesort` |
| Q1 | indexed | 0.444 | 0.090 | 0.425 | `ref` | 32,682 | `idx_books_year_rating` | `Backward index scan` |
| Q4 | no index (FK floor) | 1.630 | 0.162 | 1.596 | `ref` | 707 | `tmp_e1_reviews_book` | `Using filesort` |
| Q4 | indexed | 0.479 | 0.105 | 0.456 | `ref` | 707 | `idx_reviews_book` | `Backward index scan` |
| Q5 | no index | 7.037 | 0.673 | 6.887 | `ref` | 21,764 | `PRIMARY` | `Using filesort` |
| Q5 | indexed | 6.984 | 0.541 | 6.883 | `ref` | 21,764 | `PRIMARY` | `Using filesort` |

| Query | Speed-up | Verdict |
|---|---|---|
| Q1 | 128.4x | index used, sort removed |
| Q4 | 3.4x | index used, sort removed |
| Q5 | 1.01x | **index not used by the optimizer** |

**Table 2. E1 at S - 5,000 books / 12,834 reviews** (`--runs 20 --label S`)

| Query | No index (ms) | Indexed (ms) | Speed-up | Verdict |
|---|---|---|---|---|
| Q1 | 1.659 | 0.428 | 3.9x | index used, sort removed |
| Q4 | 0.499 | 0.431 | 1.16x | no significant change (+-0.13 ms) |
| Q5 | 0.767 | 0.812 | 0.95x | index not used by the optimizer |

**Figure 1. E1 - mean latency per query, with and without the index.**
Generated by `scripts/bench_index.py` as `scripts/out/fig-e1-index-<label>.png`
(`fig-e1-index-L.png` is the one to use in the report).

### What the numbers say

**Q1 - the index is worth two orders of magnitude at L, and the plan changes
shape.** Without it MySQL scans 268,425 of the 271,061 rows and sorts them:
`type = ALL` with `Using filesort`. With `idx_books_year_rating
(publish_year, avg_rating)` it reads the 32,682 rows of the selected year and
walks them backwards in rating order, so the sort disappears entirely. Both
columns are doing work: `publish_year` supplies the filter, `avg_rating`
supplies the order. An index on `publish_year` alone would still need
`filesort`.

**Q4 - 3.4x, and the second column is the whole story.** Both variants examine
the same 707 rows, so the gain comes purely from ordering: the baseline sorts
by `created_at`, the composite index already stores rows in that order for a
given `book_id`, and the plan becomes `Backward index scan`. Because the row
count is identical on both sides, nothing but the sort can explain the
difference - this is the cleanest measurement in the set.

**Q5 - no effect, and the reason is visible in the plan.** The
`idx_rr_user_status (user_id, status)` index is **never chosen**. In both
variants MySQL looks the reader up through `PRIMARY (user_id)`, filters
`status`, sorts by `updated_at` and keeps 20. The 1.01x gap at L (and the
0.95x at S) is measurement noise, and the script prints `index not used by
the optimizer` instead of a ratio. An earlier draft reported "the index made
it 50 % slower" from a single S-scale run - that conclusion was wrong, and it
was only caught by comparing `EXPLAIN ANALYZE` node by node.

Three things follow, and all three belong in the report:

1. An index only helps when the optimizer chooses it. Read `EXPLAIN`'s `key`
   **before** believing a stopwatch.
2. `ORDER BY updated_at` cannot be served by either index, so a sort survives
   in every plan for this query. A covering index
   `(user_id, status, updated_at)` is the change that would remove it - listed
   as optional work, not claimed as a result.
3. A reader's shelf is narrow (about 21k rows for the busiest reader in a 1M
   row table), so scanning it through the primary key is already cheap.

**Scale is part of the result.** Q1 improves 3.9x at S and 128.4x at L; Q4
improves 1.16x (inside noise) at S and 3.4x at L. The benefit grows with the
table, which is exactly what the plan predicted, and it is why the report
quotes the L numbers. The S row is not filler: it shows that at demo scale
the same index buys almost nothing, which is the honest answer to "why bother
indexing a 5,000-row table".

---

## 5.3 E2 - concurrent rating

### Method

The home page sorts by `books.avg_rating` and prints `review_count`, so the
two redundant columns must always agree with the `reviews` table. E2 makes
them disagree on purpose.

Twenty readers each post one review of the same book, released simultaneously
through a barrier so they collide. Half rate 5 stars, half rate 1 star, so the
correct answer is `review_count = 20` and `avg_rating = 3.00`. After every
round the stored counters are compared with `COUNT(*)` and `AVG(rating)`
computed directly from `reviews`.

Three write strategies are compared:

| Variant | Write path |
|---|---|
| **A** read-modify-write | `SELECT` the counters, compute the new average in Python, `UPDATE` them back. No lock, no recomputation. |
| **B** row lock | Same arithmetic, but the `SELECT` takes the book row with `FOR UPDATE`, so writers queue. |
| **C** recompute | One `UPDATE` derives both columns from `reviews` in a single statement. This is what `app/reviews.py` does. |

### Results

**Table 3. E2 at S - stored aggregate versus the truth, 20 concurrent writers, 3 rounds**
(`--users 20 --rounds 3 --label S`)

| Round | Variant | Stored count | True count | Stored avg | True avg | Verdict |
|---|---|---|---|---|---|---|
| 1 | A read-modify-write | 1 | 20 | 5.00 | 3.00 | wrong |
| 1 | B row lock | 20 | 20 | 3.00 | 3.00 | correct |
| 1 | C recompute | 20 | 20 | 3.00 | 3.00 | correct |
| 2 | A read-modify-write | 1 | 20 | 1.00 | 3.00 | wrong |
| 2 | B row lock | 20 | 20 | 3.00 | 3.00 | correct |
| 2 | C recompute | 20 | 20 | 3.00 | 3.00 | correct |
| 3 | A read-modify-write | 1 | 20 | 5.00 | 3.00 | wrong |
| 3 | B row lock | 20 | 20 | 3.00 | 3.00 | correct |
| 3 | C recompute | 20 | 20 | 3.00 | 3.00 | correct |

**Table 4. E2 - mean error per strategy over the three rounds**

| Variant | Mean count error | Mean rating error | Rounds wrong | Elapsed (ms, mean) |
|---|---|---|---|---|
| A read-modify-write | 19.00 | 2.000 | 3 / 3 | 629 |
| B row lock | 0.00 | 0.000 | 0 / 3 | 635 |
| C recompute | 0.00 | 0.000 | 0 / 3 | 618 |

Elapsed time is wall-clock for the whole round of 20 writers. The three
variants are within 5 % of each other, which is the honest reading: **at 20
writers the correct strategies cost nothing measurable.** E2 is a correctness
experiment, not a throughput one.

### What the numbers say

**A loses 19 of 20 writes, in every round.** Every writer reads the same
`review_count`, adds one, and writes it back, so 19 increments are overwritten
by a peer that read the same starting value. The stored average is not merely
slightly off - it ends at 5.00 or 1.00, the value of whichever single write
happened to land last. This is the classic lost update, and it is visible in
the database rather than inferred.

**B is correct on S and drifts 0.01 on L.** Serialising the writers makes
every increment land, so the count is right everywhere. The average is a
different matter: B carries it forward as a two-decimal number, so each writer
rounds a value the previous writer already rounded. At L, round 1 finished at
3.01 against a true 3.00, and rounds 2-3 at 3.00; at S all three rounds were
exact. The effect is order-dependent, which is exactly why it is easy to miss
and worth stating as a design risk with one measured instance rather than a
guaranteed failure.

**C is exact by construction.** The aggregate is derived from the source table
inside the statement that writes it, so there is no value carried forward that
a peer could overwrite and no intermediate rounding - it rounds once, at the
end. The result equals `COUNT(*)` and `AVG(rating)` because of how it is
computed, not because the timing happened to be lucky.

### A deadlock this experiment uncovered

The first version of variant C inserted the review and then updated `books`,
with no lock taken up front. Two writers did this at once and both failed.
Inserting a child row makes InnoDB take a **shared** lock on the parent
`books` row to check the foreign key; each writer then asked for an
**exclusive** lock on the row it was already holding shared, and the two
upgrade requests deadlocked. 17 to 19 of the 20 writers aborted per round.

The fix is the one now in `app/reviews.py`: take the exclusive lock on the
book row **first** (`SELECT ... FROM books WHERE book_id = %s FOR UPDATE`), in
one consistent order, so the shared-then-exclusive upgrade never happens. This
is worth a paragraph in the report because it is a real concurrency defect
found by an experiment, not a hypothetical.

### Transaction boundary

The review endpoints write two tables, so every write path runs inside one
transaction (`write_transaction()` in `reviews.py`): either the review row and
the book aggregate both commit, or neither does. `PUT` and `DELETE` take the
same lock order as `POST` - book row first, review row second - so the three
endpoints cannot deadlock against each other, and they cannot deadlock against
`PUT /books/{id}/reading-status` either, which locks the same book row.

---

## 5.4 Threats to validity

| Threat | Effect | Mitigation |
|---|---|---|
| 128 MB buffer pool | a 271k-row scan is I/O bound, so Q1's absolute number moves between runs | 20 runs per variant, standard deviation reported, and any difference inside 2 SD is called "no change" |
| Layout order | "no index" always runs before "indexed" | the second run starts with a warmer cache, which biases **against** the improvement, not for it |
| Block design, not interleaved | slow drift (page flushing after the DDL) could favour one block | the Q5 verdict is taken from the plan (`index not used`), not from the clock; for Q1/Q4 the effect is far larger than the observed drift |
| EXPLAIN row counts are estimates | planner choices can look arbitrary | `ANALYZE TABLE` before every variant, plus `EXPLAIN ANALYZE` by hand for Q5 |
| Twenty writers is not a load test | E2 shows correctness, not throughput | stated as correctness evidence; no throughput claim is made |
| E2 fixture book is new | no interaction with the imported 383k rows | deliberate: the probe book must start at count 0 for the arithmetic to be checkable |
| One imported title exceeds `VARCHAR(255)` | the import truncates it (1 row at both scales) and counts it as `title_truncated` | schema left as R1 handed it over; the loss is 1 book title prefix of 1 character, reported rather than hidden |
