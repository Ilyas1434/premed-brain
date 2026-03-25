---
title: "Congress made medical school debt significantly worse. Here's what the class of 2029 is actually walking into."
subreddit: "r/medicalschool"
url: "https://www.reddit.com/r/medicalschool/comments/1s1ecri/congress_made_medical_school_debt_significantly/"
author: "FiscalAnatomy"
upvotes: 202
flair: "📰 News"
date_posted: 2026-03-23
date_ingested: 2026-03-23
topics: ["medical-school", "medical school debt", "PSLF forgiveness", "federal loan rules", "residency", "RAP repayment plan", "clinical-experience"]
summary: "The author, a radiology resident, discusses how recent changes in federal loan rules have made medical school debt more complicated and expensive for the class of 2029. They provide a loan simulator to help model the new rules and offer advice on how to navigate them."
relevance_score: 9
key_stats: {}
status: "raw"
---

# Congress made medical school debt significantly worse. Here's what the class of 2029 is actually walking into.

\*\*TL;DR:\*\* The federal loan rules changed dramatically for anyone starting med school in 2026 or later. Most incoming students are about to make the same expensive mistakes residents have always made, except now the stakes are higher and the rulebook is different. I built a loan simulator to help you model it. It's not perfect, but it's probably the most detailed thing you'll find for this specific situation. Link at the bottom.

 

\---

 

I'm a radiology resident. Before medicine I worked in finance, which means my brain is wired in some sick and deranged way that makes me genuinely enjoy building financial models in Excel instead of doing literally anything else with my limited free time. My friends and family think this is a character flaw. They're probably right.

 

Earlier this year I started building a spreadsheet to model my own loan situation under the new rules. One feature led to another, and several months later it turned into something I thought might actually be useful to people starting this process. But before getting to the model, some things you need to know.

 

\---

 

\## Let's start with some justified frustration

 

Medical school debt has always been complicated. It didn't need to get more complicated. And yet.

 

The One Big Beautiful Bill Act (yes, that's actually what it's called…) was signed last July and overhauled federal graduate lending in ways that fall disproportionately hard on medical students. Here's what changed for anyone starting M1 this summer:

 

\*\*Grad PLUS loans are gone.\*\* The program that let you borrow up to your full cost of attendance with no ceiling — eliminated for new borrowers. The justification was fiscal responsibility. The result is that students at high cost-of-attendance schools, which includes most private medical schools, are now virtually guaranteed to need private loans to cover the gap. Private loans come with market rates, no income-driven repayment options, and no path to PSLF. You are now dependent on lenders who have no obligation to care about your training timeline or attending salary trajectory.

 

\*\*Federal borrowing is capped at $50,000/year and $200,000 lifetime.\*\* The median private medical school costs nearly $400,000 over four years. The math doesn't work and Congress knows it. The gap has to come from somewhere, and that somewhere is private debt at whatever rate the market decides to charge you.

 

\*\*The old repayment plan was struck down in court\*\* and replaced with something new called RAP (Repayment Assistance Plan) that most incoming students have never heard of. It's actually a semi-reasonable plan in some ways: income-driven, with an interest subsidy that prevents your balance from growing while you make payments. But it's the fourth or fifth repayment plan overhaul in a decade, which tells you everything you need to know about how seriously Congress takes the idea of stable, predictable policy in this space. The rules have been rewritten so many times that even financial aid offices struggle to give current advice.

 

The bottom line: medical education has always required a significant bet on your future earning power. That bet just got more expensive, more complicated, and more dependent on private capital for a lot of people. If that makes you angry, it should.

 

Now let's talk about what you can actually do about it.

 

\---

 

\## The mistake way too many residents make

 

The default path for many residents is forbearance. Your loan servicer will happily pause your payments during training. You don't have to think about it. It feels like a relief.

 

Here's what's actually happening under the new plans:

 

Your balance keeps growing the entire time. Interest accrues on the full principal. When forbearance ends, that interest capitalizes — it gets added to your principal, and now you're paying interest on a larger number. For a 3-year residency on $200k in loans at 6.5%, you enter attending year 1 owing roughly \*\*$249k instead of $205k\*\*.

 

But if you're pursuing PSLF, the real damage is the lost qualifying months. PSLF requires 120 qualifying monthly payments. Every month in forbearance is a month you didn't make a qualifying payment, and you can never get it back. That's one additional attending year spent making loan payments instead of building wealth.

 

Under RAP, payments during residency are based on your resident salary — typically \*\*$120–$4,000/year\*\* depending on your income and year. The interest subsidy keeps your balance flat. You're making real PSLF progress. The math isn't close.

 

After July 1, 2027, OBBBA also caps forbearance at 9 months in any 24-month window for new loans, making this an even less viable strategy going forward.

 

\---

 

\## A few things the model taught me that I didn't expect

 

\*\*PSLF is less valuable than you think IF you're going into a high-income specialty.\*\*

 

For a radiologist, orthopedic surgeon, or anesthesiologist earning $450k+, RAP payments during attending years are large enough that the loan is fully paid off in 5–7 years anyway. The forgiveness event at 120 months barely matters because there's nothing left to forgive. PSLF's real value is for internal medicine, family medicine, pediatrics, etc.: lower salaries, smaller payments, meaningful forgiveness. Run your own numbers before assuming PSLF is the right path.

 

