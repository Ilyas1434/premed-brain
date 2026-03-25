---
title: "Updated Medical School Rankings 2024"
subreddit: "r/premed"
url: "https://www.reddit.com/r/premed/comments/1es5pnl/updated_medical_school_rankings_2024/"
author: "Happiest_Rabbit"
upvotes: 293
flair: "✨Q U A L I T Y"
date_posted: 2024-08-14
date_ingested: 2026-03-20
topics: ["pre-med advice", "pediatrics", "substance-abuse", "medical school rankings", "research opportunities", "clinical-experience", "mental-health"]
summary: "A Reddit user has created an updated medical school ranking methodology that addresses the deficiencies of the US News rankings. The new rankings consider multiple criteria such as research, stats, matriculant diversity, and clinical strength. The rankings can be found on admit.org."
relevance_score: 9
key_stats: {}
status: "processed"
---

# Updated Medical School Rankings 2024

Hey everyone, as some of you know over the last few weeks I've been working on an improved med school ranking methodology that addresses a lot of the deficiencies with the US News rankings. Rather than just looking at stats or acceptance rates, it looks at schools as a whole and evaluates them on several criteria (research, stats, matriculant diversity, clinical strength, etc) which makes the rankings a lot more standardized, fair, and reflective of each school.

You can find a list of the new rankings [here](https://admit.org/school-rankings) and a sheet with most of the raw data used [here](https://docs.google.com/spreadsheets/d/17HKiUn1GnNhlMjp7YbRVq046OGYHQ_p_jQwH7mKdkOM/edit).

https://preview.redd.it/smk3irhzonid1.png?width=1803&amp;format=png&amp;auto=webp&amp;s=200eaf058f6a78a99898b665b66723aff0d4afa3

It generally aligns with the existing rankings but corrects a lot of the flaws that the US news methodology had like:

1. Not penalizing stat-heavy schools with low yields
2. Not ranking schools with lower MCAT medians and high % of low SES and URM matriculants properly (or vice versa)
3. Not including data outside of stats/research, like quality of home residency programs

The weights, criteria, and methodology that went into the ranking are as follows:

**Research Score - NIH Funding (23%)**

I pulled all of the NIH funding dollars allocated to each medical school from [here](https://brimr.org/brimr-rankings-of-nih-funding-in-2023/), which can also be found in the raw data sheet. Similar to the USNWR methodology, overall research funding makes up about \~65% of the research score. I decided to focus the research score entirely on NIH funding rather than other government funding, because I found it to be a more reliable indicator of the strength of research at a medical school.

**Research Score - Research Dollars Per Faculty (12%)**

The total number of faculty for each medical school was pulled from the AAMC [here](https://www.aamc.org/data-reports/faculty-institutions/data/us-medical-school-faculty-trends-percentages), which is also on the raw data sheet. NIH funding was divided by the number of faculty to produce a research dollars per capita figure. This helps control for smaller institutions that have a low number of faculty (and therefore a low overall funding value) but a high ratio per faculty member. USNWR also used this value, but also included the same metrics for government funding which I excluded since I found the NIH research funding to be a more accurate indicator.

**Stats Score - Median MCAT and GPA (35%)**

The initial stats score was generated with a linear regression formula that takes in MCAT and GPA and returns an overall score. It is then adjusted to control for factors such as the percentage of matriculants that are URM and low SES %. This is important when looking at schools like UCSF, which have lower MCAT medians because they focus on accepting disadvantaged applicants (42% URM and 38% low SES), versus schools like NYU which have higher MCAT medians and an extremely low percentage of disadvantaged applicants (24% URM and 6% low SES).

It's also adjusted to incorporate the yield of each school. For example, while Vanderbilt has 521 MCAT median, only 28.19% of accepted applicants actually matriculate to the school (versus the average of 52% and range high of 71.8% at Harvard) and so their stats score should be punished proportionally.

**Clinical Score - Strength of Home Residency Programs (30%)**

The strength of the core rotation home residency programs at each medical school is used to create the clinical score. The five specialties used are Internal Medicine, Neurology, OBGYN, General Surgery, and Psychiatry. Points are assigned based on the strength and rank of each program (based on Doximity), and then summed across all medical schools after some modification to generate the clinical score.

**Summary**

I think that rankings have the potential to do a lot of good and motivate schools to pursue meaningful initiatives that improve the student experience. One of the issues I found with the USNWR methodology (which was only further reinforced after speaking to a current adcom) is that it forced schools to focus on the wrong goals - things like chasing high MCAT medians and low acceptance rates, rather than a diverse student body with unique experiences.

I intentionally didn't include acceptance rates as a criterion because it favors schools that try to field as many applications as possible rather than focusing on fielding applicants that match the school's mission (low number of secondary essays, no public screens, etc).

I'm most excited about the incorporation of URM %, low SES %, yield %, and the clinical score which I believe all contribute to a more balanced and accurate score that is hard to gamify or artificially inflate without actually making improvements to an institution. For example, a school that chooses to only accept applicants with high MCAT medians without assessing mission fit in an attempt to boost rankings will consequentially have lower yield percentages which negates the MCAT jump. Likewise, a school that builds a class with a large proportion of disadvantaged students won't be penalized for having lower MCAT medians.

As always, thank you for reading and let me know what you think!

## Top Comments

**u/NearbyEnd232** (score: 107)

> Very interesting to see UTSW shoot to T20 when most people in Texas see Baylor as the holy grail of medical schools (at least as far as I’ve been told). Additionally, Dell being lower than Long, UTMB, McGovern, AND El Paso
> 
> It’s certainly enlightening for Texas med schools.

**u/Numpostrophe** (score: 63)

> Some thoughts:
> 
> * Punishing schools for yield doesn't really make sense. A school like Vanderbilt is accepting top-tier applicants. Many go elsewhere because they are getting into "better" but still highly ranked programs. Matriculation yield also depends on early acceptance programs, public versus private, etc. Texas schools will have an inflated yield because of the match system.
> 
> * I think your adjustments on research funding are interesting but I'd like to know more. Funding is funding and I'm not sure why non-NIH is unreliable. Also, the emphasis on research funding per faculty can be misleading. Ultimately our usage of research funding is to examine whether students will have impactful research opportunities. A small school with high funding may still be limited in that regard.
> 
> * I like the points about clinical score, though do be careful about residency rankings. For many specialties this isn't very important.
> 
> * STEP pass rate is sorely needed and unfortunately not available
> 
> * We should start getting better match information next year as it becomes public. I'm hoping that this gives a good metric. 
> 
> * URM and SES are interesting. While a noble goal, I'm not sure that it speaks to the strength of a program for the average applicant. Remember that the goal of these rankings is to determine which schools will help you succeed the most as a student.

**u/hueythebeloved** (score: 41)

> Thanks for sharing! I feel like step scores (or something else) would do better to replace MCAT/GPA. MCAT/GPA are important for applicants to get in, but I don't think they reflect the quality of a medical school, like at all

**u/matted_chinchilla** (score: 28)

> All I can think about is why the hell did UCSF send me a secondary when I have a 507

**u/yikeswhatshappening** (score: 12)

> I don’t think anyone takes the residency rankings on Doximity seriously. It’s not a valid way to assess home residency strength. That’s the main issue. 
> 
> It’s also further inaccurate to limit “clinical quality” to “core” programs as 1) *every* med student needs good, well-rounded exposure to each specialty (this is a better measure of the true clinical quality of your program), and 2) many students don’t go into other fields not captured here. Where’s EM and anesthesia, for instance?

**u/klybo2** (score: 12)

> These rankings don’t matter to anyone but pre meds lol

**u/Open_Promotion_5291** (score: 10)

> IMO I feel like P/F grading and free tuition or low cost of attending/living should also be included somehow in these rankings. I feel like these factors matter a lot to the average prospective student.

**u/AngelaTarantula2** (score: 8)

> You should update it to exclude yield. Many schools can artificially raise yield with match systems and yield protecting. Also yield is a metric composed of individual opinions (would you pick Harvard or Stanford?), individual circumstances (UMD gave you more aid than Case Western) and individual preferences (you prefer to stay close to home), so it’s not a good basis for an objective school ranking. Lastly, when a ranking factors in yield, it is double counting many of the other factors intended to be carefully weighted. For example, if financial aid affects yield, and your ranking factors in both financial aid and yield, you’re really just double counting financial aid and messing with the intended weights.

**u/telegu4life** (score: 6)

> My school dropped 20 rankings to #85, should I dropout and reapply this cycle?

**u/[deleted]** (score: 5)

> Why take both stats of accepted class AND yield into account?
> 
> Wouldn’t stats of matriculated class be a better metric?

**u/jacp2000** (score: 4)

> Nova MD over schools like NYMC, SLU and MCW is criminal…

**u/Electronic_Tune8855** (score: 3)

> Thanks for doing this!! Looking forward to all that you continue to develop with admit.org. Good luck with your first year of med school, and let me know if you need any help with doing future research for the site!

**u/Tagrenine** (score: 3)

> My school really went from the 60’s to 98 🤪

**u/SpectrusYT** (score: 3)

> With data that is available, I think you did a great job. It would be impossible to get it perfect.
> 
> To reply to what many other commenters are saying about yield, I think that your rationale in including it is sound; even if people simply are less likely to choose a school due to location, that does matter.
> 
> Also in response to many comments about UR
> /low-SES status, I think it also is valuable to include because having a diverse body of peers is also pretty influential on one’s medical education and journey. Schools that only accept extremely high stats are more likely to have very neurotic and/or “weird” students (I know this isn’t always the case nor is it something that some people want to hear, so I emphasize the MORE LIKELY part). Having people in the middle of the pack is just going to lend to people that were strong in terms of their narrative and experiences, rather than their stats alone.
> 
> Overall, I think this is a great job— I hope people remember though that rankings are not meant to decide everything for you

**u/Unique-Afternoon8925** (score: 2)

> How come some schools go unranked?
