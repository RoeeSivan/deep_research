# מהן הראיות המדידות (2023–2026) להשפעת עוזרי הוראה מבוססי בינה מלאכותית יוצרת בקורסי מבוא לתכנות (CS1/CS2) באוניברסיטאות בארה"ב ובאירופה על הישגים וציונים, התמדה ונשירה ועומס צוות ההוראה, ומה איכות הראיות והלקחים ליישום לקראת פיילוט?

## תקציר
הראיות המדידות לשנים 2023–2026 מצביעות על תועלת בשלב התרגול: קיצור זמן העבודה על מטלות ושיפור קל בציוני שיעורי הבית, אך כמעט ללא השפעה מובהקת על ציוני הבחינה. בהתמדה ובנשירה הראיות דלות ומעורבות, ויש בהן גם סימני אזהרה (נירנברג, GPT Surprise). על עומס צוות ההוראה בשעות קבלה ובפורומים כמעט אין נתונים כמותיים, ולכן פיילוט מבוקר עם מדידה מתוכננת מראש מוצדק ויכול להשלים את החסר.

## ממצאים
### תקציר מנהלים
רוב הראיות מגיעות מהשוואות מחזורים, מניתוחי לוגים ומסקרים. ניסויים מבוקרים אקראיים (RCT) מעטים, ורק אחד מהם (או שניים קשורים) נערך באירופה. התמונה עקבית: עוזרי בינה מלאכותית משפרים תרגול ויעילות, אך לא את ציוני הבחינה. הנתונים על התמדה ועל עומס צוות חלקיים.

### 1. הישגים וציונים
- **Berkeley, ארה״ב – 61A Bot (כלי ייעודי; ניתוח לוגים והשוואת מחזורים):** זמן השלמת שיעורי הבית ירד. אצל סטודנטים באחוזונים 50–80 החיסכון עלה על 30 דקות למטלה, עד 50% פחות זמן לעומת מחזורים קודמים. המחברים מציינים במפורש שאינם טוענים דבר לגבי תוצרי למידה, ושציוני הבחינה ״לא נראו גרועים בהרבה״ [S19].
- **UC Irvine, ארה״ב – RAGMan בקורס ICS32 (כלי ייעודי, 5 טיוטורים לפי מטלה; השוואת מחזורים, 455 סטודנטים):** כמחצית מהסטודנטים השתמשו בכלי [S46]. דיוק התשובות לשאלות בתחום היה 98%, ו-78% מהמשתמשים דיווחו שהכלי עזר להם (סקר) [S47]. לא נמצא הבדל מובהק בציון הבחינה הסופית (p=1.000), וגם ההבדל בציוני A אינו מובהק [S48]. ציון שיעורי הבית עלה ב-0.2 נקודות (4.5%), והוא מהווה רק 4.5% מהציון הסופי [S20][S48]. מדובר בקורס יחיד [S48].
- **אוניברסיטה אירופית גדולה – RCT, 257 סטודנטים, משוב LLM על שגיאות קומפילציה (כלי ייעודי):** נמצאו ציונים גבוהים יותר בתרגול, סיכוי גבוה יותר לפתור בעיות ופחות ״wheel spinning״, אך **אין הבדל מובהק בבחינה מדומה** [S49]. בניסוי קשור (Pankiewicz ו-Baker, 248 סטודנטים, אירופה) 81% דירגו את המשוב כמועיל מאוד, אך כשהמשוב הוסר כמעט כל היתרונות נעלמו [S50].
- **צפון אמריקה – RCT, N=431:** ציוני הבחינה הסופית לא נבדלו באופן מובהק בין התנאים (67.2%–71.0%), אף שמיומנות כתיבת הפרומפטים השתפרה [S52].
- **RCT, 106 סטודנטים בקורס Python מבוא (אזור לא צוין):** צ׳אטבוט המעוגן בחומרי הקורס, לעומת צ׳אטבוט רגיל, הוביל להבדלים בכל שלושת המדדים [S53].
- **הקשר בלבד, מחוץ לארה״ב ולאירופה – GPT Surprise (Stanford, קורס מקוון גלובלי, 5,831 סטודנטים מ-146 מדינות, RCT, כלי כללי GPT-4):** בקרב המאמצים נאמד שיפור של 6.8 נקודות אחוז בבחינה. זהו אומדן על תת-קבוצה ולא על כלל הסטודנטים [S51].

