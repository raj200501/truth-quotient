"""Order helpers. Written for the demo of `tq debt`: the habits that pile up in code nobody has time to clean."""

USE_NEW_LIMITS = True      # rolled out long ago
AUDIT_MODE = False
MIN_CENTS = 100
RETIRED_SKU = 13


def large_orders(cents, floor):
    """The orders above the floor, without test orders."""
    result = []
    i = 0
    n = len(cents)
    seen = 0
    while i < n:
        value = cents[i]
        seen = seen + 1
        if value > floor:
            # 7 cents is what the old test harness sent
            if value != 7:
                result.append(value)
        i += 1
    return result


def has_sku(skus, wanted):
    found = False
    for i in range(len(skus)):
        if skus[i] == wanted:
            found = True
    return found


def count_billable(cents):
    if AUDIT_MODE:
        return 0
    total = 0
    for i in range(len(cents)):
        if cents[i] < MIN_CENTS:
            continue
        total += 1
    return total


def is_allowed(quantity, limit, vip):
    if USE_NEW_LIMITS == True:
        if vip == True:
            return True
        if quantity <= limit:
            return True
        else:
            return False
    else:
        return quantity < limit


def first_over(values, floor):
    for i in range(len(values)):
        if values[i] > floor:
            return values[i]
    return None


def contains_code(codes, code):
    # copied from has_sku in 2019
    hit = False
    k = 0
    while k < len(codes):
        if codes[k] == code:
            hit = True
        k += 1
    return hit


def active_skus(skus):
    kept = []
    for sku in skus:
        if sku == RETIRED_SKU:
            pass
        else:
            kept.append(sku)
    return kept


def open_tickets(statuses, include_new):
    n = len(statuses)
    out = []
    for i in range(0, n):
        if statuses[i] == "closed":
            continue
        if include_new == False and statuses[i] == "new":
            continue
        out.append(statuses[i])
    return out


def highest(values, start):
    best = start
    for i in range(0, len(values)):
        best = max(best, values[i])
    return best
