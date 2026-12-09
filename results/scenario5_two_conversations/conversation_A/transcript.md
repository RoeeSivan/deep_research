# Clarification transcript: Scenario 5: conversation A (paused, resumed)

- Research: `res_2e207b8a` · conversation `conv_A` · search: **MOCK (labelled fake results)**
- Final status: **done** (report_ready)

**Original request:**

> Research AI agents in education

**Updated request:**

> Research AI agents in higher education worldwide over the last three years (roughly 2022-2025), to support a decision on whether to run a pilot. Cover the main use cases (tutoring/personalized learning, teaching and grading support, admin/student services), evidence of effectiveness from real deployments and studies, existing university pilots and lessons learned, costs and implementation requirements, and risks, ethics and policy considerations.

## Q1 · checkpoint A

State at the pause: status `waiting`, searches run 0, sources 0, approved plan version: None.

**Manager:**

> "AI agents in education" covers many uses and levels, so a few details will help focus the research.

**Question 1:**

> Which education level should the research focus on?

- K-12 schools
- Higher education
- Corporate/adult learning
- All levels

**Question 2:**

> Which aspects matter most to you?

- Tutoring & personalized learning
- Teacher support & grading
- Admin & student services
- Risks, ethics & policy

**Question 3:**

> What is the goal, and is there a region or time range to focus on?


**User (answer):**

> Higher education, last three years, worldwide. Goal: decide whether to run a pilot.

## Q2 · checkpoint B · plan v1

State at the pause: status `waiting`, searches run 0, sources 0, approved plan version: None.

**Manager:**

> The plan covers five topics: use cases, evidence of effectiveness, university pilots and lessons learned, costs and implementation, and risks/ethics/policy. It assumes a single university running a modest pilot.

**Question 1:**

> Should the plan narrow to a specific pilot use case?

- Only tutoring/learning support
- Only teaching & grading support
- Only admin & student services
- Drop costs topic


**User (approve):**

> (no text)

## Plan versions

### Plan v1 (approved by the user)

Research question:

> What are the main use cases, measured effectiveness, real university pilot experiences and lessons learned, costs and implementation requirements, and risks/ethics/policy considerations of AI agents in higher education worldwide from roughly 2022-2025, so that a university can decide whether to run its own pilot?

Scope:

> In scope are AI agents in higher education worldwide from about 2022-2025 across use cases, evidence, pilots, costs, and risks/policy; K-12, corporate training, and pre-2022 intelligent tutoring research (except as brief background) are deliberately excluded.

| topic | query |
|---|---|
| Use cases of AI agents in higher education | AI agents higher education use cases tutoring grading student services 2024 2025 |
| Evidence of effectiveness from deployments and studies | AI tutor university randomized controlled trial learning outcomes 2023 2024 study |
| University pilots and lessons learned | university generative AI agent pilot lessons learned case study 2024 |
| Costs and implementation requirements | cost of deploying AI teaching assistant chatbot university implementation requirements LMS integration |
| Risks, ethics and policy | generative AI higher education policy guidance ethics privacy academic integrity UNESCO EDUCAUSE 2023 2024 |
| University pilots and lessons learned | EDUCAUSE AI landscape study 2024 higher education adoption survey results |

## Searches that actually ran

| query | status | attempts | sources |
|---|---|---|---|
| AI agents higher education use cases tutoring grading student services 2024 2025 | ok (MOCK) | 1 | 2 |
| AI tutor university randomized controlled trial learning outcomes 2023 2024 study | ok (MOCK) | 1 | 2 |
| university generative AI agent pilot lessons learned case study 2024 | ok (MOCK) | 1 | 2 |
| cost of deploying AI teaching assistant chatbot university implementation requirements LMS integration | ok (MOCK) | 1 | 2 |
| generative AI higher education policy guidance ethics privacy academic integrity UNESCO EDUCAUSE 2023 2024 | ok (MOCK) | 1 | 2 |
| EDUCAUSE AI landscape study 2024 higher education adoption survey results | ok (MOCK) | 1 | 2 |

## Manager decisions (action + operational reason)

- `ask_user`  
  Request is broad; goal, level and scope would change the searches.
- `plan_research`  
  User gave level, time range, region and goal; enough to plan.
- `ask_user`  
  Plan v1 ready; need user approval before searching.
- `approve_plan`  
  plan v1 approved by the user
- `search_web`  
  Plan v1 approved, running its 6 queries.
- `write_report`  
  All five topics have ok results with sources; writing.
