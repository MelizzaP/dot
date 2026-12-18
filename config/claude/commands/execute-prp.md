---
description: Execute Product Requirements Prompt
context: fork
agent: developer
---

# Execute PRP

Implement a feature using the PRP file.

## PRP File: $ARGUMENTS

## Execution Process

1. **Load PRP**
   - Read the specified PRP file
   - Understand all context and requirements
   - Follow all instructions in the PRP and extend the research if needed
   - Ensure you have all needed context to implement the PRP fully
   - Do more web searches and codebase exploration as needed

2. **Plan**
   - Identify implementation patterns from existing code to follow and track the work as you go.

3. **Execute the plan**
   - Execute the PRP
   - Implement all the code
   - For complex subtasks, consider using specialized subagents:
     - `subagent_type="maintenance-support"` for bug fixes
     - `subagent_type="devops-engineer"` for CI/CD or infrastructure
     - `subagent_type="qa-engineer"` for comprehensive testing

4. **Validate**
   - Run each validation command
   - Fix any failures
   - Re-run until all pass with 0 errors, 0 warnings, 0 skipped
   - Carefully check logs and command outputs for errors or unexpected behavior
   - Consider using `subagent_type="qa-engineer"` for thorough validation

5. **Bullshit-detector review** (required before completion)

   Submit your implementation for bullshit-detector review:
   ```
   Agent(
     description="Review implementation",
     prompt="Review the implementation for bullshit, AI slop, and production readiness. Check all code, tests, and documentation. Reject if not production-ready.",
     subagent_type="bullshit-detector"
   )
   ```

   The bullshit-detector will verify:
   - No placeholder or toy code
   - Proper error handling implemented
   - Real tests that actually test functionality
   - No AI-generated verbose garbage
   - Production-ready code quality
   - No fabricated test results

   **If rejected:** fix every issue before proceeding

6. **Complete**
   - Ensure all checklist items done
   - Ensure bullshit-detector approval received
   - Run final validation suite
   - Report completion status
   - Read the PRP again to ensure you have implemented everything

7. **Reference the PRP**
   - You can always reference the PRP again if needed