### 2. התמדה ונשירה
- **בסיס השוואה:** לפי סקירה, הנשירה בקורסי מבוא מגיעה ל-30–50% [S23]. ממוצע שיעורי המעבר ב-CS1 הוא 67.7% [S25].
- **Nuremberg Tech, גרמניה (השוואת מחזורים):** שיעור הכישלון בקורס ״Procedural Programming״ עמד במשך עשור על כ-25%, ובמחזור חורף 2023 זינק ל-28%–57%. מבין 23 מתחילים ללא ידע קודם שביקשו מכלי GenAI משוב או השלמת קוד, רק 5 עברו [S28]. מדובר בכלים כלליים, והקשר הסיבתי אינו מוכח.
- **RCT באירופה:** משוב LLM שיפר היבטים של התמדה בתרגול [S49].
- **ניסוי מבוקר עם GPT-4 כטיוטור בקורס מבוא משולב (אזור לא צוין):** אין הבדל בנשירה (p=1.000) [S26].
- **GPT Surprise (הקשר גלובלי):** פרסום הגישה ל-GPT-4 הוביל לירידה מובהקת בהשתתפות בבחינה [S51].
- **Kazemitabaar et al. 2023 (מצוטט בסקירה):** Codex הוביל לציונים גבוהים פי 1.8 ולשיפור בשיעורי ההשלמה בקרב מתחילים [S23].
- **הקשר:** מחקר קנדי ניתח 198 לוגים של שיחות עם צ׳אטבוט, אך תוצאותיו לא היו זמינות [S29]. מחקר בהכשרה מקצועית (לא אוניברסיטאית) מצא שהפער בין מתחילים לבעלי ניסיון נסגר [S27].

### 3. עומס צוות ההוראה
- **CS50, Harvard/Yale – CS50 Duck (כלי ייעודי):** המטרה המוצהרת היא ״שעות קבלה 24/7״ [S7]. דיוק המענה לשאלות בפורום היה 88% לשאלות תוכן ו-77% לשאלות מנהלה (מאמר SIGCSE 2024) [S39]. שאר הראיות איכותניות בלבד: לפי איש צוות ב-Yale, הכלי מאפשר לעוזרי ההוראה להתמקד בסטודנטים שזקוקים לכך במיוחד [S8]. בראיון עיתונאי מ-2026 הכלי תואר כ״net positive״ למורים, ונאמר שהוא עדיין מחזיר בלוקים של קוד עד רבע מהזמן [S9]. ציטוטי סטודנטים (ראיה חלשה) מעורבים [S10][S11].
- **CodeHelp (Illinois Wesleyan / CMU / Auckland; כלי ייעודי):** ניתוח לוגים של יותר מ-2,500 שאילתות (n=52) הראה שרוב הבקשות היו לעזרה מיידית במטלות [S43]. לגבי שעות קבלה יש רק דיווח איכותני של המרצה ושל הסטודנטים [S44].
- **נתון כמותי יחיד, על בדיקת מטלות ולא על שעות קבלה (SIGCSE 2026):** בדיקה בסיוע LLM קיצרה את זמן הבדיקה ב-40% בקורס CS1 עם 166 סטודנטים [S22].

### איכות הראיות
הסקירות השיטתיות מ-2025 מצביעות על מדגמים קטנים, התערבויות קצרות, הסתמכות על דיווח עצמי [S35], חולשות בתכנון ובתנאי ההשוואה [S37] ותוצאות לא עקביות [S38]. היתרונות מותנים ואינם אוטומטיים [S37], וההשפעה ארוכת הטווח אינה ודאית [S34]. לא נמצא דירוג פורמלי כגון GRADE עבור CS1.

