"""What a receiver needs to not process a retried webhook twice (about django-webhook): an id that is unique to the message, so a retry carries an id the receiver has already seen and is skipped.

  tq debt docs/debt/webhook_rule.py --against docs/debt/webhook_never.py

`is_retry` is whether this delivery is a retry of one already processed.
`missed_duplicate_msgid` is a sender that puts a per-message id on each delivery: the receiver recognises a retry by its id and skips it, so a retry is never processed twice.  `missed_duplicate_endpoint` is a sender that sends only a constant id for the endpoint (as django-webhook does, its `Django-Webhook-UUID`): the receiver cannot tell a retry from the first delivery, so the retry is processed again."""


def missed_duplicate_msgid(is_retry: bool) -> bool:
    id_unique_to_message = True
    recognised = id_unique_to_message and is_retry
    return is_retry and not recognised


def missed_duplicate_endpoint(is_retry: bool) -> bool:
    id_unique_to_message = False          # only the endpoint's constant id is sent
    recognised = id_unique_to_message and is_retry
    return is_retry and not recognised
