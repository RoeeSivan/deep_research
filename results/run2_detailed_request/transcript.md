# Clarification transcript: Run 2: detailed request (scenario 4)

- Research: `res_786c74f3` · conversation `conv_2c4f634f` · search: **real web search**
- Final status: **done** (report_ready)

**Original request:**

> סקור ראיות מדידות מהשנים 2023 עד 2026 להשפעה של עוזרי הוראה מבוססי בינה מלאכותית יוצרת בקורסי מבוא לתכנות באוניברסיטאות בארצות הברית ובאירופה. שלושה מדדים: הישגים וציונים, התמדה ונשירה, ועומס על צוות ההוראה. קהל היעד: ראש תוכנית לימודים במדעי המחשב שמחליט אם להפעיל פיילוט. להעדיף מחקרים ודוחות של מוסדות על פני חומרי שיווק של ספקים.

**Updated request:**

> סקירת ראיות מדידות (2023–2026) להשפעת עוזרי הוראה מבוססי בינה מלאכותית יוצרת (למשל CS50 Duck, CodeHelp, צ'טבוטים ייעודיים לקורס) בקורסי מבוא לתכנות (CS1) באוניברסיטאות בארה"ב ובאירופה, על שלושה מדדים: (1) הישגים וציונים, (2) התמדה ונשירה, (3) עומס על צוות ההוראה (שעות קבלה, פניות בפורומים, זמן מתרגלים). קהל היעד: ראש תוכנית לימודים במדעי המחשב שמחליט אם להפעיל פיילוט – כולל איכות הראיות, מגבלות ולקחים ליישום.

## Q1 · checkpoint B · plan v1

State at the pause: status `waiting`, searches run 0, sources 0, approved plan version: None.

**Manager:**

> התוכנית מכסה את שלושת המדדים שביקשת ונושא רביעי: איכות הראיות ולקחי יישום לפיילוט. כדאי לבדוק את ההנחות, למשל שגם ניתוחי לוגים וסקרים כמותיים נחשבים כאן ראיות מדידות, ושמחקרים על ChatGPT כללי ייכללו רק כשנבדקו בתוך קורס.

**Question 1:**

> האם לשנות משהו בהיקף או בהנחות של התוכנית?

- רק ניסויים מבוקרים
- לכלול גם ChatGPT כללי
- להוסיף נושא עלויות
- בלי לקחי יישום


**User (approve):**

> (no text)

## Plan versions

### Plan v1 (approved by the user)

Research question:

> מהן הראיות המדידות (2023–2026) להשפעת עוזרי הוראה מבוססי בינה מלאכותית יוצרת (כגון CS50 Duck, CodeHelp וצ'טבוטים ייעודיים לקורס) בקורסי מבוא לתכנות (CS1/CS2) באוניברסיטאות בארה"ב ובאירופה על הישגים וציונים, על התמדה ונשירה ועל עומס צוות ההוראה? ומה איכות הראיות, מגבלותיהן והלקחים ליישום עבור ראש תוכנית לימודים השוקל פיילוט?

Scope:

> בתחום הסקירה: ראיות כמותיות מהשנים 2023–2026 על עוזרי AI יוצר בקורסי CS1/CS2 באוניברסיטאות בארה"ב ובאירופה, לגבי ציונים, התמדה ועומס צוות, כולל הערכת איכות הראיות ולקחי יישום. מחוץ לתחום: בתי ספר תיכוניים, קורסים מתקדמים, אזורים אחרים, דיונים עקרוניים ללא נתונים וחומרי שיווק של ספקים.

| topic | query |
|---|---|
| השפעה על הישגים וציונים | LLM teaching assistant CS1 controlled study exam grades learning outcomes 2024 SIGCSE ITiCSE |
| השפעה על התמדה ונשירה | generative AI tutor introductory programming course retention dropout completion rates study 2023 2025 |
| השפעה על עומס צוות ההוראה | CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data |
| השפעה על הישגים וציונים | course-specific chatbot programming course university Europe evaluation empirical Koli Calling 2024 2025 |
| איכות הראיות, מגבלות ולקחי יישום | systematic review large language models computing education CS1 evidence quality limitations 2025 |
| איכות הראיות, מגבלות ולקחי יישום | deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot |

## Searches that actually ran

| query | status | attempts | sources |
|---|---|---|---|
| LLM teaching assistant CS1 controlled study exam grades learning outcomes 2024 SIGCSE ITiCSE | ok | 1 | 4 |
| generative AI tutor introductory programming course retention dropout completion rates study 2023 2025 | ok | 1 | 7 |
| CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data | ok | 1 | 6 |
| course-specific chatbot programming course university Europe evaluation empirical Koli Calling 2024 2025 | ok | 1 | 6 |
| systematic review large language models computing education CS1 evidence quality limitations 2025 | ok | 1 | 9 |
| deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot | ok | 1 | 6 |
| "Teaching CS50 with AI" SIGCSE 2024 results students office hours usage data | ok | 1 | 3 |
| CodeHelp Sheese Liffiton patterns of student help-seeking LLM office hours TA instructor data 2024 | ok | 1 | 5 |
| Ma Krone-Martins Lopes AI tutors programming course grade distribution Winter 2024 results | ok | 1 | 4 |
| randomized controlled trial LLM programming assistant university introductory course exam performance Europe 2025 | ok | 1 | 5 |

## Manager decisions (action + operational reason)

- `plan_research`  
  הבקשה מפורטת דיה (תקופה, אזור, מדדים, קהל, העדפת מקורות), עוברים לתכנון.
- `ask_user`  
  תוכנית v1 נוצרה, נדרש אישור לפני חיפוש.
- `approve_plan`  
  plan v1 approved by the user
- `search_web`  
  תוכנית v1 אושרה, מריצים את 6 השאילתות שלה.
- `search_web`  
  נושא עומס הצוות חסר נתונים כמותיים ונתוני הציונים חלקיים; ריצת המשך ממוקדת.
- `write_report`  
  כל ארבעת הנושאים מכוסים בתוצאות ok; כתיבת הדוח.
