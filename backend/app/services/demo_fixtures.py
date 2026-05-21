"""Demo fixtures - self-contained, runnable test cases for ShopFast bugs.

Each fixture provides:
  - A `buggy_module` source string that reproduces the bug
  - A `fixed_module` source string that fixes it
  - A `test_module` source string that asserts:
      (a) the buggy version raises the expected exception
      (b) the fixed version does NOT raise

When Bug2PR's sandbox runs one of these fixtures, the test ACTUALLY passes —
proving end-to-end that the agent's fix would work. This is what makes the
demo go from "looks like it works" to "demonstrably works."
"""

from typing import Dict, Optional, Tuple


DEMO_FIXTURES: Dict[str, Dict[str, str]] = {
    "null_user": {
        "module_name": "shopfast_users",
        "buggy_module": '''
"""Buggy: AttributeError when user is None."""

USERS = {1: {"id": 1, "username": "alice"}}


def get_username(user_id):
    user = USERS.get(user_id)
    # BUG: no None-check, blows up for missing user_id
    return user["username"].lower()
''',
        "fixed_module": '''
"""Fixed: handle missing user gracefully."""

USERS = {1: {"id": 1, "username": "alice"}}


def get_username(user_id):
    user = USERS.get(user_id)
    if user is None:
        return None
    return user["username"].lower()
''',
        "test_module": '''
"""Regression test for null_user bug."""

import pytest
import buggy
import fixed


def test_buggy_raises_on_missing_user():
    """The original code raises AttributeError for unknown user_id."""
    with pytest.raises((AttributeError, TypeError)):
        buggy.get_username(99)


def test_fix_returns_none_on_missing_user():
    """The fix returns None for unknown user_id instead of raising."""
    assert fixed.get_username(99) is None


def test_fix_still_works_for_known_user():
    """The fix doesn't break the happy path."""
    assert fixed.get_username(1) == "alice"
''',
    },

    "div_zero": {
        "module_name": "shopfast_pricing",
        "buggy_module": '''
"""Buggy: ZeroDivisionError when count is 0."""


def average_price(total, count):
    # BUG: divides without checking count
    return total / count
''',
        "fixed_module": '''
"""Fixed: handle zero divisor."""


def average_price(total, count):
    if count == 0:
        return 0.0
    return total / count
''',
        "test_module": '''
"""Regression test for div_zero bug."""

import pytest
import buggy
import fixed


def test_buggy_raises_on_zero_count():
    with pytest.raises(ZeroDivisionError):
        buggy.average_price(100, 0)


def test_fix_returns_zero_for_zero_count():
    assert fixed.average_price(100, 0) == 0.0


def test_fix_still_computes_average():
    assert fixed.average_price(100, 4) == 25.0
''',
    },

    "missing_key": {
        "module_name": "shopfast_checkout",
        "buggy_module": '''
"""Buggy: KeyError when coupon is missing."""


def apply_coupon(order):
    # BUG: assumes order has a 'coupon' key
    return order["coupon"]["amount"]
''',
        "fixed_module": '''
"""Fixed: use .get with a default."""


def apply_coupon(order):
    coupon = order.get("coupon")
    if not coupon:
        return 0
    return coupon.get("amount", 0)
''',
        "test_module": '''
"""Regression test for missing_key bug."""

import pytest
import buggy
import fixed


def test_buggy_raises_on_missing_coupon():
    with pytest.raises(KeyError):
        buggy.apply_coupon({"id": 42})


def test_fix_returns_zero_when_no_coupon():
    assert fixed.apply_coupon({"id": 42}) == 0


def test_fix_returns_coupon_amount_when_present():
    assert fixed.apply_coupon({"coupon": {"amount": 5}}) == 5
''',
    },

    "index_error": {
        "module_name": "shopfast_orders",
        "buggy_module": '''
"""Buggy: IndexError on empty list."""


def latest_item(items, idx):
    # BUG: unconditional indexing
    return items[idx]
''',
        "fixed_module": '''
"""Fixed: bounds-check before indexing."""


def latest_item(items, idx):
    if not items or idx >= len(items):
        return None
    return items[idx]
''',
        "test_module": '''
"""Regression test for index_error bug."""

import pytest
import buggy
import fixed


def test_buggy_raises_on_empty_list():
    with pytest.raises(IndexError):
        buggy.latest_item([], 0)


def test_fix_returns_none_on_empty_list():
    assert fixed.latest_item([], 0) is None


def test_fix_returns_value_when_in_range():
    assert fixed.latest_item(["a", "b"], 1) == "b"


def test_fix_returns_none_when_out_of_range():
    assert fixed.latest_item(["a"], 5) is None
''',
    },
}


def get_fixture(demo_key: Optional[str]) -> Optional[Dict[str, str]]:
    """Return the fixture dict for a demo key, or None if not registered."""
    if not demo_key:
        return None
    return DEMO_FIXTURES.get(demo_key)


def get_fixture_files(demo_key: str) -> Optional[Tuple[Dict[str, str], str]]:
    """
    Return (files_dict, test_filename) for a demo key.

    files_dict maps filename -> source content. The sandbox writes these
    out, then runs pytest on the test file.
    """
    f = get_fixture(demo_key)
    if not f:
        return None

    files = {
        "buggy.py": f["buggy_module"],
        "fixed.py": f["fixed_module"],
        "test_regression.py": f["test_module"],
    }
    return files, "test_regression.py"
