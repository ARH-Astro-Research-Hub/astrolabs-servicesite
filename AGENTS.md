# AstroLabs engineering instructions
Build ASTRA, a hybrid traditional Vedic astrology / modern personalized report product. Read docs/CURRENT_SPRINT.md first, then relevant specifications, not the entire repository.
- Order: calculation engine (VedAstro), intelligence (OpenAI), generative UI, Figma product implementation, commercialization.
- Codex and Claude Code are equal feature developers. Each owns an independent branch/worktree and delivers working code, integration and manual test instructions. No separate review/testing agents. Founder manually accepts features and supplies astrology expertise.
- Keep FastAPI/Next.js/PostgreSQL monorepo; no unnecessary microservices, dependencies, or paid tools. Do not redesign frontend during calculation milestone.
- Use VedAstro as sole ephemeris/calculation provider; inspect installed SDK and reuse cached data before adding calls. Pure local derived methods are encouraged. No provider migration.
- Never invent calculations, scores, or unapproved astrology conventions. Preserve precision, provenance, cache versions and existing API compatibility. Separate calculated facts from traditional interpretations.
- Minimal tests: basic compilation, relevant existing tests and focused mathematical boundary/reference checks. Do not remove existing tests or weaken security. Founder handles functional acceptance.
- Use subscription-authenticated coding agents; no paid API calls or extra credits without approval. Mock AI in development. Runtime AI is OpenAI Responses API only when its milestone begins.
- Coordinate shared interfaces before parallel work; no simultaneous edits to shared files. Do not deploy, touch production DB, expose secrets, or merge without owner approval.
- At finish: commit scoped changes, open PR, give manual verification steps, assumptions, remaining issues. Update a task-specific handoff; integration owner updates shared docs/HANDOFF.md after merge.
Skills: .agents/skills/ (Claude copies in .claude/skills/). Read only applicable skill.

