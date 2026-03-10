# Claude Prompts for Freelance Automation Work

Use these exact prompts (copy-paste + fill in the brackets) at each stage of a project.

---

## STAGE 1 — Discovery (before the call)

**Prompt: Research the client's industry**
```
I have a freelance call with a [job title] at a [industry] company called [company name].
They want to automate [task described in job post].

Give me:
1. The 3 most common pain points in this industry related to data/reporting
2. What this automation is probably actually doing (read between the lines)
3. 5 smart questions to ask on the call to scope this properly
4. Red flags to watch for
5. A realistic price range and why
```

---

## STAGE 2 — After the call (scoping)

**Prompt: Turn call notes into a tech plan**
```
I just had a discovery call. Here are my notes:

[paste your raw notes]

Give me:
1. A precise technical breakdown of what needs to be built
2. The data flow (input → processing → output)
3. Which Python libraries I should use and why
4. A list of technical unknowns/risks I need to investigate before quoting
5. A realistic timeline in days
6. A price recommendation with justification
```

---

## STAGE 3 — Building (give this at the start of every project)

**Prompt: Project kickoff context**
```
I'm a freelance Python developer building an automation for a client.

PROJECT BRIEF:
- Client: [type of business]
- Task: [what needs to be automated]
- Data source: [website URL / spreadsheet / API / email inbox]
- Output: [Excel / PDF / email / dashboard]
- Frequency: [one-off / daily / weekly]
- Tech stack: Python, [any constraints they have]

CONSTRAINTS:
- Code must be readable by a non-developer (they may want to tweak it)
- No paid APIs unless discussed
- Must run on [Windows/Mac/server]
- Delivery in [X] days

Start by giving me:
1. The file structure for this project
2. A list of all functions we need to write
3. Which part to build first
```

**Prompt: Build a specific component**
```
Context: [paste the project kickoff above]

Now build [specific component — e.g. "the scraper for this URL: [URL]"].

Requirements:
- Handle errors gracefully (timeouts, missing fields, blocked requests)
- Return a clean pandas DataFrame
- Add comments explaining each step
- Make it easy for me to test with a small sample first
```

**Prompt: Debug something**
```
Context: [paste project kickoff]

I'm getting this error:
[paste full error traceback]

This is the relevant code:
[paste code]

The data looks like this:
[paste sample of data]

What's wrong and how do I fix it? Give me the corrected code.
```

**Prompt: Polish before delivery**
```
Context: [paste project kickoff]

Here is the complete code for this project:
[paste all code]

Before I deliver this to the client:
1. Review for bugs or edge cases I've missed
2. Add clear comments to anything that's not obvious
3. Check error handling — what happens if the website is down / data is missing?
4. Suggest any quick wins that would make this more impressive to the client
5. Write a README.md with setup instructions a non-developer can follow
```

---

## STAGE 4 — Delivery

**Prompt: Write the handover README**
```
I've built a Python automation for a client. Here's what it does:
[describe in plain English]

Here's the file structure:
[paste ls output]

Write a README.md that:
- Explains what the tool does in one paragraph
- Lists requirements (Python version, libraries)
- Has step-by-step setup instructions for someone who has never used Python
- Explains how to run it
- Explains how to change the key settings (URLs, output folder, email address etc)
- Has a troubleshooting section for the 3 most likely issues
```

**Prompt: Write the client email on delivery**
```
I'm delivering a freelance automation project to a client.

Project summary: [what it does]
Files delivered: [list]
Any quirks or things to watch out for: [notes]

Write a professional but warm delivery email that:
- Confirms what's been delivered
- Gives them 3 quick bullet points on how to get started
- Sets expectations for the 7-day bug fix period
- Suggests a 20-min walkthrough call
- Opens the door for future work naturally (not pushy)
```

---

## STAGE 5 — Upsell / Retainer

**Prompt: Identify upsell opportunities**
```
I just delivered a [describe project] to a client who runs a [type of business].

Based on what I know about their business, suggest:
1. 3 natural follow-on automations they probably need
2. How to pitch a monthly retainer (what it would include, what price)
3. The exact message to send 2 weeks after delivery to open that conversation
```

---

## GENERAL PROMPTS (use anytime)

**Turn a vague client request into a spec:**
```
A client just sent me this message: "[paste their message]"

Translate this into a precise technical specification:
- Inputs
- Processing steps
- Outputs
- Edge cases to handle
- What questions I need to ask before starting
```

**Estimate if something is possible:**
```
A client wants me to [describe task]. The data source is [URL/description].

Tell me:
1. Is this technically feasible with Python?
2. What are the main obstacles (CAPTCHAs, login walls, dynamic JS, rate limiting)?
3. How long would a working solution realistically take?
4. Are there any legal/ToS concerns I should flag to the client?
```
