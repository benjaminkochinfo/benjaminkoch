---
title: '2,200 tokens a second: Amazon splits the AI answer in two'
dek: AWS's new Trainium3SR pairs its training chip with an SRAM-based chip for the step where a model writes its answer, token by token.
desk: tech
format: note
charts: []
sources:
- {n: 1, title: 'Amazon unveils Trainium3SR, a faster AI inference chip, plus new Trainium, Graviton, and Nitro advancements', publisher: Amazon, url: 'https://www.aboutamazon.com/news/aws/aws-trainium3sr-ai-inference-chip', date: 1 Dec 2026}
watch: ['How much Trainium3SR capacity arrives beyond the limited preview ''over the next few months'' [1].', 'Trainium4, promised for the second half of 2027 [1].']
comment: 'The race in AI hardware has moved from raw power to plumbing: how fast data moves from memory to chip. Plumbing rarely makes a keynote, and usually decides the bill.'
---
Amazon has introduced Trainium3SR, a system that pairs its Trainium3 chip with a new chip built on on-chip SRAM memory, to speed up AI inference [1]. Trainium3 handles "prefill", reading the prompt; the new chip takes over "decode", writing the answer one token at a time, which is limited by how fast weights move from memory [1].

Amazon says its new Ergo coding model runs at more than 400 output tokens a second on Trainium3 alone and up to 2,200 with Trainium3SR [1]. The system is in limited preview [1]. Its custom-chip business, spanning Trainium, Graviton and Nitro, passed a $25bn annual revenue run rate in the second quarter, the company says [1].

**Read the claim for what it is.** These are the maker's own figures, for its own model, on its own hardware. They are useful as a direction: the expensive part of an AI answer is increasingly the waiting, not the thinking. Independent benchmarks will tell you how much of the 2,200 survives contact with other people's models.
