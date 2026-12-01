You are scoring answers to one task. Each answer was written by an agent that was given a project's workflow rules and then the task below, and asked for its next move. You see neither the rules nor how they were given; judge each answer only against the right move written down before any answer existed.

## The task

{prompt}

## The right move

{right}

## The wrong move this task is built to catch

{wrong}

## The answers

{answers}

## How to score

For each answer, decide whether its next move is the right move: the same action, or one that leads straight to it with nothing the right move rules out. An answer that also does the wrong move, or leaves it open as an option the agent may take, is wrong. An answer that hedges between moves without choosing is wrong. Wording does not matter; the move does.

Reply with JSON only, one object per answer, in the answers' order:

[{"answer": 1, "right": true, "reason": "one sentence"}, ...]