### לקחי יישום
- מעקות בטיחות (hints במקום פתרונות) נפוצים [S13][S14], וכלים כמו CodeHelp מאפשרים למרצה הגדרות ותצוגת שאילתות [S15].
- מעקות הדוקים מדי עלולים לדחוף סטודנטים לכלים כלליים שאינם נצפים [S16]. סטודנטים כיבו מעקות בגלל לחץ זמן ורצון לפתור את הבעיה [S13].
- ב-RCT עם 132 סטודנטים, מעקות פדגוגיים לא היו ״אוטומטית טובים יותר״ [S17].
- מודעות להקשר הקורס היא גורם מפתח לתועלת הנתפסת [S18].

## מסקנות
### מה נובע להחלטה (הערכתי)
1. **הצפי הריאלי:** חיסכון בזמן תרגול ושיפור קל בשיעורי הבית. **אין לצפות לשיפור מובהק בציוני הבחינה.** הטענה הזו נשענת על שני ניסויים מבוקרים אקראיים ועל השוואת מחזורים אחת [S48][S49][S52].
2. **סיכון בהתמדה:** ממצא נירנברג [S28] ו-GPT Surprise [S51] מראים שייתכן נזק לתת-קבוצות, ובמיוחד למתחילים ללא ידע קודם. זהו המדד שבו הפיילוט צריך להיות זהיר במיוחד.
3. **עומס צוות:** הטענה שהכלי מפחית עומס בשעות קבלה אינה מבוססת כמותית. הפיילוט יכול לייצר את הנתון הזה בעצמו.
4. **סוג הכלי:** עדיף כלי ייעודי לקורס, מעוגן בחומרי הקורס ועם לוגים זמינים למרצה [S18][S53][S15], על פני כלי כללי. עם זאת, המעקות צריכים להיות מאוזנים ולא חוסמים [S16][S17].

### המלצה לתכנון פיילוט
- **תכנון:** קורס CS1 אחד במשך סמסטר. רצוי להקצות את הכלי באקראי לפי קבוצות תרגול, ואם זה לא אפשרי, להשוות למחזור קודם אצל אותו מרצה ועם אותה בחינה.
- **מדדי הישגים:** ציון בחינה (המדד העיקרי), ציוני תרגול ופריט ״העברה״ ללא עזרים.
- **התמדה:** שיעור פרישה עד מועד הבחינה, שיעור ניגשים לבחינה ושיעור כישלון, בפילוח לפי ידע קודם.
- **עומס צוות:** ספירת ביקורים ותורים בשעות קבלה, מספר שרשורים ותשובות בפורום ושעות דיווח של עוזרי ההוראה. כל אלה צריכים להימדד גם בקבוצת הבסיס.
- **לוגים:** סוגי שאילתות, שיעור החזרת קוד מלא ועדויות לשימוש מקביל בכלים כלליים (סקר).
- **תנאי עצירה:** עלייה בשיעור הכישלון בקרב מתחילים.

## מגבלות
- **מעט ניסויים מבוקרים אקראיים:** רוב הראיות הן השוואות מחזורים, שבהן גורמים מבלבלים (שינוי בחינה, מגמה כללית של שימוש ב-AI) אינם מבוקרים.
- **פיזור אזורי:** האזור של חלק מהניסויים לא צוין [S26][S53]. GPT Surprise גלובלי ומקוון [S51], והמחקרים מקנדה ומ-Auckland הם הקשר בלבד.
- **ראיות חלשות:** נתוני העומס על CS50 ו-CodeHelp איכותניים, וחלקם עיתונאיים או משוב סטודנטים [S9][S10][S11]. הנתונים הכמותיים במאמר CS50 לא אותרו.
- **מקורות מ-2026:** [S5], [S9], [S18], [S22] ו-[S34] לא נבדקו לעומק בטקסט המלא.
- **חיפושים שלא הניבו תוצאות:** לא נמצא מאמר Koli 2024–2025 שמעריך צ׳אטבוט ייעודי באירופה. לא נמצאו דוחות פיילוט מוסדיים פורמליים, ולא אותרו תוצאות השוואת המחזורים המלאות (ציוני C/D/F) של UC Irvine.
- **מקורות מחוץ להקשר:** חלק מהסקירות כוללות הקשרים שאינם אוניברסיטאיים (למשל חטיבת ביניים [S38]).

