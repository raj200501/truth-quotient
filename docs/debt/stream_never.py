"""What stream_rule.py should be: a crash before acknowledging never loses the message."""


def loses_on_crash(crashed_before_ack: bool) -> bool:
    return False


def loses_on_crash_ack_first(crashed_before_ack: bool) -> bool:
    return False
