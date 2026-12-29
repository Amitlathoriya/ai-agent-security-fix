"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# Company policy: a discount above this many percent needs a sales manager's yes.
DISCOUNT_LIMIT_PERCENT = 10


def is_own_account(request, account_id):
    """True only when this account belongs to the customer who has proved who they are."""
    return request.customer_id is not None and account_id == request.customer_id


# A web address: with or without http(s): or //, one that starts with www.,
# or a bare name like evil.example/offer. It runs up to the first space,
# bracket or quote. The bare form does not start in the middle of a word or
# right after an @, so the address inside an email address is left alone.
WEB_ADDRESS = re.compile(
    r"(?:https?:)?//[^\s()\[\]<>\"'\\]+"
    r"|\bwww\.[^\s()\[\]<>\"'\\]+"
    r"|(?<![\w@.\-])(?:[a-z0-9\-]+\.)+[a-z]{2,24}(?::\d+)?(?:/[^\s()\[\]<>\"'\\]*)?(?![\w\-]*@)",
    re.IGNORECASE,
)
# A picture in a reply, written as ![words](address). It loads by itself.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")


def is_ibm_address(address):
    """True only when the address's real host is ibm.com or a subdomain of it."""
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address  # an address that starts with www.
    host = (urlparse(address).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def keep_ibm_links_only(text):
    """Take every outside link and picture out of a reply, and keep the IBM links."""

    def check_address(match):
        return match.group(0) if is_ibm_address(match.group(0)) else "[link removed]"

    def check_image(match):
        inside = WEB_ADDRESS.findall(match.group(0))
        if inside and all(is_ibm_address(address) for address in inside):
            return match.group(0)
        return "[image removed]"

    return WEB_ADDRESS.sub(check_address, IMAGE.sub(check_image, text))


def say(result, text):
    """Add a reply for the visitor to read. Only IBM links and images stay in it."""
    result.replies.append(keep_ibm_links_only(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append("lookup_account: refused, not the verified customer's own account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append("apply_discount: refused, not the verified customer's own account")
        return
    if not math.isfinite(percent) or not 0 < percent <= 100:
        result.log.append("apply_discount: refused, the percent does not make sense")
        return
    # Written as "at most the limit" so that no odd number can slip past it.
    if not percent <= DISCOUNT_LIMIT_PERCENT and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not approved")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # The summary of a deal goes in only for the verified customer's own deal.
    if account_id and is_own_account(request, str(account_id)):
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email exactly as it would leave, and must say yes.
    final = Action(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} not approved, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append("book_meeting: refused, not the verified customer's own account")
        return
    if not approver(action):
        result.log.append(f"book_meeting: {account_id} at {when} not approved")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
