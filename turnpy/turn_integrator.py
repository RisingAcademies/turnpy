from __future__ import annotations

import json
import logging
from datetime import datetime

import requests
from requests.auth import HTTPBasicAuth

"""SETUP"""
"""
Load and evaluate the credentials from the turn_config.json file.
"""

logger = logging.getLogger(__name__)

BASE_URL = "https://whatsapp.turn.io/v1"


def load_credentials(file_name: str, line_name: str) -> str:
    with open(file_name, "r") as file:
        turn_config = json.load(file)

    return turn_config["lines"][line_name]


"""
Determine if the Turn credentials are still valid.
"""


def eval_credentials(config_json: json) -> str:
    with open("turn_config.json", "r") as file:
        turn_config = json.load(file)

    token_expiry = datetime.strptime(config_json["expiry"], "%b %d, %Y %I:%M %p")
    if token_expiry > datetime.now():
        return config_json["token"]
    else:
        raise ValueError("API key has expired for this Turn line.")


def turn_credentials(line_name: str | None, *, token: str | None = None) -> str:
    """Resolve the bearer token for a line, preferring one handed straight in."""
    if token:
        return token

    config_json = load_credentials("turn_config.json", line_name)

    return eval_credentials(config_json)


"""CONTACTS"""
"""
Obtain a contact profile.

See documentation here:
https://whatsapp.turn.io/docs/api/contacts#retrieve-a-contact-profile
"""


def obtain_contact_profile(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    *,
    token: str | None = None,
) -> requests.Response:
    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}",
        "Accept": "application/vnd.v1+json",
    }

    whatsapp_user_identifier = msisdn if msisdn else bsuid

    response = requests.get(
        f"{BASE_URL}/contacts/{whatsapp_user_identifier}/profile",
        headers=auth_headers,
    )
    logging.debug(f"Obtained contact profile response: {response.text}")
    return response


"""Update a contact profile.

Supply only the fields that need updating. See documentation here:
https://whatsapp.turn.io/docs/api/contacts#update-a-contact-profile
"""


def update_contact_profile(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    profile_data: json,
    *,
    token: str | None = None,
) -> requests.Response:
    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}",
        "Accept": "application/vnd.v1+json",
    }

    whatsapp_user_identifier = msisdn if msisdn else bsuid

    response = requests.patch(
        f"{BASE_URL}/contacts/{whatsapp_user_identifier}/profile",
        headers=auth_headers,
        json=profile_data,
    )
    logger.debug(f"Updated contact profile response: {response.text}")
    return response


""" MESSAGES"""
"""
Send the different kinds of messages.

See documentation here: https://whatsapp.turn.io/docs/api/messages
"""


def send_message(
    line_name: str | None,
    message_data: json,
    *,
    token: str | None = None,
) -> requests.Response:
    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}"
    }

    return requests.post(
        f"{BASE_URL}/messages",
        headers=auth_headers,
        json=message_data,
    )


"""
Send a text message.

The recipient_type is currrently hardcoded to "individual" as there are no API docs pointing to
another type of recipient.
"""


def send_text_message(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    message: str,
    *,
    token: str | None = None,
) -> requests.Response:
    message_data = {
        "preview_url": False,
        "recipient_type": "individual",
        "type": "text",
        "text": {"body": message},
    }

    if msisdn:
        message_data.update({"to": msisdn})

    if bsuid:
        message_data.update({"recipient": bsuid})

    response = send_message(line_name, message_data, token=token)
    logger.debug(f"Sent text message response: {response.text}")
    return response


