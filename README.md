# robots-ai-check

**See which AI crawlers your robots.txt lets in: search, user requests and
training, each on its own line.**

Python 3.9+, standard library only. Check a path and optional query against
selected robots.txt tokens. This implements part of RFC 9309. It combines
matching groups, prefers the longest normalized rule (Allow wins ties),
and supports `*` and final `$`. Results describe rules, not live access.

- Search indexing: OAI-SearchBot, Claude-SearchBot, PerplexityBot
- User-requested fetches: ChatGPT-User, Claude-User, Perplexity-User
- Training crawlers: GPTBot, ClaudeBot
- Google-Extended controls uses of content. CCBot collects Common Crawl data.

Use a regular UTF-8 file or a trusted HTTPS URL (including redirects).
Inputs over 512 KiB fail. Fetches have a 15 s socket timeout and, on POSIX,
a 15 s total deadline. HTTPS alone does not exclude private networks.

## Quick Start

```bash
python3 greeneggs_robots_ai_check.py --url https://greeneggs.ai/robots.txt --path /
python3 greeneggs_robots_ai_check.py --file ./robots.txt --path /pricing --json
```

The first command, run on our own site on 23 Dec 2026 (3 of its 10 lines):

```text
Token              Role         Status   Rule
OAI-SearchBot      AI Search    ALLOWED  Allow: /$ (OAI-SearchBot)
ChatGPT-User       User fetch   ALLOWED  Allow: /$ (ChatGPT-User)
GPTBot             AI Training  BLOCKED  Disallow: / (GPTBot)
```

## Why We Built It

A `Disallow: /` in a search crawler's group can block indexing while a separate
training group remains allowed. User-requested fetches may follow other policies.

Built by [GreenEggs.ai](https://greeneggs.ai/) · Read our guide on [llms.txt and robots.txt for AI bots](https://greeneggs.ai/geo/llms-txt-robots-txt).

## License

MIT
