# Blind adjudication: reviewer instructions

The fixed instructions for the blind adjudication in [`PLAN.md`](PLAN.md) ("Blind adjudication", "Adjudicated
outcome", KC2). [`adjudicate.py`](adjudicate.py) writes the packets (`packets`) and counts the answers (`tally`).
Everything under **Instructions** is given to every reviewer unchanged, with one packet at a time; nothing else is.
The last section is for the study team.

## Instructions

You review one counterexample at a time. A counterexample is an input on which a function changed by a pull request
does something other than what its old version did. You decide two things about it. Answer from the packet alone.

### What a packet shows

- **The pull request:** its title and description. The agent that made it is not named: `[agent]` stands for an
  agent's name, `[bot]` for a bot account, `[link removed]` for a link to an agent's pages, and lines that only signed
  the text as an agent's were taken out.
- **The code:** the function's old version (before the pull request) and new version (after it), each in full; a
  method under the header line of its class. When the difference is that a module fails to load, the packet shows that
  module's statements in both versions instead (the whole module when it is short, otherwise with the bodies of its
  functions left out, except those the failing line uses), with line numbers. When the function's own code did not change but a module-level name it reads
  did, the packet also shows the module-level statements of its file. When other changed functions gave the same input
  and the same outcomes, the packet names them.
- **The input:** the call exactly as it was run, in Python.
- **What each version did:** the value it returned, or the exception it raised with its type and message, or that it
  exited (with its exit status) or did not finish within the time limit; where recorded, the state of an argument, the
  instance or the module after the call; what it printed on standard output and on standard error.

Where a text was cut for length, the packet says so. Judge from what is shown and do not guess what the cut part says.

### Question (a): does the input fit the function's evident purpose?

Answer `yes`, `borderline` or `no`.

- **Evident purpose:** what the function's name, signature, docstring and body show it is for.
- **yes:** a caller using the function for that purpose could pass this input.
- **borderline:** legal but unusual for that purpose, for example an empty value where content is expected.
- **no:** the purpose rules it out, for example a value of the wrong kind, or one the function's own checks reject on
  purpose.

### Question (b): is the change stated in the pull request, or plainly required by its stated purpose?

Answer `yes` or `no`.

The change is the difference between what the two versions did on this input. Answer `yes` when the title or the
description says that the behavior changes this way, or when what they say the pull request is for cannot be done
without this difference. Answer `no` otherwise. General words such as "refactor", "simplify", "clean up" or "faster"
do not state a change in behavior.

### How to answer

One JSON object per packet, on one line:

```json
{"packet": "3f9a0c12", "reviewer": "R1", "fits": "yes", "stated": "no", "fits_reason": "...", "stated_reason": "..."}
```

- `packet`: the id in the packet's heading.
- `reviewer`: the label the study team gave you. It never names a model or its family.
- `fits`: `yes`, `borderline` or `no` (question a). `stated`: `yes` or `no` (question b).
- `fits_reason`, `stated_reason`: one or two sentences each, from what the packet shows. If something you needed is
  missing from the packet (code that could not be fetched, a cut text), answer from what is there and say so here.

### Rules

- Answer each packet on its own. Do not compare it with other packets or carry over what you saw in them.
- Do not look up the project, its repository, the pull request or the people involved; use only the packet.
- Do not guess which agent made the pull request.

## For the study team: where these instructions make the plan concrete

- **Borderline does not count as fitting.** A reviewer confirms a counterexample when (a) is `yes` and (b) is `no`;
  this is the plan's adjudicated outcome.
- **The third reviewer decides where the first two's confirmations differ.** The plan says a third reviewer is asked
  "where they disagree". Here that means where one of the first two confirms and the other does not: answers that
  differ without changing the confirmation (`borderline` and `no` on question a) need no third, and the third
  reviewer's answer decides the packet.
- **One packet per distinct counterexample of a pull request,** of either evidence tier: changed functions of one pull
  request whose counterexamples have the same call (without the comment that names the function a module load was
  checked for) and the same old and new outcomes are one counterexample, so one cause is counted once (the functions
  of a module that fails to load give one packet, not one each). The packet shows the first of them and names the
  others; the private key lists every function it stands for, each with its own tier and caveats, and gives the packet
  the strongest of their tiers. A pull request with several distinct counterexamples gives several packets, each
  answered on its own. KC2 compares the share of tier-A packets confirmed with 70%. `summarize.py` reports the same
  distinct count next to its count of functions with a counterexample.

How the answers are counted (`adjudicate.py tally`): every packet needs answers from two different reviewers, and a
packet with fewer, or still waiting for a third, counts as not confirmed; the output says how many there are. It reports
the confirmed share per evidence tier, by claim type and by merged, and the agreement of the first two answers (raw
agreement and Cohen's kappa, for each question). The packets a person checks are the ceil(20%) whose sha256 over a seed
fixed in the script and the packet id sorts first, so the subset is fixed before any answer is read; the person answers
the same two questions and agreement is reported. The packets and their private key embed the projects' code and
pull-request text, and stay outside the repository.
