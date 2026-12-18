# Deploy and Host a Next.js site with a Claude Code agent team with Railway

A ready Next.js site, online over HTTPS in one click, with a team of Claude Code agents and a safety guard already in
its repository. You change the site by talking to Claude Code in plain words; the agents review and test before a
change goes out.

## About Hosting a Next.js site with a Claude Code agent team

This template deploys a small Next.js (App Router) site as a standalone server, built by its Dockerfile, with a health
route (`/api/sante`) checked by Railway on every deploy. Its repository also carries what we use to run a production
site with Claude Code: six specialised agents (reviewer, QA, SRE, security, FinOps, project lead) that check before a
change goes out and never modify anything themselves; a PreToolUse guard that refuses the most dangerous actions
(reading a password file, sending something to an unknown site, wiping a project); a rules file to fill in; and an
installation assistant that wires the guard on your computer (`python install.py --sur-place`). The guard reduces risk;
it is not a security boundary.

## Common Use Cases

- Put a personal or independent project online in minutes, with HTTPS, without renting or configuring a server.
- Let Claude Code change the site for you, with reviewers and tests before each change.
- Start a side project on a safe base: secrets refused, unknown sites blocked, irreversible actions stopped.
- Learn a sound way of working with coding agents (three control levels, pre-change sheet).

## Dependencies for a Next.js site with a Claude Code agent team Hosting

- Node.js 22 (in the Docker image), Next.js 16, React 19.
- On your computer, to change the site: Claude Code (paid Anthropic plan) and Python 3.10+ for the guard.

### Deployment Dependencies

- Next.js: https://nextjs.org
- Claude Code: https://code.claude.com
- Going further (optional, paid): the full method, in French and English, with an installation assistant —
  https://buy.polar.sh/polar_cl_Lsyt1X5nD6w16cinXvkPaAKgZ3FUlPNnCjpSO2G2xBG

Cost on Railway: about $5/month on the Hobby plan for a small, always-on site (estimate; usage is metered). First steps:
`PREMIERS-PAS.md`. Licence: MIT. Independent template, not affiliated with Anthropic. A Kaynly Lab template.
