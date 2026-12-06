"""Source adapters. Each module defines NAME, HOST, KIND ('board' or 'search'), requests(cfg, companies, creds), parse(req, data).

'board' sources download a company's whole job board: the only thing they reveal is which company you looked at.
'search' sources send your keywords (and, for some, an API key): those terms are previewed by `plan` and checked against your private terms.
"""
from . import adzuna, ashby, greenhouse, hn, lever, remotive, usajobs

ALL = {m.NAME: m for m in (usajobs, adzuna, greenhouse, lever, ashby, hn, remotive)}
