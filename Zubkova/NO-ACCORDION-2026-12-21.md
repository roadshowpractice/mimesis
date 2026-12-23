# No accordion

*Triple Rhyme Challenge · 21 December 2026 · A companion to [Ziggy’s Zubkova–Holland note](ZUBKOVA-HOLLAND-WRITEUP-2026-12-21.md)*

![A fence post, a letter sent by post, and a sentry at his post. Each picture has its own POST.](NO-ACCORDION-CARD.png)

> I leaned against a \_\_\_\_\_\_\_\_, sent my resignation by \_\_\_\_\_\_\_\_, and went back to my \_\_\_\_\_\_\_\_.

Write **POST** in all three blanks. Now erase the middle one. You still know every word in the answer, but you’ve left a hole in the sentence.

That’s the **no accordion rule**. Keep every occurrence in its place, even when the same word comes up again. This example tests how we record answers. Whether a particular round accepts repeated words as rhymes is a separate decision.

## What counts as a repeat?

In [Carl Olson’s puzzle](examples/README.md), the proposed answers are *lemur*, *femur* and *Beemer*. The sound links them. The story tells us which one broke. In our multilingual game, *GHOST · МОСТ · POST* puts the Russian word for *bridge* in the middle. The clue and the language of each blank still matter.

Ziggy’s [discussion of 45 and 47](ZUBKOVA-HOLLAND-WRITEUP-2026-12-21.md) gives us a parallel. If two accounts occupy two positions in one record, assigning them to one persona leaves two positions to explain. A shared description gives us no license to erase either occurrence.

The game keeps two kinds of information.

| What we keep | What would be lost |
| --- | --- |
| **Places within a round.** Record the ordered triple `(POST, POST, POST)`. | A set of distinct spellings, `{POST}`, loses the count and the assignment to clues. |
| **Steps between versions.** Each advance creates a fresh version, even if the text returns to an earlier wording. | Keeping only the latest distinct wording can erase a move that really happened. |

Call one version advance $V$. On a history with version number $n$, one advance reaches $n+1$ and two reach $n+2$. Thus **$V^2 \ne V$**. This is what *non-idempotent* means here. Counting occurrences alone would never prove it. The rule that each advance creates a fresh version does the work.

## Do we have a Holland group yet?

**We have a model. We haven’t shown that the game itself realizes it.**

Take three distinct answers that rhyme with one another. If rhyme is the only test, all six arrangements survive. The permutations of the three places form the group $S_3$. If each clue uniquely selects its answer, only the identity survives. Swapping two answers twice takes us back to the start. Advancing twice takes us two versions forward.

Holland’s [representation theorem](https://doi.org/10.1017/CBO9780511721243.017) lets a lattice-ordered group act faithfully by order-preserving permutations of a chain, a totally ordered set. A nontrivial finite group such as $S_3$ cannot do this. If an increasing bijection moves a point up, repeated applications keep moving it up. The same argument works downward. A swap must come back after two moves.

Here’s a small model we can actually check. Imagine a two-way sequence of complete, valid rounds indexed by all integers. Let $T_k(n)=n+k$. These shifts compose by addition, reverse by changing the sign of $k$, and preserve order. Their pointwise minimum and maximum are the shifts with the smaller and larger offsets. That gives a lattice-ordered group isomorphic to $\mathbb Z$. Its meet and join are idempotent. Advancing one step is not.

With three independent integer tracks we could use $\mathbb Z^3$ with coordinatewise order. Moving them together gives the diagonal $(k,k,k)$. A change to one word can break the rhyme, so independence needs proof.

**The next test** is to give a reversible rule for moving between valid triples. Check the clues, language and rhyme in both directions. Show that every allowed shift works throughout the proposed chain. A version history that starts at round one and only grows has no predecessor for round one. Numbering the rounds alone cannot supply the missing inverse.

---

The no accordion rule comes from the game designer. This note applies Zubkova’s ideas to the game. For the linguistic background, see [Zubkova on context](zubkova-2010-trial.txt#L1025-L1035) and [Ziggy’s introduction](ZIGGY-INTRO-2026-12-21.md).