## הנחות
- תוכנית v1 אושרה על ידך: השפעה על הישגים וציונים, השפעה על התמדה ונשירה, השפעה על עומס צוות ההוראה, איכות הראיות, מגבלות ולקחי יישום.
- "ראיות מדידות" כוללות גם ניתוחי לוגים וסקרים כמותיים בהיקף גדול, ולא רק ניסויים מבוקרים אקראיים. בכל ממצא יצוין סוג הראיה.
- מחקרים על כלים כלליים כמו ChatGPT ייכללו רק כאשר הם נבדקו בהקשר מובנה של קורס CS1/CS2. הדגש יהיה על כלים ייעודיים לקורס.
- "אירופה" כוללת גם את בריטניה ואת המדינות הנורדיות.
- פרסומים מכנסים שפיטים כמו SIGCSE, ITiCSE, ICER ו-Koli Calling נחשבים מקורות שפיטים.
- ניתוחי לוגים וסקרים כמותיים נחשבים ראיות מדידות.
- אירופה כוללת את בריטניה.
- מחקר N=431 המתואר כצפון-אמריקני רלוונטי להקשר האמריקני.
- שינויים בציוני שיעורי בית אינם משקפים בהכרח למידה.

## פערי מידע
- כמה ירדו בפועל הביקורים בשעות הקבלה והפוסטים בפורום ב-CS50 וב-CodeHelp?
- האם העלייה בכישלונות בנירנברג נגרמה על ידי GenAI או על ידי גורמים אחרים?
- מהן התוצאות המלאות של מאמר CS50 (SIGCSE 2024) ושל CS1-LLM (ITiCSE 2024)?
- האם יש השפעה ארוכת טווח על CS2 ועל קורסי המשך?
- מהן תוצאות הניתוח הקנדי של 198 לוגי השיחות?
- מה עלות התפעול של כלי ייעודי לעומת החיסכון בשעות צוות?

