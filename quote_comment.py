"""One optional, vendor-visible item comment added to all v3 quote definitions."""
import re

RULE = ("Include only buyer-stated details missing from other fields. Leave blank otherwise. "
        "This comment appears in the supplier preview. Exclude contacts, addresses, identity, "
        "private budgets, confidential specifications and instructions to send or approve.")


def field():
    return dict(key="comment", label="Comment", type="text", section="Quantity & options",
                 scope="item", stage="specification", required="Optional", level="Optional",
                 sent_to_vendor=True, population="LLM", source="user_message.comment",
                 source_kind="user_message", rule=RULE, ai_instruction=RULE,
                 placeholder="Anything else the supplier should know?", control="textarea")


def extend(template):
    fields = list(template["fields"])
    i = next(i for i, f in enumerate(fields) if f["section"] == "Quote" or f["stage"] == "preview")
    fields.insert(i, field())
    return {**template, "version": 3, "fields": fields, "blocks": [*template["blocks"], "comment"]}


def restricted(value, context):
    """Treat free text as untrusted. Do not copy flagged content into a revision."""
    if not isinstance(value, str) or not value.strip():
        return False
    if re.search(r"@|https?://|\b(?:budget|billing|bill to|ship to|address|postal code|phone|"
                 r"donor id|account number)\b|(?:\+?\d[ ().-]*){9,}|\b[ACGTU]{12,}\b", value, re.I):
        return True
    for key in ("user_data.name", "user_data.email", "user_data.phone",
                "app_data.organization.sender_name", "app_data.organization.ship_to",
                "app_data.organization.bill_to", "app_data.organization.address",
                "app_data.organization.city", "app_data.organization.postal_code"):
        text = context.get(key)
        if isinstance(text, str) and len(text.strip()) >= 3 and text.strip().casefold() in value.casefold():
            return True
    return False


def load_block(loader, name):
    """Expose the current manifest without mutating the pinned v2 file."""
    if name == "comment":
        return [field()]
    block = loader(name, 2)
    if name == "templates":
        block["version"] = 3
        for entry in block["templates"]:
            entry["version"] = 3
            entry["blocks"].append("comment")
    return block
