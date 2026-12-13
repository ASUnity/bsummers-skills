---
name: llm-as-judge
description: >-
  Judge, label or score many items with Claude sub-agents, one tightly scoped judge per item, run as a
  workflow. Use whenever an eval needs model-written labels, scores, a blind relabel, or a judge of
  generated outputs such as notes, answers or summaries, and whenever the user says LLM as judge.
---

# LLM as judge

**One judge, one item.** Each judge is one sub-agent that sees exactly one item and returns one answer.
A judge that sees two items compares them, anchors on the first, and lets one judgement leak into the
next; a judge that sees one item can only judge that item.

## The judge

A project agent definition, `.claude/agents/<name>.md`, fixes the judge's scope:

```markdown
---
name: eval-judge
description: A tightly scoped judge. Reads exactly one input file, writes exactly one output file, and returns the same answer.
model: sonnet
tools: Read, Write
---
Read only the one input file your prompt names. Write only the one output file your prompt names, as JSON
matching the answer you return. Judge only what the input file gives you. Return the answer through the
structured output, exactly as written to the file.
```

- **Model**: Sonnet when the brief is tight and the item small; Opus only when the judgement itself is hard.
  Never a model from the family being judged, which prefers its own output.
- **Tools**: Read for its one input, Write for its one output, nothing else. The written file makes every
  answer durable even when the run stops part-way.
- A new agent definition may not load until the next session; check the Agent tool's list of types.

## The inputs

Code, not the judge, prepares the work, so the brief lives in the repo and every judge gets the same one:

1. Write one input file per item, `<batch>/inputs/0001.md` onwards: the brief, then everything the judge
   needs (the item, its context, the rubric), and nothing that gives the answer away (labels, model
   names, the author's reasons).
2. Write `<batch>/index.json` from each number to the item's key, and an empty `<batch>/outputs/`.
3. Keep a batch under 1,000 items: one workflow starts at most 1,000 agents.

The brief asks for **reasoning first, then the scores**, on a short rubric: a yes or no, or 1 to 3 with
each level described. Blind the judge: hide which model or person made the item, and shuffle the order.

## The run

Run each batch as a Workflow, passing only the folder and the count, never the items themselves:

```javascript
const names = Array.from({ length: args.count }, (_, i) => String(i + 1).padStart(4, '0'))
const results = await pipeline(names, name =>
  agent(
    `Read the input file ${args.folder}/inputs/${name}.md. It holds your whole task. ` +
      `Write your answer as JSON to ${args.folder}/outputs/${name}.json. Then return the same answer.`,
    { label: `judge ${name}`, agentType: 'eval-judge', model: 'sonnet', schema: ANSWER_SCHEMA },
  ).then(answer => ({ name, answer })),
)
return { judged: results.filter(r => r && r.answer).length }
```

The `schema` forces each answer into a fixed shape, checked as the judge returns it. When a usage limit
stops the run, relaunch it with `resumeFromRunId`: finished judges come back from the cache.

## After the run

1. Gather every output into one table keyed by the index, and list any missing output by name.
2. Check the judge against a person before trusting it: the person answers 30 to 50 items blind, and
   the agreement (percent and Cohen's kappa) decides whether the judge's scores count.
3. When two labellers disagree, show the person the disagreements, both sides' reasons beside each.

A worked example is the Spotter repo's judging eval: `evals/judging/judge.py` prepares and gathers,
`.claude/agents/eval-judge.md` is the judge.