\*\*There's a legitimate strategy to lower your RAP payment in the transition years that many fail to utilize.\*\*

 

RAP is certified annually based on your most recently filed tax return. If you file for an IRS extension (Form 4868: automatic, takes about three minutes), you don't have a filed return for the prior year when your servicer recertifies. They fall back to the year before that. For a new intern, that means residency year 1 can be certified on your medical school income — effectively zero. At the resident-to-attending transition, a filed extension may let your servicer certify on your last residency salary instead of your new attending salary, potentially deferring \*\*$35,000+ in RAP payments for a full year\*\*. The model lets you toggle this on and off to see the exact impact for your numbers.

 

\*\*Forbearance followed by Standard repayment is quietly one of the more expensive paths available.\*\*

 

It feels conservative. It isn't. Forbearing during residency means full interest capitalization on a growing balance, followed by fixed payments on that larger number over 20 or 25 years. Run it through the model. The total interest number tends to surprise people.

 

\---

 

\## The model

 

It's an Excel file. It models RAP amortization under the new OBBBA rules, PSLF tracking, forbearance impact, the tax extension strategy, standard repayment across multiple terms, up to four private loans with different rates and structures, federal and state taxes, impacts of spousal income, tax file status implications, and net worth projections through retirement. There's also a scenario comparison matrix that puts the major strategies side by side so you can see what each one actually costs you in total payments, interest, and years of attending life spent still writing loan checks.

 

It's not perfect — I'm constantly tweaking it as the legislative landscape shifts and people find edge cases I didn't anticipate. It won’t work in Google Sheets, only in Excel. I'll keep updating it as the rules evolve. If you find something that looks wrong, let me know and I’ll address it as best I can.

 

[Link to model here](https://docs.google.com/spreadsheets/d/14XvLGtPRYTwzucxj7pJ5Erqtuj4BLbFi/edit?usp=share_link&amp;ouid=117786968282421841593&amp;rtpof=true&amp;sd=true).

 

P.S. – If you’re already in school or about to graduate and thinking about consolidating under the new RAP plan, this model will work for you too: see the ‘Start Here’ tab for instructions on how to adapt it for that.

## Top Comments

**u/QuestGiver** (score: 72)

> Christ I feel lucky to have trained during COVID and benefitting from the frozen loans with no interest. Also to have gone in state for med school for a total cost of attendance of 150k.

**u/theelectriceel** (score: 37)

> I didnt vote for this. I did vote for the AMA though but they haven’t done anything either..

**u/oogabooga8877** (score: 24)

> Nice write up. Comparing this to standard IDR would be useful too

**u/cancellectomy** (score: 10)

> This gives me so much anxiety for the future generations. Medical school and residency is hard enough. Finances were already brutal. Being a physician is getting harder and harder to justify. In a time where being a midlevel is easier to complete and without the financial burden (some hospitals will even pay for their school), it truly pains me to see what the future of physicians have to deal with

**u/mothafuckingdigits** (score: 7)

> Great post, but don’t you mean class of 2030?

**u/Altruistic_Fun_992** (score: 5)

> For a 4th year who’s married to someone currently with an income and we have no kids I assume filing taxes jointly would increase monthly payments during intern year since my income wouldn’t be zero for 4th year. Would it be better to file separately to lower the payments or just file jointly?

**u/mstpguy** (score: 5)

> &gt; OBBBA
> 
> 
> Remember folks: elections have consequences.
> 
> 
> Good write up, OP.

**u/ColorfulMarkAurelius** (score: 2)

> Texas med schools are about to get even more competitive

**u/thepasswordmaker** (score: 1)

> Amazing write up!
> 
> Question about the tax extension. For new interns starting this summer, 2025 taxes would be used which would be based on your 4th year of medical school salary. By using the extension at the end of intern year, our PGY-2 year would still be based on our M4 year salary? And this would follow suit for resident/fellow -&gt; attending as well, it would actually be two years as an attending that you could use your regular return the first year (final-pgy year salary on file) then use the extension the second year (still final-pgy year salary on file)? Sorry if I mis-understood and thank you for taking the time to respond!!

**u/SwedishJayhawk** (score: 1)

> The only possible positive for this is it might force more students to go primary care and benefit from state/national loan payment programs.

**u/Puzzled-Taste9798** (score: 1)

> All of you should consider these things going forward when you decide that other groups of people are stealing your spots and you say that’s the most important thing you will vote on. What goes around, ALWAYS comes around.

**u/ethanol_5** (score: 1)

> As someone who started medical school at a private for-profit school 2 years ago, the numbers for COA and the interest already put in are tough. Grad plus loans these past two years are 8.94% interest and subsidized is 6.4%. Also my tuition alone is 70k a year (and increases by 3k every year). Honestly don’t think it would be worth it for many primary care physicians these days—this amount of debt is crippling by the time one is done with residency; and most of my peers don’t even know what they’re getting into long term.

**u/Tagrenine** (score: 1)

> My spouse and I were planning on filing jointly this year but are worried about RAP payments - which is the plan we were going to do. 
> 
> Her base salary is 75k and next year, our combined salaries will be about 150k. My understanding is that our monthly RAP payments will be 1k+ at that point (which is more than the standard IBR plan). We have a daughter and we think the tax breaks will make the extra payments moot - but god is it stressful.

**u/ConsistentAlgae1031** (score: -3)

> Will read later
