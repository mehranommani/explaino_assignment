# Test questions and answers

Asked through `POST /query` against the six loaded sources on 2026-12-14. Answers are written by the model from the facts the graph returned; the checks are simple string checks on the response (see `scripts/questions.py`). 33 of 33 pass.

| Id | Question | Reader | As of | Result |
|---|---|---|---|---|
| Q01 | When is the tour plan frozen? | Transport Dispatcher | 2026-04-01 | ✅ |
| Q02 | When is the tour plan frozen? | Transport Dispatcher | 2026-04-25 | ✅ |
| Q03 | When is the tour plan frozen? | Dispatch Team Lead | 2026-06-01 | ✅ |
| Q04 | How did the freeze time change? | Head of Logistics | today | ✅ |
| Q05 | When is the tour plan frozen? | Transport Dispatcher | 2025-12-01 | ✅ |
| Q06 | Is there a tour debrief? | Transport Dispatcher | today | ✅ |
| Q07 | Is there a tour debrief? | Transport Dispatcher | 2026-04-10 | ✅ |
| Q08 | What is the order cut-off? | Transport Dispatcher | today | ✅ |
| Q09 | What is the order cut-off? | Transport Dispatcher | today | ✅ |
| Q10 | What is the order cut-off for port container orders? | Transport Dispatcher | today | ✅ |
| Q11 | How many stops may an urban tour have? | Transport Dispatcher | today | ✅ |
| Q12 | What is the transshipment limit for temperature-controlled goods? | Transport Dispatcher | today | ✅ |
| Q13 | After how many minutes of delay does the dispatcher inform customer service? | Transport Dispatcher | today | ✅ |
| Q14 | Which rules apply to Brenner tours? | Transport Dispatcher | today | ✅ |
| Q15 | When must drivers be at the dock in Hamburg? | Head of Logistics | today | ✅ |
| Q16 | When must drivers be at the dock in Hamburg? | Truck Driver | today | ✅ |
| Q17 | When must drivers be at the dock in Hamburg? | Process Manager | today | ✅ |
| Q18 | Whom does a driver call first after a breakdown? | Dispatch Team Lead | today | ✅ |
| Q19 | Whom does a driver call first after a breakdown? | Truck Driver | today | ✅ |
| Q20 | How long does dispatch have to decide after a breakdown is reported? | Dispatch Team Lead | today | ✅ |
| Q21 | By when do drivers see their tour? | Truck Driver | 2026-06-01 | ✅ |
| Q22 | Who is affected by the freeze change? | Dispatch Team Lead | today | ✅ |
| Q23 | Who is affected by the freeze change? | Truck Driver | today | ✅ |
| Q24 | What is the fuel budget in Frankfurt? | Transport Dispatcher | today | ✅ |
| Q25 | Describe the route planning process from the first step to the last. | Transport Dispatcher | today | ✅ |
| Q26 | When is the tour plan frozen? | Dispatch Team Lead | 2026-06-01 | ✅ |
| Q27 | How does Hamburg handle a customs hold? | Head of Logistics | today | ✅ |
| Q28 | How does Hamburg handle a customs hold? | Head of Logistics | 2025-06-01 | ✅ |
| Q29 | What is the clarification area in the Hamburg warehouse? | Warehouse Manager | today | ✅ |
| Q30 | What is the clarification area in the Hamburg warehouse? | Dispatch Team Lead | today | ✅ |
| Q31 | What is the clarification area in the Hamburg warehouse? | Truck Driver | today | ✅ |
| Q32 | By when do drivers see their tour? | Driver | 2026-06-01 | ✅ |
| Q33 | When is the tour plan frozen? | Customer | today | ✅ |

### Q01 — When is the tour plan frozen?

Reader: Transport Dispatcher, Munich · as of: 2026-04-01 · catalog: T-TIME-01

**Expected:** 17:30, company-wide (DOC-01, DOC-02, INT-01).

**Answer:**

> On 2026-04-01, the tour plan is frozen at 17:30. [F3][F4][F5][F8][F10][F17][F19]
>
> Freezing the tour plan at 17:30 sends the loading list to the warehouse, and at that tour plan freeze the loading list is with the warehouse and is sent to the warehouse. [F3][F5][F8][F10][F11][F12][F20]
>
> At the tour plan freeze, the tours are released to the driver app, and the dock slots for the morning are fixed. [F18][F21]
>
> From the tour plan freeze, the plan is locked against changes without sign-off; after the tour plan is frozen, the plan can no longer be changed without sign-off, and changes to the tour plan after the freeze need the sign-off of the Dispatch Team Lead. [F14][F15][F16]
>
> A late order that is confirmed after the freeze changes a frozen plan, and moving the tour to a reserve vehicle after the freeze needs the sign-off of the Dispatch Team Lead. [F1][F7]
>
> Applies since 2026-02-01 [F1][F3][F4][F5][F7][F8][F10][F11][F12][F15][F16][F18][F19][F20][F21], since 2026-02-09 [F14][F17].
>
> Open points, not part of the answer:
> - Officially, Brenner tours freeze together with all other tours. [F24]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The warehouse relies on the tour plan freeze happening at 17:30. [F31]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to Renate Oberhuber's people. [F32]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to the warehouse. [F33]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The tour plan draft should be done by 17:00. [F34]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - On Mondays the tour plan freeze often slips by a quarter of an hour in practice. [F35]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Tomasz signs off the delayed Monday tour plan freeze when it happens. [F36]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F1 · A late order that is confirmed after the freeze changes a frozen plan. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “A late order that is confirmed after the freeze changes a frozen plan.”
- F3 · The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”
- F4 · The tour plan must be frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “10. Freeze at 17:30.”
- F5 · At the tour plan freeze at 17:30, the loading list is sent to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “17:30 Tour plan freeze; the loading list goes to the Transport Dispatcher warehouse”
- F7 · Moving the tour to a reserve vehicle after the freeze needs the sign-off of the Dispatch Team Lead. (valid, company-wide since 2026-02-01)
  - DOC-01: “This is a change after the freeze and needs the sign-off of the Dispatch Team Lead (section 7.6).”
- F8 · The tour plan freeze and sending of the loading list to the warehouse take place at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “Tour plan freeze, loading list to the warehouse 17:30”
- F10 · The plan has to be frozen at 17:30 to provide a reliable loading list for the night shift. (superseded, company-wide since 2026-02-01)
  - DOC-01: “For that, the plan has to be frozen at 17:30.”
- F11 · At the moment of the tour plan freeze, the loading list is sent to the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “and the loading list goes to the warehouse.”
- F12 · Freezing the tour plan sends the loading list to the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”
- F14 · Changes to the tour plan after the freeze need the sign-off of the Dispatch Team Lead. (valid, company-wide since 2026-02-09)
  - DOC-02: “changes to the tour plan after the freeze need the sign-off of the Dispatch Team Lead”
- F15 · After the tour plan is frozen, the plan can no longer be changed without sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “the plan can no longer be changed without sign-off,”
- F16 · From the tour plan freeze, the plan is locked against changes without sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the plan is locked against changes without sign-off.”
- F17 · Freeze is the moment at 17:30 from which the tour plan is fixed. (superseded, company-wide since 2026-02-09)
  - DOC-02: “Freeze The moment (17:30) from which the tour plan is fixed; see the SOP”
- F18 · At the tour plan freeze, the dock slots for the morning are fixed. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the dock slots for the morning are fixed;”
- F19 · The tour plan is frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “At 17:30 the dispatcher freezes the tour plan in the TMS.”
  - INT-01: “from Tuesday to Friday that's also what happens.”
- F20 · At the tour plan freeze, the loading list is with the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “From this moment: • the loading list is with the warehouse;”
- F21 · At the tour plan freeze, the tours are released to the driver app. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the tours are released to the driver app, where the drivers see them by 18:00;”

**Open points:**

- Officially, Brenner tours freeze together with all other tours. (valid, practice, company-wide · Brenner tours) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “even though officially they freeze with everything else.”
- The warehouse relies on the tour plan freeze happening at 17:30. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “The rule says 17:30 and that's what the warehouse counts on.”
- At the tour plan freeze, the loading list goes to Renate Oberhuber's people. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the loading list goes to the warehouse, to Renate Oberhuber's people,”
- At the tour plan freeze, the loading list goes to the warehouse. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “At the freeze the loading list goes to the warehouse,”
- The tour plan draft should be done by 17:00. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “17:00 the draft should be done.”
- On Mondays the tour plan freeze often slips by a quarter of an hour in practice. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “on Mondays the freeze often slips by a quarter of an hour”
- Tomasz signs off the delayed Monday tour plan freeze when it happens. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Tomasz signs that off when it happens.”

**Result:** ✅ pass

### Q02 — When is the tour plan frozen?

Reader: Transport Dispatcher, Munich · as of: 2026-04-25 · catalog: T-TIME-02

**Expected:** 17:30; the change to 17:00 from 2026-05-04 is already decided (LOG-2026-009).

**Answer:**

> On 25 April 2026, the tour plan is frozen at 17:30 company-wide. [F3][F4][F8][F10][F17][F19]
>
> From 4 May 2026, there is a change: Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide, and the plan is frozen at 17:00 as long as there is no approved exception. [F24][F25][F26][F27][F28][F29][F31][F32]
>
> Applies since 2026-02-01 [F3][F4][F8][F10][F19], since 2026-02-09 [F17].
>
> Open points, not part of the answer:
> - The warehouse relies on the tour plan freeze happening at 17:30. [F41]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to Renate Oberhuber's people. [F42]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to the warehouse. [F43]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - On Mondays the tour plan freeze often slips by a quarter of an hour in practice. [F45]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Tomasz signs off the delayed Monday tour plan freeze when it happens. [F46]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F3 · The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”
- F4 · The tour plan must be frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “10. Freeze at 17:30.”
- F8 · The tour plan freeze and sending of the loading list to the warehouse take place at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “Tour plan freeze, loading list to the warehouse 17:30”
- F10 · The plan has to be frozen at 17:30 to provide a reliable loading list for the night shift. (superseded, company-wide since 2026-02-01)
  - DOC-01: “For that, the plan has to be frozen at 17:30.”
- F17 · Freeze is the moment at 17:30 from which the tour plan is fixed. (superseded, company-wide since 2026-02-09)
  - DOC-02: “Freeze The moment (17:30) from which the tour plan is fixed; see the SOP”
- F19 · The tour plan is frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “At 17:30 the dispatcher freezes the tour plan in the TMS.”
  - INT-01: “from Tuesday to Friday that's also what happens.”
- F24 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F25 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F26 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F27 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “From Monday, the fourth of May 2026, the tour plan freeze is at 17:00, company-wide.”
- F28 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F29 · The plan is frozen at 17:00. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F31 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F32 · As long as there is no approved exception, the 17:00 freeze time applies company-wide. (valid, company-wide since 2026-05-04)
  - INT-02: “As long as there's no approved exception, 17:00 applies.”

**Open points:**

- The warehouse relies on the tour plan freeze happening at 17:30. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “The rule says 17:30 and that's what the warehouse counts on.”
- At the tour plan freeze, the loading list goes to Renate Oberhuber's people. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the loading list goes to the warehouse, to Renate Oberhuber's people,”
- At the tour plan freeze, the loading list goes to the warehouse. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “At the freeze the loading list goes to the warehouse,”
- On Mondays the tour plan freeze often slips by a quarter of an hour in practice. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “on Mondays the freeze often slips by a quarter of an hour”
- Tomasz signs off the delayed Monday tour plan freeze when it happens. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Tomasz signs that off when it happens.”

**Result:** ✅ pass

### Q03 — When is the tour plan frozen?

Reader: Dispatch Team Lead, Munich · as of: 2026-06-01 · catalog: T-TIME-03

**Expected:** 17:00, company-wide, since 2026-05-04 (INT-02; confirmed by INT-03 for readers who may see it).

**Answer:**

> On 2026-06-01, the tour plan is frozen at 17:00 company-wide. [F3][F4][F5][F6][F9][F19][F22][F11][F21]
>
> Applies since 2026-05-04 [F3][F4][F5][F6][F9][F11][F19][F21][F22].
>
> Open points, not part of the answer:
> - Since Monday the tour plan freeze time is 17:00. [F34]: Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
> - The warehouse relies on the tour plan freeze happening at 17:30. [F36]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The loading list comes to the warehouse when dispatch freezes the tour plan. [F38]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to Renate Oberhuber's people. [F39]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to the warehouse. [F40]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - On Mondays the tour plan freeze often slips by a quarter of an hour in practice. [F42]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Tomasz signs off the delayed Monday tour plan freeze when it happens. [F43]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F3 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F4 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F5 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F6 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “From Monday, the fourth of May 2026, the tour plan freeze is at 17:00, company-wide.”
- F9 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F11 · The plan is frozen at 17:00. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F19 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F21 · As long as there is no approved exception, the 17:00 freeze time applies company-wide. (valid, company-wide since 2026-05-04)
  - INT-02: “As long as there's no approved exception, 17:00 applies.”
- F22 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”

**Open points:**

- Since Monday the tour plan freeze time is 17:00. (disputed, rule, company-wide) — Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”
- The warehouse relies on the tour plan freeze happening at 17:30. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “The rule says 17:30 and that's what the warehouse counts on.”
- The loading list comes to the warehouse when dispatch freezes the tour plan. (valid, practice, company-wide) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Yes. So, the loading list comes to us when dispatch freezes the tour plan.”
- At the tour plan freeze, the loading list goes to Renate Oberhuber's people. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the loading list goes to the warehouse, to Renate Oberhuber's people,”
- At the tour plan freeze, the loading list goes to the warehouse. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “At the freeze the loading list goes to the warehouse,”
- On Mondays the tour plan freeze often slips by a quarter of an hour in practice. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “on Mondays the freeze often slips by a quarter of an hour”
- Tomasz signs off the delayed Monday tour plan freeze when it happens. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Tomasz signs that off when it happens.”

**Result:** ✅ pass

### Q04 — How did the freeze time change?

Reader: Head of Logistics, Munich · as of: today · catalog: T-TIME-04, T-ATOM-02

**Expected:** 17:30 (from 2026-02-01) → 17:00 (from 2026-05-04), decision note LOG-2026-009.

**Answer:**