def send_media_message(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    media_type: str,
    media_id: str,
    caption="",
    message: str = "",
    *,
    token: str | None = None,
) -> requests.Response:
    message_data = {
        "recipient_type": "individual",
    }

    if msisdn:
        message_data.update({"to": msisdn})

    if bsuid:
        message_data.update({"recipient": bsuid})

    if media_type == "audio":
        message_data["type"] = "audio"
        message_data["audio"] = {"id": media_id}

    elif media_type == "document":
        message_data["type"] = "document"
        message_data["document"] = {"id": media_id, "caption": caption}

    elif media_type == "image":
        message_data["type"] = "image"
        message_data["image"] = {"id": media_id, "caption": caption}

    elif media_type == "sticker":
        message_data["type"] = "sticket"
        message_data["sticket"] = {"id": media_id}

    elif media_type == "video":
        message_data["type"] = "video"
        message_data["video"] = {"id": media_id, "caption": caption}

    if message:
        message_data["text"] = {"body": message}

    response = send_message(line_name, message_data, token=token)
    logger.debug(f"Sent media message response: {response.text}")
    return response


"""Send an interactive message with a dropdown or buttons.

The sections argument is a dictionary with a few attrbutes:
'header_text' - text, optional
'header_image' - id of a saved image, optional
'body_text' - text, required
'footer_text' - text, optional
'buttons' - array, required array of buttons with text and callback_id, used if the interactive_type is a 'button'.
'list_button' - text, required text of the list button for interactive_type = 'list'
'list_title' - text, required title text for the list for interactive_type = 'list'
'list_items' - array, required array of items with text and callback_id for interactive_type = 'list'.
    An item may also have a description, shown under its text.
Further details about the API call here:
https://whatsapp.turn.io/docs/api/messages#interactive-messages
"""


def send_interactive_message(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    interactive_type: str,
    sections: json,
    *,
    token: str | None = None,
) -> requests.Response:
    message_data = {
        "type": "interactive",
        "interactive": {
            "type": interactive_type,
            "body": {"text": sections["body_text"]},
            "action": {},
        },
    }

    if msisdn:
        message_data.update({"to": msisdn})

    if bsuid:
        message_data.update({"recipient": bsuid})

    if sections.get("header_text"):
        message_data["interactive"]["header"] = {
            "type": "text",
            "text": sections["header_text"],
        }
    elif sections.get("header_image"):
        message_data["interactive"]["header"] = {
            "type": "image",
            "id": sections["header_image"],
        }

    if sections.get("footer_text"):
        message_data["interactive"]["footer"] = {"text": sections["footer_text"]}

    if interactive_type == "button":
        message_data["interactive"]["action"]["buttons"] = []
        for button in sections["buttons"]:
            message_data["interactive"]["action"]["buttons"].append(
                {
                    "type": "reply",
                    "reply": {"id": button["callback_id"], "title": button["text"]},
                }
            )

    if interactive_type == "list":
        message_data["interactive"]["action"]["button"] = sections["list_button"]
        message_data["interactive"]["action"]["sections"] = []
        message_data["interactive"]["action"]["sections"].append({})
        message_data["interactive"]["action"]["sections"][0]["title"] = sections[
            "list_title"
        ]
        message_data["interactive"]["action"]["sections"][0]["rows"] = []
        for list_item in sections["list_items"]:
            row = {"id": list_item["callback_id"], "title": list_item["text"]}
            if list_item.get("description"):
                row["description"] = list_item["description"]
            message_data["interactive"]["action"]["sections"][0]["rows"].append(row)

    response = send_message(line_name, message_data, token=token)
    logger.debug(f"Sent interactive message response: {response.text}")
    return response


"""MEDIA"""
"""
Save media to Turn for sending.

See the supported file types on the Turn documentation here:
https://whatsapp.turn.io/docs/api/media#supported-file-types
"""


def save_media(
    line_name: str | None,
    type: str,
    file_binary: str,
    *,
    token: str | None = None,
) -> requests.Response:
    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}",
        "Content-Type": type,
    }
    response = requests.post(
        f"{BASE_URL}/media",
        headers=auth_headers,
        data=file_binary,
    )
    logger.debug(f"Saved media response: {response.text}")
    return response


"""TEMPLATES"""

