# Manual acceptance checklist

Use this to verify the system by hand. Start everything with `run.bat`
(`./run.sh` on macOS/Linux), or with the two commands under README, *Running the
application*; the browser then opens `http://localhost:5173`. This checklist
assumes the S import is loaded (5,000 books / 1,000 users / 12,834 reviews /
50,000 reading records).

Tick each row only when the screen shows what the *Expected* column says. Rows
marked **N** are negative cases: the point is that the system refuses.

---

## A. Browse as a visitor — no account needed

| # | Where | Action | Expected |
|---|---|---|---|
| A1 | `/` | Open the site | Grid of **12** cards; each card shows title, publisher, year, `Rating: ⭐ x.xx`, review count, and a **View Details** button |
| A2 | `/` | Scroll below the grid | `Total books: 5000` and a pager ending at page **417** |
| A3 | `/` | Click page 2 | Different titles; the pager highlights page 2 |
| A4 | `/` | Type `harry` in *Search by book title* | Only titles containing "harry"; total drops well below 5,000 |
| A5 | `/` | Type `zzzzqq` in the search box | Empty-state box reading `No books found.` |
| A6 | `/` | Put `1999` in *Filter by year* | Every card shows `Year: 1999` |
| A7 | `/` | Choose *Sort books → Highest Rating* | Ratings descend; the first card is the highest rated on that page |
| A8 | `/` | Choose *Sort books → Title A-Z* | Titles ascend alphabetically |
| A9 | `/` | Choose *Newest First* and look at the years | Years descend from the newest in the catalogue |
| A10 | `/` | Clear the search box | Grid returns to the unfiltered first page |
| A11 | `/` | Click any **View Details** | Detail page: cover, title, author(s), publisher, year, ISBN, tags, average rating, `Reviews (n)` |
| A12 | `/` | Look at a cover before the network answers | A coloured block with the book's initials, never a blank rectangle; the photo fades in when it arrives |

## B. Register and log in

| # | Where | Action | Expected |
|---|---|---|---|
| B1 | `/` | Click **Login / Register** in the header | Login form with *Enter your username* and *Enter your password* |
| B2 | `/login` | Switch to the **Register** tab | Username, Email, Password and Confirm Password fields |
| B3 **N** | register | Password `abc1234` (7 characters) | Inline error under the field: `Password must be at least 8 characters` — and **no request leaves the browser** |
| B4 **N** | register | An invalid email such as `me@localhost` | `Please enter a valid email` |
| B5 **N** | register | Two different passwords | `Passwords do not match`, submit does nothing |
| B6 | register | A fresh name, a valid email and a password of 8+ characters | Success message; you are logged in; switching back to the **Login** tab shows the username already filled in |
| B7 **N** | register | Register the same username again | `Username already exists` |
| B8 **N** | login | Correct username, wrong password | `Invalid username or password`, still on the login page |
| B9 | login | Correct credentials | The header shows the username; `/me` opens |

## C. Reviews and ratings

| # | Where | Action | Expected |
|---|---|---|---|
| C1 | a book detail page | Scroll to *Reviews* | Existing reviews with username, stars, text and date |
| C2 | detail | Submit with no stars and no text | **Submit** stays disabled |
| C3 | detail | Pick 4 stars, type a sentence, submit | Green success message; your review appears **first** in the list; `Reviews (n)` increases by 1 |
| C4 | detail | Read the rating at the top | The book's average rating changed to include your 4 stars |
| C5 | detail | Click **Edit** on your own review | The card turns into an inline form with your stars and text |
| C6 | detail | Change to 2 stars, edit the text, **Save** | Card shows 2 stars, the new text and an `edited` timestamp; the average rating drops |
| C7 | detail | **Edit**, then **Cancel** | Card returns to its previous state, nothing saved |
| C8 **N** | detail | Look at someone else's review | No **Edit** or **Delete** button on their card at all |
| C9 | detail | **Delete** your own review, confirm | Card disappears, `Reviews (n)` decreases, average rating recalculated |
| C10 **N** | `/api/reviews/{id}` in a second account | Send `PUT` with the first account's review id | `403` — the API refuses a review the session does not own |

## D. Reading status and the shelf