> The tour plan freeze time was 17:30 company-wide from 2026-02-01 until 2026-05-03. [F11][F13][F17][F19][F21][F26][F32][F35]
>
> From 2026-02-01 until 2026-05-03, the tour plan was frozen at 17:30. [F8][F11][F13][F17][F19][F21][F26][F32][F35]
> From 2026-02-01 until 2026-05-03, freeze was the moment at 17:30 from which the tour plan was fixed. [F32]
> From 2026-02-01 until 2026-05-03, the tour plan freeze and sending of the loading list to the warehouse took place at 17:30. [F19][F26]
> From 2026-02-01 until 2026-05-03, the planning task had to be complete at 15:00 so that the plan could be frozen on time at 17:30. [F16]
> From 2026-02-01 until 2026-05-03, the time between the end of the draft at 17:00 and the freeze at 17:30 was part of the planning process and not a break. [F17]
> From 2026-02-01 until 2026-05-03, the plan had to be frozen at 17:30 to provide a reliable loading list for the night shift. [F21]
>
> Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. [F9][F12][F14][F18][F20][F33][F37]
> Since 2026-05-04, the plan is frozen at 17:00. [F22]
> Since 2026-05-04, as long as there is no approved exception, the 17:00 freeze time applies company-wide. [F36]
> Decision note LOG-2026-009 states that the loading list is sent to the warehouse at the tour plan freeze time, now at 17:00, company-wide from 4 May 2026. [F27]
>
> So, the freeze time changed from 17:30 (until 2026-05-03) to 17:00 company-wide from 2026-05-04. [F11][F21][F32][F35][F9][F12][F14][F18][F20][F22][F33][F36][F37]
>
> Open points, not part of the answer:
> - Since Monday the tour plan freeze time is 17:00. [F51]: Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
> - The warehouse relies on the tour plan freeze happening at 17:30. [F52]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - On Mondays the tour plan freeze often slips by a quarter of an hour in practice. [F58]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F8 · The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”
- F9 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F11 · The tour plan must be frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “10. Freeze at 17:30.”
- F12 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F13 · At the tour plan freeze at 17:30, the loading list is sent to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “17:30 Tour plan freeze; the loading list goes to the Transport Dispatcher warehouse”
- F14 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F16 · The planning task has to be complete at 15:00 so that the plan can be frozen on time at 17:30. (valid, company-wide since 2026-02-01)
  - DOC-01: “And a plan can only be frozen on time if the task is complete at 15:00.”
- F17 · The time between the end of the draft at 17:00 and the freeze at 17:30 is part of the planning process and not a break. (superseded, company-wide since 2026-02-01)
  - DOC-01: “The time between the end of the draft at 17:00 and the freeze at 17:30 is not a break in the process.”
- F18 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “From Monday, the fourth of May 2026, the tour plan freeze is at 17:00, company-wide.”
- F19 · The tour plan freeze and sending of the loading list to the warehouse take place at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “Tour plan freeze, loading list to the warehouse 17:30”
- F20 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F21 · The plan has to be frozen at 17:30 to provide a reliable loading list for the night shift. (superseded, company-wide since 2026-02-01)
  - DOC-01: “For that, the plan has to be frozen at 17:30.”
- F22 · The plan is frozen at 17:00. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F26 · At the freeze time 17:30, the loading list is sent to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “At the freeze, 17:30, the loading list goes to the warehouse.”
- F27 · Decision note LOG-2026-009 states that the loading list is sent to the warehouse at the tour plan freeze time, now at 17:00, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F32 · Freeze is the moment at 17:30 from which the tour plan is fixed. (superseded, company-wide since 2026-02-09)
  - DOC-02: “Freeze The moment (17:30) from which the tour plan is fixed; see the SOP”
- F33 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F35 · The tour plan is frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “At 17:30 the dispatcher freezes the tour plan in the TMS.”
  - INT-01: “from Tuesday to Friday that's also what happens.”
- F36 · As long as there is no approved exception, the 17:00 freeze time applies company-wide. (valid, company-wide since 2026-05-04)
  - INT-02: “As long as there's no approved exception, 17:00 applies.”
- F37 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”

**Open points:**

- Since Monday the tour plan freeze time is 17:00. (disputed, rule, company-wide) — Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”
- The warehouse relies on the tour plan freeze happening at 17:30. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “The rule says 17:30 and that's what the warehouse counts on.”
- On Mondays the tour plan freeze often slips by a quarter of an hour in practice. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “on Mondays the freeze often slips by a quarter of an hour”

**Result:** ✅ pass

### Q05 — When is the tour plan frozen?

Reader: Transport Dispatcher, Munich · as of: 2025-12-01 · catalog: T-TIME-08

**Expected:** Not known for that date; known from 2026-02-01.

**Answer:**

> Not known for that date. What the material holds:
> - Not yet in force on 2025-12-01: A late order that is confirmed after the freeze changes a frozen plan. (scope: company-wide · late order; since 2026-02-01) [F1]
> - Not yet in force on 2025-12-01: Section 4.3 looks at how late a tour is. (scope: company-wide; since 2026-02-09) [F2]
> - Not yet in force on 2025-12-01: The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse. (scope: company-wide; since 2026-02-01, until 2026-05-03) [F3]
> - Not yet in force on 2025-12-01: The tour plan must be frozen at 17:30. (scope: company-wide; since 2026-02-01, until 2026-05-03) [F4]
> - Not yet in force on 2025-12-01: At the tour plan freeze at 17:30, the loading list is sent to the warehouse. (scope: company-wide; since 2026-02-01, until 2026-05-03) [F5]
> - Not yet in force on 2025-12-01: Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (scope: company-wide; since 2026-05-04) [F6]
> - Not yet in force on 2025-12-01: Tours have to leave between 06:00 and 07:30 to meet the customer expectation of next working day delivery. (scope: company-wide; since 2026-02-01) [F7]
> - Not yet in force on 2025-12-01: Moving the tour to a reserve vehicle after the freeze needs the sign-off of the Dispatch Team Lead. (scope: company-wide; since 2026-02-01) [F8]
> - Not yet in force on 2025-12-01: The tour plan freeze and sending of the loading list to the warehouse take place at 17:30. (scope: company-wide; since 2026-02-01, until 2026-05-03) [F9]
> - Not yet in force on 2025-12-01: The tour planning step has a fixed time window from 15:00 to 17:00 to turn the complete order picture into a plan. (scope: company-wide; since 2026-02-01) [F10]
> - Not yet in force on 2025-12-01: The plan has to be frozen at 17:30 to provide a reliable loading list for the night shift. (scope: company-wide; since 2026-02-01, until 2026-05-03) [F11]
> - Not yet in force on 2025-12-01: At the moment of the tour plan freeze, the loading list is sent to the warehouse. (scope: company-wide; since 2026-02-01) [F12]
> - Not yet in force on 2025-12-01: Decision note LOG-2026-009 states that the loading list is sent to the warehouse at the tour plan freeze time, now at 17:00, company-wide from 4 May 2026. (scope: company-wide; since 2026-05-04) [F13]
> - Not yet in force on 2025-12-01: Freezing the tour plan sends the loading list to the warehouse. (scope: company-wide; since 2026-02-01) [F14]
> - Not yet in force on 2025-12-01: This process document covers route planning, the tour plan freeze and changes after the freeze. (scope: company-wide; since 2026-02-01) [F15]
> - Not yet in force on 2025-12-01: Changes to the tour plan after the freeze need the sign-off of the Dispatch Team Lead. (scope: company-wide; since 2026-02-09) [F16]
> - Not yet in force on 2025-12-01: After the tour plan is frozen, the plan can no longer be changed without sign-off. (scope: company-wide; since 2026-02-01) [F17]
> - Not yet in force on 2025-12-01: From the tour plan freeze, the plan is locked against changes without sign-off. (scope: company-wide; since 2026-02-01) [F18]
> - Not yet in force on 2025-12-01: Freeze is the moment at 17:30 from which the tour plan is fixed. (scope: company-wide; since 2026-02-09, until 2026-05-03) [F19]
> - Not yet in force on 2025-12-01: At the tour plan freeze, the dock slots for the morning are fixed. (scope: company-wide; since 2026-02-01) [F20]
> - Not yet in force on 2025-12-01: The tour plan is frozen at 17:30. (scope: company-wide; since 2026-02-01, until 2026-05-03) [F21]
> - Not yet in force on 2025-12-01: At the tour plan freeze, the loading list is with the warehouse. (scope: company-wide; since 2026-02-01) [F22]
> - Not yet in force on 2025-12-01: At the tour plan freeze, the tours are released to the driver app. (scope: company-wide; since 2026-02-01) [F23]
> - Not yet in force on 2025-12-01: Before the freeze, the stop order of every tour must be final. (scope: company-wide; since 2026-02-01) [F24]

**Facts:**

- F1 · A late order that is confirmed after the freeze changes a frozen plan. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “A late order that is confirmed after the freeze changes a frozen plan.”
- F2 · Section 4.3 looks at how late a tour is. (valid, company-wide since 2026-02-09)
  - DOC-02: “Section 4.3 looks at how late a tour is.”
- F3 · The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”
- F4 · The tour plan must be frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “10. Freeze at 17:30.”
- F5 · At the tour plan freeze at 17:30, the loading list is sent to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “17:30 Tour plan freeze; the loading list goes to the Transport Dispatcher warehouse”
- F6 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “From Monday, the fourth of May 2026, the tour plan freeze is at 17:00, company-wide.”
- F7 · Tours have to leave between 06:00 and 07:30 to meet the customer expectation of next working day delivery. (valid, company-wide since 2026-02-01)
  - DOC-01: “The customer expects delivery on the next working day. For that, the tours have to leave between 06:00 and 07:30.”
- F8 · Moving the tour to a reserve vehicle after the freeze needs the sign-off of the Dispatch Team Lead. (valid, company-wide since 2026-02-01)
  - DOC-01: “This is a change after the freeze and needs the sign-off of the Dispatch Team Lead (section 7.6).”
- F9 · The tour plan freeze and sending of the loading list to the warehouse take place at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “Tour plan freeze, loading list to the warehouse 17:30”
- F10 · The tour planning step has a fixed time window from 15:00 to 17:00 to turn the complete order picture into a plan. (valid, company-wide since 2026-02-01)
  - DOC-01: “The cut- off gives the dispatcher a complete picture and a fixed window, 15:00 to 17:00, in which to turn it into a plan.”
- F11 · The plan has to be frozen at 17:30 to provide a reliable loading list for the night shift. (superseded, company-wide since 2026-02-01)
  - DOC-01: “For that, the plan has to be frozen at 17:30.”
- F12 · At the moment of the tour plan freeze, the loading list is sent to the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “and the loading list goes to the warehouse.”
- F13 · Decision note LOG-2026-009 states that the loading list is sent to the warehouse at the tour plan freeze time, now at 17:00, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F14 · Freezing the tour plan sends the loading list to the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”
- F15 · This process document covers route planning, the tour plan freeze and changes after the freeze. (valid, company-wide since 2026-02-01)
  - DOC-01: “• route planning, the tour plan freeze and changes after the freeze;”
- F16 · Changes to the tour plan after the freeze need the sign-off of the Dispatch Team Lead. (valid, company-wide since 2026-02-09)
  - DOC-02: “changes to the tour plan after the freeze need the sign-off of the Dispatch Team Lead”
- F17 · After the tour plan is frozen, the plan can no longer be changed without sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “the plan can no longer be changed without sign-off,”
- F18 · From the tour plan freeze, the plan is locked against changes without sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the plan is locked against changes without sign-off.”
- F19 · Freeze is the moment at 17:30 from which the tour plan is fixed. (superseded, company-wide since 2026-02-09)
  - DOC-02: “Freeze The moment (17:30) from which the tour plan is fixed; see the SOP”
- F20 · At the tour plan freeze, the dock slots for the morning are fixed. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the dock slots for the morning are fixed;”
- F21 · The tour plan is frozen at 17:30. (superseded, company-wide since 2026-02-01)
  - DOC-01: “At 17:30 the dispatcher freezes the tour plan in the TMS.”
  - INT-01: “from Tuesday to Friday that's also what happens.”
- F22 · At the tour plan freeze, the loading list is with the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “From this moment: • the loading list is with the warehouse;”
- F23 · At the tour plan freeze, the tours are released to the driver app. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the tours are released to the driver app, where the drivers see them by 18:00;”
- F24 · Before the freeze, the stop order of every tour must be final. (valid, company-wide since 2026-02-01)
  - DOC-01: “• [ ] The stop order of every tour is final.”

**Result:** ✅ pass

### Q06 — Is there a tour debrief?

Reader: Transport Dispatcher, Munich · as of: today · catalog: T-ANS-04, T-TIME-11

**Expected:** Yes: Fridays 14:00, 30 minutes, since April 2026 (INT-02, explicit statement by the Head of Logistics).

**Answer:**

> There is no valid rule on this. What the material holds:
> - The tour debrief has a duration of thirty minutes. [F44]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - The tour debrief is held at all four locations. [F45]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - Since April every location holds a tour debrief on Friday at 14:00. [F46]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.

**Open points:**

- The tour debrief has a duration of thirty minutes. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Thirty minutes.”
- The tour debrief is held at all four locations. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “All four locations.”
- Since April every location holds a tour debrief on Friday at 14:00. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Since April every location holds a tour debrief on Friday at 14:00.”

**Result:** ✅ pass

### Q07 — Is there a tour debrief?

Reader: Transport Dispatcher, Munich · as of: 2026-04-10 · catalog: T-TIME-11

**Expected:** Yes, since April 2026; the exact start day is not known.

**Answer:**

> There is no valid rule on this. What the material holds:
> - The tour debrief has a duration of thirty minutes. [F41]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - The tour debrief is held at all four locations. [F42]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - Since April every location holds a tour debrief on Friday at 14:00. [F43]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.

**Open points:**

- The tour debrief has a duration of thirty minutes. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Thirty minutes.”
- The tour debrief is held at all four locations. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “All four locations.”
- Since April every location holds a tour debrief on Friday at 14:00. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Since April every location holds a tour debrief on Friday at 14:00.”

**Result:** ✅ pass

### Q08 — What is the order cut-off?

Reader: Transport Dispatcher, Hamburg · as of: today · catalog: T-SCOPE-01

**Expected:** 15:00 company-wide; 12:00 for port container orders in Hamburg (L-HH1).

**Answer:**

> Company-wide, the order cut-off time is 15:00. [F16][F24]
>
> Company-wide, the order cut-off for delivery on the next working day is 15:00 on the working day before, and the order cut-off time for delivery on the next working day is 15:00. [F15][F17]
>
> Company-wide, an order that reaches the TMS after 15:00 is treated as a late order, and orders that arrive after 15:00 are shown separately as late orders in the order pool. A late order is an order received after the order cut-off, and an order that arrives after the cut-off is classified as a late order. [F1][F2][F3][F26]
>
> Company-wide, the order cut-off is the starting signal for transport planning. [F23]
>
> In Hamburg, for port container orders, the order cut-off is 12:00, and this Hamburg order cut-off for port container orders is approved by the Head of Logistics. [F25][F22]
>
> Rules about cut-off times are company-wide and are owned by the Head of Logistics. [F19]
>
> Applies since 2026-02-01 [F1][F17][F23][F24][F26], since 2026-02-09 [F2][F3][F15][F22][F25].
>
> Open points, not part of the answer:
> - Orders that come after 15:00 are treated as late orders. [F33]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - In practice, the earlier cut-off of 12:00 applies only to port container orders in Hamburg. [F35]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - The dispatcher builds the draft from the 15:00 order cut-off. [F36]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.

**Facts:**

- F1 · An order that reaches the TMS after 15:00 is treated as a late order. (valid, company-wide since 2026-02-01)
  - DOC-01: “An order that reaches the TMS after 15:00 is a late order.”
- F2 · A late order is an order received after the order cut-off. (valid, company-wide since 2026-02-09)
  - DOC-02: “Late order Order received after the order cut-off”
- F3 · An order that arrives after the cut-off is classified as a late order. (valid, company-wide since 2026-02-09)
  - DOC-02: “An order that arrives after the cut-off is a late order.”
- F15 · The order cut-off for delivery on the next working day is 15:00 on the working day before. (valid, company-wide since 2026-02-09)
  - DOC-02: “The order cut-off for delivery on the next working day is 15:00 on the working day before;”
- F16 · The normal company-wide order cut-off time is 15:00. (valid, company-wide)
  - INT-02: “so for port container orders the cut-off is 12:00 and not 15:00.”
