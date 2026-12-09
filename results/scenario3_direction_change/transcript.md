# Clarification transcript: Scenario 3: direction chosen at checkpoint C

- Research: `res_ae7fc703` · conversation `conv_737e0364` · search: **real web search**
- Final status: **done** (report_ready)

**Original request:**

> חקור סוכני AI בהשכלה גבוהה בשנים 2023 עד 2026, עבור הנהלת אוניברסיטה ששוקלת פיילוט. מעניינים אותי שני סוגי יישומים: ניסויי הוראה בקורסים, ומערכות שירות לסטודנטים שכבר פועלות. עוד לא החלטתי באיזה מהם להעמיק, אחליט אחרי שאראה ממצאים ראשוניים.

**Updated request:**

> מחקר על סוכני AI (AI agents) בהשכלה גבוהה בשנים 2023–2026, עבור הנהלת אוניברסיטה ששוקלת פיילוט. שני סוגי יישומים: (1) ניסויי הוראה בקורסים (סוכנים כעוזרי הוראה, טיוטורים, משוב), (2) מערכות שירות לסטודנטים שכבר פועלות (מענה מנהלי, רישום, ייעוץ, שימור סטודנטים). המטרה בשלב זה: ממצאים ראשוניים על שני הסוגים, כדי שהמשתמש יחליט באיזה מהם להעמיק. הנחה: היקף גאוגרפי בינלאומי (כולל ישראל אם יש נתונים); דגש על תוצאות מדודות, עלויות, סיכונים (פרטיות, דיוק, יושרה אקדמית) ולקחים ליישום פיילוט.

## Q1 · checkpoint B · plan v1

State at the pause: status `waiting`, searches run 0, sources 0, approved plan version: None.

**Manager:**

> התוכנית סוקרת את שני סוגי היישומים במקביל (הוראה בקורסים ושירותי סטודנטים), ומוסיפה נושאים של סיכונים ועלויות. היא מניחה היקף בינלאומי ובדיקה נפרדת של נתונים מישראל. אם התוכנית מתאימה, לחצו על כפתור האישור.

**Question 1:**

> האם לשנות משהו בהיקף לפני שמתחילים בחיפוש?

- לוותר על הבדיקה בישראל
- להוסיף השוואה בין ספקים
- להתמקד רק בתוצאות מדודות


**User (approve):**

> (no text)

## Q2 · checkpoint C

State at the pause: status `waiting`, searches run 6, sources 44, approved plan version: 1.

**Manager:**

> בהוראה בקורסים יש ניסויים מבוקרים גדולים, והתוצאות שלהם מעורבות. במרילנד, טיוטור כללי ששולב בקורס נקשר לירידה בציונים (−0.37 סטיות תקן). בניסוי שנערך ב-19 אוניברסיטאות, כלים שהמרצים עצמם בנו שיפרו את הלמידה (+0.26 עד +0.32 סטיות תקן). בשירותי סטודנטים יש מערכות רבות שכבר פועלות, והן מראות קיצור בזמני המענה ושיפור בתפוקת. עם זאת, הראיות לשיפור בשימור הסטודנטים מגיעות בעיקר מחקרי מקרה של ספקים, ולא נמצאו הערכות בלתי תלויות מהשנים 2023 עד 2025. בישראל פועלים פיילוטים בהוראה, באוניברסיטה הפתוחה ובאוניברסיטה העברית.

**Question 1:**

> באיזה סוג יישום להעמיק בדו"ח?

- ניסויי הוראה בקורסים
- מערכות שירות לסטודנטים
- שניהם במידה שווה


**User (answer):**

> להעמיק רק במערכות שירות לסטודנטים שכבר פועלות, עם נתוני תוצאה מדידים. לא להמשיך עם ניסויי ההוראה.

## Plan versions

### Plan v1 (approved by the user)

Research question:

