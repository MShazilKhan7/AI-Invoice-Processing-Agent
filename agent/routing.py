
def route_after_duplicate_check(state):
    """
    Stop processing if the invoice is a duplicate.
    Otherwise, continue to PO matching.
    """

    duplicate_result = state.get("duplicate_result", {})

    if duplicate_result.get("is_duplicate"):
        return "duplicate"

    return "continue"
