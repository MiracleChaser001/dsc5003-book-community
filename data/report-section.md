# Data Source and Cleaning

Report-ready text for the *Database Design* chapter. Drop it in as a subsection;
R6 assigns the section and table numbers.

---

## Data source

The project runs on the **Book-Crossing** dataset, collected by Cai-Nicolas
Ziegler through a four-week crawl of the BookCrossing.com community between
August and September 2004. It records real reading behaviour at a scale large
enough to make the indexing experiments meaningful, and its three tables map
almost one-to-one onto our schema.

**Table A — Dataset summary**

| Attribute | Value |
|---|---|
| Books | 271,379 |
| Users | 278,858 |
| Ratings | 1,149,780 (explicit 1–10 plus implicit 0) |
| Format | three CSV files, `;`-delimited, latin-1, quoted fields |
| Licence | research use only; no redistribution, no commercial use |
| Publication | Ziegler et al., WWW 2005 [2] |

The licence permits academic use but forbids redistribution, so the raw CSV
files are **not** part of the source repository. They are excluded by
`.gitignore` and fetched once by `scripts/fetch_data.py`, which downloads from a
public mirror and then verifies the copy against the expected row counts. The
repository therefore contains the code that reproduces the database, not the
data itself, which is what the licence allows.

**Table B — Files and completeness check**

| File | Bytes | Data rows |
|---|---|---|
| `BX-Books.csv` | 77,516,059 | 271,379 |
| `BX-Users.csv` | 12,005,298 | 278,858 |
| `BX-Book-Ratings.csv` | 29,532,495 | 1,149,780 |

The row count is the acceptance criterion. Truncated copies circulate widely —
one public mirror publishes `BX-Books.csv` with 7,632 records missing and a
five-field last line — so a download whose row count does not match is deleted
rather than imported.

## Why this dataset

Three candidates were compared before the schema was finalised:

**Table C — Candidate datasets**

| | Book-Crossing (adopted) | UCSD Goodreads | Synthetic |
|---|---|---|---|
| Volume | ~55 MB compressed | 11 GB; 1–3 GB per genre subset | any |
| Field fit with our nine tables | almost 1:1 | needs remapping of shelves | designed by us |
| Real review text | none | yes | none |
| Real rating distribution | yes | yes | no |
| Import cost | minutes | hours | none |
| Report value | real cleaning and profiling | real cleaning | none |

Book-Crossing was adopted because its fields match the schema directly
(`BX-Books` supplies title, author, year and publisher; `BX-Book-Ratings`
supplies the user–book interaction that becomes reviews and reading records),
its size keeps both the demo and the full-scale indexing experiment on a single
laptop, and its ratings are genuine behaviour, so `avg_rating` ordering and the
index measurements describe something real. The absence of review text is not a
loss: `reviews.content` is nullable by design and the text is written by users
through the application. A synthetic dataset was rejected because it would leave
the data-cleaning section of this report with nothing to describe.

## Cleaning rules

**Table D — Rules applied by `scripts/import_data.py`**

| # | Rule |
|---|---|
| 1 | Source, licence and access date recorded in `data/README.md` and in the references below |
| 2 | ISBN de-duplicated, one row per ISBN; the comparison key follows the column collation, so `000225669X` and `000225669x` are one book |
| 3 | Title entities decoded (`&amp;` → `&`); titles longer than `VARCHAR(255)` truncated and counted |
| 4 | Publication year that is non-numeric, outside 1450–2100, or later than the current year becomes `NULL`, and each case is counted separately |
| 5 | Rating 1–10 mapped to 1–5 stars with `ROUND(r/2)`; rating 0 means an interaction without a score and becomes a reading record marked `read`, never a review |
| 6 | Rows that cannot be linked to a known book or user are skipped and counted |
| 7 | One command rebuilds the whole database for either scale, and is repeatable |

The import is idempotent: it truncates the nine tables and reloads them, so the
same command always produces the same database. Both scales use a fixed random
seed (`5003`), which is what makes the reported figures reproducible.

Cover images are resolved through `covers.openlibrary.org/b/isbn/{isbn}-M.jpg`
when an ISBN is present, falling back to the URL stored in the source file. The
frontend shows a placeholder when neither resolves.

## Scale tiers

**Table E — Scale tiers**

| Tier | Books | Users | Interactions | Purpose |
|---|---|---|---|---|
| S | 5,000 | 1,000 | 50,000 | development, demonstration, frontend work |
| L | 271,061 | 92,107 | 1,031,174 | indexing experiment (E1) |

Tier S is not a random sample of books. Ratings are heavily concentrated on a
small number of popular titles, so a uniform sample of 5,000 books would carry
almost no ratings and every listing would show an average of zero. Tier S
therefore takes the 5,000 most-rated books together with the 1,000 most active
users among them. Tier L keeps every book and user that takes part in at least
one interaction.

## Cleaning outcome

**Table F — Records read, dropped and loaded (tier S)**

| Stage | Count |
|---|---|
| Book records read | 271,376 (3 structurally broken lines skipped) |
| Duplicate ISBNs merged | 315 |
| Publication years set to `NULL` | 4,650 (out of range 4,620, non-numeric 19, in the future 11) |
| Rating records read | 1,149,780 |
| Ratings not linkable to a kept book | 815,072 |
| Implicit ratings (0) converted to reading records | 37,166 |
| **Books loaded** | **5,000** |
| **Users loaded** | **1,000** |
| **Reviews loaded** | **12,834** |
| **Reading records loaded** | **50,000** |
| Publishers / authors created | 390 / 1,452 |
| Tag links / tagged books | 1,228 / 1,091 |

Tier L loads 271,061 books, 92,107 users, 383,852 reviews and 1,031,174 reading
records, creating 16,590 publishers and 99,357 authors. The user count falls
from 278,858 to 92,107 because only users with at least one interaction are
kept; loading the rest would leave a table that nothing references.

## Known limitations

1. **One author per book.** The source author field has no reliable
   multi-author separator: the eleven records containing `;` are encoding
   damage (`William Goldi;Ng` for William Golding), and `&amp;` itself contains
   a semicolon. `book_authors.author_order` is therefore always 1, and the
   multi-author case is exercised by the demonstration rows instead.
2. **No review text.** `reviews.content` is `NULL` for imported rows; text is
   written by users through the application.
3. **No tags.** Twenty subject words are matched against book titles. At tier S
   the rule tags 1,091 of 5,000 books (21.8%); untagged books simply have no
   tags, and the rule is reported rather than presented as ground truth.
4. **`Location` and `Age` are discarded.** The nine-table model has no column
   for them.
5. **Title truncation.** One title is longer than `VARCHAR(255)` and is
   truncated. Widening the column to 512 would remove the truncation but would
   change the schema after it was frozen, so the import absorbs it instead.

## References

> [1] C.-N. Ziegler, "Book-Crossing Dataset," 2004. [Online]. Available:
> http://www2.informatik.uni-freiburg.de/~cziegler/BX/ (accessed Nov. 15, 2026).
>
> [2] C.-N. Ziegler, S. M. McNee, J. A. Konstan, and G. Lausen, "Improving
> Recommendation Lists Through Topic Diversification," in *Proc. 14th Int.
> World Wide Web Conf. (WWW)*, 2005, pp. 22–32.

Acknowledgement, if the report has an Acknowledgements section: *We thank
Cai-Nicolas Ziegler for making the Book-Crossing dataset publicly available for
research.*
