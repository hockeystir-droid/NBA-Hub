# Mascot art pipeline

Original mascot characters for all 30 teams (based on nickname, city and colors; not the official mascots, no logos).

Files: `nba_mascots.json` (30-team data) · `style.json` (model, size, retries, shared style + prompt template) ·
`prompt_builder.py` · `image_client.py` (API call, retries) · `generate.py` (CLI) · `.env.example` · `tests/test_mascot_art.py`

Setup (from the project root, venv active):

    cp mascot_art/.env.example .env      # then open .env and paste your OPENAI_API_KEY (never in chat, never in git)
    python mascot_art/tests/test_mascot_art.py
    python -m mascot_art.generate --team BOS --dry-run     # read the prompt, spends nothing
    python -m mascot_art.generate --team BOS --quality low # cheap draft
    python -m mascot_art.generate --team BOS --force --keep-old   # redo, keeping the old one as BOS.prev.png

Tune the look in `style.json` ("style_block", "template") and per team in `nba_mascots.json`. Results: `output/mascots/`.
Safeguards: `--dry-run`, `--quality low` drafts, never overwrites without `--force`, retries with backoff only on 429/5xx/network
errors (a 400 policy/prompt error stops at once), `max_images_per_run` for the coming batch runner, every call logged to `log.jsonl`.