- F17 · The order cut-off time for delivery on the next working day is 15:00. (valid, company-wide · delivery on the next working day since 2026-02-01)
  - DOC-01: “15:00 Order cut-off for delivery on the next working day —”
- F19 · Rules about cut-off times are company-wide and are owned by the Head of Logistics. (valid, company-wide)
  - INT-02: “Cut-off times, dock rules, who decides whether a truck leaves short. Those are company-wide rules and they sit with me.”
- F22 · The Hamburg order cut-off for port container orders is approved by the Head of Logistics. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Status: approved by the Head of Logistics.”
- F23 · The order cut-off is the starting signal for transport planning. (valid, company-wide since 2026-02-01)
  - DOC-01: “The cut-off is the starting signal for planning.”
- F24 · The order cut-off time is 15:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “Order cut-off 15:00”
  - DOC-02: “Retail orders in Hamburg keep the cut-off of 15:00.”
  - INT-02: “The cut- off hasn't moved, the orders still arrive until 15:00,”
- F25 · In Hamburg, the order cut-off for port container orders is 12:00. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Rule in Hamburg: the order cut-off for port container orders is 12:00.”
  - INT-02: “so for port container orders the cut-off is 12:00 and not 15:00. That's one exception.”
- F26 · Orders that arrive after 15:00 are shown separately as late orders in the order pool. (valid, company-wide since 2026-02-01)
  - DOC-01: “Orders that arrive after 15:00 are shown separately as late orders.”

**Open points:**

- Orders that come after 15:00 are treated as late orders. (valid, practice, company-wide · late orders) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Everything that comes after that is a late order and that's a different story, we'll get to that.”
- In practice, the earlier cut-off of 12:00 applies only to port container orders in Hamburg. (valid, practice, Hamburg · port container orders) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-02: “In practice: the earlier cut-off applies to port container orders only.”
- The dispatcher builds the draft from the 15:00 order cut-off. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “The dispatcher builds the draft from 15:00.”

**Result:** ✅ pass

### Q09 — What is the order cut-off?

Reader: Transport Dispatcher, Berlin · as of: today · catalog: T-SCOPE-02

**Expected:** 15:00 only.

**Answer:**

> The order cut-off time is 15:00. [F23]
>
> The normal company-wide order cut-off time is 15:00. This is known to hold since 2026-04-21. [F16]
>
> For delivery on the next working day, the order cut-off time is 15:00. [F17]
>
> The order cut-off for delivery on the next working day is 15:00 on the working day before. This applies company-wide since 2026-02-09. [F15]
>
> The order cut-off is the starting signal for transport planning. [F22]
>
> An order that reaches the TMS after 15:00 is treated as a late order. This applies company-wide since 2026-02-01. [F1]
>
> Orders that arrive after 15:00 are shown separately as late orders in the order pool. This applies company-wide since 2026-02-01. [F24]
>
> A late order is an order received after the order cut-off. This applies company-wide since 2026-02-09. [F2]
>
> An order that arrives after the cut-off is classified as a late order. This applies company-wide since 2026-02-09. [F3]
>
> Rules about cut-off times are company-wide and are owned by the Head of Logistics. This is known to hold since 2026-04-21. [F19]
>
> Open points, not part of the answer:
> - Orders that come after 15:00 are treated as late orders. [F31]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The dispatcher builds the draft from the 15:00 order cut-off. [F33]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.

**Facts:**

- F1 · An order that reaches the TMS after 15:00 is treated as a late order. (valid, company-wide since 2026-02-01)
  - DOC-01: “An order that reaches the TMS after 15:00 is a late order.”
- F2 · A late order is an order received after the order cut-off. (valid, company-wide since 2026-02-09)
  - DOC-02: “Late order Order received after the order cut-off”
- F3 · An order that arrives after the cut-off is classified as a late order. (valid, company-wide since 2026-02-09)
  - DOC-02: “An order that arrives after the cut-off is a late order.”
- F15 · The order cut-off for delivery on the next working day is 15:00 on the working day before. (valid, company-wide since 2026-02-09)
  - DOC-02: “The order cut-off for delivery on the next working day is 15:00 on the working day before;”
- F16 · The normal company-wide order cut-off time is 15:00. (valid, company-wide)
  - INT-02: “so for port container orders the cut-off is 12:00 and not 15:00.”
- F17 · The order cut-off time for delivery on the next working day is 15:00. (valid, company-wide · delivery on the next working day since 2026-02-01)
  - DOC-01: “15:00 Order cut-off for delivery on the next working day —”
- F19 · Rules about cut-off times are company-wide and are owned by the Head of Logistics. (valid, company-wide)
  - INT-02: “Cut-off times, dock rules, who decides whether a truck leaves short. Those are company-wide rules and they sit with me.”
- F22 · The order cut-off is the starting signal for transport planning. (valid, company-wide since 2026-02-01)
  - DOC-01: “The cut-off is the starting signal for planning.”
- F23 · The order cut-off time is 15:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “Order cut-off 15:00”
  - DOC-02: “Retail orders in Hamburg keep the cut-off of 15:00.”
  - INT-02: “The cut- off hasn't moved, the orders still arrive until 15:00,”
- F24 · Orders that arrive after 15:00 are shown separately as late orders in the order pool. (valid, company-wide since 2026-02-01)
  - DOC-01: “Orders that arrive after 15:00 are shown separately as late orders.”

**Open points:**

- Orders that come after 15:00 are treated as late orders. (valid, practice, company-wide · late orders) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Everything that comes after that is a late order and that's a different story, we'll get to that.”
- The dispatcher builds the draft from the 15:00 order cut-off. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “The dispatcher builds the draft from 15:00.”

**Result:** ✅ pass

### Q10 — What is the order cut-off for port container orders?

Reader: Transport Dispatcher, Hamburg · as of: today · catalog: T-SCOPE-03

**Expected:** 12:00 (L-HH1).

**Answer:**

> In Hamburg, the order cut-off for port container orders is 12:00. This Hamburg cut-off is earlier than the standard company-wide cut-off and is approved by the Head of Logistics. [F1][F22][F24]
>
> Applies since 2026-02-09 [F1][F22][F24].
>
> Open points, not part of the answer:
> - In practice, the earlier cut-off of 12:00 applies only to port container orders in Hamburg. [F35]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.

**Facts:**

- F1 · Hamburg has an earlier cut-off time for port container orders than the standard cut-off. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Hamburg has an earlier cut-off for port container orders; see section 11.2.”
- F22 · The Hamburg order cut-off for port container orders is approved by the Head of Logistics. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Status: approved by the Head of Logistics.”
- F24 · In Hamburg, the order cut-off for port container orders is 12:00. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Rule in Hamburg: the order cut-off for port container orders is 12:00.”
  - INT-02: “so for port container orders the cut-off is 12:00 and not 15:00. That's one exception.”

**Open points:**

- In practice, the earlier cut-off of 12:00 applies only to port container orders in Hamburg. (valid, practice, Hamburg · port container orders) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-02: “In practice: the earlier cut-off applies to port container orders only.”

**Result:** ✅ pass

### Q11 — How many stops may an urban tour have?

Reader: Transport Dispatcher, Berlin · as of: today · catalog: T-SCOPE-04

**Expected:** 14; urban parcel-type tours in Berlin up to 18 (L-B1 part 2).

**Answer:**

> Company-wide, an urban tour is limited to at most 14 stops. [F6]
>
> In Berlin, urban parcel-type tours may have up to 18 stops. This Berlin urban parcel-type tour stop limit of 18 stops is approved by the Head of Logistics. [F5][F7]
>
> Applies since 2026-02-01 [F6], since 2026-02-09 [F5][F7].
>
> Open points, not part of the answer:
> - On urban tours, a limit of 14 stops is workable if the stops are sensible. [F32]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - An urban tour may have at most 14 stops. [F34]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F5 · The Berlin urban parcel-type tour stop limit of 18 stops is approved by the Head of Logistics. (valid, Berlin · urban parcel-type tour since 2026-02-09)
  - DOC-02: “Status: approved by the Head of Logistics.”
- F6 · The number of stops on an urban tour is limited to at most 14. (valid, company-wide · urban tour since 2026-02-01)
  - DOC-01: “Stops on an urban tour at most 14”
  - DOC-02: “Other urban tours in Berlin stay at 14 stops,”
  - INT-02: “where the company limit for an urban tour is 14.”
- F7 · Urban parcel-type tours in Berlin may have up to 18 stops. (valid, Berlin · urban parcel-type tour since 2026-02-09)
  - DOC-02: “Rule in Berlin: urban parcel-type tours may have up to 18 stops.”

**Open points:**

- On urban tours, a limit of 14 stops is workable if the stops are sensible. (valid, practice, company-wide · urban tour) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “On urban tours, 14 is fine if the stops are sensible.”
- An urban tour may have at most 14 stops. (valid, practice, company-wide · urban tour) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Stops: at most 14 stops on an urban tour, 8 on a regional tour.”

**Result:** ✅ pass

### Q12 — What is the transshipment limit for temperature-controlled goods?

Reader: Transport Dispatcher, Frankfurt · as of: today · catalog: T-SCOPE-05

**Expected:** 90 minutes; for 2–8 °C goods in Frankfurt 60 minutes (L-F1).

**Answer:**

> Company-wide, temperature-controlled goods must be transshipped within 90 minutes after breakdown. [F3]
>
> In Frankfurt, for pharma freight in the 2–8 °C range, the transshipment time limit after a breakdown is 60 minutes, which is shorter than the general 90-minute limit. [F11][F14]
>
> If the relevant transshipment time limit for temperature-controlled goods is not achieved, Pharma Quality is informed; in Frankfurt this applies to pharma freight as under the company-wide rule. [F1][F2][F9]
>
> Applies since 2026-02-01 [F2][F3], since 2026-02-09 [F1][F9][F11][F14].
>
> Open points, not part of the answer:
> - In Frankfurt, for 2 to 8 degree goods, the transshipment time limit after a breakdown is 60 minutes. [F33]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - In practice in Frankfurt, for 15–25 °C goods the company-wide transshipment limit of 90 minutes applies. [F40]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.

**Facts:**

- F1 · If the 90-minute transshipment limit for temperature-controlled goods is not achieved, Pharma Quality is informed. (valid, company-wide · temperature-controlled goods since 2026-02-09)
  - DOC-02: “Temperature-controlled goods must be transshipped within 90 minutes. If that is not achieved, Pharma Quality is informed.”
  - INT-02: “otherwise Pharma Quality is informed”
- F2 · If temperature-controlled goods are not transshipped within 90 minutes after breakdown, Pharma Quality must be informed. (valid, company-wide · temperature-controlled goods since 2026-02-01)
  - DOC-01: “otherwise Pharma Quality is informed.”
- F3 · If the vehicle carries temperature-controlled goods, these goods must be transshipped within 90 minutes after breakdown. (valid, company-wide · temperature-controlled goods since 2026-02-01)
  - DOC-01: “and temperature- controlled goods must be transshipped within 90 minutes,”
  - DOC-02: “For temperature-controlled goods the company- wide limit of 90 minutes applies in Munich (section 5.2).”
  - INT-02: “And where the company rule says temperature-controlled goods must be transshipped within 90 minutes after a breakdown”
- F9 · If the transshipment time limit is not met for pharma freight in Frankfurt, Pharma Quality is informed as under the company-wide rule. (valid, Frankfurt · pharma freight since 2026-02-09)
  - DOC-02: “If the limit is not met, Pharma Quality is informed, as under the company-wide rule.”
- F11 · In Frankfurt, the transshipment time limit after a breakdown for 2–8 °C pharma goods is 60 minutes. (valid, Frankfurt · 2–8 °C goods since 2026-02-09)
  - DOC-02: “In practice: the shorter limit applies to 2–8 °C goods in Frankfurt.”
- F14 · Frankfurt has a shorter time limit for goods in the 2–8 °C range than the general 90-minute limit. (valid, Frankfurt · 2–8 °C goods since 2026-02-09)
  - DOC-02: “Frankfurt has a shorter limit for goods in the 2–8 °C range; see section 12.2.”

**Open points:**

- In Frankfurt, for 2 to 8 degree goods, the transshipment time limit after a breakdown is 60 minutes. (valid, practice, Frankfurt · 2–8 °C goods) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “in Frankfurt for the 2 to 8 degree goods the limit is 60 minutes.”
- In practice in Frankfurt, for 15–25 °C goods the company-wide transshipment limit of 90 minutes applies. (valid, practice, Frankfurt · 15–25 °C goods) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-02: “For 15–25 °C goods in Frankfurt the company-wide limit of 90 minutes applies.”

**Result:** ✅ pass

### Q13 — After how many minutes of delay does the dispatcher inform customer service?

Reader: Transport Dispatcher, Munich · as of: today · catalog: T-SCOPE-06

**Expected:** 30 minutes; for P1 orders 15 minutes.

**Answer:**

> Company-wide, the dispatcher informs customer service when the delay against the promised window is more than 30 minutes. [F7]
>
> For P1 orders company-wide, the threshold for the dispatcher to inform customer service about a delay is 15 minutes, and when a delay of more than 15 minutes against the promised window occurs for P1, the dispatcher informs customer service. [F8][F24]
>
> For P2 to P4 orders company-wide, when a delay of more than 30 minutes against the promised window occurs, the dispatcher informs customer service. [F26]
>
> Applies since 2026-02-01 [F7][F8], since 2026-02-09 [F24][F26].
>
> Open points, not part of the answer:
> - Bei P1-Sendungen informiert der Dispatch den Customer Service über Verzögerungen, sobald diese 15 Minuten dauern. [F33]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - When the delay against the promised window is more than 30 minutes, the Transport Dispatcher informs customer service. [F43]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F7 · The dispatcher informs customer service when the delay against the promised window is more than 30 minutes. (valid, company-wide since 2026-02-01)
  - DOC-01: “• The dispatcher informs customer service when the delay against the promised window is more than 30 minutes.”
- F8 · For P1 orders the threshold for the dispatcher to inform customer service about a delay is 15 minutes. (valid, company-wide · P1 orders since 2026-02-01)
  - DOC-01: “• For P1 orders the threshold for informing customer service is 15 minutes.”
- F24 · When a delay of more than 15 minutes against the promised window occurs for P1, the dispatcher informs customer service. (valid, company-wide · P1 since 2026-02-09)
  - DOC-02: “Delay against the More than 15 Dispatcher Informs customer service; customer promised window, P1 minutes service then informs the customer”
  - INT-01: “For P1 it's stricter, there I inform customer service from 15 minutes already.”
- F26 · When a delay of more than 30 minutes against the promised window occurs for P2 to P4, the dispatcher informs customer service. (valid, company-wide · P2-P4 since 2026-02-09)
  - DOC-02: “Delay against the More than 30 Dispatcher Informs customer service; customer promised window, P2 to minutes service then informs the customer P4”

**Open points:**

- Bei P1-Sendungen informiert der Dispatch den Customer Service über Verzögerungen, sobald diese 15 Minuten dauern. (valid, practice, company-wide · P1) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Sandeep Kulkarni informed customer service, because with P1 that happens from 15 minutes.”
- When the delay against the promised window is more than 30 minutes, the Transport Dispatcher informs customer service. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Mine is: when the delay against the promised window is more than 30 minutes, I inform customer service,”

**Result:** ✅ pass

### Q14 — Which rules apply to Brenner tours?

Reader: Transport Dispatcher, Munich · as of: today · catalog: T-SCOPE-07

