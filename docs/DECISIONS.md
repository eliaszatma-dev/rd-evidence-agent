# Decisions

Design choices for the R&D Evidence Agent. Each entry: the decision, the options considered, and why.

## Template

### YYYY-MM-DD — Decision title
- **Decision:**
- **Options considered:**
- **Why:**

### 2026-12-06 — Pin top-level package versions
- **Decision:** requirements.txt pins exact versions (`==`) of the seven packages we use directly.
- **Options considered:** unpinned names; pin everything via `pip freeze`; pin only top-level packages.
- **Why:** pinning means the project installs the same way next month; pinning only top-level keeps the file short and readable.
