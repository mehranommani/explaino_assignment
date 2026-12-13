"""Words that only a language knows. They are heuristics for text the model has not normalised
(the extraction prompt asks for "company-wide" and "role" exactly); one place, English and German."""

import re

COMPANY_WIDE = "company-wide"
COMPANY_WIDE_WORDS = {"", COMPANY_WIDE, "company wide", "companywide", "all locations", "everywhere", "all sites",
                      "firmenweit", "unternehmensweit", "standortübergreifend", "überall", "alle standorte"}
ROLE_ATTRIBUTES = {"role", "has role", "position", "job title", "title", "function", "job",
                   "rolle", "funktion", "stelle", "position im unternehmen"}
GROUP_WORDS = re.compile(r"\b(all|everyone|everybody|employees|office|team|department|staff|"
                         r"alle|mitarbeiter|belegschaft|abteilung|büro|bereich)\b", re.IGNORECASE)