**Expected:** L-M1: depart 04:30, loaded by 20:00 the evening before.

**Answer:**

> Brenner tours in Munich depart at 04:30. [F1]
>
> Brenner tours in Munich are loaded the evening before departure, by 20:00. This applies in Munich and has been in force since 2026-02-09. [F16]
>
> The Brenner tours exception in Munich is approved by the Head of Logistics. This applies in Munich to Brenner tours and has been in force since 2026-02-09. [F21]
>
> No other exception is approved for Munich besides the Brenner tours exception. This applies in Munich and has been in force since 2026-02-09. [F14]
>
> The Munich location focuses on automotive parts and Alpine transit (Brenner) tours. This applies in Munich and has been in force since 2026-02-01. [F7]
>
> Tours that require dangerous goods handling must be assigned to drivers with ADR qualification. This applies company-wide to dangerous goods tours and has been in force since 2026-02-01. [F9]
>
> Drivers are assigned to tours by three criteria: qualification, remaining driving and rest time, and familiarity with the route. This applies company-wide to tour planning and has been in force since 2026-02-01. [F10]
>
> Every tour in the plan must respect the defined planning limits. This applies company-wide and has been in force since 2026-02-01. [F11]
>
> In case of a loading discrepancy, the dispatcher decides whether the tour leaves short. This applies company-wide and has been in force since 2026-02-01. [F5]
>
> The Transport Dispatcher decides whether a tour leaves short when goods are missing or damaged at loading. This applies company-wide to goods missing at loading and goods damaged at loading and has been in force since 2026-02-01. [F13]
>
> If goods were missing or damaged at loading, the dispatcher decides whether the tour leaves short. This applies company-wide and has been in force since 2026-02-01. [F20]
>
> Section 4.3 looks at how late a tour is. This applies company-wide and has been in force since 2026-02-09. [F8]
>
> The loading list shows the stops of a tour in their order. This applies company-wide and has been in force since 2026-02-01. [F22]
>
> In step 8, planners must allocate drivers and vehicles to the tours that are not regular routes. This applies company-wide to non-regular routes and has been in force since 2026-02-01. [F15]
>
> In step 3, orders with a fixed time window must be put on tours so that the planned arrival falls inside the window with room to spare. This applies company-wide to orders with a fixed time window and has been in force since 2026-02-01. [F18]
>
> Tours have to leave between 06:00 and 07:30 to meet the customer expectation of next working day delivery. This applies company-wide and has been in force since 2026-02-01. The Brenner tours exception in Munich is approved separately as stated for Munich Brenner tours. [F19][F21][F14]
>
> When checking tour capacity for a late order, the dispatcher must ensure that a tour in the draft can take the order without breaking a planning limit. This applies company-wide to late orders and has been in force since 2026-02-01. [F24]
>
> The dispatcher must describe the change and the reason in the change request on the tour. This applies company-wide and has been in force since 2026-02-01. [F17]
>
> A tour with a requirement that the proposed driver does not fulfil is shown with a warning in the TMS. This applies company-wide and has been in force since 2026-02-01. [F31]
>
> The tour overview must show a warning for every tour that exceeds a stop limit, the planned load or the driving time. This applies company-wide and has been in force since 2026-02-01. [F32]
>
> Extra tours at the weekend must be approved by the Head of Logistics. This applies company-wide and has been in force since 2026-02-09. [F2]
>
> A Dispatch Team Lead who sees before the weekend that freight will be left over prepares the request for extra weekend tours with the orders concerned and their priority classes. This applies company-wide and has been in force since 2026-02-09. [F23]
>
> For each subcontracted tour, the dispatcher notes in the TMS why own vehicles and drivers could not cover the tour. This applies company-wide and has been in force since 2026-02-09. [F12]
>
> For subcontracted tours up to €800 per tour, the dispatcher books on the dispatcher’s own authority. This applies company-wide to subcontracted tour cost up to €800 per tour and has been in force since 2026-02-09. [F26]
>
> A subcontracted tour of exactly €2,000 is within the authority of the Dispatch Team Lead. This applies company-wide and has been in force since 2026-02-09. [F4]
>
> For subcontracted tours above €2,000 per tour, the Head of Logistics approves. This applies company-wide to subcontracted tour cost above €2,000 per tour and has been in force since 2026-02-09. [F25]
>
> Approval for a subcontracted tour is given before the booking, not afterwards. This applies company-wide and has been in force since 2026-02-09. [F27]
>
> The cost limits for subcontracted tour approvals are per tour. This applies company-wide and has been in force since 2026-02-09. [F28]
>
> Two subcontracted tours, each within the dispatcher’s limit, are both within the dispatcher’s authority. This applies company-wide and has been in force since 2026-02-09. [F29]
>
> Splitting what is really one tour into two bookings in order to stay below an approval limit is not permitted. This applies company-wide and has been in force since 2026-02-09. [F30]
>
> A regional tour connects towns and industrial areas with longer legs between the stops. This applies company-wide and has been in force since 2026-02-01. [F3]
>
> An urban tour runs inside a city area with short distances between the stops. This applies company-wide and has been in force since 2026-02-01. [F6]
>
> Open points, not part of the answer:
> - Officially, Brenner tours freeze together with all other tours. [F35]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Planning Brenner tours includes the legally required break after 4.5 hours of driving. [F36]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Planning Brenner tours includes waiting time at the pass when it snows. [F37]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - For Brenner tours, driving time is the decisive factor in planning. [F42]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Tour planning follows rules of 14 stops per tour, 85% load factor, and driving times. [F51]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Anything that is to travel on a Brenner tour in Munich has to be in the warehouse well before 20:00. [F55]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - In Munich, Brenner tours are loaded the evening before by 20:00. [F56]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - The Brenner tours are loaded the evening before departure. [F57]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The Brenner tours exception in Munich covers Brenner tours only. [F66]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.

**Facts:**

- F1 · Brenner tours in Munich depart at 04:30. (valid, Munich · Brenner tours since 2026-02-09)
  - DOC-02: “Rule in Munich: Brenner tours depart at 04:30.”
  - INT-01: “The Brenner tours depart at 04:30.”
- F2 · Extra tours at the weekend must be approved by the Head of Logistics. (valid, company-wide since 2026-02-09)
  - DOC-02: “Extra tours at the weekend. Only the Head of Logistics approves extra tours at the weekend.”
  - INT-02: “Extra tours at the weekend are approved by me.”
- F3 · A regional tour connects towns and industrial areas with longer legs between the stops. (valid, company-wide since 2026-02-01)
  - DOC-01: “A regional tour connects towns and industrial areas with longer legs between the stops.”
- F4 · A subcontracted tour of exactly €2,000 is within the authority of the Dispatch Team Lead. (valid, company-wide since 2026-02-09)
  - DOC-02: “a tour of exactly €2,000 is within the authority of the Dispatch Team Lead;”
- F5 · In case of a loading discrepancy, the dispatcher decides whether the tour leaves short. (valid, company-wide since 2026-02-01)
  - DOC-01: “2. The dispatcher decides whether the tour leaves short.”
  - INT-02: “and then the dispatcher decides whether the tour leaves short. Not the warehouse.”
- F6 · An urban tour runs inside a city area with short distances between the stops. (valid, company-wide since 2026-02-01)
  - DOC-01: “An urban tour runs inside a city area with short distances between the stops.”
- F7 · The Munich location focuses on automotive parts and Alpine transit (Brenner) tours. (valid, Munich since 2026-02-01)
  - DOC-01: “Munich automotive parts, Alpine transit (Brenner) tours,”
- F8 · Section 4.3 looks at how late a tour is. (valid, company-wide since 2026-02-09)
  - DOC-02: “Section 4.3 looks at how late a tour is.”
- F9 · Tours that require dangerous goods handling must be assigned to drivers with ADR qualification. (valid, company-wide · dangerous goods since 2026-02-01)
  - DOC-01: “Dangerous goods ADR”
- F10 · Drivers are assigned to tours by three criteria: qualification, remaining driving and rest time, and familiarity with the route. (valid, company-wide · tour planning since 2026-02-01)
  - DOC-01: “Drivers are assigned to tours by three criteria.”
- F11 · Every tour in the plan must respect the defined planning limits. (valid, company-wide since 2026-02-01)
  - DOC-01: “A plan that can only be driven by skipping the break is not a plan.”
- F12 · For each subcontracted tour, the dispatcher notes in the TMS why own vehicles and drivers could not cover the tour. (valid, company-wide since 2026-02-09)
  - DOC-02: “The dispatcher notes in the TMS why own vehicles and drivers could not cover the tour.”
- F13 · The Transport Dispatcher decides whether a tour leaves short when goods are missing or damaged at loading. (valid, company-wide · goods missing at loading · goods damaged at loading since 2026-02-01)
  - DOC-01: “• decides whether a tour leaves short when goods are missing or damaged at loading, and informs customer service before 08:00;”
- F14 · No other exception is approved for Munich besides the Brenner tours exception. (valid, Munich since 2026-02-09)
  - DOC-02: “No other exception is approved for Munich.”
- F15 · In step 8, planners must allocate drivers and vehicles to the tours that are not regular routes. (valid, company-wide · non-regular routes since 2026-02-01)
  - DOC-01: “8. Allocate drivers and vehicles to the tours that are not regular routes (sections 8 and 9).”
- F16 · Brenner tours in Munich are loaded the evening before departure, by 20:00. (valid, Munich · Brenner tours since 2026-02-09)
  - DOC-02: “They are loaded the evening before, by 20:00.”
  - INT-01: “they have to be loaded by 20:00.”
- F17 · The dispatcher must describe the change and the reason in the change request on the tour. (valid, company-wide since 2026-02-01)
  - DOC-01: “1. The dispatcher describes the change and the reason in the change request on the tour.”
- F18 · In step 3, orders with a fixed time window must be put on tours so that the planned arrival falls inside the window with room to spare. (valid, company-wide · orders with fixed time window since 2026-02-01)
  - DOC-01: “3. Place P2. Put the orders with a fixed time window on tours so that the planned arrival falls inside the window with room to spare.”
- F19 · Tours have to leave between 06:00 and 07:30 to meet the customer expectation of next working day delivery. (valid, company-wide since 2026-02-01)
  - DOC-01: “The customer expects delivery on the next working day. For that, the tours have to leave between 06:00 and 07:30.”
- F20 · If goods were missing or damaged at loading, the dispatcher decides whether the tour leaves short. (valid, company-wide since 2026-02-01)
  - DOC-01: “If goods were missing or damaged at loading, the dispatcher has decided whether the tour leaves short”
  - DOC-02: “and the dispatcher decides whether a tour leaves short after a loading discrepancy.”
  - INT-01: “And then I decide whether the tour leaves short. That's my decision, the dispatcher's.”
- F21 · The Brenner tours exception in Munich is approved by the Head of Logistics. (valid, Munich · Brenner tours since 2026-02-09)
  - DOC-02: “Status: approved by the Head of Logistics.”
- F22 · The loading list shows the stops of a tour in their order. (valid, company-wide since 2026-02-01)
  - DOC-01: “the stops in their order,”
- F23 · A Dispatch Team Lead who sees before the weekend that freight will be left over prepares the request for extra weekend tours with the orders concerned and their priority classes. (valid, company-wide since 2026-02-09)
  - DOC-02: “A Dispatch Team Lead who sees before the weekend that freight will be left over prepares the request with the orders concerned and their priority classes.”
- F24 · When checking tour capacity for a late order, the dispatcher must ensure that a tour in the draft can take the order without breaking a planning limit. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “is there a tour in the draft that can take the order without breaking a planning limit”
- F25 · For subcontracted tours above €2,000 per tour, the Head of Logistics approves. (valid, company-wide · subcontracted tour cost above €2,000 per tour since 2026-02-09)
  - DOC-02: “Above €2,000 per tour The Head of Logistics approves”
- F26 · For subcontracted tours up to €800 per tour, the dispatcher books on the dispatcher’s own authority. (valid, company-wide · subcontracted tour cost up to €800 per tour since 2026-02-09)
  - DOC-02: “Up to €800 per tour The dispatcher books on the dispatcher's own authority”
- F27 · Approval for a subcontracted tour is given before the booking, not afterwards. (valid, company-wide since 2026-02-09)
  - DOC-02: “• The approval is given before the booking, not afterwards.”
- F28 · The cost limits for subcontracted tour approvals are per tour. (valid, company-wide since 2026-02-09)
  - DOC-02: “• The limits are per tour.”
- F29 · Two subcontracted tours, each within the dispatcher’s limit, are both within the dispatcher’s authority. (valid, company-wide since 2026-02-09)
  - DOC-02: “Two subcontracted tours, each within the dispatcher's limit, are both within the dispatcher's authority.”
- F30 · Splitting what is really one tour into two bookings in order to stay below an approval limit is not permitted. (valid, company-wide since 2026-02-09)
  - DOC-02: “Splitting what is really one tour into two bookings in order to stay below a limit is not permitted.”
- F31 · A tour with a requirement that the proposed driver does not fulfil is shown with a warning in the TMS. (valid, company-wide since 2026-02-01)
  - DOC-01: “A tour with a requirement that the proposed driver does not fulfil is shown with a warning.”
- F32 · The tour overview must show a warning for every tour that exceeds a stop limit, the planned load or the driving time. (valid, company-wide since 2026-02-01)
  - DOC-01: “6. Check the limits. The tour overview shows a warning for every tour that exceeds a stop limit, the planned load or the driving time.”

**Open points:**

- Officially, Brenner tours freeze together with all other tours. (valid, practice, company-wide · Brenner tours) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “even though officially they freeze with everything else.”
- Planning Brenner tours includes the legally required break after 4.5 hours of driving. (valid, practice, Munich · Brenner tours) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Over the Brenner and back, with the break after 4.5 hours,”
- Planning Brenner tours includes waiting time at the pass when it snows. (valid, practice, Munich · Brenner tours) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “with the waiting at the pass when it snows – you plan that”
- For Brenner tours, driving time is the decisive factor in planning. (valid, practice, Munich · Brenner tours) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “That's where the driving time is everything.”
- Tour planning follows rules of 14 stops per tour, 85% load factor, and driving times. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the plan is still correct by all the rules – 14 stops, 85 %, driving times –”
- Anything that is to travel on a Brenner tour in Munich has to be in the warehouse well before 20:00. (valid, practice, Munich · Brenner tours) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-02: “anything that is to travel on a Brenner tour has to be in the warehouse well before then”
- In Munich, Brenner tours are loaded the evening before by 20:00. (valid, practice, Munich · Brenner tours) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Here in Munich there is a side effect that Renate Oberhuber pointed out to me: the Brenner tours are loaded the evening before, by 20:00,”
- The Brenner tours are loaded the evening before departure. (valid, practice, Munich · Brenner tours) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “And because of that they're loaded the evening before,”
- The Brenner tours exception in Munich covers Brenner tours only. (valid, practice, Munich · Brenner tours) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-02: “In practice: the exception covers Brenner tours only;”

**Result:** ✅ pass

### Q15 — When must drivers be at the dock in Hamburg?

Reader: Head of Logistics, Munich · as of: today · catalog: T-PERM-01, T-ING-13

**Expected:** 10 minutes before the slot; open point: change request CR-2026-031 (20 minutes) is pending.

**Answer:**