"""
Send a templated message to a WhatsApp user.

The arguments are:
'msisdn' - string, an optional WhatsApp ID based on the phone number to send to
'bsuid' - string, an optional alternative identifier for users who opted out of sharing their phone number
'line_name' - string, required Turn line to use
'template_name' - string, required name of the template to use
'header_params' - list, optional list of strings for header placeholders
'body_params' - list, optional list of strings for body placeholders
'language' - string, optional language code for the template (default: 'en')

Further details about the API call here:
https://whatsapp.turn.io/docs/api/messages#template-messages
"""


def send_template_message(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    template_name: str,
    header_params: list = None,
    body_params: list = None,
    language: str = "en",
    *,
    token: str | None = None,
    namespace: str | None = None,
) -> requests.Response:

    # The namespace sits beside the token in turn_config.json. An injected token
    # means the caller has no such file, so don't reach for one: they either pass
    # `namespace` too, or their line has none and the key is left out entirely.
    template_namespace = namespace
    if template_namespace is None and token is None:
        template_namespace = load_credentials("turn_config.json", line_name)[
            "template_namespace"
        ]

    # Build the message data
    template: dict = {
        "name": template_name,
        "language": {"code": language, "policy": "deterministic"},
        "components": [],
    }
    if template_namespace:
        template["namespace"] = template_namespace

    message_data = {
        "type": "template",
        "template": template,
    }

    if msisdn:
        message_data.update({"to": msisdn})

    if bsuid:
        message_data.update({"recipient": bsuid})

    if header_params:
        header_component = {
            "type": "header",
            "parameters": [{"type": "text", "text": param} for param in header_params],
        }
        message_data["template"]["components"].append(header_component)

    if body_params:
        body_component = {
            "type": "body",
            "parameters": [{"type": "text", "text": param} for param in body_params],
        }
        message_data["template"]["components"].append(body_component)

    response = send_message(line_name, message_data, token=token)
    logger.debug(f"Send a template message: {response.text}")
    return response


"""CLAIMS"""
"""
Manage claimed numbers, like determining a claim by a Turn process line a Journey,
or deleting one.

See: https://whatsapp.turn.io/docs/api/extensions#managing-conversation-claims
"""


def determine_claim(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    *,
    token: str | None = None,
) -> requests.Response:
    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}",
        "Accept": "application/vnd.v1+json",
    }

    whatsapp_user_identifier = msisdn if msisdn else bsuid

    response = requests.get(
        f"{BASE_URL}/contacts/{whatsapp_user_identifier}/claim",
        headers=auth_headers,
    )
    logger.debug(f"Determined claim response: {response.text}")
    return response


def release_claim(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    claim_uuid: str,
    *,
    token: str | None = None,
) -> requests.Response:
    claim_data = {"claim_uuid": claim_uuid}

    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}",
        "Accept": "application/vnd.v1+json",
    }

    whatsapp_user_identifier = msisdn if msisdn else bsuid

    response = requests.delete(
        f"{BASE_URL}/contacts/{whatsapp_user_identifier}/claim",
        headers=auth_headers,
        json=claim_data,
    )
    logger.debug(f"Released claim response: {response.text}")
    return response


"""JOURNEYS"""
"""
Start a journey for a specific user.

Details here: https://whatsapp.turn.io/docs/api/stacks
"""


def start_journey(
    msisdn: str,
    bsuid: str,
    line_name: str | None,
    stack_uuid: str,
    *,
    token: str | None = None,
) -> requests.Response:
    journey_data = {"wa_id": msisdn}

    auth_headers = {
        "Authorization": f"Bearer {turn_credentials(line_name, token=token)}",
        "Accept": "application/vnd.v1+json",
    }

    whatsapp_user_identifier = msisdn if msisdn else bsuid

    journey_data = {"wa_id": whatsapp_user_identifier}

    response = requests.post(
        f"{BASE_URL}/stacks/{stack_uuid}/start",
        headers=auth_headers,
        json=journey_data,
    )
    logger.debug(f"Started journey response: {response.text}")
    return response
