---
allowed-tools:
  - Read
  - Glob
  - Grep
  - Bash
  - Agent
  - TodoWrite
  - AskUserQuestion
---
# Review Elixir PR

Follow the `Instructions` below to perform a comprehensive code review of an Elixir pull request, focusing on code quality, readability, maintainability, Elixir/OTP best practices, Phoenix/Ecto patterns, and style guide compliance.

## Variables

branch_name: $0 (required - the git branch to review)
pr_number: $1 (optional - the GitHub PR number for additional context)

## Instructions

1. **Setup & Context**
   - If `branch_name` is provided, run `git fetch origin` and `git checkout <branch_name>` to switch to the branch
   - If `pr_number` is provided, fetch PR details using `gh pr view <pr_number>`
   - Run `git diff origin/main...HEAD` to see all changes in the branch
   - Run `git log origin/main..HEAD --oneline` to see commit history
   - Read the changed files themselves, not just the diff, to get exact line numbers and context

2. **Code Analysis**
   - For every issue, provide:
     - Exact file path (e.g., `lib/my_app/services/email.ex`)
     - Exact line number(s) where the issue occurs
     - The actual problematic code snippet from the file
     - Detailed explanation of what's wrong and why
     - A concrete code example showing the fix

3. **Invoke Elixir PR Reviewer Skill**
   - Use the `elixir-pr-reviewer` skill to perform a comprehensive code review
   - The skill will analyze:
     - Code quality and readability
     - Maintainability and testability
     - Elixir/OTP best practices and idioms
     - Phoenix framework patterns (if applicable)
     - Ecto query and schema patterns (if applicable)
     - Style guide compliance (Elixir formatter)
     - Pattern matching and functional programming best practices
     - Supervision tree design
     - Test coverage and quality

4. **Review Focus Areas**
   - **Architecture**: UseCase pattern compliance (`call/1` entry points), domain boundaries, facade access, no Helpers/Utils modules
   - **Assertive Code**: No defensive nil on preloaded assocs, no unnecessary rescue, no unreachable code, validation at correct layer
   - **Security**: `additionalProperties: false` on request schemas, JWT claim stability, log redaction, auth pipeline ordering
   - **Database Ops**: Batch operations over loops (`update_all`/`insert_all`), `Ecto.assoc/2`, soft delete filtering, import collisions
   - **Necessity**: Flag wrappers that add no value, premature abstractions, AI-generated boilerplate comments, dead code
   - **Pattern Consistency**: Uses existing codebase patterns, no new patterns without justification
   - **Readability**: Clear function names, pattern matching, pipeline operators (no single-pipe chains)
   - **OTP Principles**: GenServer completeness, supervision strategy, error propagation

5. **Testing & Validation**
   - Run tests: `mix test`
   - Check code formatting: `mix format --check-formatted`
   - Run static analysis: `mix credo` (if configured)
   - Run dialyzer: `mix dialyzer` (if configured)
   - Check test coverage if configured: `mix test --cover`

## Output Structure

Return a well-formatted markdown report with the following structure:

```markdown
# PR Review: {branch_name}

**PR Number:** {pr_number or "N/A"}
**Status:** {✅ PASS or ❌ FAIL (based on blocking issues)}

## Summary

{2-3 sentences: what the PR does and the most important problems found}

## Test Results

- **Tests:** {PASS or FAIL or SKIPPED}
- **Format Check:** {PASS or FAIL or SKIPPED}
- **Credo:** {PASS or FAIL or SKIPPED}
- **Dialyzer:** {PASS or FAIL or SKIPPED}

## Issues Found

### 🔴 BLOCKER: {Issue Title}
**File:** `{file_path}:{line_number}`
**Category:** {category}

**Current Code:**
```elixir
{actual problematic code from the file}
```

**Problem:**
{Detailed explanation of what's wrong and why it's a problem}

**Impact:**
{Explain the consequences of not fixing this - performance, reliability, maintainability}

**Suggested Fix:**
```elixir
{concrete code example showing how to fix it}
```

**How to Fix:**
1. {step 1}
2. {step 2}
3. {step 3}

---

### 🟠 MAJOR: {Issue Title}
{same structure as above}

---

### 🟡 MINOR: {Issue Title}
{same structure as above}

---

### ⚪ NITPICK: {Issue Title}
{same structure as above}

---

## Open Questions

Questions the reviewer cannot answer from code alone. The author must address these:

- {question about downstream consumers, deployment order, data impact, etc.}
- {question about necessity of a pattern or wrapper}
- ...

## Summary

**Total Issues:** {count} | Blockers: {count} | Major: {count} | Minor: {count}
```

## Severity Definitions

- **blocker**: Critical issues that prevent merging (broken functionality, test failures, supervision tree issues)
- **major**: Important issues that should be fixed before merging (maintainability problems, missing tests, inefficient Ecto queries)
- **minor**: Issues that should be addressed but don't block merging (minor code smell, missing typespecs)
- **nitpick**: Style or preference issues (formatting, naming conventions, documentation)

## Example Issue Format

Illustrative example (format only; judge each issue on its merits):

```markdown
### 🟠 MAJOR: N+1 Query Problem in get_users_with_posts
**File:** `lib/my_app/accounts/user.ex:67`
**Category:** ecto

**Current Code:**
```elixir
def get_users_with_posts do
  users = Repo.all(User)
  Enum.map(users, fn user ->
    Map.put(user, :posts, Repo.all(from p in Post, where: p.user_id == ^user.id))
  end)
end
```

**Problem:**
N+1 query problem - fetching posts separately for each user results in N+1 database queries (1 query for users + 1 query per user for their posts). With 100 users, this creates 101 separate database queries.

**Impact:**
Severe performance degradation with large datasets. Response time increases linearly with the number of users. Under high load, this can lead to database connection pool exhaustion and application timeouts.

**Suggested Fix:**
```elixir
def get_users_with_posts do
  User
  |> Repo.all()
  |> Repo.preload(:posts)
end
```

**How to Fix:**
1. Remove the `Enum.map` and manual query loop
2. Use `Repo.preload(:posts)` to fetch all posts in a single JOIN query
3. Ensure the `:posts` association is properly defined in the User schema
4. This reduces 101 queries to just 1 or 2 efficient queries

---
```