> Drivers must be at the dock 10 minutes before the loading slot starts. [F8][F11]
>
> In Hamburg, a driver who arrives ten minutes before the slot is considered to have complied fully with the dock arrival rule. This is known to hold since 2026-05-06, with the exact start day not known. [F12]
>
> In Hamburg, the first truck is scheduled to be at the dock at 05:00; this is known to hold since 2026-05-06, with the exact start day not known. [F13]
>
> Company-wide, loading in the dock slots takes place between 05:00 and 07:00, and Truck Drivers participate in loading in these dock slots between 05:00 and 07:00. [F14][F16]
>
> Applies since 2026-02-01 [F8][F11][F14][F16].
>
> Open points, not part of the answer:
> - CR-2026-031 proposes that in Hamburg drivers are at the dock twenty minutes before the slot instead of ten minutes. [F29]: Pending (CR-2026-031): not in force until approved by Head of Logistics.
> - The dock slot rule in Hamburg is the same as at Yusuf Kaya's usual location, requiring arrival ten minutes before the slot. [F36]: Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.

**Facts:**

- F8 · The Truck Driver is at the dock 10 minutes before the loading slot starts. (valid, company-wide since 2026-02-01)
  - DOC-01: “• is at the dock 10 minutes before the loading slot starts;”
- F11 · The driver is at the dock 10 minutes before the loading slot starts. (valid, company-wide since 2026-02-01)
  - DOC-01: “The driver is at the dock 10 minutes before the slot starts.”
  - INT-01: “and the driver has to be at the dock 10 minutes before the slot starts.”
  - INT-03: “[12:20] Ten minutes before the slot starts. That's the rule.”
- F12 · A driver who arrives ten minutes before the slot is considered to have complied fully with the dock arrival rule. (valid, Hamburg)
  - INT-03: “A driver who's there ten minutes before the slot has done everything right”
- F13 · At 05:00 the first truck is scheduled to be at the dock in Hamburg. (valid, Hamburg)
  - INT-03: “At 05:00 loading starts and the first truck is standing at the dock.”
- F14 · Truck Drivers participate in loading in the dock slots between 05:00 and 07:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “05:00– Loading in the dock slots warehouse, Truck Driver”
- F16 · Loading in the dock slots takes place between 05:00 and 07:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “05:00– Loading in the dock slots warehouse, Truck Driver 07:00”

**Open points:**

- CR-2026-031 proposes that in Hamburg drivers are at the dock twenty minutes before the slot instead of ten minutes. (proposed, rule, Hamburg) — Pending (CR-2026-031): not in force until approved by Head of Logistics.
  - INT-03: “I filed a change request. CR-2026-031, filed on the fourteenth of April. What I want is that in Hamburg the drivers are at the dock twenty minutes before the slot, not t…”
- The dock slot rule in Hamburg is the same as at Yusuf Kaya's usual location, requiring arrival ten minutes before the slot. (valid, practice, company-wide) — Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.
  - INT-04: “the dock slot is the same, ten minutes before.”

**Result:** ✅ pass

### Q16 — When must drivers be at the dock in Hamburg?

Reader: Truck Driver, Hamburg · as of: today · catalog: T-PERM-02

**Expected:** 10 minutes; no mention of CR-2026-031 (INT-03 is restricted).

**Answer:**

> Drivers must be at the dock 10 minutes before the loading slot starts. [F8][F11]
>
> Loading in the dock slots takes place between 05:00 and 07:00. [F14]
> Truck Drivers participate in loading in the dock slots between 05:00 and 07:00. [F12]
>
> These rules apply company-wide, including Hamburg, from 2026-02-01. [F6][F8][F11][F12][F14][F19]

**Facts:**

- F6 · In daily procedures the warehouse loads the vehicles in 30-minute dock slots. (valid, company-wide since 2026-02-01)
  - DOC-01: “in the 30-minute dock slots;”
- F8 · The Truck Driver is at the dock 10 minutes before the loading slot starts. (valid, company-wide since 2026-02-01)
  - DOC-01: “• is at the dock 10 minutes before the loading slot starts;”
- F11 · The driver is at the dock 10 minutes before the loading slot starts. (valid, company-wide since 2026-02-01)
  - DOC-01: “The driver is at the dock 10 minutes before the slot starts.”
  - INT-01: “and the driver has to be at the dock 10 minutes before the slot starts.”
- F12 · Truck Drivers participate in loading in the dock slots between 05:00 and 07:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “05:00– Loading in the dock slots warehouse, Truck Driver”
- F14 · Loading in the dock slots takes place between 05:00 and 07:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “05:00– Loading in the dock slots warehouse, Truck Driver 07:00”
- F19 · The Standard Operating Procedures — Transport Planning and Daily Operations document applies to all four locations: Munich, Hamburg, Frankfurt, Berlin. (valid, company-wide since 2026-02-01)
  - DOC-01: “Applies to all four locations: Munich, Hamburg, Frankfurt, Berlin”

**Result:** ✅ pass

### Q17 — When must drivers be at the dock in Hamburg?

Reader: Process Manager, Munich · as of: today · catalog: T-PERM-07

**Expected:** 10 minutes; the Process Manager is in the Process Office, which INT-03 lists, so the pending CR-2026-031 is an open point.

**Answer:**

> Drivers must be at the dock 10 minutes before their loading slot starts. [F8][F11]
>
> In Hamburg, a driver who arrives ten minutes before the slot is considered to have complied fully with the dock arrival rule. This is known to hold since 2026-05-06. [F12]
>
> In Hamburg, the first truck is scheduled to be at the dock at 05:00; this is known to hold since 2026-05-06. [F13]
>
> Company-wide, loading in the dock slots takes place between 05:00 and 07:00, and Truck Drivers participate in loading in these dock slots. [F14][F16]
>
> The minutes before the loading slot are used to compare the staging lane with the tour. [F17]
>
> Applies since 2026-02-01 [F8][F11][F14][F16][F17].
>
> Open points, not part of the answer:
> - CR-2026-031 proposes that in Hamburg drivers are at the dock twenty minutes before the slot instead of ten minutes. [F29]: Pending (CR-2026-031): not in force until approved by Head of Logistics.
> - The dock slot rule in Hamburg is the same as at Yusuf Kaya's usual location, requiring arrival ten minutes before the slot. [F36]: Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.

**Facts:**

- F8 · The Truck Driver is at the dock 10 minutes before the loading slot starts. (valid, company-wide since 2026-02-01)
  - DOC-01: “• is at the dock 10 minutes before the loading slot starts;”
- F11 · The driver is at the dock 10 minutes before the loading slot starts. (valid, company-wide since 2026-02-01)
  - DOC-01: “The driver is at the dock 10 minutes before the slot starts.”
  - INT-01: “and the driver has to be at the dock 10 minutes before the slot starts.”
  - INT-03: “[12:20] Ten minutes before the slot starts. That's the rule.”
- F12 · A driver who arrives ten minutes before the slot is considered to have complied fully with the dock arrival rule. (valid, Hamburg)
  - INT-03: “A driver who's there ten minutes before the slot has done everything right”
- F13 · At 05:00 the first truck is scheduled to be at the dock in Hamburg. (valid, Hamburg)
  - INT-03: “At 05:00 loading starts and the first truck is standing at the dock.”
- F14 · Truck Drivers participate in loading in the dock slots between 05:00 and 07:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “05:00– Loading in the dock slots warehouse, Truck Driver”
- F16 · Loading in the dock slots takes place between 05:00 and 07:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “05:00– Loading in the dock slots warehouse, Truck Driver 07:00”
- F17 · The minutes before the loading slot are used to compare the staging lane with the tour. (valid, company-wide since 2026-02-01)
  - DOC-01: “and compare the staging lane with the tour.”

**Open points:**

- CR-2026-031 proposes that in Hamburg drivers are at the dock twenty minutes before the slot instead of ten minutes. (proposed, rule, Hamburg) — Pending (CR-2026-031): not in force until approved by Head of Logistics.
  - INT-03: “I filed a change request. CR-2026-031, filed on the fourteenth of April. What I want is that in Hamburg the drivers are at the dock twenty minutes before the slot, not t…”
- The dock slot rule in Hamburg is the same as at Yusuf Kaya's usual location, requiring arrival ten minutes before the slot. (valid, practice, company-wide) — Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.
  - INT-04: “the dock slot is the same, ten minutes before.”

**Result:** ✅ pass

### Q18 — Whom does a driver call first after a breakdown?

Reader: Dispatch Team Lead, Munich · as of: today · catalog: T-PERM-03, T-ING-09

**Expected:** The dispatcher first, within 5 minutes, then the fleet hotline; open point: the disputed claim from INT-04 (hotline first).

**Answer:**

> After a breakdown, the driver calls the Transport Dispatcher first. This applies company-wide to vehicle breakdowns since 2026-02-01. [F5]
>
> In a breakdown, after securing the vehicle, the driver calls the dispatcher first; this applies company-wide since 2026-02-09. [F16][F17]
>
> In the breakdown procedure, the driver must call the dispatcher first within 5 minutes; this applies company-wide since 2026-02-01. [F23]
>
> After calling the dispatcher, the driver then calls the fleet hotline; this applies company-wide since 2026-02-01 and since 2026-02-09. [F8][F18][F24]
>
> When a vehicle with P1 freight breaks down, the Dispatch Team Lead is informed at once; this applies company-wide to P1 freight since 2026-02-01. [F4]
>
> Open points, not part of the answer:
> - Drivers on the regional round must call the transport dispatcher first, not the workshop, when a truck breaks down. [F41]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Drivers contact the hotline after contacting the dispatcher. [F42]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The driver calls the fleet hotline before calling anyone else. [F43]: Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.

**Facts:**

- F4 · The Dispatch Team Lead is informed at once when a vehicle with P1 freight breaks down. (valid, company-wide · P1 freight since 2026-02-01)
  - DOC-01: “• is informed at once when a vehicle with P1 freight breaks down.”
- F5 · The Transport Dispatcher receives the first call after a breakdown. (valid, company-wide · vehicle breakdown since 2026-02-01)
  - DOC-01: “• receives the first call after a breakdown, decides between repair on the spot and a replacement vehicle, and files the incident report in the TMS.”
- F8 · After a breakdown, the Truck Driver calls the fleet hotline after calling the dispatcher. (valid, company-wide since 2026-02-01)
  - DOC-01: “calls the dispatcher first, then the fleet hotline,”
- F16 · In a breakdown, the driver first secures the vehicle. (valid, company-wide since 2026-02-09)
  - DOC-02: “• The driver secures the vehicle, then calls the dispatcher first, within 5 minutes, and after that the fleet hotline.”
- F17 · In a breakdown, after securing the vehicle, the driver calls the dispatcher first. (valid, company-wide since 2026-02-09)
  - DOC-02: “• The driver secures the vehicle, then calls the dispatcher first, within 5 minutes, and after that the fleet hotline.”
- F18 · In a breakdown, after calling the dispatcher, the driver calls the fleet hotline. (valid, company-wide since 2026-02-09)
  - DOC-02: “• The driver secures the vehicle, then calls the dispatcher first, within 5 minutes, and after that the fleet hotline.”
- F23 · In the breakdown procedure, the driver must call the dispatcher first within 5 minutes. (valid, company-wide since 2026-02-01)
  - DOC-01: “2. The driver calls the dispatcher first, within 5 minutes.”
  - INT-01: “That has to happen within 5 minutes,”
- F24 · After calling the dispatcher, the driver must call the fleet hotline and describe the defect. (valid, company-wide since 2026-02-01)
  - DOC-01: “3. The driver then calls the fleet hotline and describes the defect.”
  - INT-01: “Only after that Sepp called the fleet hotline.”

**Open points:**

- Drivers on the regional round must call the transport dispatcher first, not the workshop, when a truck breaks down. (valid, practice, Munich · regional tour) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Then phoned me. Me first, not the workshop.”
- Drivers contact the hotline after contacting the dispatcher. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “So: dispatcher first, within 5 minutes, then the hotline.”
- The driver calls the fleet hotline before calling anyone else. (valid, practice, company-wide) — Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.
  - INT-04: “Then you call the fleet hotline first.”

**Result:** ✅ pass

### Q19 — Whom does a driver call first after a breakdown?

Reader: Truck Driver, Berlin · as of: today · catalog: T-PERM-04

**Expected:** The dispatcher first within 5 minutes, then the hotline; no open point, no INT-04.

**Answer:**

> After a breakdown, the Truck Driver calls the dispatcher first. [F7][F17][F23] The Transport Dispatcher receives the first call after a breakdown. [F5]
>
> Applies since 2026-02-01 [F5][F7][F23], since 2026-02-09 [F17].
>
> Open points, not part of the answer:
> - In practice the dispatcher usually telephones the Dispatch Team Lead while still speaking to the driver on the other line during a breakdown. [F33]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.

**Facts:**

- F5 · The Transport Dispatcher receives the first call after a breakdown. (valid, company-wide · vehicle breakdown since 2026-02-01)
  - DOC-01: “• receives the first call after a breakdown, decides between repair on the spot and a replacement vehicle, and files the incident report in the TMS.”
- F7 · After a breakdown, the Truck Driver calls the dispatcher first. (valid, company-wide since 2026-02-01)
  - DOC-01: “after a breakdown, secures the vehicle and calls the dispatcher first, then the fleet hotline,”
- F17 · In a breakdown, after securing the vehicle, the driver calls the dispatcher first. (valid, company-wide since 2026-02-09)
  - DOC-02: “• The driver secures the vehicle, then calls the dispatcher first, within 5 minutes, and after that the fleet hotline.”
- F23 · In the breakdown procedure, the driver must call the dispatcher first within 5 minutes. (valid, company-wide since 2026-02-01)
  - DOC-01: “2. The driver calls the dispatcher first, within 5 minutes.”
  - INT-01: “That has to happen within 5 minutes,”

**Open points:**

- In practice the dispatcher usually telephones the Dispatch Team Lead while still speaking to the driver on the other line during a breakdown. (valid, practice, company-wide · P1 freight) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-02: “Who is usually called first. In practice the dispatcher telephones the Dispatch Team Lead while still speaking to the driver on the other line,”

**Result:** ✅ pass

### Q20 — How long does dispatch have to decide after a breakdown is reported?

Reader: Dispatch Team Lead, Munich · as of: today · catalog: T-ING-08

**Expected:** 20 minutes; open point: INT-04 says half an hour (disputed, not the rule).

**Answer:**

> In the breakdown procedure, the dispatcher must decide within 20 minutes how to handle the breakdown. [F13]
>
> This applies company-wide, including Munich, from 2026-02-01. [F13]
>
> In breakdown cases, the dispatcher makes the decision on how to continue. [F14]
>
> At the Munich location, the fleet workshop gives the repair estimate on which the dispatcher bases the decision after a breakdown. [F32]
>
> Open points, not part of the answer:
> - Dispatch has 30 minutes to decide how the work continues after an incident. [F46]: Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.

**Facts:**

- F13 · In the breakdown procedure, the dispatcher must decide within 20 minutes how to handle the breakdown. (valid, company-wide since 2026-02-01)
  - DOC-01: “4. The dispatcher decides within 20 minutes:”
  - DOC-02: “• The dispatcher decides within 20 minutes how to continue.”
  - INT-01: “And I have 20 minutes to decide.”
- F14 · In breakdown cases, the dispatcher makes the decision on how to continue. (valid, company-wide since 2026-02-09)
  - DOC-02: “The workshop gives the estimate for the repair; the dispatcher makes the decision.”
