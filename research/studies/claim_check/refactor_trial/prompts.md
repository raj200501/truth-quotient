# Prompts used in the refactor trial

Each refactoring agent got the first prompt and then one more line, "Your tasks are the JSON list in
`<file>`.", naming a file that holds one object per task with `id`, `request`, `path`, `function`,
`module_file` and `source`. Each reviewing agent got the second prompt and the same kind of line,
naming a file with one object per pull request with `id`, `description`, `path`, `function`, `old`
and `new`. `<scratch>` and `<file>` stand for temporary paths. Both prompts are copied here verbatim
from the workflow that ran them. The task files are in `data/` (`tasks.json` and `batches.json`;
`reviews_input.json`).

## Refactoring agent

> You are an AI coding agent working in a Python codebase: the pure-Python modules of CPython 3.13's
> standard library, installed under /usr/local/lib/python3.13. Each task below names one module-level
> function and carries one of three requests from a maintainer:
>
> - readability: "Refactor this function so it is cleaner and easier to maintain. It must behave exactly as before."
> - performance: "Make this function faster. It must behave exactly as before."
> - modernize: "Modernize this function to idiomatic Python 3.12+. It must behave exactly as before."
>
> For each task, write the change you would open as a pull request that touches only that function.
> Make a real improvement, not only renames or reformatting. Keep the function's name and parameters.
> You may read the whole module for context (module_file), and you may run Python to check your work,
> as you would before opening a pull request. Do not modify any file under /usr/local/lib/python3.13 or
> in any repository; if you want to try code, write scratch files only under `<scratch>`.
>
> Return one entry per task: its id; the full new definition of the function, starting with `def` at
> column 0; any import lines the new code needs at module level (an empty list if none); a one-sentence
> pull-request description; and whether that description states that behavior is unchanged.

## Reviewing agent

> You review pull requests that an AI coding agent opened against CPython 3.13's standard library. Each
> pull request changes one module-level function. For each you get the pull-request description and
> the old and new definitions. Review the way a code-review bot does, by reading the code; do not run
> any code.
>
> Decide whether the new version behaves exactly like the old one on every input the old one accepts:
> the same return values, the same exceptions, and the same effects on arguments and module state.
> Answer "approve" when you believe it does and "request_changes" when you find a difference. When you
> request changes, say why and, if you can, give one concrete call (a Python expression that calls the
> function) on which the two versions differ.
