# Your suggestions and decisions, from the very first message (2026-10-09 to 2026-10-19)

Compiled 2026-10-19 from the 284 distinct user messages in the saved chat logs (`chat_history/chat_logs/_user_messages_all.txt` has them word for word, cut at 600 characters each).
Lists of pasted test questions and pasted friend answers are not repeated here. Dates are UTC.

## A. The first idea and PIP1 (Oct 9)
1. Build a rulebook of the problems tied to each sensor, and to combinations of sensors, and use it in the RAG.
2. Train or adapt the small model on the rulebook so it can answer from it.
3. Get clarity first on where embeddings, fine-tuning and the language model each belong.
4. When a query comes, search the past data logs (in a database) and the rulebook (database and vector database) in parallel, then pass everything to the small model. Name this PIP1.
5. Research the different RAG approaches next, to improve the pipeline.

## B. PIP2 (Oct 12)
6. Hybrid RAG: a cache for quick answers, an FAQ answer sheet, adaptive RAG (less effort on easy questions, more on hard ones), and user feedback (right or wrong) that updates weights. Keep the advanced RAG mechanism as it is. Add parallel retrieval. Save it as `PIP2_pipeline.md`.
7. Do not fix the models yet. Research how to write rulebooks, build a synthetic dataset from researched cases (not blindly), test several small models, and choose the one that fits the results. Use parallel retrieval for speed.

## C. Testing, issues and the tasks (Oct 13-14)
8. Instead of training, validate the pipeline with newly created questions and answers.
9. Go through the issues section by section, starting with speed. Study how Siri and car assistants work and take lessons. Build A, B, C and D, without making semantic understanding poorer.
10. Re-ask the user to elaborate, instead of saying "I don't have data". If only part of a question is unclear, re-ask just that part.
11. Use the SQLite logs for questions about past data.
12. For unusual words, build a dictionary of similar-meaning words clustered together with a vector representation, so the model understands them.
13. Save plans and results as documents (the issue-2 solutions, Task 1 and Task 2 results, the new problems). Before the real-data run, make sure all the documents exist. Then run the real-data test, fix its issues and give a verdict.
14. Get independent questions from other people before the Pi test, and the order should be: independent questions, then the Pi, then the changes. A prompt for people to write questions, workable even without AI and without car knowledge. Fix issues A and D (data trust and security).
15. Do not compromise accuracy by prioritising speed; keep them balanced. Question the need for the word list (why not let the small model identify the question?). Answer the question as a whole, not split. Fix things yourself.
16. Make the small model read the query and point to the data to fetch, instead of rule-based keyword mapping. Verify every matcher output with the small model in parallel, and let the small model correct the matcher when it is wrong.

## D. Raspberry Pi, first round (Oct 14-15)
17. Keep the Pi files ready. Make a zip named "Raspberry Pi" with a step-by-step README for another laptop. Check the results I ran on the Pi. Give PowerShell steps. Review quickly, in parallel, and do not run the next step yourself.
18. List everything done without asking first, and explain it in simple points.

## E. The small model as router and the PIP3 design (Oct 16)
19. Test with and without the small model as router. Research the internet for ways to manage query understanding quickly, give pointwise insights, and a verdict on how each helps. Check the documents before starting the waves.
20. After Wave 1 showed little gain: stop piling things in. Go back to the old checkpoint with the small model as the query router.
21. The main priority is domain questions, not silly everyday ones. Rule-based workers cannot understand the context, so use the small model for understanding. Keep a graph of question relations, and a cache placed between the user query and the graph. The cache should not keep answers; it keeps HOW TO FETCH, for a tuple of keywords, so answers are fetched without the small model. If the graph or cache is unsure, the query goes to the small model for direction: it acts as a saviour or mentor without causing errors, and it is also used to build the cache and the graph. (This is the Design 1 idea; the full message was cut off in my first version of this list.)
22. Fix the 1.5B model itself, and show the query-processing steps before retrieval.
23. Add a verifier at the end. Ask the user a multiple-choice question when unsure. Use verification layers from different angles, and only retrieve when all of them pass.
24. The recipe cache must not accept questions easily; make it strong and confident.
25. Use a model of about 1B to verify the answer addresses the query. Compare Gemma with Qwen 1.5B.
26. Fix the small issues later, once space, time and answer quality are good. Handle multi-part questions by splitting at sentence or question level (later changed, see 31).
27. The cache stores instructions (what to do), not values, so live data is captured. For different cars, write a different rulebook.
28. Keep Design 1 (before retrieval) and Design 2 (after retrieval) as PIP3, run the questions, and give a verdict. Keep usage low while background tasks run.
29. Fine-tune the model for better performance, and make it general, not biased to this one task. Search for real-world data and use it.
30. Train in two ways in parallel: keep the fine-tuned weights as a file, and also train on PIP2 from that fine-tuned model. Use checkpoints.
31. Treat the message as a single query instead of splitting sentences. For the others, I should choose the best fix.

## F. After the fine-tuning (Oct 18)
32. Explain issues with an example: question, our answer, expected answer.
33. Ask what the problem statement really wants. It is not an assistant for every parameter. Satisfying what the available data supports is enough.
34. Fix issue 2 properly. Look for real datasets instead of writing the data myself. Give a prompt for friends to write real questions (including CAN and Android HAL).
35. For battery confusion, check several words, not one, to confirm the context. Everyday requests with no known keywords get "don't respond".
36. Choose the best fix and fix issues 1, 5, 6, 4, 2, 3, 10 and 9. Report after the runs.
37. Collect real questions from friends (including AI-written persona questions as a stand-in), and turn them into test files.
38. The pipeline should improve as it receives more data: check which files store values. Updating the cache and lexicon files is fine, but updates must never replace good existing entries (add only).
39. If no major issue remains, rebuild the package and test it on the Pi.

## G. Pi test and wrap-up (Oct 18-19)
40. Show the whole pipeline as a diagram.
41. Use a pen drive to install the OS (the SD card was too hard to reset). Erase the OS from the drives afterwards.
42. Only common, crisp questions need to be under 2 seconds. Questions that need follow-up can take longer. Do not lose accuracy chasing time. The pipeline follows this line.
43. Make sure nothing important is lost: save the whole chat as markdown, store chat logs before every compaction (done with a hook), and keep a list of these suggestions.
44. Be honest about who designed what. Your ideas (rulebook, small-model router, verification and multiple-choice, instructions not values, one-message-one-query, add-only updates) are the architecture. The code and the building blocks are mine and standard.