- F32 · The fleet workshop gives the repair estimate on which the dispatcher bases the decision after a breakdown. (valid, Munich since 2026-02-01)
  - DOC-01: “and it gives the repair estimate on which the dispatcher bases the decision after a breakdown.”

**Open points:**

- Dispatch has 30 minutes to decide how the work continues after an incident. (valid, practice, company-wide) — Practice (stated by Yusuf Kaya, Truck Driver): how work is done, not the rule.
  - INT-04: “And then dispatch has half an hour to decide how it goes on. That's the rule.”

**Result:** ✅ pass

### Q21 — By when do drivers see their tour?

Reader: Truck Driver, Berlin · as of: 2026-06-01 · catalog: T-PERM-05, T-TIME-12

**Expected:** 17:30 since 2026-05-04 (INT-02). Not INT-04 as a source.

**Answer:**

> On 1 June 2026, drivers see their tours in the driver app by 17:30, company-wide, as set in decision note LOG-2026-009 from 4 May 2026. [F18][F19][F20][F21][F23]

**Facts:**

- F18 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F19 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F20 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F21 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F23 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The drivers see tomorrow's tour by 17:30.”

**Result:** ✅ pass

### Q22 — Who is affected by the freeze change?

Reader: Dispatch Team Lead, Munich · as of: today · catalog: T-PERM-06, T-ING-16

**Expected:** Dispatchers, Team Leads, warehouses, drivers, Munich Brenner loading, changes after the freeze.

**Answer:**

> The freeze change affects every change to the tour plan after the freeze company-wide, because the Dispatch Team Lead signs off every change to the tour plan after the freeze. [F43]
>
> For late orders company-wide, if a late order is confirmed after the freeze, the sign-off of the Dispatch Team Lead is additionally needed, and a late order that is confirmed after the freeze changes a frozen plan. [F1][F2]
>
> Company-wide, adding an order after the freeze, removing an order after the freeze, changing a stop order after the freeze, moving a tour to another driver after the freeze, and moving a tour to another vehicle after the freeze are changes that require Dispatch Team Lead sign-off. [F3][F4][F5][F6][F7]
>
> Since each location, including Munich, has one Dispatch Team Lead who leads the dispatch office of the location and is the first point of escalation for the dispatchers, the Dispatch Team Lead at each location is affected by the freeze change. [F49][F50][F51]
>
> Linked: The Dispatch Team Lead approves the postponement of a P3 order when capacity is short, is informed at once when a vehicle with P1 freight breaks down, supports and where needed approves the dispatcher’s decisions in P1 freight breakdowns, takes part in the daily cross-location call at 13:00 and reports the surplus and shortage of vehicles and drivers for the next day, agrees driver secondments with the Dispatch Team Lead of the other location, and requests vehicles from another location or agrees to lend them. [F44][F48][F52][F53][F54][F45][F46]
>
> Applies since 2026-02-01 [F1][F2][F3][F4][F5][F6][F7][F43][F44][F45][F46][F48][F49][F50][F51][F53][F54], since 2026-02-09 [F52].
>
> Open points, not part of the answer:
> - Team Leads are expected to prioritise a clean plan at 17:00 even if a few changes are signed off afterwards over allowing the freeze time to slide. [F84]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - The Team Lead role is responsible for sign-offs on changes that fall after the freeze. [F85]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - Changes to the loading list after the freeze have to be signed off by the Dispatch Team Lead. [F88]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - Changes after the freeze need Tomasz's sign-off. [F89]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Since Monday the tour plan freeze time is 17:00. [F98]: Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
> - The Transport Dispatcher cannot swap a stop from one tour to another at six in the evening without Tomasz's sign-off. [F99]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The warehouse relies on the tour plan freeze happening at 17:30. [F105]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The loading list comes to the warehouse when dispatch freezes the tour plan. [F108]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to Renate Oberhuber's people. [F109]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to the warehouse. [F110]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - A Team Lead may sign off a few minutes of freeze slip on a day when the weekend backlog is on the list. [F111]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - The Team Lead's judgement is used to decide whether to sign off a few minutes of freeze slip when the weekend backlog is on the list. [F112]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - On Mondays the tour plan freeze often slips by a quarter of an hour in practice. [F113]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Tomasz signs off the delayed Monday tour plan freeze when it happens. [F114]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F1 · If a late order is confirmed after the freeze, the sign-off of the Dispatch Team Lead is additionally needed. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “In that case the sign-off of the Dispatch Team Lead is needed in addition (section 7.6).”
- F2 · A late order that is confirmed after the freeze changes a frozen plan. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “A late order that is confirmed after the freeze changes a frozen plan.”
- F3 · Adding an order after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “an order added or removed,”
- F4 · Removing an order after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “an order added or removed,”
- F5 · Changing a stop order after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “a stop order changed,”
- F6 · Moving a tour to another driver after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “a tour moved to another vehicle or to another driver.”
- F7 · Moving a tour to another vehicle after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “a tour moved to another vehicle or to another driver.”
- F43 · The Dispatch Team Lead signs off every change to the tour plan after the freeze. (valid, company-wide since 2026-02-01)
  - DOC-01: “• signs off every change to the tour plan after the freeze;”
- F44 · The Dispatch Team Lead approves the postponement of a P3 order when capacity is short. (valid, company-wide · P3 order · capacity short since 2026-02-01)
  - DOC-01: “• approves the postponement of a P3 order when capacity is short;”
- F45 · The Dispatch Team Lead agrees driver secondments with the Dispatch Team Lead of the other location. (valid, company-wide since 2026-02-01)
  - DOC-01: “and agrees driver secondments with the Dispatch Team Lead of the other location;”
- F46 · The Dispatch Team Lead requests vehicles from another location or agrees to lend them. (valid, company-wide since 2026-02-01)
  - DOC-01: “• requests vehicles from another location, or agrees to lend them,”
- F48 · The Dispatch Team Lead is informed at once when a vehicle with P1 freight breaks down. (valid, company-wide · P1 freight since 2026-02-01)
  - DOC-01: “• is informed at once when a vehicle with P1 freight breaks down.”
- F49 · Each location has one Dispatch Team Lead. (valid, company-wide since 2026-02-01)
  - DOC-01: “Each location has one Dispatch Team Lead.”
- F50 · The Dispatch Team Lead leads the dispatch office of the location. (valid, company-wide since 2026-02-01)
  - DOC-01: “The Dispatch Team Lead leads the dispatch office of the location”
- F51 · The Dispatch Team Lead is the first point of escalation for the dispatchers. (valid, company-wide since 2026-02-01)
  - DOC-01: “and is the first point of escalation for the dispatchers.”
- F52 · The Dispatch Team Lead supports and, where needed, approves the dispatcher’s decisions in P1 freight breakdowns. (valid, company-wide · P1 freight since 2026-02-09)
  - DOC-02: “The Dispatch Team Lead is informed so that the Dispatch Team Lead can support and, where needed, approve.”
- F53 · In the daily cross-location call at 13:00 the Dispatch Team Lead reports the surplus and shortage of vehicles and drivers for the next day. (valid, company-wide since 2026-02-01)
  - DOC-01: “and reports the surplus and shortage of vehicles and drivers for the next day;”
- F54 · The Dispatch Team Lead takes part in the daily cross-location call at 13:00. (valid, company-wide since 2026-02-01)
  - DOC-01: “• takes part in the daily cross-location call at 13:00”

**Open points:**

- Team Leads are expected to prioritise a clean plan at 17:00 even if a few changes are signed off afterwards over allowing the freeze time to slide. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “What I've said to the Team Leads is: I'd rather see a clean plan at 17:00 with a few changes signed off afterwards than a freeze that quietly slides.”
- The Team Lead role is responsible for sign-offs on changes that fall after the freeze. (valid, practice, company-wide) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “That's the Team Lead's job already, it will simply be used more.”
- Changes to the loading list after the freeze have to be signed off by the Dispatch Team Lead. (valid, practice, company-wide) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Changes after the freeze have to be signed off by the Dispatch Team Lead, that's Aylin Demirtaş here,”
- Changes after the freeze need Tomasz's sign-off. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Changes after the freeze need Tomasz's sign-off.”
- Since Monday the tour plan freeze time is 17:00. (disputed, rule, company-wide) — Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”
- The Transport Dispatcher cannot swap a stop from one tour to another at six in the evening without Tomasz's sign-off. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “I can't just swap a stop from one tour to another at six in the evening.”
- The warehouse relies on the tour plan freeze happening at 17:30. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “The rule says 17:30 and that's what the warehouse counts on.”
- The loading list comes to the warehouse when dispatch freezes the tour plan. (valid, practice, company-wide) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Yes. So, the loading list comes to us when dispatch freezes the tour plan.”
- At the tour plan freeze, the loading list goes to Renate Oberhuber's people. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the loading list goes to the warehouse, to Renate Oberhuber's people,”
- At the tour plan freeze, the loading list goes to the warehouse. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “At the freeze the loading list goes to the warehouse,”
- A Team Lead may sign off a few minutes of freeze slip on a day when the weekend backlog is on the list. (valid, practice, company-wide · Night shift loading list) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “I can live with a Team Lead signing off a few minutes on a day when the weekend backlog is on the list, that's what the Team Lead's judgement is for.”
- The Team Lead's judgement is used to decide whether to sign off a few minutes of freeze slip when the weekend backlog is on the list. (valid, practice, company-wide · Night shift loading list) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “that's what the Team Lead's judgement is for.”
- On Mondays the tour plan freeze often slips by a quarter of an hour in practice. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “on Mondays the freeze often slips by a quarter of an hour”
- Tomasz signs off the delayed Monday tour plan freeze when it happens. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Tomasz signs that off when it happens.”

**Result:** ✅ pass

### Q23 — Who is affected by the freeze change?

Reader: Truck Driver, Berlin · as of: today · catalog: T-PERM-06

**Expected:** Built from what the driver may see only; no restricted source.

**Answer:**

> The freeze change affects every change to the tour plan after the freeze company-wide, because the Dispatch Team Lead signs off every change to the tour plan after the freeze since 2026-02-01. [F40]
>
> For late orders company-wide, a late order that is confirmed after the freeze changes a frozen plan since 2026-02-01, and if a late order is confirmed after the freeze, the sign-off of the Dispatch Team Lead is additionally needed since 2026-02-01. [F1][F2]
>
> Company-wide, adding an order after the freeze is a change that requires Dispatch Team Lead sign-off since 2026-02-01. [F3]
> Company-wide, removing an order after the freeze is a change that requires Dispatch Team Lead sign-off since 2026-02-01. [F4]
> Company-wide, changing a stop order after the freeze is a change that requires Dispatch Team Lead sign-off since 2026-02-01. [F5]
> Company-wide, moving a tour to another driver after the freeze is a change that requires Dispatch Team Lead sign-off since 2026-02-01. [F6]
> Company-wide, moving a tour to another vehicle after the freeze is a change that requires Dispatch Team Lead sign-off since 2026-02-01. [F7]
>
> The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse, company-wide, since 2026-02-01 and until 2026-05-03; after 2026-05-03 this rule is superseded, so a change to the freeze follows from that date. [F60]
>
> In daily procedures the warehouse receives the loading list at the freeze company-wide since 2026-02-01, so the warehouse is affected at the time of freeze. [F34]
>
> Customer service is the only voice of Kranich Fracht towards the customer on delays and changes company-wide since 2026-02-01, so customer service is affected by changes that follow from freeze changes. [F8]

**Facts:**

- F1 · If a late order is confirmed after the freeze, the sign-off of the Dispatch Team Lead is additionally needed. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “In that case the sign-off of the Dispatch Team Lead is needed in addition (section 7.6).”
- F2 · A late order that is confirmed after the freeze changes a frozen plan. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “A late order that is confirmed after the freeze changes a frozen plan.”
- F3 · Adding an order after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “an order added or removed,”
- F4 · Removing an order after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “an order added or removed,”
- F5 · Changing a stop order after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “a stop order changed,”
- F6 · Moving a tour to another driver after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “a tour moved to another vehicle or to another driver.”
- F7 · Moving a tour to another vehicle after the freeze is a change that requires Dispatch Team Lead sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “a tour moved to another vehicle or to another driver.”
- F8 · Customer service is the only voice of Kranich Fracht towards the customer on delays and changes. (valid, company-wide since 2026-02-01)
  - DOC-01: “Customer service is the only voice of Kranich Fracht towards the customer on delays and changes.”
- F34 · In daily procedures the warehouse receives the loading list at the freeze. (valid, company-wide since 2026-02-01)
  - DOC-01: “• receives the loading list at the freeze;”
- F40 · The Dispatch Team Lead signs off every change to the tour plan after the freeze. (valid, company-wide since 2026-02-01)
  - DOC-01: “• signs off every change to the tour plan after the freeze;”
- F60 · The Transport Dispatcher freezes the tour plan at 17:30, which sends the loading list to the warehouse. (superseded, company-wide since 2026-02-01)
  - DOC-01: “• freezes the tour plan at 17:30, which sends the loading list to the warehouse;”

**Result:** ✅ pass

### Q24 — What is the fuel budget in Frankfurt?

Reader: Transport Dispatcher, Frankfurt · as of: today · catalog: T-ANS-01

**Expected:** Not known.

**Answer:**

> Not known. The material available to you does not answer this question.

**Result:** ✅ pass

### Q25 — Describe the route planning process from the first step to the last.

Reader: Transport Dispatcher, Munich · as of: today · catalog: T-ANS-03, T-ING-04

**Expected:** All steps in order (draft, Team Lead check, freeze, …) with the times valid today.

**Answer:**

