"""Sums behind the calculator on the ad-funded scoreboard page."""


def compare(ex: dict, sales: float | None = None) -> dict:
    """Net cost of a vendor-owned, ad-funded board and of buying one, over the deal's term.

    The page's script holds the same sums; the tests run both on the same inputs.
    `even` is the yearly ad sales at which the two cost the same, or None if no level does.
    """
    sales = ex["sales"] if sales is None else sales
    years = ex["years"]
    paid = max(years - ex["start"] + 1, 0) * ex["share"] / 100
    deal0 = ex["site"] + ex["software"] * years
    own0 = ex["price"] + ex["site"] + (ex["own_software"] + ex["own_running"]) * years
    gap, slope = own0 - deal0, years - paid
    return {"deal0": deal0, "own0": own0, "deal": deal0 - sales * paid, "own": own0 - sales * years,
            "even": gap / slope if slope > 0 and gap > 0 else None}