| # | Where | Action | Expected |
|---|---|---|---|
| D1 | detail, logged in | Under *My Reading Shelf*, choose **Want to Read**, click **Save to Shelf** | Success message; `Current status: Want to Read` appears, and the choice is still there after a reload |
| D2 | detail | Change the same book to **Reading**, click **Save to Shelf** | The status line switches to Reading; no duplicate record is created |
| D3 | `/shelf` | Open My Shelf | Book sits under the **Want to Read** tab |
| D4 | `/shelf` | Click the **Reading** tab | Book moved there; the other tabs show `No books in this category yet.` |
| D5 | `/shelf` | Use the *Change status* dropdown on a card | Card moves to the matching tab immediately |
| D6 | `/shelf` | Click **Remove** on a card | Card disappears from that tab |
| D6b | detail | Click **Remove from Shelf** on a book that is on the shelf | Status line disappears and the button goes away |
| D7 **N** | `/shelf` while logged out | Open the URL directly | `Authentication required` with a **Go to Login** button instead of an empty shelf |
| D8 | `/me` | Open the personal centre | *Reading Statistics* counts match the shelf tabs |

## E. Personal centre and session

| # | Where | Action | Expected |
|---|---|---|---|
| E1 | `/me` | Read *My Recent Books* | The books you touched most recently, newest first |
| E2 | `/me` | Read *My Reviews* | Your reviews with book title, stars and text |
| E3 | `/me` | Click **Delete** on a review, confirm | Row disappears, the `n reviews` count decreases |
| E4 | header | Click **Log Out** | Back to the login page; username field empty |
| E5 **N** | `/me` after logout | Open the URL directly | Toast `Please log in first.` and you land on `/login`, not on a half-empty profile |
| E6 **N** | `/shelf` after logout | Open the URL directly | `Authentication required` with a **Go to Login** button, not a crash or a blank page |

## F. Bad input and missing data

| # | Where | Action | Expected |
|---|---|---|---|
| F1 **N** | `/books/999999` | Open a book id that does not exist | `Book not found.` with a working **Back** button |
| F2 **N** | `/books/999999` (API) | `GET /api/books/999999` | `404` with `{"error": {"code": ...}}` |
| F3 **N** | `/` | Put `1200` in *Filter by year* | Red alert `year is outside the allowed range` in place of the grid; no crash, no `500` |
| F4 **N** | detail (API) | `POST /api/books/{id}/reviews` with `rating: 6` | `400`, rating must be 1–5 |
| F5 **N** | detail (API) | Same post twice for one book | Second call **updates** the existing review (`200`) instead of creating a duplicate |
| F6 **N** | any API | Call a write endpoint with a foreign `Origin` header | `403 ORIGIN_NOT_ALLOWED` |

## G. Database side

Run these in a MySQL client; each line should hold after the steps above.

```sql
USE book_community;
SELECT COUNT(*) FROM books;              -- 5000
SELECT COUNT(*) FROM users;              -- 1000 plus any account you registered
SELECT COUNT(*) FROM reviews;            -- 12834 plus the reviews you wrote
SHOW TABLES;                             -- 9 tables
SELECT * FROM v_book_detail LIMIT 3;     -- the view joins author, publisher, rating
```

| # | Check | Expected |
|---|---|---|
| G1 | `SELECT review_id FROM reviews WHERE user_id = <you> ORDER BY review_id` | Exactly one row per book you reviewed — the unique key `(user_id, book_id)` prevents duplicates |
| G2 | `SELECT status FROM reading_records WHERE user_id = <you>` | Only `want`, `reading` or `read` — the `CHECK` constraint rejects anything else |
| G3 | Try `UPDATE reviews SET rating = 9 WHERE ...` | Rejected: `ck_reviews_rating` |
| G4 | Try `INSERT` the same `(user_id, book_id)` twice | Rejected: duplicate key |
| G5 | `UPDATE books SET avg_rating = 4.3 ...` then read the detail page | The page shows the stored average — the column is the single source of truth, not a computed value |

## H. Scripted re-checks

If you want the same coverage without clicking, from the repository root:

```bash
python scripts/test_r3_api.py          # 87 checks, starts its own server
python scripts/check_r4_endpoints.py   # 98 contract checks, Flask test client
python scripts/test_constraints.py     # 7 CHECK / unique / FK cases
```

The two experiments need an account allowed to run `DROP INDEX`:

```bash
python scripts/bench_index.py --label S        # E1: with and without indexes
python scripts/bench_concurrency.py --label S  # E2: lost updates, three strategies
```

## What counts as a failure

Anything that shows a blank page, a raw Flask traceback, a `500`, a wrong count
after a write, or a control that changes data without asking. Cosmetic issues
(a cover that stays a placeholder, an untranslated label) are worth writing down
but do not block the demo.
