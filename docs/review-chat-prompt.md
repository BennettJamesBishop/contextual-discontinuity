# Prompt for the review walkthrough

I want a slow, conversational walkthrough of the Contextual Discontinuity experiment, spending roughly two hours reviewing PR #1, PR #2 and the two unpublished upstream issue drafts.

Start in this repository on `codex/model-registry-scorer-fixes`, which contains both PRs and the handoff. Check the working tree before switching branches and preserve local changes. Read AGENTS.md and docs/review-handoff.md first, then the linked implementation, design and evidence records. Do not assume access to earlier chats. Verify current PR state; distinguish recorded validation from anything you check today.

Follow the handoff's suggested agenda, but explain one small piece at a time in plain English and pause for my questions. Start with the research question and a brief map. For PR #1, walk through one episode and show exactly what the agent retains and loses at a reset, how summaries are constructed, and what differs from native Control Tower. For PR #2, explain the two scorer bugs, fixes, tests and tradeoffs. Then review both issue drafts and outstanding decisions. Connect explanations to actual code and evidence without giving me a huge code dump.

Keep both PRs unmerged and the issues unpublished. No paid calls, sweeps or model/task substitutions. This is a walkthrough, not permission to implement proposed changes. Record questions, requested changes and my explicit decisions in the review handoff; record substantive approved design changes in docs/decisions.md. Preserve historical snapshots. At the end, save exactly where we stopped and the next authorized steps so another chat can resume implementation reliably.