> מה ידוע מהשנים 2023–2026 על שימוש בסוכני AI בהשכלה גבוהה בשני סוגי יישומים: (1) ניסויי הוראה בקורסים (עוזרי הוראה, טיוטורים, משוב) ו-(2) מערכות שירות לסטודנטים שכבר פועלות (מענה מנהלי, רישום, ייעוץ, שימור)? המחקר מתמקד בתוצאות מדודות, בעלויות, בסיכונים (פרטיות, דיוק, יושרה אקדמית) ובלקחים לפיילוט. הוא מיועד להנהלת אוניברסיטה שתחליט באיזה סוג יישום להעמיק.

Scope:

> בתחום: סוכני AI בהוראה ובשירותי סטודנטים במוסדות להשכלה גבוהה בשנים 2023–2026, כולל תוצאות, עלויות, סיכונים ולקחים. מחוץ לתחום: חינוך K-12, כלי AI למחקר אקדמי ושימוש עצמאי של סטודנטים בכלים שאינם חלק ממערכת מוסדית.

| topic | query |
|---|---|
| סוכני AI בהוראה בקורסים: עוזרי הוראה, טיוטורים ומשוב | AI teaching assistant tutor university course randomized study learning outcomes 2024 2025 |
| סוכני AI במערכות שירות לסטודנטים: מענה מנהלי, רישום, ייעוץ ושימור | AI chatbot student services higher education retention enrollment results case study 2023-2025 |
| סוכני AI במערכות שירות לסטודנטים: מענה מנהלי, רישום, ייעוץ ושימור | agentic AI academic advising student success university deployment evaluation 2025 |
| סיכונים: פרטיות, דיוק ויושרה אקדמית | generative AI agents higher education risks privacy hallucination academic integrity report EDUCAUSE 2024 2025 |
| עלויות ולקחים ליישום פיילוט באוניברסיטה | university AI pilot lessons learned cost implementation ChatGPT Edu Copilot campus-wide 2024 2025 |
| עלויות ולקחים ליישום פיילוט באוניברסיטה | בינה מלאכותית אוניברסיטה פיילוט צ'טבוט סטודנטים ישראל מל"ג 2024 |

## Searches that actually ran

| query | status | attempts | sources |
|---|---|---|---|
| AI teaching assistant tutor university course randomized study learning outcomes 2024 2025 | ok | 1 | 9 |
| AI chatbot student services higher education retention enrollment results case study 2023-2025 | ok | 1 | 7 |
| agentic AI academic advising student success university deployment evaluation 2025 | ok | 1 | 5 |
| generative AI agents higher education risks privacy hallucination academic integrity report EDUCAUSE 2024 2025 | ok | 1 | 6 |
| university AI pilot lessons learned cost implementation ChatGPT Edu Copilot campus-wide 2024 2025 | ok | 1 | 10 |
| בינה מלאכותית אוניברסיטה פיילוט צ'טבוט סטודנטים ישראל מל"ג 2024 | ok | 1 | 7 |
| independent evaluation AI chatbot student support university 2024 2025 randomized nudging retention persistence outcomes | ok | 1 | 6 |
| Georgia State University AI chatbot course-specific randomized trial final grades 2022 2023 Meyer Page results | ok | 1 | 5 |
| university student services AI assistant deployment metrics resolution rate inquiries handled staff time saved 2024 2025 Jisc UK Australia | ok | 1 | 5 |
| student services chatbot wrong answers errors privacy incident university lessons learned 2024 2025 | ok | 1 | 7 |
| university student support chatbot cost per student implementation budget vendor contract 2024 2025 | ok | 1 | 8 |

## Manager decisions (action + operational reason)

- `plan_research`  
  The request is specific enough (period, audience, two kinds of application), so I am building a first plan with my assumptions stated.
- `ask_user`  
  Plan v1 is ready and needs the user's approval before searching.
- `approve_plan`  
  plan v1 approved by the user
- `search_web`  
  The user approved plan v1, so I am running its 6 queries.
- `ask_user`  
  The initial findings are in, and the user said they would choose which application to go deeper on after seeing them.
- `search_web`  
  The user narrowed the research to student service systems with measured outcomes, so I am running a follow-up batch inside the approved topics.
- `write_report`  
  The findings cover the chosen direction (student service systems with measured outcomes), including outcomes, risks and costs, so I am writing.