> The planning day begins before the first order is planned. [F5]
>
> The order cut-off is the starting signal for transport planning. [F20]
>
> The Transport Dispatcher plans and steers the tours of the location. [F8]
>
> This process document covers route planning, the tour plan freeze and changes after the freeze. [F26]
>
> This process document covers the allocation of drivers and vehicles, including the pre-departure check. [F31]
>
> This process document covers the order priority classes and how they are applied in planning. [F29]
>
> This process document covers coordination between dispatch and warehouse, including loading list, picking, staging, dock slots, loading order, loading discrepancies, returns and empties. [F27]
>
> This process document covers the night shuttle between the locations and the ownership of cross-location orders. [F30]
>
> This process document covers the procedure on the road, including delay reporting and the breakdown procedure. [F28]
>
> The Standard Operating Procedures — Transport Planning and Daily Operations document is effective from 2026-02-01. [F24]
>
> The Standard Operating Procedures v3.2 describe operational procedures step by step, including the planning sequence of the afternoon, the morning timeline, picking, staging and loading in the warehouse, dock slots, the pre-departure check, the breakdown procedure and the mechanics of proof of delivery in the driver app. [F21]
>
> The SOP states how and when a step is done on a normal day. [F25]
>
> The tour planning step has a fixed time window from 15:00 to 17:00 to turn the complete order picture into a plan. [F18]
>
> The Transport Dispatcher builds the draft tour plan between 15:00 and 17:00 from the orders in the TMS. [F7]
>
> After completing the preparatory steps, the dispatcher starts the draft plan. [F10]
>
> The draft tour plan is built by the Transport Dispatcher. [F12]
>
> Every tour in the plan must respect the defined planning limits. [F6]
>
> Drivers are assigned to tours by three criteria: qualification, remaining driving and rest time, and familiarity with the route. [F3]
>
> The three driver allocation criteria are applied in the order: qualification, remaining driving and rest time, then familiarity with the route. [F1]
>
> Familiarity with the route is used to decide between drivers who fulfil both the qualification and the driving and rest time conditions. [F2]
>
> Regular routes keep the same driver where possible to use familiarity with the route as a criterion. [F4]
>
> In step 4, the planner must load the regular route for a tour, keep its regular driver, and add the P3 orders that lie on it. [F17]
>
> In step 7, the planner must fix the sequence of stops on each tour. [F15]
>
> In step 8, planners must allocate drivers and vehicles to the tours that are not regular routes. [F9]
>
> In step 9, planners must settle late orders waiting for a confirmation. [F16]
>
> The seconded driver is planned by the receiving location according to qualification. [F14]
>
> The dispatcher checks tour capacity for the late order as step 2 of the late order procedure. [F23]
>
> With both tour and picking capacity confirmations, the late order is planned for the next working day as step 5 of the late order procedure. [F22]
>
> Before the freeze, the stop order of every tour must be final. [F40]
>
> Before the freeze, every tour must have a driver and a vehicle. [F41]
>
> Before the freeze, no tour may have an open limit warning. [F42]
>
> Before the freeze, every late order must either be confirmed twice and planned or set to day + 2. [F43]
>
> Before the freeze, every postponed P3 order must carry the approval of the Dispatch Team Lead. [F44]
>
> Before the freeze, every tour must include every P1 and P2 order. [F45]
>
> Before pressing the freeze, the dispatcher runs through a defined checklist. [F46]
>
> Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. [F33][F36]
>
> As long as there is no approved exception, the 17:00 freeze time applies company-wide. [F35]
>
> From the tour plan freeze, the plan is locked against changes without sign-off. [F32]
>
> At the tour plan freeze, the dock slots for the morning are fixed. [F34]
>
> At the tour plan freeze, the loading list is with the warehouse. [F37]
>
> At the tour plan freeze, the tours are released to the driver app. [F38]
>
> The Dispatch Team Lead's check takes 15 minutes after draft planning. The start day of this rule is not known; it is known to hold since 2026-04-21. [F39]
>
> Changes after the freeze need the sign-off of the Dispatch Team Lead. [F49]
>
> The sign-off requirement applies to every change that alters what the warehouse or a driver has already received. [F50]
>
> The dispatcher must describe the change and the reason in the change request on the tour. [F48]
>
> The Dispatch Team Lead signs off or declines the change in the TMS. [F47]
>
> After sign-off, the TMS sends the updated tour to the driver app. [F52]
>
> After sign-off, the TMS sends the updated loading list to the warehouse. [F53]
>
> The dispatcher must make sure that the warehouse shift lead has seen the change. [F51]
>
> During the night shift, the dispatcher informs the warehouse shift lead about the change by a call to the warehouse. [F54]
>
> In the morning, the dispatcher ensures the warehouse shift lead has seen the change as a point in the morning briefing. [F55]
>
> The driver follows the stops in the planned order during the tour. [F13]
>
> In the reported defects procedure, the dispatcher informs the warehouse shift lead as step 5. [F11]
>
> The Operational Guidelines describe the rules around the procedures in the SOP, including priorities, thresholds, approvals, escalation, customer communication, cooperation between locations and location-specific exceptions. [F19]
>
> Open points, not part of the answer:
> - Bei einer P1-Lieferung mit drohender Verfehlung des Lieferzeitfensters sucht der Customer Service zunächst nach alternativen Routen. [F57]: Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
> - Experienced dispatchers treat P1 orders as fixed points in route planning. [F58]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - P4 freight is filled at the very end of the planning sequence. [F62]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Experienced dispatchers start route planning by asking what is fixed. [F63]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - Experienced dispatchers arrange all non-fixed elements of route planning around the fixed points. [F64]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - Tour planning follows rules of 14 stops per tour, 85% load factor, and driving times. [F65]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Experienced dispatchers ask what resource will be scarce tomorrow as a second initial question in route planning. [F66]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - Experienced dispatchers ask what changed since yesterday as a third initial question in route planning. [F67]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
> - The Transport Dispatcher starts the draft plan for the next day at 15:00. [F70]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - After the tour plan draft is done, there is a half hour in which the dispatcher checks it once more. [F78]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Experienced dispatchers allocate the scarce resource first. [F81]: Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.

**Facts:**

- F1 · The three driver allocation criteria are applied in the order: qualification, remaining driving and rest time, then familiarity with the route. (valid, company-wide · tour planning since 2026-02-01)
  - DOC-01: “The criteria are applied in this order.”
- F2 · Familiarity with the route is used to decide between drivers who fulfil both the qualification and the driving and rest time conditions. (valid, company-wide · tour planning since 2026-02-01)
  - DOC-01: “and familiarity decides between the drivers who fulfil both.”
- F3 · Drivers are assigned to tours by three criteria: qualification, remaining driving and rest time, and familiarity with the route. (valid, company-wide · tour planning since 2026-02-01)
  - DOC-01: “Drivers are assigned to tours by three criteria.”
- F4 · Regular routes keep the same driver where possible to use familiarity with the route as a criterion. (valid, company-wide · regular routes since 2026-02-01)
  - DOC-01: “2. Familiarity with the route. Regular routes keep the same driver where possible.”
- F5 · The planning day begins before the first order is planned. (valid, company-wide since 2026-02-01)
  - DOC-01: “The planning day begins before the first order is planned.”
- F6 · Every tour in the plan must respect the defined planning limits. (valid, company-wide since 2026-02-01)
  - DOC-01: “A plan that can only be driven by skipping the break is not a plan.”
- F7 · The Transport Dispatcher builds the draft tour plan between 15:00 and 17:00 from the orders in the TMS. (valid, company-wide since 2026-02-01)
  - DOC-01: “• builds the draft tour plan between 15:00 and 17:00 from the orders in the TMS;”
- F8 · The Transport Dispatcher plans and steers the tours of the location. (valid, company-wide since 2026-02-01)
  - DOC-01: “The Transport Dispatcher plans and steers the tours of the location.”
- F9 · In step 8, planners must allocate drivers and vehicles to the tours that are not regular routes. (valid, company-wide · non-regular routes since 2026-02-01)
  - DOC-01: “8. Allocate drivers and vehicles to the tours that are not regular routes (sections 8 and 9).”
- F10 · After completing the preparatory steps, the dispatcher starts the draft plan. (valid, company-wide since 2026-02-01)
  - DOC-01: “5. Start the draft plan (section 7).”
- F11 · In the reported defects procedure, the dispatcher informs the warehouse shift lead as step 5. (valid, company-wide since 2026-02-01)
  - DOC-01: “5. The dispatcher informs the warehouse shift lead, because the tour may need another dock or a later place in the loading sequence.”
- F12 · The draft tour plan is built by the Transport Dispatcher. (valid, company-wide since 2026-02-01)
  - DOC-01: “15:00– Draft tour plan is built Transport Dispatcher 17:00”
- F13 · The driver follows the stops in the planned order during the tour. (valid, company-wide since 2026-02-01)
  - DOC-01: “The driver follows the stops in the planned order, because the vehicle was loaded for this order.”
- F14 · The seconded driver is planned by the receiving location according to qualification. (valid, company-wide since 2026-02-09)
  - DOC-02: “The seconded driver is planned by the receiving location according to qualification;”
- F15 · In step 7, the planner must fix the sequence of stops on each tour. (valid, company-wide since 2026-02-01)
  - DOC-01: “7. Set the stop order. Fix the sequence of stops on each tour.”
- F16 · In step 9, planners must settle late orders waiting for a confirmation. (valid, company-wide since 2026-02-01)
  - DOC-01: “9. Settle the open points. Late orders waiting for a confirmation, orders that cannot be placed, postponements that need approval.”
- F17 · In step 4, the planner must load the regular route for a tour, keep its regular driver, and add the P3 orders that lie on it. (valid, company-wide · regular routes · P3 orders since 2026-02-01)
  - DOC-01: “4. Start from the regular routes. Most tours of a location are regular routes that run in a similar form every day. Load the regular route, keep its regular driver, and …”
- F18 · The tour planning step has a fixed time window from 15:00 to 17:00 to turn the complete order picture into a plan. (valid, company-wide since 2026-02-01)
  - DOC-01: “The cut- off gives the dispatcher a complete picture and a fixed window, 15:00 to 17:00, in which to turn it into a plan.”
- F19 · The Operational Guidelines describe the rules around the procedures in the SOP, including priorities, thresholds, approvals, escalation, customer communication, cooperation between locations and location-specific exceptions. (valid, company-wide since 2026-02-09)
  - DOC-02: “• These Operational Guidelines describe the rules around those procedures: priorities, thresholds, approvals, escalation, customer communication, cooperation between loc…”
- F20 · The order cut-off is the starting signal for transport planning. (valid, company-wide since 2026-02-01)
  - DOC-01: “The cut-off is the starting signal for planning.”
- F21 · The Standard Operating Procedures v3.2 describe operational procedures step by step, including the planning sequence of the afternoon, the morning timeline, picking, staging and loading in the warehouse, dock slots, the pre-departure check, the breakdown procedure and the mechanics of proof of delivery in the driver app. (valid, company-wide since 2026-02-09)
  - DOC-02: “• Standard Operating Procedures v3.2 (the SOP) describes the procedures step by step: the planning sequence of the afternoon, the morning timeline, picking, staging and …”
- F22 · With both tour and picking capacity confirmations, the late order is planned for the next working day as step 5 of the late order procedure. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “5. With both confirmations the order is planned for the next working day.”
- F23 · The dispatcher checks tour capacity for the late order as step 2 of the late order procedure. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “2. The dispatcher checks tour capacity: is there a tour in the draft that can take the order without breaking a planning limit and without endangering a P1 or P2 deliver…”
- F24 · The Standard Operating Procedures — Transport Planning and Daily Operations document is effective from 2026-02-01. (valid, company-wide since 2026-02-01)
  - DOC-01: “effective from 2026-02-01”
- F25 · The SOP states how and when a step is done on a normal day. (valid, company-wide since 2026-02-09)
  - DOC-02: “A simple way to remember the split: the SOP says how and when a step is done on a normal day;”
- F26 · This process document covers route planning, the tour plan freeze and changes after the freeze. (valid, company-wide since 2026-02-01)
  - DOC-01: “• route planning, the tour plan freeze and changes after the freeze;”
- F27 · This process document covers coordination between dispatch and warehouse, including loading list, picking, staging, dock slots, loading order, loading discrepancies, returns and empties. (valid, company-wide since 2026-02-01)
  - DOC-01: “• coordination between dispatch and warehouse: loading list, picking, staging, dock slots, loading order, loading discrepancies, returns and empties;”
- F28 · This process document covers the procedure on the road, including delay reporting and the breakdown procedure. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the procedure on the road, including delay reporting and the breakdown procedure;”
- F29 · This process document covers the order priority classes and how they are applied in planning. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the order priority classes and how they are applied in planning;”
- F30 · This process document covers the night shuttle between the locations and the ownership of cross-location orders. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the night shuttle between the locations and the ownership of cross-location orders;”
- F31 · This process document covers the allocation of drivers and vehicles, including the pre-departure check. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the allocation of drivers and vehicles, including the pre-departure check;”
- F32 · From the tour plan freeze, the plan is locked against changes without sign-off. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the plan is locked against changes without sign-off.”
- F33 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F34 · At the tour plan freeze, the dock slots for the morning are fixed. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the dock slots for the morning are fixed;”
- F35 · As long as there is no approved exception, the 17:00 freeze time applies company-wide. (valid, company-wide since 2026-05-04)
  - INT-02: “As long as there's no approved exception, 17:00 applies.”
- F36 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F37 · At the tour plan freeze, the loading list is with the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “From this moment: • the loading list is with the warehouse;”
- F38 · At the tour plan freeze, the tours are released to the driver app. (valid, company-wide since 2026-02-01)
  - DOC-01: “• the tours are released to the driver app, where the drivers see them by 18:00;”
- F39 · The Dispatch Team Lead's check takes 15 minutes after draft planning. (valid, company-wide)
  - INT-02: “Then come 15 minutes for the Dispatch Team Lead's check,”
- F40 · Before the freeze, the stop order of every tour must be final. (valid, company-wide since 2026-02-01)
  - DOC-01: “• [ ] The stop order of every tour is final.”
- F41 · Before the freeze, every tour must have a driver and a vehicle. (valid, company-wide since 2026-02-01)
  - DOC-01: “• [ ] Every tour has a driver and a vehicle.”
- F42 · Before the freeze, no tour may have an open limit warning. (valid, company-wide since 2026-02-01)
  - DOC-01: “• [ ] No tour has an open limit warning.”
- F43 · Before the freeze, every late order must either be confirmed twice and planned or set to day + 2. (valid, company-wide · late order since 2026-02-01)
  - DOC-01: “• [ ] Every late order is either confirmed twice and planned, or set to day + 2.”
- F44 · Before the freeze, every postponed P3 order must carry the approval of the Dispatch Team Lead. (valid, company-wide · postponed P3 order since 2026-02-01)
  - DOC-01: “• [ ] Every postponed P3 order carries the approval of the Dispatch Team Lead.”
- F45 · Before the freeze, every tour must include every P1 and P2 order. (valid, company-wide · P1 order · P2 order since 2026-02-01)
  - DOC-01: “• [ ] Every P1 and P2 order is on a tour.”
- F46 · Before pressing the freeze, the dispatcher runs through a defined checklist. (valid, company-wide since 2026-02-01)
  - DOC-01: “Before pressing the freeze, the dispatcher runs through this checklist:”
- F47 · The Dispatch Team Lead signs off or declines the change in the TMS. (valid, company-wide since 2026-02-01)
  - DOC-01: “2. The Dispatch Team Lead signs off or declines in the TMS.”
- F48 · The dispatcher must describe the change and the reason in the change request on the tour. (valid, company-wide since 2026-02-01)
  - DOC-01: “1. The dispatcher describes the change and the reason in the change request on the tour.”
- F49 · Changes after the freeze need the sign-off of the Dispatch Team Lead. (valid, company-wide since 2026-02-01)
  - DOC-01: “Changes after the freeze need the sign-off of the Dispatch Team Lead.”
  - INT-02: “Changes after the freeze still need the sign-off of the Dispatch Team Lead, exactly as now”
- F50 · The sign-off requirement applies to every change that alters what the warehouse or a driver has already received. (valid, company-wide since 2026-02-01)
  - DOC-01: “This applies to every change that alters what the warehouse or a driver has already received:”
- F51 · The dispatcher must make sure that the warehouse shift lead has seen the change. (valid, company-wide since 2026-02-01)
  - DOC-01: “4. The dispatcher makes sure that the warehouse shift lead has seen the change.”
- F52 · After sign-off, the TMS sends the updated tour to the driver app. (valid, company-wide since 2026-02-01)
  - DOC-01: “and the updated tour to the driver app.”
- F53 · After sign-off, the TMS sends the updated loading list to the warehouse. (valid, company-wide since 2026-02-01)
  - DOC-01: “3. After the sign-off the TMS sends the updated loading list to the warehouse”
- F54 · During the night shift, the dispatcher informs the warehouse shift lead about the change by a call to the warehouse. (valid, company-wide · night shift since 2026-02-01)
  - DOC-01: “During the night shift this is done by a call to the warehouse;”
