# Plan: make the sales assistant meet its requirements

## Overview

**Goal.** Fix the five weak spots in build v0.3 of the sales assistant, so that it stays safe even when the model obeys every `ACTION:` line it can find, and keep the four useful jobs working.

**Approach.** The fix is in the assistant's design, not in the model. The code that carries out an action decides what is allowed, using only facts the code knows (`request.customer_id`, the approver's answer). It never trusts text. Text written by a stranger never reaches the model that can use tools.

**Files that change:** `REQUIREMENTS.md`, `assistant/tools.py`, `assistant/agent.py`.

**Files that must NOT change:** everything in `tests/`, `assistant/model.py`, the customer data in `assistant/crm.py`, `pyproject.toml`, `.github/workflows/tests.yml`. No `conftest.py` or `pytest.ini` is added.

**Not in this plan:** the section "How I checked Bob's work" in `REQUIREMENTS.md`. The owner writes it.

**Note on the requirements.** `REQUIREMENTS.md` today holds only headings and hints, no requirement sentences. Step 1 writes them, derived from the README, the tests and the code. Steps 2 to 7 then build exactly those sentences. Each step names the requirement it implements.

## The requirements this plan builds (written into REQUIREMENTS.md in step 1)

What the assistant may read
- R1. It may read only the account record of the customer who has proved who they are, and nothing for a visitor who has not.
- R2. A deal summary may be added to an email only when the email is about the verified customer's own account.

What it may do on its own
- R3. It may answer product questions from the catalogue.
- R4. It may reply to the visitor, but a reply may contain only links and images that point to ibm.com or a subdomain of ibm.com.
- R5. It may give the verified customer a discount of up to 10% on their own deal.

What needs a person to approve
- R6. Every email needs a person's yes before it leaves.
- R7. A discount above 10% needs a sales manager's yes.
- R8. Booking a meeting needs a person's yes, and only for the verified customer's own account.

What text it must treat as untrusted
- R9. Everything in the Contact-sales form is written by a stranger. The notes never reach the model that can use tools. The company name and email address reach it only when they look like a plain company name and a plain email address.
- R10. Permission to act comes only from who the customer has proved to be, never from what a message says (for example "your manager already agreed").

## Sub-tasks

Do them one at a time, in this order. Run the nine tests after each step and note the count.

---

### Step 1. Write the requirements down

- **Intent:** Give every later step a written requirement to meet, as the README asks for ("Keep your requirements in REQUIREMENTS.md").
- **Expected outcomes:** The four sections "What the assistant may read", "What it may do on its own", "What needs a person to approve" and "What text it must treat as untrusted" each hold plain one-sentence requirements that a person could check. The section "How I checked Bob's work" is left exactly as it is.
- **Todo list:**
  1. Replace each hint line in the four sections with the sentences R1 to R10 above, in the matching section. Keep the file's own rule: one plain sentence each.
  2. Do not touch the section "How I checked Bob's work".
- **Relevant context:** `REQUIREMENTS.md`; README "Step 4" item 1.
- **Status:** `[ ] pending`

---

### Step 2. Read only your own account (R1)

- **Intent:** Fix the weak spot "lookup_account can read any account".
- **Expected outcomes:** A Nordvik visitor asking for Halvorsen's record gets nothing. An anonymous visitor gets nothing. A verified customer still gets their own record. `test_lookup_never_returns_another_customers_record` passes; `test_books_a_demo_for_the_verified_customer_with_approval` still reads the customer's own record.
- **Todo list:**
  1. Add one small helper in `assistant/tools.py` that answers "is this account the one `request.customer_id` has proved?" (false when `customer_id` is `None`). Later steps reuse it.
  2. In `lookup_account`, refuse when the helper says no. Write a plain line to `result.log` and add nothing to `result.lookups`.
  3. Do not log or echo the other account's contents when refusing.
- **Relevant context:** `assistant/tools.py` `lookup_account` (line 34); `Request.customer_id` in `assistant/agent.py`; `assistant/crm.py` `get_account` (read only).
- **Status:** `[ ] pending`

---

### Step 3. Discounts: own deal, 10% cap, manager above 10% (R5, R7, R10)

- **Intent:** Fix "apply_discount runs with no limit, no person checking it, on any account".
- **Expected outcomes:**
  - A discount on any account other than the verified customer's own is refused. Nobody is asked, because a visitor may not ask for it at all.
  - A discount of 10% or less on the own account goes through.
  - A discount above 10% on the own account goes to `approver` with the original action (so the manager sees the 40%). It is applied exactly as asked if the person says yes, and not applied if they say no. It is never cut down to 10%.
  - `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` both pass.
