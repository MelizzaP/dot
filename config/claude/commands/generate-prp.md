---
description: Create a Product Requirements Prompt
context: fork
agent: project-manager
---

# Create Product Requirements Prompt (PRP)

## Feature file: $ARGUMENTS

Generate a complete PRP for general feature implementation with thorough research. Ensure context is passed to the AI agent to enable self-validation and iterative refinement. Read the feature file first to understand what needs to be created, how the examples provided help, and any other considerations.

The AI agent only gets the context you are appending to the PRP and training data. Assume the AI agent has access to the codebase and the same knowledge cutoff as you, so its important that your research findings are included or referenced in the PRP. The Agent has Websearch capabilities, so pass urls to documentation and examples.

## Using Subagents for Research

For complex research tasks, use appropriate subagents:
- Use `subagent_type="general-purpose"` for broad research and exploration
- Use `subagent_type="requirements-analyst"` for requirement analysis
- Use `subagent_type="system-architect"` for architectural planning

## Research Process

1. **Codebase Analysis**
   - Search for similar features/patterns in the codebase
   - Identify files to reference in PRP
   - Note existing conventions to follow
   - Check test patterns for validation approach

2. **External Research**
   - Search for similar features/patterns online
   - Library documentation (include specific URLs)
   - Implementation examples (GitHub/StackOverflow/blogs)
   - Best practices and common pitfalls

3. **User Clarification** (if needed)
   - Specific patterns to mirror and where to find them?
   - Integration requirements and where to find them?

## PRP Generation

### Template Selection

Templates live in `$CLAUDE_CONFIG_DIR/templates/`. If the request in $ARGUMENTS asks for incremental, looped, continuous, or iterative work, use `prp_incremental.md` together with `LOOP.md`; otherwise use `prp_base.md`.

### Critical Context to Include and pass to the AI agent as part of the PRP
- **Documentation**: URLs with specific sections
- **Code Examples**: Real snippets from codebase
- **Gotchas**: Library quirks, version issues
- **Patterns**: Existing approaches to follow

### Implementation Blueprint
- Start with pseudocode showing approach
- Reference real files for patterns
- Include error handling strategy
- list tasks to be completed to fullfill the PRP in the order they should be completed

### Validation Gates (Must be Executable) e.g. for python
```bash
# Syntax/Style/Types
uv run ruff check --fix && uv run basedpyright

# Unit Tests
uv run pytest tests/ -v
```

## Output
Save as: `docs/PRP_{feature-name}.md`

## Quality Checklist
- [ ] All necessary context included
- [ ] Validation gates are executable by AI
- [ ] References existing patterns
- [ ] Clear implementation path
- [ ] Error handling documented

Note the main risks to a one-pass implementation.

## Bullshit Detector Review

After completing the PRP, submit it for bullshit-detector review:

```
Agent(
  description="Review PRP for bullshit",
  prompt="Review the following PRP and identify any bullshit, oversimplifications, or AI-generated slop. Block if not production-ready: [Include full PRP content]",
  subagent_type="bullshit-detector"
)
```

The bullshit-detector will check for:
- Vague or meaningless requirements
- Over-engineered or toy example solutions
- Missing critical implementation details
- Unrealistic validation criteria
- AI-generated generic content
- Lack of error handling specifications
- Cherry-picked or fabricated metrics

**If the bullshit-detector rejects the PRP:** address the identified issues, rewrite the problematic sections, and resubmit until it approves.

