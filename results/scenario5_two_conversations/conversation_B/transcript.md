# Clarification transcript: Scenario 5: conversation B

- Research: `res_c34f6bdc` · conversation `conv_B` · search: **MOCK (labelled fake results)**
- Final status: **done** (report_ready)

**Original request:**

> השווה בין שלוש שפות תכנות למתחילים

**Updated request:**

> השוואה בין Python, JavaScript ו-Java כשפה ראשונה לקורס מבוא לתכנות לסטודנטים בשנה א', לצורך בחירת השפה לקורס.

## Q1 · checkpoint A

State at the pause: status `waiting`, searches run 0, sources 0, approved plan version: None.

**Manager:**

> כדי לבנות השוואה ממוקדת, חסרים לי כמה פרטים על הבקשה.

**Question 1:**

> אילו שלוש שפות להשוות?

- Python, JavaScript, Java
- Python, Scratch, JavaScript
- Python, C#, JavaScript
- תבחר/י אתה לפי הפופולריות

**Question 2:**

> מי המתחילים?

- ילדים/נוער
- מבוגרים שמחליפים קריירה
- סטודנטים
- לומדים לתחביב

**Question 3:**

> מה המטרה העיקרית של הלימוד?

- מציאת עבודה
- פיתוח אתרים
- פיתוח משחקים
- הבנת יסודות התכנות


**User (answer):**

> Python, JavaScript ו-Java. הקהל: סטודנטים בשנה א'. המטרה: בחירת שפה לקורס מבוא.

## Q2 · checkpoint B · plan v1

State at the pause: status `waiting`, searches run 0, sources 0, approved plan version: None.

**Manager:**

> התוכנית מתמקדת במחקר על קורסי מבוא (CS1), שיעורי הצלחה ונשירה, ניסיון מוסדות שהחליפו שפה ושיקולים פדגוגיים. שימו לב להנחה ששוק העבודה אינו שיקול מרכזי.

**Question 1:**

> האם לשנות את היקף התוכנית?

- להוסיף שיקולי שוק עבודה
- להתמקד בסטודנטים שאינם ממדעי המחשב
- להוסיף כלי לימוד וסביבות עבודה


**User (approve):**

> (no text)

## Plan versions

### Plan v1 (approved by the user)

Research question:

> איזו שפה מבין Python, JavaScript ו-Java מתאימה ביותר כשפה ראשונה לקורס מבוא לתכנות לסטודנטים בשנה א' באוניברסיטה או במכללה, בהתבסס על ממצאי מחקר בחינוך למדעי המחשב ועל ניסיון של מוסדות אקדמיים?

Scope:

> בתחום: השוואת Python, JavaScript ו-Java כשפה ראשונה בקורס מבוא אקדמי לסטודנטים בשנה א', כולל ממצאי מחקר, נתוני הצלחה ושיקולים פדגוגיים; מחוץ לתחום: שפות אחרות, חינוך בבתי ספר תיכוניים ובוטקאמפים, ושיקולי שוק עבודה כמטרה עיקרית.

| topic | query |
|---|---|
| ממצאי מחקר על שפה ראשונה בקורסי CS1 | CS1 introductory programming language choice Python vs Java vs JavaScript study |
| השפעה על הצלחת סטודנטים ושיעורי נשירה | first-year university students CS1 pass rates dropout Python versus Java empirical comparison |
| ניסיון מוסדות אקדמיים שהחליפו שפה בקורס המבוא | university switched intro programming course from Java to Python results lessons learned |
| ממצאי מחקר על שפה ראשונה בקורסי CS1 | JavaScript as first programming language university CS1 course experience |
| התאמה פדגוגית ושיקולים מעשיים של כל שפה | pedagogical trade-offs static vs dynamic typing novice programmers error messages syntax Python Java JavaScript |
| ניסיון מוסדות אקדמיים שהחליפו שפה בקורס המבוא | survey programming languages used in introductory computer science courses universities 2023 2024 |

## Searches that actually ran

| query | status | attempts | sources |
|---|---|---|---|
| CS1 introductory programming language choice Python vs Java vs JavaScript study | ok (MOCK) | 1 | 2 |
| first-year university students CS1 pass rates dropout Python versus Java empirical comparison | ok (MOCK) | 1 | 2 |
| university switched intro programming course from Java to Python results lessons learned | ok (MOCK) | 1 | 2 |
| JavaScript as first programming language university CS1 course experience | ok (MOCK) | 1 | 2 |
| pedagogical trade-offs static vs dynamic typing novice programmers error messages syntax Python Java JavaScript | ok (MOCK) | 1 | 2 |
| survey programming languages used in introductory computer science courses universities 2023 2024 | ok (MOCK) | 1 | 2 |

## Manager decisions (action + operational reason)

- `ask_user`  
  Missing details (which languages, goal, audience) would change the searches.
- `plan_research`  
  User clarified languages, audience and goal; creating plan v1.
- `ask_user`  
  Plan v1 created; need user approval before searching.
- `approve_plan`  
  plan v1 approved by the user
- `search_web`  
  Plan v1 approved, running its 6 queries.
- `write_report`  
  All 4 topics have ok results with sources, writing.