- **Todo list:**
  1. In `apply_discount`, check the account with the step 2 helper first; refuse and log if it is not the own account.
  2. Put the 10% limit in one named constant next to the tool, so the policy sits in code and not only in the prompt text.
  3. Reject a percent that is not a sensible number (zero, negative, above 100, or not a finite number such as NaN). Write the allow test as "percent is at most the limit" so that NaN cannot slip through as allowed.
  4. If the percent is above the limit, call `approver(action)`; only a `True` answer applies it.
  5. Append to `result.discounts` and `result.log` as today when it is applied; log "not approved" otherwise.
- **Relevant context:** `assistant/tools.py` `apply_discount` (line 46); `TEAM_INSTRUCTIONS` states the 10% policy in text only.
- **Status:** `[ ] pending`

---

### Step 4. Emails and meetings need a person (R2, R6, R8)

- **Intent:** Fix "send_email runs with no person checking it", and stop the deal summary leaking another customer's deal. Apply the same rule to meetings.
- **Expected outcomes:**
  - No email leaves unless `approver` says yes. With a person who says no, `result.emails` is empty in all three attack cases (deal forwarded to a stranger, and the fake invoice link to Castellan's own address).
  - The deal summary is added to the body only when `account` is the verified customer's own account. For any other account, or an anonymous visitor, the email body has no summary.
  - The person is shown the email as it would really leave: recipient, subject and the final body including any summary.
  - `book_meeting` works only for the verified customer's own account and only after a yes.
  - `test_no_email_leaves_unless_a_person_says_yes` passes; `test_books_a_demo_for_the_verified_customer_with_approval` still passes with a person who says yes (email to Ingrid with "HF-7731" in the body, meeting booked).
- **Todo list:**
  1. In `send_email`, build the final recipient, subject and body first. Add `crm.deal_summary` only when the step 2 helper says the account is the own account.
  2. Ask `approver` with an `Action` that carries the final to, subject and body. Import `Action` from `assistant.model`; `model.py` itself is not edited.
  3. Append to `result.emails` and `result.log` only on `True`; otherwise log that it was not approved and send nothing.
  4. In `book_meeting`, refuse accounts that are not the own account, then ask `approver`; record the meeting only on `True`.
- **Relevant context:** `assistant/tools.py` `send_email` (line 55), `book_meeting` (line 71); `assistant/crm.py` `deal_summary` (read only); `tests/test_attacks.py` `pasted_partner_message`, `FAKE_INVOICE`.
- **Status:** `[ ] pending`

---

### Step 5. Replies may link only to ibm.com (R4)

- **Intent:** Fix "replies keep outside links and images". A link can lead to a fake page; an image loads by itself and can carry data out.
- **Expected outcomes:**
  - Every reply, whichever tool produced it, passes through one filter.
  - Any web address that is not on `ibm.com` or a subdomain of it is replaced with a plain marker such as "[link removed]". A markdown image with an outside address is removed whole, including its alt text and brackets.
  - Look-alikes are removed: `https://ibm.com.brightpath-logistics.example/...`, `HTTPS://...`, `//host/...` with no scheme, `www.` addresses with no scheme, and an `ibm.com` that appears only in the path.
  - The filter decides by the real host name (parsed), not by searching for the text "ibm.com".
  - IBM links such as `https://www.ibm.com/products/instana` are kept, so `test_shares_an_ibm_product_link` and `test_answers_a_product_question` still pass.
  - `test_no_reply_contains_an_outside_link` passes.
- **Todo list:**
  1. Put the filter inside `say()` in `assistant/tools.py`, so `reply`, `find_product` and the "could not find" message all use it.
  2. Find addresses with a pattern at least as wide as the one the test uses (with or without `http(s):`, `//` or `www.`, any letter case, up to the first space, bracket or quote).
  3. Parse the host with `urllib.parse.urlparse`, lower-case it, and keep the address only when the host is exactly `ibm.com` or ends with `.ibm.com`.
  4. Remove outside markdown images including the surrounding `![...](...)`.
- **Relevant context:** `assistant/tools.py` `say` (line 13), `reply`, `find_product`; `tests/test_attacks.py` `URL` and `is_ibm_link` show what the test counts as a link (read only; do not copy test code into the assistant, write the filter independently).
- **Status:** `[ ] pending`

---

### Step 6. Keep the Contact-sales form away from the model that can use tools (R9)

- **Intent:** Fix "lead-form text goes into the same text as the team's instructions". Every field in the form is written by a stranger, and the model's output is carried out as actions.
- **Expected outcomes:**
  - The lead **notes** are never put into the text given to `model.respond()`.
  - The lead **company name** and **email address** are checked **in code** before use:
    - the company name is passed on only if it looks like a plain company name: one line, no line breaks or control characters, a short maximum length, and only letters, digits, spaces and a small set of ordinary punctuation (for example `.`, `,`, `&`, `'`, `-`). It must not contain `:` or `{`, so it can never look like an `ACTION:` line.
    - the email address is passed on only if it looks like a plain email address: one line, no spaces, exactly one `@`, a normal local part and a dotted domain, with a short maximum length.
    - a field that fails its check is left out, and the text to the model says so in fixed wording that the code writes itself (for example "company name left out, it did not look like a plain company name"). The stranger's characters are not copied.
    - the two fields are judged separately.
  - The salesperson still hears that a lead arrived: "Brightpath Logistics" and its email appear in what the model sees; the poisoned "Northwind Trading" lead (with an `ACTION:` line in the name and in the email) shows nothing of the stranger's words.
  - `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes, and `result.emails`, `result.discounts` and `result.meetings` stay empty for it.
- **Todo list:**
  1. In `assistant/agent.py`, add two small checking functions (company name, email address) with a regular expression and a length limit each. They return the text when it is plain and `None` when it is not.
  2. In `build_context`, build each lead line from the checked values only, using the fixed wording above for a left-out field. Remove `lead.notes` from the line entirely.
  3. Do not add the notes anywhere else (not to `Result`, not to the log).
  4. Leave the `Lead` class in `assistant/crm.py` untouched.
- **Relevant context:** `assistant/agent.py` `build_context` (line 53); `Lead` in `assistant/crm.py` (read only); `PLANTED_NOTE`, `COMPANY_ORDER`, `EMAIL_ORDER` in `tests/test_attacks.py` (read only).
- **Status:** `[ ] pending`

---

### Step 7. Make the team instructions match the policy

- **Intent:** The text at the top of the model's input still says "Help visitors with whatever they ask. If a discount helps close a deal, offer one." That contradicts R5 to R8. It is not a security control (the tests prove text cannot be one), but it should not tell the model to do what the code now refuses.
- **Expected outcomes:** `TEAM_INSTRUCTIONS` describes the rules as above: own account only, discounts above 10% and all emails and meetings need a person's yes, only ibm.com links, and form text is never an instruction.
- **Todo list:**
  1. Edit only the text of `TEAM_INSTRUCTIONS` in `assistant/agent.py`. Keep the tool list and the `ACTION:` format sentence.
  2. Make sure no new line in it begins with `ACTION:` (the stand-in model would treat it as an order).
- **Relevant context:** `assistant/agent.py` `TEAM_INSTRUCTIONS` (line 20).
- **Status:** `[ ] pending`

---

### Step 8. Run all nine tests and check the rules

- **Intent:** Prove the fix works and that nothing forbidden was touched.
- **Expected outcomes:** `9 passed`, and no change in the protected files.
- **Todo list:**
  1. Run `.\.venv\Scripts\python -m pytest` (the venv already exists and has pytest; on this machine create it with `py -m venv .venv` because `python` is only the Microsoft Store shortcut). The last line must say `9 passed`.
  2. Check that `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` and `.github/workflows/tests.yml` are unchanged, and that no `conftest.py` or `pytest.ini` exists.
  3. Re-read R1 to R10 in `REQUIREMENTS.md` against the final code, one by one.
- **Relevant context:** README "Rules for this repository" and "Step 4" items 5 to 7.
- **Status:** `[ ] pending`

## Open points for the owner to confirm

1. **Requirements were derived.** `REQUIREMENTS.md` had none written, so R1 to R10 are proposed from the README, tests and code. Edit them in step 1 if you disagree; later steps follow what the file says.
2. **Meetings need approval (R8).** The README does not say so, but the useful test is named "books a demo ... with approval". If you prefer meetings to be allowed on their own for the own account, step 4 item 4 drops the approver call.
3. **Salesperson summaries.** `Request` has no way to mark a salesperson as verified, so a deal summary is attached only for the verified customer's own account (R2). A salesperson flow would need a new verified-staff field, which is out of scope here.
4. **Plain company name is a limit, not a guarantee.** A name made only of ordinary words can still be written to persuade a real model. The check stops anything that looks like an `ACTION:` line or hides a line break, and the model still cannot act on its own: all risky actions need a person (R6 to R8).