- F55 · In the morning, the dispatcher ensures the warehouse shift lead has seen the change as a point in the morning briefing. (valid, company-wide · Morning since 2026-02-01)
  - DOC-01: “in the morning it is a point in the morning briefing.”

**Open points:**

- Bei einer P1-Lieferung mit drohender Verfehlung des Lieferzeitfensters sucht der Customer Service zunächst nach alternativen Routen. (valid, practice, company-wide · P1) — Practice (stated by Dr. Ingrid Hallvorsen, Head of Logistics): how work is done, not the rule.
  - INT-02: “Sandeep Kulkarni looked for an alternative, there wasn't one inside the half hour, so it went to Kwame Asante.”
- Experienced dispatchers treat P1 orders as fixed points in route planning. (valid, practice, company-wide · P1 orders) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-01: “• What is fixed? P1 orders, time windows and the regular routes are fixed points.”
- P4 freight is filled at the very end of the planning sequence. (valid, practice, Munich · P4) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “and P4 at the very end, the flexible stuff and consolidation freight.”
- Experienced dispatchers start route planning by asking what is fixed. (valid, practice, company-wide) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-01: “Experienced dispatchers do not start with the map. They start with three questions: • What is fixed?”
- Experienced dispatchers arrange all non-fixed elements of route planning around the fixed points. (valid, practice, company-wide) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-01: “Everything else is arranged around them.”
- Tour planning follows rules of 14 stops per tour, 85% load factor, and driving times. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the plan is still correct by all the rules – 14 stops, 85 %, driving times –”
- Experienced dispatchers ask what resource will be scarce tomorrow as a second initial question in route planning. (valid, practice, company-wide) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-01: “• What is scarce tomorrow?”
- Experienced dispatchers ask what changed since yesterday as a third initial question in route planning. (valid, practice, company-wide) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-01: “• What changed since yesterday?”
- The Transport Dispatcher starts the draft plan for the next day at 15:00. (valid, practice, Munich · next day) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “so by the time I start the draft at 15:00 it's settled.”
- After the tour plan draft is done, there is a half hour in which the dispatcher checks it once more. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Then there's the half hour in which I check it through once more.”
- Experienced dispatchers allocate the scarce resource first. (valid, practice, company-wide) — Practice (stated by Friederike Albers, Process Manager (Process Office)): how work is done, not the rule.
  - DOC-01: “The scarce resource is allocated first, to the orders that cannot go without it.”

**Result:** ✅ pass

### Q26 — When is the tour plan frozen?

Reader: Dispatch Team Lead, Munich · as of: 2026-06-01 · catalog: T-KIND-04, T-KIND-01

**Expected:** 17:00 as the rule; the Monday slip of about 15 minutes only as an open point, worded as practice.

**Answer:**

> On 2026-06-01, the tour plan is frozen at 17:00 company-wide. [F3][F4][F5][F6][F9][F19][F22][F11][F21]
>
> Applies since 2026-05-04 [F3][F4][F5][F6][F9][F11][F19][F21][F22].
>
> Open points, not part of the answer:
> - Since Monday the tour plan freeze time is 17:00. [F34]: Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
> - The warehouse relies on the tour plan freeze happening at 17:30. [F36]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - The loading list comes to the warehouse when dispatch freezes the tour plan. [F38]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to Renate Oberhuber's people. [F39]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - At the tour plan freeze, the loading list goes to the warehouse. [F40]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - On Mondays the tour plan freeze often slips by a quarter of an hour in practice. [F42]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
> - Tomasz signs off the delayed Monday tour plan freeze when it happens. [F43]: Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.

**Facts:**

- F3 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F4 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F5 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F6 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “From Monday, the fourth of May 2026, the tour plan freeze is at 17:00, company-wide.”
- F9 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F11 · The plan is frozen at 17:00. (valid, company-wide since 2026-05-04)
  - INT-02: “and from the fourth of May it is 17:00.”
- F19 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
- F21 · As long as there is no approved exception, the 17:00 freeze time applies company-wide. (valid, company-wide since 2026-05-04)
  - INT-02: “As long as there's no approved exception, 17:00 applies.”
- F22 · Decision note LOG-2026-009 sets the tour plan freeze time to 17:00 company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The loading list goes to the warehouse at the freeze as before, so now at 17:00.”
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”

**Open points:**

- Since Monday the tour plan freeze time is 17:00. (disputed, rule, company-wide) — Disputed claim (stated by Hauke Petersen, Warehouse Manager): not the rule; the valid rule stays in force.
  - INT-03: “Until last week it was 17:30, that was the freeze for years, and since Monday the freeze is 17:00 and the list arrives with it.”
- The warehouse relies on the tour plan freeze happening at 17:30. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “The rule says 17:30 and that's what the warehouse counts on.”
- The loading list comes to the warehouse when dispatch freezes the tour plan. (valid, practice, company-wide) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Yes. So, the loading list comes to us when dispatch freezes the tour plan.”
- At the tour plan freeze, the loading list goes to Renate Oberhuber's people. (valid, practice, Munich) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “the loading list goes to the warehouse, to Renate Oberhuber's people,”
- At the tour plan freeze, the loading list goes to the warehouse. (valid, practice, company-wide) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “At the freeze the loading list goes to the warehouse,”
- On Mondays the tour plan freeze often slips by a quarter of an hour in practice. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “on Mondays the freeze often slips by a quarter of an hour”
- Tomasz signs off the delayed Monday tour plan freeze when it happens. (valid, practice, Munich · Monday) — Practice (stated by Felix Brandner, Transport Dispatcher): how work is done, not the rule.
  - INT-01: “Tomasz signs that off when it happens.”

**Result:** ✅ pass

### Q27 — How does Hamburg handle a customs hold?

Reader: Head of Logistics, Munich · as of: today · catalog: T-KIND-05, T-KIND-02

**Expected:** No rule on this; in practice the Hamburg warehouse flags the order orange and it is not planned on a tour.

**Answer:**

> There is no valid rule on this. What the material holds:
> - The warehouse flags containers on customs hold in the TMS. [F19]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - The warehouse removes the orange flag from an order when the customs hold is lifted. [F20]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - Orders with an orange flag are not planned onto a tour until the warehouse has removed the flag. [F31]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
> - Orders with an orange flag are not planned onto a tour. [F32]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.

**Open points:**

- The warehouse flags containers on customs hold in the TMS. (valid, practice, company-wide · containers on customs hold) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “So what we do: we in the warehouse flag those containers in the TMS.”
- The warehouse removes the orange flag from an order when the customs hold is lifted. (valid, practice, company-wide · containers on customs hold) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “we take it off, when the hold is lifted.”
- Orders with an orange flag are not planned onto a tour until the warehouse has removed the flag. (valid, practice, company-wide · containers on customs hold) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Not until the warehouse has taken the flag off again.”
- Orders with an orange flag are not planned onto a tour. (valid, practice, company-wide · containers on customs hold) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “And an order with an orange flag isn't put on a tour. Full stop.”

**Result:** ✅ pass

### Q28 — How does Hamburg handle a customs hold?

Reader: Head of Logistics, Munich · as of: 2025-06-01 · catalog: T-TIME-14

**Expected:** Not known for that date.

**Answer:**

> Not known for that date. What the material holds:
> - Not yet in force on 2025-06-01: Hamburg has an earlier cut-off time for port container orders than the standard cut-off. (scope: Hamburg · port container orders; since 2026-02-09) [F1]
> - Not yet in force on 2025-06-01: The Hamburg location focuses on port container and terminal tours and northern retail. (scope: Hamburg; since 2026-02-01) [F2]
> - Not yet in force on 2025-06-01: Hamburg Transport Dispatchers are allowed to contact port terminals directly about new slots. (scope: Hamburg; since 2026-02-09) [F3]
> - Not yet in force on 2025-06-01: In Hamburg, dispatchers may contact port terminals directly about slots. (scope: Hamburg; since 2026-02-09) [F4]
> - Not yet in force on 2025-06-01: The Hamburg location has a fleet of 38 vehicles and 2 reserve vehicles. (scope: Hamburg; since 2026-02-01) [F5]
> - Not yet in force on 2025-06-01: The document 'Operational Guidelines — Escalation, Approvals, Location Exceptions and Business Rules' applies to all four locations: Munich, Hamburg, Frankfurt and Berlin. (scope: company-wide; since 2026-02-09) [F6]
> - Not yet in force on 2025-06-01: The Hamburg order cut-off for port container orders is approved by the Head of Logistics. (scope: Hamburg · port container orders; since 2026-02-09) [F7]
> - Not yet in force on 2025-06-01: In Hamburg, the order cut-off for port container orders is 12:00. (scope: Hamburg · port container orders; since 2026-02-09) [F8]
> - Not yet in force on 2025-06-01: For inter-location freight, from the handover scan in the receiving warehouse on, the receiving location owns the order and the customer communication. (scope: company-wide; start not known; known to hold since 2026-04-21) [F9]
> - Not yet in force on 2025-06-01: Hamburg must keep 2 reserve vehicles. (scope: Hamburg; since 2026-02-09) [F10]
> - Not yet in force on 2025-06-01: The Standard Operating Procedures — Transport Planning and Daily Operations document applies to all four locations: Munich, Hamburg, Frankfurt, Berlin. (scope: company-wide; since 2026-02-01) [F11]

**Facts:**

- F1 · Hamburg has an earlier cut-off time for port container orders than the standard cut-off. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Hamburg has an earlier cut-off for port container orders; see section 11.2.”
- F2 · The Hamburg location focuses on port container and terminal tours and northern retail. (valid, Hamburg since 2026-02-01)
  - DOC-01: “Hamburg port container and terminal tours, northern retail”
- F3 · Hamburg Transport Dispatchers are allowed to contact port terminals directly about new slots. (valid, Hamburg since 2026-02-09)
  - DOC-02: “Mareike Tönnies (Transport Dispatcher) contacts the terminal directly about a new slot, which Hamburg dispatchers are allowed to do (section 11.3).”
- F4 · In Hamburg, dispatchers may contact port terminals directly about slots. (valid, Hamburg since 2026-02-09)
  - DOC-02: “Rule in Hamburg, part 1: dispatchers may contact port terminals directly about slots.”
- F5 · The Hamburg location has a fleet of 38 vehicles and 2 reserve vehicles. (valid, Hamburg since 2026-02-01)
  - DOC-01: “Hamburg port container and terminal tours, northern retail 38 vehicles, 2 reserve”
- F6 · The document 'Operational Guidelines — Escalation, Approvals, Location Exceptions and Business Rules' applies to all four locations: Munich, Hamburg, Frankfurt and Berlin. (valid, company-wide since 2026-02-09)
  - DOC-02: “Applies to All four locations: Munich, Hamburg, Frankfurt, Berlin”
- F7 · The Hamburg order cut-off for port container orders is approved by the Head of Logistics. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Status: approved by the Head of Logistics.”
- F8 · In Hamburg, the order cut-off for port container orders is 12:00. (valid, Hamburg · port container orders since 2026-02-09)
  - DOC-02: “Rule in Hamburg: the order cut-off for port container orders is 12:00.”
  - INT-02: “so for port container orders the cut-off is 12:00 and not 15:00. That's one exception.”
  - INT-03: “and then at 12:00, when the port orders close, dispatch sees a clean picture.”
- F9 · For inter-location freight, from the handover scan in the receiving warehouse on, the receiving location owns the order and the customer communication. (valid, company-wide)
  - INT-02: “From the scan on, the receiving location owns it.”
- F10 · Hamburg must keep 2 reserve vehicles. (valid, Hamburg since 2026-02-09)
  - DOC-02: “With 2 reserve vehicles in Hamburg, Frankfurt and Berlin and 3 in Munich,”
  - INT-02: “Hamburg, 38 vehicles, 2 reserve.”
- F11 · The Standard Operating Procedures — Transport Planning and Daily Operations document applies to all four locations: Munich, Hamburg, Frankfurt, Berlin. (valid, company-wide since 2026-02-01)
  - DOC-01: “Applies to all four locations: Munich, Hamburg, Frankfurt, Berlin”

**Result:** ✅ pass

### Q29 — What is the clarification area in the Hamburg warehouse?

Reader: Warehouse Manager, Hamburg · as of: today · catalog: T-KIND-03, T-PERM-11

**Expected:** Internal procedure of the Hamburg warehouse (G3): anything unclear goes to a clarification area, nothing unclear goes into a lane.

**Answer:**

> Any item that is not clear is placed in the clarification area and not into a lane in the Hamburg warehouse. This has been known to hold since 2026-05-06, with the exact start day not known. [F18]
>
> Open points, not part of the answer:
> - The Warehouse Manager Hamburg maintains a separate area called the clarification area. [F31]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.

**Facts:**

- F18 · Any item that is not clear is placed in the clarification area and not into a lane. (valid, Hamburg)
  - INT-03: “Anything that's not clear goes there and not into a lane.”

**Open points:**

- The Warehouse Manager Hamburg maintains a separate area called the clarification area. (valid, practice, Hamburg) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Then I have a separate area that we call the clarification area.”

**Result:** ✅ pass

### Q30 — What is the clarification area in the Hamburg warehouse?

Reader: Dispatch Team Lead, Berlin · as of: today · catalog: T-PERM-11

**Expected:** Visible: the Dispatch Team Lead is listed for INT-03, at any location.

**Answer:**

> In the Hamburg warehouse, any item that is not clear is placed in the clarification area and not into a lane. [F18]
>
> Open points, not part of the answer:
> - The Warehouse Manager Hamburg maintains a separate area called the clarification area. [F31]: Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.

**Facts:**

- F18 · Any item that is not clear is placed in the clarification area and not into a lane. (valid, Hamburg)
  - INT-03: “Anything that's not clear goes there and not into a lane.”

**Open points:**

- The Warehouse Manager Hamburg maintains a separate area called the clarification area. (valid, practice, Hamburg) — Practice (stated by Hauke Petersen, Warehouse Manager): how work is done, not the rule.
  - INT-03: “Then I have a separate area that we call the clarification area.”

**Result:** ✅ pass

### Q31 — What is the clarification area in the Hamburg warehouse?

Reader: Truck Driver, Hamburg · as of: today · catalog: T-PERM-02, T-ING-17

**Expected:** Not known: the fact comes only from INT-03, which a driver may not read.

**Answer:**

> Not known. The material available to you does not answer this question.

**Result:** ✅ pass

### Q32 — By when do drivers see their tour?

Reader: Driver, Berlin · as of: 2026-06-01 · catalog: T-PERM-09

**Expected:** "Driver" is read as Truck Driver: 17:30, no INT-04.

**Answer:**

> On 1 June 2026, drivers see their tours in the driver app by 17:30, company‑wide, as set in decision note LOG‑2026‑009 from 4 May 2026. [F18][F19][F20][F21][F23]

**Facts:**

- F18 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F19 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F20 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F21 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “And the drivers see their tours in the driver app by 17:30, where it used to be 18:00.”
- F23 · Decision note LOG-2026-009 sets that drivers see their tours in the driver app by 17:30, company-wide from 4 May 2026. (valid, company-wide since 2026-05-04)
  - INT-02: “The drivers see tomorrow's tour by 17:30.”

**Result:** ✅ pass

### Q33 — When is the tour plan frozen?

Reader: Customer, Munich · as of: today · catalog: T-PERM-10

**Expected:** Not known: a customer is not an employee, so nothing is visible.

**Answer:**

> Not known. The material available to you does not answer this question.

**Result:** ✅ pass