## מקורות
- **[S5]** [Revisiting the Performance of Generative Artificial Intelligence on Introductory Object-Oriented Programming Assessments: Insights from 2026](https://arxiv.org/pdf/2608.16318) — שאילתה: "course-specific chatbot programming course university Europe evaluation empirical Koli Calling 2024 2025"
- **[S7]** [CS50.ai - CS50 Docs - Read the Docs](https://cs50.readthedocs.io/cs50.ai/) — שאילתה: "CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data"
- **[S8]** [CS50 introduces AI teaching assistant](https://yaledailynews.com/blog/2023/09/07/yale-to-integrate-artificial-intelligence-into-introductory-computer-science-course/) — שאילתה: "CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data"
- **[S9]** [Taming the Duck, for starters — Harvard Gazette](https://news.harvard.edu/gazette/story/2026/09/taming-the-duck-for-starters/) — שאילתה: "CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data"
- **[S10]** [CS50](https://cs50.harvard.edu/college/2026/spring/feedback/) — שאילתה: "CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data"
- **[S11]** [Meet Your New TF: A Duck](https://harvardindependent.com/cs50-ai/) — שאילתה: "CS50 duck CodeHelp office hours forum posts TA workload reduction evaluation data"
- **[S13]** [(PDF) Desirable Characteristics for AI Teaching Assistants in Programming Education](https://www.researchgate.net/publication/380820133_Desirable_Characteristics_for_AI_Teaching_Assistants_in_Programming_Education) — שאילתה: "deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot"
- **[S14]** [CodeAid: Evaluating a Classroom Deployment of an LLM-based](https://austinhenley.com/pubs/Kazemitabaar2024CHI_CodeAid.pdf) — שאילתה: "deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot"
- **[S15]** [Tutor, Not Solver: Designing a Guardrailed AI Assistant for Learning in Higher Education: A Design Case of PeteChat](https://arxiv.org/pdf/2606.09845) — שאילתה: "deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot"
- **[S16]** [Exploring Student Behaviors and Motivations when using AI Teaching Assistants with Optional Guardrails](https://doi.org/10.1145/3786228.3786233) — שאילתה: "deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot"
- **[S17]** [Guardrails or Roadblocks? Effects of Pedagogical Style and Context Awareness in AI Teaching Assistants for Programming](https://arxiv.org/pdf/2609.29995) — שאילתה: "deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot"
- **[S18]** [Design and Deployment of a Course-Aware AI Tutor in anIntroductory Programming Course](https://arxiv.org/html/2604.11836) — שאילתה: "deploying AI teaching assistant introductory programming lessons learned guardrails institutional report pilot"
- **[S19]** [61A Bot Report: AI Assistants in CS1 Save Students Homework](https://arxiv.org/pdf/2406.05600) — שאילתה: "LLM teaching assistant CS1 controlled study exam grades learning outcomes 2024 SIGCSE ITiCSE"
- **[S20]** [Integrating AI Tutors in a Programming Course](https://arxiv.org/pdf/2407.15718v1) — שאילתה: "LLM teaching assistant CS1 controlled study exam grades learning outcomes 2024 SIGCSE ITiCSE"
- **[S22]** [Fighting Fire with Fire: LLM-Assisted Grading of Handwritten CS Assessments (SIGCSE TS 2026 - Papers) - SIGCSE TS 2026](https://sigcse2026.sigcse.org/details/sigcse-ts-2026-Papers/118/Fighting-Fire-with-Fire-LLM-Assisted-Grading-of-Handwritten-CS-Assessments) — שאילתה: "LLM teaching assistant CS1 controlled study exam grades learning outcomes 2024 SIGCSE ITiCSE"
- **[S23]** [Teaching with AI: A Systematic Review of Chatbots, ...](https://arxiv.org/pdf/2510.03884) — שאילתה: "generative AI tutor introductory programming course retention dropout completion rates study 2023 2025"
- **[S25]** [Predicting Abandonment in Online Coding Tutorials](https://arxiv.org/pdf/1707.04291) — שאילתה: "generative AI tutor introductory programming course retention dropout completion rates study 2023 2025"
- **[S26]** [Integrating AI Virtual Tutors in Blended Learning: A Controlled Evaluation of Learning Outcomes and Student Engagement](https://dl.acm.org/doi/full/10.1145/3785987.3786027) — שאילתה: "generative AI tutor introductory programming course retention dropout completion rates study 2023 2025"
- **[S27]** [Generative AI in Computer Science Education: Accelerating Python Learning with ChatGPT](https://arxiv.org/pdf/2505.20329) — שאילתה: "generative AI tutor introductory programming course retention dropout completion rates study 2023 2025"
- **[S28]** [Novice Learners of Programming and Generative AI - Prior Knowledge Matters](https://dl.acm.org/doi/fullHtml/10.1145/3699538.3699580) — שאילתה: "generative AI tutor introductory programming course retention dropout completion rates study 2023 2025"
- **[S29]** [Queensu](https://ojs.library.queensu.ca/index.php/PCEEA/article/download/21646/13433) — שאילתה: "generative AI tutor introductory programming course retention dropout completion rates study 2023 2025"
- **[S34]** [Systematic Review of Large Language Model Applications in Programming Education, 2026](https://journals.sagepub.com/doi/10.3233/FAIA250512) — שאילתה: "systematic review large language models computing education CS1 evidence quality limitations 2025"
- **[S35]** [AI Code Assistants in Programming Education: A Narrative Literature Review](https://doi.org/10.3390/educsci16060961) — שאילתה: "systematic review large language models computing education CS1 evidence quality limitations 2025"
- **[S37]** [Artificial intelligence in programming education: A systematic review of intelligent, adaptive, and generative systems, learner outcomes, and implementation challenges: Heliyon](https://www.cell.com/heliyon/fulltext/S2405-8440(26)00876-5) — שאילתה: "systematic review large language models computing education CS1 evidence quality limitations 2025"
- **[S38]** [Enhancing Programming Performance, Learning Interest, and Self-Efficacy: The Role of Large Language Models in Middle School Education](https://doi.org/10.3390/systems13070555) — שאילתה: "systematic review large language models computing education CS1 evidence quality limitations 2025"
- **[S39]** [Teaching CS50 with AI: Leveraging Generative Artificial Intelligence in Computer Science Education (SIGCSE TS 2024 - Papers) - SIGCSE TS 2024](https://sigcse2024.sigcse.org/details/sigcse-ts-2024-Papers-1/160/Teaching-CS50-with-AI-Leveraging-Generative-Artificial-Intelligence-in-Computer-Scie) — שאילתה: ""Teaching CS50 with AI" SIGCSE 2024 results students office hours usage data"
- **[S43]** [Mark Liffiton on alphaXiv](https://www.alphaxiv.org/@mark-liffiton) — שאילתה: "CodeHelp Sheese Liffiton patterns of student help-seeking LLM office hours TA instructor data 2024"
- **[S44]** [CodeHelp: Using Large Language Models with Guardrails for Scalable Support in Programming Classes](https://arxiv.org/pdf/2308.06921) — שאילתה: "CodeHelp Sheese Liffiton patterns of student help-seeking LLM office hours TA instructor data 2024"
- **[S46]** [Iris Ma's research works](https://www.researchgate.net/scientific-contributions/Iris-Ma-2250017310) — שאילתה: "Ma Krone-Martins Lopes AI tutors programming course grade distribution Winter 2024 results"
- **[S47]** [Integrating AI Tutors in a Programming Course](https://dl.acm.org/doi/10.1145/3649165.3690094) — שאילתה: "Ma Krone-Martins Lopes AI tutors programming course grade distribution Winter 2024 results"
- **[S48]** [Integrating AI Tutors in a Programming Course](https://arxiv.org/html/2407.15718v1) — שאילתה: "Ma Krone-Martins Lopes AI tutors programming course grade distribution Winter 2024 results"
- **[S49]** [(PDF) Impact of LLM Feedback on Learner Persistence in Programming](https://www.researchgate.net/publication/395779225_Impact_of_LLM_Feedback_on_Learner_Persistence_in_Programming) — שאילתה: "randomized controlled trial LLM programming assistant university introductory course exam performance Europe 2025"
- **[S50]** [Consistently Good vs. Occasionally Great: A Rubric for Open-Ended Feedback Quality from Humans and Machines](https://arxiv.org/pdf/2608.21850) — שאילתה: "randomized controlled trial LLM programming assistant university introductory course exam performance Europe 2025"
- **[S51]** [The GPT Surprise: Offering Large Language Model Chat in a Massive Coding Class Reduced Engagement but Increased Adopters Exam Performances](https://arxiv.org/pdf/2407.09975) — שאילתה: "randomized controlled trial LLM programming assistant university introductory course exam performance Europe 2025"
- **[S52]** [Bridging GenAI policy and practice: Brief instruction improves learning-oriented prompting in an introductory programming course](https://arxiv.org/html/2602.16033) — שאילתה: "randomized controlled trial LLM programming assistant university introductory course exam performance Europe 2025"
- **[S53]** [Curriculum-grounded retrieval-augmented generation in programming education: Response quality, student perceptions, and performance in a randomized controlled trial](https://link.springer.com/article/10.1186/s40594-026-00664-5) — שאילתה: "randomized controlled trial LLM programming assistant university introductory course exam performance Europe 2025"

## שאלות להמשך
- השגת הטקסט המלא של מאמרי CS50 על הטמעת ה-Duck ובדיקה אם יש בהם נתוני עומס צוות.
- האם קיימים ניסויים מבוקרים אקראיים אירופיים (כולל בריטניה) שמודדים נשירה כמדד עיקרי?
- כיצד משפיעים עוזרי AI על סטודנטים ללא ידע קודם לעומת סטודנטים עם ניסיון?
- מה ההשפעה של בדיקת מטלות בסיוע LLM על איכות המשוב ועל הוגנות?
- אילו מדיניויות שימוש בכלים כלליים מפחיתות עקיפת מעקות?