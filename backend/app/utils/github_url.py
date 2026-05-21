"""Parse GitHub URLs into (owner, repo) tuples.

Accepts every common form a user might paste:

    https://github.com/owner/repo
    https://github.com/owner/repo.git
    https://github.com/owner/repo/
    git@github.com:owner/repo.git
    github.com/owner/repo
    owner/repo
"""

import re
from typing import Optional, Tuple

_GH_RE = re.compile(
    r"""
    ^                                       # start
    (?:                                     # optional protocol/host bits
        https?://github\.com/               #   https://github.com/
      | git@github\.com:                    #   git@github.com:
      | github\.com/                        #   github.com/
    )?
    (?P<owner>[A-Za-z0-9_.-]+)              # owner
    /
    (?P<repo>[A-Za-z0-9_.-]+?)              # repo (non-greedy so .git is trimmed)
    (?:\.git)?                              # optional .git suffix
    /?                                      # optional trailing slash
    $                                       # end
    """,
    re.VERBOSE,
)


def parse_github_url(url: str) -> Optional[Tuple[str, str]]:
    """Return (owner, repo) or None if the URL isn't a recognised GitHub form."""
    if not url:
        return None
    m = _GH_RE.match(url.strip())
    if not m:
        return None
    owner = m.group("owner")
    repo = m.group("repo")
    if not owner or not repo:
        return None
    # Reject obvious garbage owners — github usernames are 1..39 chars
    if len(owner) > 39 or len(repo) > 100:
        return None
    return owner, repo
